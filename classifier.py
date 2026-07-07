"""
classifier.py
Clasifica cada solicitud entrante en una categoría de negocio y una prioridad.

Incluye dos estrategias, activables según necesidad:
1. Reglas por palabras clave (rápido, sin costo, buen punto de partida).
2. Gancho para modelo de lenguaje (Claude/OpenAI) o modelo ML entrenado,
   útil cuando el volumen o la ambigüedad del texto lo justifique.
"""

import re

# --- 1. Clasificación basada en reglas -------------------------------------

"""REGLAS_CATEGORIA = {
    "soporte_tecnico": [r"\berror\b", r"no funciona", r"falla", r"caíd[oa]", r"bug"],
    "facturacion": [r"factura", r"pago", r"cobro", r"cartera", r"nota crédito"],
    "solicitud_informacion": [r"informaci[oó]n", r"consulta", r"duda", r"c[oó]mo"],
    "queja_reclamo": [r"queja", r"reclamo", r"inconformidad", r"molest[oa]"],
    "nuevo_requerimiento": [r"solicito", r"necesito", r"requiero", r"nueva funcionalidad"],
}"""


REGLAS_CATEGORIA = {
    "soporte_tecnico": [
        # Originales
        r"\berror\b", r"no funciona", r"falla", r"caíd[oa]", r"bug",
        # Nuevas sugerencias (Infraestructura, accesos y bloqueos)
        r"caid[oa]", r"no carga", r"lento", r"bloque[ado|o]", r"no ingresa", 
        r"caid[oa]", r"pantallazo", r"crash", r"congel[ado|o]", r"caer",
        r"desconectado", r"sin acceso", r"no responde", r"error\s*\d+",  # Captura "error 500", "error 404", etc.
        r"problema de red", r"fall[oó] de sistema", r"interrupci[oó]n del servicio", r"problema de inicio de sesi[oó]n"
    ],
    
    "facturacion": [
        # Originales
        r"factura", r"pago", r"cobro", r"cartera", r"nota crédito",
        # Nuevas sugerencias (Transacciones, recibos y pasarelas)
        r"nota cr[eé]dito", r"recibo", r"comprobante", r"transferencia", r"saldo", 
        r"cuenta de cobro", r"costo", r"tarifa", r"precio", r"suscripci[oó]n", 
        r"renovaci[oó]n", r"cobrado", r"descuento", r"reembolso", r"devoluci[oó]n", 
        r"pago fallido", r"pago rechazado", r"pasarela de pago", r"transacci[oó]n"
    ],
    
    "solicitud_informacion": [
        # Originales
        r"informaci[oó]n", r"consulta", r"duda", r"c[oó]mo",
        # Nuevas sugerencias (Preguntas frecuentes y onboarding)
        r"saber si", r"quisiera saber", r"d[oó]nde", r"cu[aá]l", r"gu[ií]a", 
        r"manual", r"tutorial", r"requisito", r"precio", r"planes", 
        r"ayuda con", r"explicaci[oó]n", r"pregunta", r"informaci[oó]n adicional", r"detalles sobre", r"pasos para", r"documentaci[oó]n"
    ],
    
    "queja_reclamo": [
        # Originales
        r"queja", r"reclamo", r"inconformidad", r"molest[oa]",
        # Nuevas sugerencias (Insatisfacción severa y escalamientos)
        r"mal servicio", r"p[eé]simo", r"descontent[oa]", r"insatisfech[oa]", 
        r"decepci[oó]n", r"incumplimiento", r"demora", r"malo", r"porquer[ií]a",
        r"ya no quiero", r"cancelar", r"exijo", r"atenci[oó]n al cliente",r"responsabilidad", r"compensaci[oó]n", r"indemnizaci[oó]n"
    ],
    
    "nuevo_requerimiento": [
        # Originales
        r"solicito", r"necesito", r"requiero", r"nueva funcionalidad",
        # Nuevas sugerencias (Mejoras, cambios y desarrollo)
        r"me gustar[ií]a que", r"podr[ií]an agregar", r"mejora", r"cambio", 
        r"modificaci[oó]n", r"actualizaci[oó]n", r"opci[oó]n de", r"implementar", 
        r"crear un[ao]", r"ajuste", r"desarrollo", r"personalizaci[oó]n", r"extensi[oó]n", r"integraci[oó]n",
        r"implementaci[oó]n", r"adaptaci[oó]n", r"propuesta de mejora"
    ],
}

PALABRAS_URGENCIA_ALTA = [r"urgente", r"inmediato", r"cr[ií]tico", r"caído en producción"]


def clasificar_por_reglas(texto: str) -> dict:
    texto_low = texto.lower()

    categoria = "sin_clasificar"
    for cat, patrones in REGLAS_CATEGORIA.items():
        if any(re.search(p, texto_low) for p in patrones):
            categoria = cat
            break

    prioridad = "alta" if any(re.search(p, texto_low) for p in PALABRAS_URGENCIA_ALTA) else "media"

    return {"categoria": categoria, "prioridad": prioridad}


# --- 2. Gancho para clasificación con modelo de lenguaje --------------------

def clasificar_con_llm(texto: str) -> dict:
    """
    Placeholder para integrar un modelo de lenguaje (p. ej. Claude vía API)
    cuando las reglas no sean suficientes (texto ambiguo, múltiples idiomas, etc).

    Ejemplo de uso real (requiere ANTHROPIC_API_KEY configurada):

        import anthropic
        client = anthropic.Anthropic()
        prompt = f'''Clasifica la siguiente solicitud en una de estas categorías:
        soporte_tecnico, facturacion, solicitud_informacion, queja_reclamo, nuevo_requerimiento.
        Responde solo con JSON: {{"categoria": "...", "prioridad": "alta|media|baja"}}

        Solicitud: {texto}'''
        response = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=100,
            messages=[{"role": "user", "content": prompt}],
        )
        # parsear response.content[0].text como JSON
    """
    raise NotImplementedError("Integrar según proveedor de modelo elegido")


def clasificar(texto: str, usar_llm: bool = False) -> dict:
    if usar_llm:
        try:
            return clasificar_con_llm(texto)
        except NotImplementedError:
            pass  # fallback a reglas si el LLM aún no está configurado
    return clasificar_por_reglas(texto)
