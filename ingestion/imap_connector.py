"""
imap_connector.py
Lee correos nuevos vía IMAP. Sirve como alternativa (o complemento) a
Microsoft Graph API / Gmail API: un solo conector funciona para Gmail,
Microsoft 365 o cualquier proveedor que exponga IMAP.

Configuración típica:

    Gmail:
        host = "imap.gmail.com"
        puerto = 993
        usuario = "tu_correo@gmail.com"
        password = "contraseña de aplicación" (NO la contraseña normal;
                   se genera en https://myaccount.google.com/apppasswords,
                   requiere verificación en 2 pasos activa)

    Microsoft 365 / Outlook:
        host = "outlook.office365.com"
        puerto = 993
        usuario = "tu_correo@empresa.com"
        password = "contraseña de aplicación" (requiere que el administrador
                   del tenant habilite autenticación IMAP/SMTP y MFA con
                   contraseñas de aplicación)

Notas:
- La conexión es por SSL (puerto 993).
- Se recomienda guardar host/usuario/password en variables de entorno,
  nunca en el código (ver sección de seguridad en la propuesta).
"""

import imaplib
import email
from email.header import decode_header
from datetime import datetime


def _decodificar(valor):
    if not valor:
        return ""
    partes = decode_header(valor)
    resultado = ""
    for texto, codificacion in partes:
        if isinstance(texto, bytes):
            resultado += texto.decode(codificacion or "utf-8", errors="ignore")
        else:
            resultado += texto
    return resultado


def _extraer_cuerpo(mensaje) -> str:
    if mensaje.is_multipart():
        for parte in mensaje.walk():
            tipo = parte.get_content_type()
            disposicion = str(parte.get("Content-Disposition", ""))
            if tipo == "text/plain" and "attachment" not in disposicion:
                payload = parte.get_payload(decode=True)
                if payload:
                    return payload.decode(parte.get_content_charset() or "utf-8", errors="ignore")
        return ""
    else:
        payload = mensaje.get_payload(decode=True)
        if payload:
            return payload.decode(mensaje.get_content_charset() or "utf-8", errors="ignore")
        return ""


def obtener_correos_imap(host: str, usuario: str, password: str,
                          carpeta: str = "INBOX", solo_no_leidos: bool = True,
                          puerto: int = 993, limite: int = 50) -> list[dict]:
    """
    Se conecta a un servidor IMAP y devuelve los correos ya normalizados
    al formato común usado por el resto del pipeline.
    """
    correos = []

    conexion = imaplib.IMAP4_SSL(host, puerto)
    try:
        conexion.login(usuario, password)
        conexion.select(carpeta)

        criterio = "UNSEEN" if solo_no_leidos else "ALL"
        _, datos = conexion.search(None, criterio)
        ids = datos[0].split()[-limite:]  # los últimos N para no sobrecargar

        for id_msg in ids:
            _, msg_data = conexion.fetch(id_msg, "(RFC822)")
            mensaje_crudo = email.message_from_bytes(msg_data[0][1])

            fecha = mensaje_crudo.get("Date")
            try:
                fecha_iso = email.utils.parsedate_to_datetime(fecha).isoformat()
            except Exception:
                fecha_iso = datetime.utcnow().isoformat()

            correos.append({
                "canal": "email",
                "origen_detalle": f"imap:{host}",
                "remitente": _decodificar(mensaje_crudo.get("From")),
                "fecha_recibido": fecha_iso,
                "asunto": _decodificar(mensaje_crudo.get("Subject")),
                "contenido": _extraer_cuerpo(mensaje_crudo),
                "id_externo": mensaje_crudo.get("Message-ID") or id_msg.decode(),
            })
    finally:
        try:
            conexion.close()
        except Exception:
            pass
        conexion.logout()

    return correos
