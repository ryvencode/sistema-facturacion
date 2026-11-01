import sqlite3
from contextlib import contextmanager
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"


@contextmanager
def _connect():
    """Abre una conexion y gestiona su cierre y transaccion."""
    connection = sqlite3.connect(DB_PATH)

    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _normalize_required_text(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"El {field_name} del producto es obligatorio.")

    return value.strip()


def _normalize_optional_text(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("La descripcion del producto debe ser un texto.")

    value = value.strip()
    return value or None


def _validate_positive_id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError("El identificador del producto debe ser un entero positivo.")

    return value


def _validate_price(value):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError("El precio debe ser un entero positivo en centavos.")

    return value


def _validate_stock(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            "Las existencias deben ser un entero no negativo."
        )

    return value


def _product_to_dict(row):
    return dict(row) if row is not None else None


def _escape_like_term(term):
    """Escapa los caracteres especiales de LIKE usando barra invertida."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def register_product(
    codigo,
    nombre,
    precio_centavos,
    cantidad_existencias=0,
    descripcion=None,
):
    """Registra un producto y devuelve su ID."""
    codigo = _normalize_required_text(codigo, "codigo")
    nombre = _normalize_required_text(nombre, "nombre")
    precio_centavos = _validate_price(precio_centavos)
    cantidad_existencias = _validate_stock(cantidad_existencias)
    descripcion = _normalize_optional_text(descripcion)

    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO productos (
                codigo, nombre, descripcion, precio_centavos,
                cantidad_existencias
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                codigo,
                nombre,
                descripcion,
                precio_centavos,
                cantidad_existencias,
            ),
        )
        return cursor.lastrowid


def get_product_by_id(product_id):
    """Busca un producto por su ID, este activo o no."""
    product_id = _validate_positive_id(product_id)

    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM productos WHERE id = ?",
            (product_id,),
        ).fetchone()

    return _product_to_dict(row)


def list_products(include_inactive=False):
    """Devuelve productos ordenados por nombre."""
    query = "SELECT * FROM productos"
    if not include_inactive:
        query += " WHERE activo = 1"
    query += " ORDER BY nombre COLLATE NOCASE"

    with _connect() as connection:
        rows = connection.execute(query).fetchall()

    return [dict(row) for row in rows]


def search_products(term, include_inactive=False):
    """Busca productos por codigo o nombre."""
    term = (term or "").strip()
    if not term:
        return list_products(include_inactive)

    pattern = f"%{_escape_like_term(term)}%"
    query = """
        SELECT *
        FROM productos
        WHERE (
            codigo LIKE ? ESCAPE '\\'
            OR nombre LIKE ? ESCAPE '\\'
        )
    """
    parameters = [pattern, pattern]
    if not include_inactive:
        query += " AND activo = 1"
    query += " ORDER BY nombre COLLATE NOCASE"

    with _connect() as connection:
        rows = connection.execute(query, parameters).fetchall()

    return [dict(row) for row in rows]


def get_available_stock(product_id):
    """Devuelve las existencias de un producto o None si no existe."""
    product_id = _validate_positive_id(product_id)

    with _connect() as connection:
        row = connection.execute(
            "SELECT cantidad_existencias FROM productos WHERE id = ?",
            (product_id,),
        ).fetchone()

    return row["cantidad_existencias"] if row is not None else None


def update_product(
    product_id,
    codigo,
    nombre,
    precio_centavos,
    cantidad_existencias,
    descripcion=None,
):
    """Actualiza un producto y devuelve si ya existia."""
    product_id = _validate_positive_id(product_id)
    codigo = _normalize_required_text(codigo, "codigo")
    nombre = _normalize_required_text(nombre, "nombre")
    precio_centavos = _validate_price(precio_centavos)
    cantidad_existencias = _validate_stock(cantidad_existencias)
    descripcion = _normalize_optional_text(descripcion)

    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE productos
            SET codigo = ?,
                nombre = ?,
                descripcion = ?,
                precio_centavos = ?,
                cantidad_existencias = ?
            WHERE id = ?
            """,
            (
                codigo,
                nombre,
                descripcion,
                precio_centavos,
                cantidad_existencias,
                product_id,
            ),
        )
        return cursor.rowcount > 0


def deactivate_product(product_id):
    """Desactiva un producto sin borrar su historial de facturas."""
    product_id = _validate_positive_id(product_id)

    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE productos
            SET activo = 0
            WHERE id = ? AND activo = 1
            """,
            (product_id,),
        )
        return cursor.rowcount > 0
