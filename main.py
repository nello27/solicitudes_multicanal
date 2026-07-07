"""
main.py
Orquestador del pipeline: ingesta -> clasificación -> base de datos maestra.

Canales:
- Email (Gmail + Outlook/Microsoft 365): captura vía IMAP, por polling
  periódico (se ejecuta cada N minutos con un scheduler: cron, Task
  Scheduler, Azure Function con Timer Trigger).
- Teams y WhatsApp: en tiempo real vía webhooks. Ver dashboard/app.py, que
  expone los endpoints Flask que reciben los POST de cada proveedor.

Credenciales IMAP: se leen desde variables de entorno (archivo .env local,
ver .env.example). Nunca se hardcodean en el código.
"""

from dotenv import load_dotenv
import os

from db import init_db, insertar_solicitud, existe_id_externo
from classifier import clasificar
from ingestion import imap_connector

load_dotenv()

# Un solo conector IMAP sirve tanto para Gmail como para Outlook/Microsoft 365.
# Cada cuenta se activa agregando su usuario y contraseña de aplicación al .env;
# el host tiene un valor por defecto para no tener que repetirlo.
CUENTAS_IMAP = [
    {"prefijo": "GMAIL", "host_default": "imap.gmail.com"},
    {"prefijo": "MS365", "host_default": "outlook.office365.com"},
]


def procesar_y_guardar(solicitud_normalizada: dict, usar_llm: bool = False):
    if existe_id_externo(solicitud_normalizada["id_externo"], solicitud_normalizada["canal"]):
        return  # ya procesada, evita duplicados

    texto_para_clasificar = (
        f"{solicitud_normalizada.get('asunto') or ''} {solicitud_normalizada['contenido']}"
    )
    resultado = clasificar(texto_para_clasificar, usar_llm=usar_llm)

    solicitud_normalizada["categoria"] = resultado["categoria"]
    solicitud_normalizada["prioridad"] = resultado["prioridad"]

    insertar_solicitud(solicitud_normalizada)


def ciclo_polling():
    """Se ejecuta periódicamente para revisar las cuentas de correo por IMAP."""
    correos = []

    for cuenta in CUENTAS_IMAP:
        prefijo = cuenta["prefijo"]
        usuario = os.environ.get(f"{prefijo}_IMAP_USER")
        password = os.environ.get(f"{prefijo}_IMAP_PASSWORD")
        if not usuario or not password:
            continue  # cuenta no configurada en el .env, se omite

        host = os.environ.get(f"{prefijo}_IMAP_HOST", cuenta["host_default"])
        puerto = int(os.environ.get(f"{prefijo}_IMAP_PORT", "993"))

        correos += imap_connector.obtener_correos_imap(host, usuario, password, puerto=puerto)

    for solicitud in correos:
        procesar_y_guardar(solicitud)

    return len(correos)


if __name__ == "__main__":
    init_db()
    total = ciclo_polling()
    print(f"Ciclo de ingesta completado. Correos revisados: {total}")
