"""
whatsapp_connector.py
Aún queda por definir el proveedor de WhatsApp. Este módulo deja lista la
interfaz común para que, sin importar cuál se escoja, el resto del pipeline
(clasificador, base de datos, dashboard) no tenga que cambiar.

Opciones típicas y su forma de recibir mensajes:

- WhatsApp Business API oficial (Meta Cloud API):
  Meta envía un webhook POST a una URL pública cada vez que llega un mensaje.
  Requiere: cuenta de WhatsApp Business verificada + número de teléfono.

- Proveedor (Twilio, 360dialog, MessageBird, etc.):
  Mismo modelo de webhook, pero gestionado por el proveedor; suele ser más
  rápido de aprovisionar y tiene mejor soporte/documentación, con un costo
  mensual o por mensaje.

Ambos casos terminan en la misma función: procesar_webhook_whatsapp(payload).
Cuando se defina el proveedor, solo hay que ajustar el parseo del payload
(la estructura JSON del webhook cambia levemente entre Meta directo y Twilio).
"""

from datetime import datetime


def procesar_webhook_whatsapp(payload: dict, proveedor: str = "meta_cloud_api") -> dict:
    if proveedor == "meta_cloud_api":
        # Estructura típica del webhook de Meta Cloud API
        entry = payload.get("entry", [{}])[0]
        cambios = entry.get("changes", [{}])[0].get("value", {})
        mensaje = cambios.get("messages", [{}])[0]
        return {
            "canal": "whatsapp",
            "origen_detalle": proveedor,
            "remitente": mensaje.get("from"),
            "fecha_recibido": datetime.utcfromtimestamp(
                int(mensaje.get("timestamp", 0))
            ).isoformat() if mensaje.get("timestamp") else datetime.utcnow().isoformat(),
            "asunto": None,
            "contenido": mensaje.get("text", {}).get("body", ""),
            "id_externo": mensaje.get("id"),
        }
    elif proveedor == "twilio":
        # Twilio envía application/x-www-form-urlencoded, no JSON
        return {
            "canal": "whatsapp",
            "origen_detalle": proveedor,
            "remitente": payload.get("From"),
            "fecha_recibido": datetime.utcnow().isoformat(),
            "asunto": None,
            "contenido": payload.get("Body", ""),
            "id_externo": payload.get("MessageSid"),
        }
    else:
        raise ValueError(f"Proveedor de WhatsApp no soportado aún: {proveedor}")
