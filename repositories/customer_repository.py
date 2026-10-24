import sqlite3
from contextlib import contextmanager
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"


@contextmanager
def _connect():
    """Abre una conexion y gestiona su cierre y transaccion"""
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


def _normalize_optional(value):
    """Convierte los textos vacios en None"""
    if value is None:
        return None

    value = value.strip()
    return value or None


def _customer_to_dict(row):
    """Convierte una fila de SQLite en un diccionario"""
    return dict(row) if row is not None else None


def register_customer(
    nombre,
    documento=None,
    telefono=None,
    direccion=None,
    correo=None,
):
    """Registra un cliente y devuelve su ID"""
    if not nombre or not nombre.strip():
        raise ValueError("El nombre del cliente es obligatorio.")

    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO clientes (
                nombre, documento, telefono, direccion, correo
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                nombre.strip(),
                _normalize_optional(documento),
                _normalize_optional(telefono),
                _normalize_optional(direccion),
                _normalize_optional(correo),
            ),
        )

        return cursor.lastrowid


def get_customer_by_id(customer_id):
    """Busca al cliente por su ID, este activo o no"""
    with _connect() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM clientes
            WHERE id = ?
            """,
            (customer_id,),
        ).fetchone()

    return _customer_to_dict(row)


def list_customers(include_inactive=False):
    """Devuelve los clientes ordenados por su nombre"""
    query = "SELECT * FROM clientes"
    parameters = ()

    if not include_inactive:
        query += " WHERE activo = 1"

    query += " ORDER BY nombre COLLATE NOCASE"

    with _connect() as connection:
        rows = connection.execute(query, parameters).fetchall()

    return [dict(row) for row in rows]


def search_customers(term, include_inactive=False):
    """Busca clientes por su nombre, documento, telefono o correo"""
    term = (term or "").strip()

    if not term:
        return list_customers(include_inactive)

    pattern = f"%{term}%"

    query = """
        SELECT *
        FROM clientes
        WHERE (
            nombre LIKE ?
            OR documento LIKE ?
            OR telefono LIKE ?
            OR correo LIKE ?
        )
    """
    parameters = [pattern, pattern, pattern, pattern]

    if not include_inactive:
        query += " AND activo = 1"

    query += " ORDER BY nombre COLLATE NOCASE"

    with _connect() as connection:
        rows = connection.execute(query, parameters).fetchall()

    return [dict(row) for row in rows]


def update_customer(
    customer_id,
    nombre,
    documento=None,
    telefono=None,
    direccion=None,
    correo=None,
):
    """Actualiza los datos del cliente y devuelve si ya existia."""
    if not nombre or not nombre.strip():
        raise ValueError("El nombre del cliente es obligatorio.")

    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE clientes
            SET nombre = ?,
                documento = ?,
                telefono = ?,
                direccion = ?,
                correo = ?
            WHERE id = ?
            """,
            (
                nombre.strip(),
                _normalize_optional(documento),
                _normalize_optional(telefono),
                _normalize_optional(direccion),
                _normalize_optional(correo),
                customer_id,
            ),
        )

        return cursor.rowcount > 0


def deactivate_customer(customer_id):
    """Desactiva al cliente sin borrar su historial de facturas"""
    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE clientes
            SET activo = 0
            WHERE id = ? AND activo = 1
            """,
            (customer_id,),
        )

        return cursor.rowcount > 0
