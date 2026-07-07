"""
db.py
Base de datos maestra que centraliza las solicitudes provenientes de todos los canales
(Email - Microsoft 365 / Gmail, Teams, WhatsApp).

Usa SQLite para el prototipo. En producción se recomienda migrar a PostgreSQL
(mismo esquema, cambiando el driver de conexión).
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

# Ruta absoluta (junto a este archivo) para que main.py y dashboard/app.py
# siempre lean/escriban la MISMA base de datos, sin importar desde qué
# directorio de trabajo se ejecuten. Configurable vía DB_PATH para apuntar
# a un Volume persistente en despliegues (ej. Railway), donde el sistema
# de archivos del contenedor no sobrevive entre despliegues.
DB_PATH = os.environ.get("DB_PATH") or str(Path(__file__).resolve().parent / "solicitudes_master.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS solicitudes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    canal           TEXT NOT NULL,              -- 'email' | 'teams' | 'whatsapp'
    origen_detalle  TEXT,                       -- ej: cuenta de correo, canal de Teams, numero de WhatsApp
    remitente       TEXT,
    fecha_recibido  TEXT NOT NULL,
    asunto          TEXT,
    contenido       TEXT NOT NULL,
    categoria       TEXT,                       -- resultado de la clasificación
    prioridad       TEXT,                       -- alta | media | baja
    estado          TEXT DEFAULT 'nuevo',        -- nuevo | en_proceso | resuelto
    id_externo      TEXT,                       -- id original del mensaje en el sistema origen
    metadata_json   TEXT,                       -- info adicional específica del canal
    fecha_procesado TEXT
);

CREATE INDEX IF NOT EXISTS idx_canal ON solicitudes(canal);
CREATE INDEX IF NOT EXISTS idx_categoria ON solicitudes(categoria);
CREATE INDEX IF NOT EXISTS idx_estado ON solicitudes(estado);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def insertar_solicitud(solicitud: dict) -> int:
    """
    solicitud: dict con llaves canal, origen_detalle, remitente, fecha_recibido,
    asunto, contenido, categoria, prioridad, id_externo, metadata_json (opcional)
    """
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO solicitudes
                (canal, origen_detalle, remitente, fecha_recibido, asunto,
                 contenido, categoria, prioridad, id_externo, metadata_json, fecha_procesado)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                solicitud.get("canal"),
                solicitud.get("origen_detalle"),
                solicitud.get("remitente"),
                solicitud.get("fecha_recibido"),
                solicitud.get("asunto"),
                solicitud.get("contenido"),
                solicitud.get("categoria"),
                solicitud.get("prioridad"),
                solicitud.get("id_externo"),
                solicitud.get("metadata_json"),
                datetime.utcnow().isoformat(),
            ),
        )
        return cur.lastrowid


def existe_id_externo(id_externo: str, canal: str) -> bool:
    """Evita duplicados al reprocesar el mismo mensaje (idempotencia)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM solicitudes WHERE id_externo = ? AND canal = ? LIMIT 1",
            (id_externo, canal),
        ).fetchone()
        return row is not None


def resumen_por_canal():
    with get_conn() as conn:
        return conn.execute(
            "SELECT canal, COUNT(*) as total FROM solicitudes GROUP BY canal"
        ).fetchall()


def resumen_por_categoria():
    with get_conn() as conn:
        return conn.execute(
            "SELECT categoria, COUNT(*) as total FROM solicitudes GROUP BY categoria"
        ).fetchall()


def listar_solicitudes(limit=200):
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM solicitudes ORDER BY fecha_recibido DESC LIMIT ?", (limit,)
        ).fetchall()


def listar_solicitudes_filtradas(canal=None, categoria=None, prioridad=None, estado=None):
    condiciones = []
    parametros = []
    for columna, valor in (("canal", canal), ("categoria", categoria),
                            ("prioridad", prioridad), ("estado", estado)):
        if valor:
            condiciones.append(f"{columna} = ?")
            parametros.append(valor)

    where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""
    with get_conn() as conn:
        return conn.execute(
            f"SELECT * FROM solicitudes {where} ORDER BY fecha_recibido DESC", parametros
        ).fetchall()


def listar_por_categoria(categoria: str):
    with get_conn() as conn:
        return conn.execute(
            "SELECT id, asunto, contenido FROM solicitudes WHERE categoria = ?", (categoria,)
        ).fetchall()


def actualizar_clasificacion(id_solicitud: int, categoria: str, prioridad: str):
    with get_conn() as conn:
        conn.execute(
            "UPDATE solicitudes SET categoria = ?, prioridad = ? WHERE id = ?",
            (categoria, prioridad, id_solicitud),
        )
