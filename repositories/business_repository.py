import sqlite3
import re
from contextlib import contextmanager
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"
_FIELDS = ("nombre_comercial", "razon_social", "rnc", "telefono", "correo", "direccion", "ciudad", "provincia", "pais", "logo_path")
_EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_PHONE_PATTERN = re.compile(r"^[0-9+() .-]{7,25}$")
_RNC_PATTERN = re.compile(r"^[0-9-]{9,13}$")

@contextmanager
def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def _require_active_admin(connection, administrator_id):
    if isinstance(administrator_id, bool) or not isinstance(administrator_id, int) or administrator_id <= 0:
        raise PermissionError("No tiene permisos para administrar el negocio.")
    row = connection.execute("SELECT rol, activo FROM usuarios WHERE id = ?", (administrator_id,)).fetchone()
    if row is None or row["rol"] != "admin" or row["activo"] != 1:
        raise PermissionError("No tiene permisos para administrar el negocio.")

def _normalize(values):
    result = {}
    for field in _FIELDS:
        value = values[field]
        if value is not None and not isinstance(value, str):
            raise ValueError(f"{field} debe ser un texto.")
        result[field] = value.strip() if isinstance(value, str) else None
        if field != "nombre_comercial":
            result[field] = result[field] or None
    if not result["nombre_comercial"]:
        raise ValueError("El nombre comercial es obligatorio.")
    if result["correo"] and not _EMAIL_PATTERN.fullmatch(result["correo"]):
        raise ValueError("correo no tiene un formato válido.")
    if result["telefono"] and not _PHONE_PATTERN.fullmatch(result["telefono"]):
        raise ValueError("telefono no tiene un formato válido.")
    if result["rnc"] and not _RNC_PATTERN.fullmatch(result["rnc"]):
        raise ValueError("rnc debe contener entre 9 y 13 dígitos, con guiones opcionales.")
    return result

def get_business():
    with _connect() as connection:
        row = connection.execute("SELECT * FROM negocio WHERE id = 1").fetchone()
    return dict(row) if row else None

def save_business(administrator_id, nombre_comercial, razon_social=None, rnc=None, telefono=None, correo=None, direccion=None, ciudad=None, provincia=None, pais=None, logo_path=None):
    values = _normalize(locals())
    columns = ", ".join(_FIELDS)
    marks = ", ".join("?" for _ in _FIELDS)
    updates = ", ".join(f"{field} = excluded.{field}" for field in _FIELDS)
    with _connect() as connection:
        _require_active_admin(connection, administrator_id)
        connection.execute(f"INSERT INTO negocio (id, {columns}) VALUES (1, {marks}) ON CONFLICT(id) DO UPDATE SET {updates}, fecha_actualizacion = CURRENT_TIMESTAMP", tuple(values[field] for field in _FIELDS))
    return get_business()

update_business = save_business