"""
test_imap_connection.py
Prueba rápida y aislada de la conexión IMAP para cada cuenta configurada
en el .env, sin pasar por el clasificador ni la base de datos.

Uso:
    python test_imap_connection.py
"""

from dotenv import load_dotenv
import os
import sys

from ingestion import imap_connector

load_dotenv()

# La consola de Windows (cp1252) no soporta emojis u otros caracteres fuera
# de ese charset; sin esto, un correo con emoji en el asunto haría fallar el print.
sys.stdout.reconfigure(errors="replace")

CUENTAS_IMAP = [
    {"prefijo": "GMAIL", "host_default": "imap.gmail.com"},
    {"prefijo": "MS365", "host_default": "outlook.office365.com"},
]


def main():
    alguna_configurada = False

    for cuenta in CUENTAS_IMAP:
        prefijo = cuenta["prefijo"]
        usuario = os.environ.get(f"{prefijo}_IMAP_USER")
        password = os.environ.get(f"{prefijo}_IMAP_PASSWORD")

        if not usuario or not password:
            print(f"[{prefijo}] omitida: falta {prefijo}_IMAP_USER o {prefijo}_IMAP_PASSWORD en .env")
            continue

        alguna_configurada = True
        host = os.environ.get(f"{prefijo}_IMAP_HOST", cuenta["host_default"])
        puerto = int(os.environ.get(f"{prefijo}_IMAP_PORT", "993"))

        print(f"[{prefijo}] conectando a {host}:{puerto} como {usuario} ...")
        try:
            correos = imap_connector.obtener_correos_imap(
                host, usuario, password, puerto=puerto, solo_no_leidos=True
            )
            print(f"[{prefijo}] OK - login correcto. Correos no leidos encontrados: {len(correos)}")
            for c in correos[:3]:
                print(f"    - {c['remitente']} | {c['asunto']}")
        except Exception as e:
            print(f"[{prefijo}] ERROR: {type(e).__name__}: {e}")

    if not alguna_configurada:
        print("\nNo hay ninguna cuenta configurada en .env todavia.")
        print("Edita el archivo .env (en la raiz del proyecto) y completa al menos una cuenta.")


if __name__ == "__main__":
    main()
