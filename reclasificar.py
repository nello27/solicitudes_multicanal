"""
reclasificar.py
Vuelve a aplicar las reglas actuales de classifier.py a solicitudes ya
guardadas en la base de datos. Útil después de ampliar/ajustar
REGLAS_CATEGORIA, ya que la categoría se calcula una sola vez al insertar
y no se recalcula sola cuando cambian las reglas.

Uso:
    python reclasificar.py                  -> solo las que están en "sin_clasificar"
    python reclasificar.py --categoria X     -> solo las que están en la categoría X
    python reclasificar.py --todas           -> todas las solicitudes de la base de datos
"""

import argparse
import sys

from db import listar_por_categoria, actualizar_clasificacion, get_conn
from classifier import clasificar

sys.stdout.reconfigure(errors="replace")


def reclasificar(categoria_origen: str | None, usar_llm: bool = False) -> int:
    if categoria_origen is None:
        with get_conn() as conn:
            filas = conn.execute("SELECT id, asunto, contenido FROM solicitudes").fetchall()
    else:
        filas = listar_por_categoria(categoria_origen)

    actualizadas = 0
    for fila in filas:
        texto = f"{fila['asunto'] or ''} {fila['contenido']}"
        resultado = clasificar(texto, usar_llm=usar_llm)
        actualizar_clasificacion(fila["id"], resultado["categoria"], resultado["prioridad"])
        print(f"  id={fila['id']} -> categoria={resultado['categoria']} prioridad={resultado['prioridad']}", flush=True)
        actualizadas += 1

    return actualizadas


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reclasifica solicitudes ya guardadas.")
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument("--categoria", help="Reclasificar solo esta categoría (ej. sin_clasificar)")
    grupo.add_argument("--todas", action="store_true", help="Reclasificar todas las solicitudes")
    args = parser.parse_args()

    if args.todas:
        objetivo = None
        print("Reclasificando TODAS las solicitudes...")
    else:
        objetivo = args.categoria or "sin_clasificar"
        print(f"Reclasificando solicitudes con categoria='{objetivo}'...")

    total = reclasificar(objetivo)
    print(f"\nListo. {total} solicitud(es) actualizada(s).")
