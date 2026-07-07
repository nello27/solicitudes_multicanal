"""
dashboard/app.py
- Sirve el panel visual (HTML + Bootstrap + Chart.js) con el resumen de solicitudes.
- Expone endpoints de webhook para recibir mensajes en tiempo real
  (Teams Bot, WhatsApp) sin necesidad de polling.

Ejecutar: python app.py   (usa host=0.0.0.0 para exponerlo detrás de un
túnel/reverse proxy cuando se conecten los webhooks reales de Meta/Azure).
"""

import sys
import os
import threading
import time
import csv
import io
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

from flask import Flask, render_template, jsonify, request, Response

from db import init_db, listar_solicitudes, listar_solicitudes_filtradas, resumen_por_canal, resumen_por_categoria
from main import procesar_y_guardar, ciclo_polling
from reclasificar import reclasificar
from ingestion import whatsapp_connector, teams_connector

app = Flask(__name__)
init_db()

# Segundos entre revisiones de las cuentas de correo por IMAP. El refresco
# visual del dashboard (cada 20s, ver index.html) solo relee la base de
# datos; sin este hilo nada vuelve a consultar Gmail/Outlook por nuevos
# correos mientras el panel está abierto.
INTERVALO_POLLING_IMAP_SEGUNDOS = int(os.environ.get("INTERVALO_POLLING_SEGUNDOS", "60"))


def _loop_polling_imap():
    while True:
        try:
            total = ciclo_polling()
            if total:
                print(f"[polling IMAP] {total} correo(s) revisado(s)", flush=True)
        except Exception as e:
            print(f"[polling IMAP] error: {e}", flush=True)
        time.sleep(INTERVALO_POLLING_IMAP_SEGUNDOS)


# Segundos entre reintentos de clasificación para las solicitudes que quedaron
# en "sin_clasificar". Nota: esto solo ayuda cuando el texto no matcheaba las
# reglas vigentes al insertar; si editas classifier.py con el servidor
# corriendo, este hilo sigue usando la versión que quedó cargada en memoria
# al arrancar el proceso — hay que reiniciar el servidor para tomar reglas
# nuevas (Python no recarga módulos ya importados en caliente).
INTERVALO_RECLASIFICACION_SEGUNDOS = int(os.environ.get("INTERVALO_RECLASIFICACION_SEGUNDOS", "300"))


def _loop_reclasificacion():
    while True:
        time.sleep(INTERVALO_RECLASIFICACION_SEGUNDOS)
        try:
            total = reclasificar("sin_clasificar")
            if total:
                print(f"[reclasificacion] {total} solicitud(es) reclasificada(s)", flush=True)
        except Exception as e:
            print(f"[reclasificacion] error: {e}", flush=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/resumen")
def api_resumen():
    return jsonify({
        "por_canal": [dict(r) for r in resumen_por_canal()],
        "por_categoria": [dict(r) for r in resumen_por_categoria()],
    })


@app.route("/api/solicitudes")
def api_solicitudes():
    return jsonify([dict(r) for r in listar_solicitudes()])


@app.route("/api/exportar_csv")
def exportar_csv():
    filas = listar_solicitudes_filtradas(
        canal=request.args.get("canal") or None,
        categoria=request.args.get("categoria") or None,
        prioridad=request.args.get("prioridad") or None,
        estado=request.args.get("estado") or None,
    )

    buffer = io.StringIO()
    escritor = csv.writer(buffer)
    if filas:
        columnas = filas[0].keys()
        escritor.writerow(columnas)
        for fila in filas:
            escritor.writerow([fila[c] for c in columnas])

    # BOM UTF-8 al inicio para que Excel en Windows detecte bien los acentos.
    contenido = "﻿" + buffer.getvalue()

    return Response(
        contenido,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=solicitudes.csv"},
    )


@app.route("/webhook/whatsapp", methods=["POST"])
def webhook_whatsapp():
    payload_json = request.get_json(silent=True)
    if payload_json is not None:
        # Meta Cloud API envía JSON
        solicitud = whatsapp_connector.procesar_webhook_whatsapp(payload_json, proveedor="meta_cloud_api")
    else:
        # Twilio envía application/x-www-form-urlencoded
        solicitud = whatsapp_connector.procesar_webhook_whatsapp(request.form.to_dict(), proveedor="twilio")
    procesar_y_guardar(solicitud)
    return "", 200


@app.route("/webhook/teams", methods=["POST"])
def webhook_teams():
    payload = request.get_json()
    solicitud = teams_connector.procesar_webhook_bot(payload)
    procesar_y_guardar(solicitud)
    return "", 200


# A nivel de módulo (no dentro de "if __name__") para que los hilos arranquen
# también cuando un servidor WSGI de producción (gunicorn) importa este
# archivo, no solo cuando se ejecuta "python app.py" directamente. Con
# gunicorn debe usarse un único worker (--workers 1) para no duplicar estos
# hilos en procesos separados.
threading.Thread(target=_loop_polling_imap, daemon=True).start()
threading.Thread(target=_loop_reclasificacion, daemon=True).start()

if __name__ == "__main__":
    # use_reloader=False: evita que Flask arranque el proceso dos veces
    # (lo que duplicaría el hilo de polling); el auto-reload de templates
    # sigue activo porque depende de debug=True, no del reloader.
    puerto = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", debug=True, use_reloader=False, port=puerto)
