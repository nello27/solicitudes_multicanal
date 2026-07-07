"""
teams_connector.py
Captura mensajes de canales/chats de Microsoft Teams.

Dos caminos posibles (a decidir en la Fase 1):
1. Graph API (polling): GET /teams/{team-id}/channels/{channel-id}/messages
   - Más simple de implementar, requiere permisos ChannelMessage.Read.All.
2. Bot de Teams (Bot Framework, tiempo real): recibe cada mensaje como webhook
   apenas se envía, sin necesidad de polling. Requiere registrar un bot en
   Azure Bot Service y publicarlo en el canal/organización.

Se recomienda la opción 2 a mediano plazo por ser event-driven, pero la
opción 1 permite arrancar más rápido.

Estado actual: se optó por la opción 2 (webhook del Bot, ver
procesar_webhook_bot más abajo, expuesto en dashboard/app.py). La función
obtener_mensajes_canal queda como referencia para cuando se decida sumar
polling vía Graph API; no está conectada a main.py todavía porque falta
definir cómo se obtendrá el access_token (client credentials / app
registrada en Azure AD).
"""

from datetime import datetime


def obtener_mensajes_canal(access_token: str, team_id: str, channel_id: str) -> list[dict]:
    """
    GET https://graph.microsoft.com/v1.0/teams/{team_id}/channels/{channel_id}/messages
    """
    # TODO: reemplazar por llamada real con requests.get(...)
    mensajes_crudos = []

    return [_normalizar_mensaje(m, team_id, channel_id) for m in mensajes_crudos]


def _normalizar_mensaje(mensaje_crudo: dict, team_id: str, channel_id: str) -> dict:
    return {
        "canal": "teams",
        "origen_detalle": f"{team_id}/{channel_id}",
        "remitente": mensaje_crudo.get("from", {}).get("user", {}).get("displayName"),
        "fecha_recibido": mensaje_crudo.get("createdDateTime", datetime.utcnow().isoformat()),
        "asunto": None,
        "contenido": mensaje_crudo.get("body", {}).get("content", ""),
        "id_externo": mensaje_crudo.get("id"),
    }


def procesar_webhook_bot(payload: dict) -> dict:
    """
    Punto de entrada si se opta por un Bot de Teams en tiempo real:
    el Bot Framework envía un POST por cada mensaje/actividad.
    """
    return {
        "canal": "teams",
        "origen_detalle": payload.get("channelData", {}).get("channel", {}).get("id"),
        "remitente": payload.get("from", {}).get("name"),
        "fecha_recibido": payload.get("timestamp", datetime.utcnow().isoformat()),
        "asunto": None,
        "contenido": payload.get("text", ""),
        "id_externo": payload.get("id"),
    }
