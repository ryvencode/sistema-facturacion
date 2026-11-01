import sqlite3
from contextlib import contextmanager
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"


@contextmanager
def _connect():
    """Abre una conexion y gestiona su cierre y transaccion."""
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _normalize_required_text(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"El {field_name} del proveedor es obligatorio.")
    return value.strip()


def _normalize_optional_text(value, field_name):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"El {field_name} del proveedor debe ser un texto.")
    value = value.strip()
    return value or None


def _validate_positive_id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(
            "El identificador del proveedor debe ser un entero positivo."
        )
    return value


def _escape_like_term(term):
    """Escapa los caracteres especiales de LIKE usando barra invertida."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _supplier_to_dict(row):
    return dict(row) if row is not None else None


def register_supplier(
    nombre,
    documento=None,
    telefono=None,
    direccion=None,
    correo=None,
):
    """Registra un proveedor y devuelve su ID."""
    nombre = _normalize_required_text(nombre, "nombre")
    documento = _normalize_optional_text(documento, "documento")
    telefono = _normalize_optional_text(telefono, "telefono")
    direccion = _normalize_optional_text(direccion, "direccion")
    correo = _normalize_optional_text(correo, "correo")

    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO proveedores (
                nombre, documento, telefono, direccion, correo
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (nombre, documento, telefono, direccion, correo),
        )
        return cursor.lastrowid


def get_supplier_by_id(supplier_id):
    """Busca un proveedor por su ID, este activo o no."""
    supplier_id = _validate_positive_id(supplier_id)
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM proveedores WHERE id = ?", (supplier_id,)
        ).fetchone()
    return _supplier_to_dict(row)


def list_suppliers(include_inactive=False):
    """Devuelve proveedores ordenados por nombre."""
    query = "SELECT * FROM proveedores"
    if not include_inactive:
        query += " WHERE activo = 1"
    query += " ORDER BY nombre COLLATE NOCASE"

    with _connect() as connection:
        rows = connection.execute(query).fetchall()
    return [dict(row) for row in rows]


def search_suppliers(term, include_inactive=False):
    """Busca proveedores por sus campos de contacto disponibles."""
    term = _normalize_optional_text(term, "termino de busqueda")
    if term is None:
        return list_suppliers(include_inactive)

    pattern = f"%{_escape_like_term(term)}%"
    query = """
        SELECT *
        FROM proveedores
        WHERE (
            nombre LIKE ? ESCAPE '\\'
            OR documento LIKE ? ESCAPE '\\'
            OR telefono LIKE ? ESCAPE '\\'
            OR direccion LIKE ? ESCAPE '\\'
            OR correo LIKE ? ESCAPE '\\'
        )
    """
    parameters = [pattern] * 5
    if not include_inactive:
        query += " AND activo = 1"
    query += " ORDER BY nombre COLLATE NOCASE"

    with _connect() as connection:
        rows = connection.execute(query, parameters).fetchall()
    return [dict(row) for row in rows]


def update_supplier(
    supplier_id,
    nombre,
    documento=None,
    telefono=None,
    direccion=None,
    correo=None,
):
    """Actualiza un proveedor sin cambiar su estado y devuelve si existia."""
    supplier_id = _validate_positive_id(supplier_id)
    nombre = _normalize_required_text(nombre, "nombre")
    documento = _normalize_optional_text(documento, "documento")
    telefono = _normalize_optional_text(telefono, "telefono")
    direccion = _normalize_optional_text(direccion, "direccion")
    correo = _normalize_optional_text(correo, "correo")

    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE proveedores
            SET nombre = ?, documento = ?, telefono = ?, direccion = ?, correo = ?
            WHERE id = ?
            """,
            (nombre, documento, telefono, direccion, correo, supplier_id),
        )
        return cursor.rowcount > 0


def deactivate_supplier(supplier_id):
    """Desactiva un proveedor sin eliminar sus datos."""
    supplier_id = _validate_positive_id(supplier_id)
    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE proveedores
            SET activo = 0
            WHERE id = ? AND activo = 1
            """,
            (supplier_id,),
        )
        return cursor.rowcount > 0
