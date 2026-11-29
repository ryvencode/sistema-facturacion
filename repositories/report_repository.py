import sqlite3
from datetime import datetime, date
from pathlib import Path
from contextlib import contextmanager

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"

@contextmanager
def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
    finally:
        connection.close()

def _validate_date(value):
    if value is None:
        return None

    if isinstance(value, date):
        return value.isoformat()

    try:
        datetime.strptime(value, "%Y-%m-%d")
        return value
    except (TypeError, ValueError):
        raise ValueError("La fecha debe tener el formato YYYY-MM-DD.")

def get_sales_report(start_date=None, end_date=None):
    start_date = _validate_date(start_date)
    end_date = _validate_date(end_date)

    if start_date and end_date and start_date > end_date:
        raise ValueError(
            "La fecha inicial no puede ser posterior a la fecha final."
        )

    query = """
        SELECT
            f.id,
            f.numero_factura,
            c.nombre AS cliente,
            f.fecha_emision,
            f.subtotal_centavos,
            f.impuesto_centavos,
            f.total_centavos
        FROM facturas f
        INNER JOIN clientes c ON c.id = f.cliente_id
        WHERE f.estado = 'emitida'
    """

    params = []

    if start_date:
        query += " AND f.fecha_emision >= ?"
        params.append(start_date)

    if end_date:
        query += " AND f.fecha_emision < date(?, '+1 day')"
        params.append(end_date)

    query += " ORDER BY f.fecha_emision DESC, f.id DESC"

    with _connect() as connection:
        rows = connection.execute(query, params).fetchall()

    return [dict(row) for row in rows]


def get_sales_summary(start_date=None, end_date=None):
    start_date = _validate_date(start_date)
    end_date = _validate_date(end_date)

    if start_date and end_date and start_date > end_date:
        raise ValueError(
            "La fecha inicial no puede ser posterior a la fecha final."
        )

    query = """
        SELECT
            COUNT(*) AS cantidad_facturas,
            COALESCE(SUM(f.subtotal_centavos), 0) AS subtotal_centavos,
            COALESCE(SUM(f.impuesto_centavos), 0) AS impuesto_centavos,
            COALESCE(SUM(f.total_centavos), 0) AS total_centavos
        FROM facturas f
        WHERE f.estado = 'emitida'
    """

    params = []

    if start_date:
        query += " AND f.fecha_emision >= ?"
        params.append(start_date)

    if end_date:
        query += " AND f.fecha_emision < date(?, '+1 day')"
        params.append(end_date)

    with _connect() as connection:
        row = connection.execute(query, params).fetchone()

    return dict(row)

def get_purchases_report(start_date=None, end_date=None):
    start_date = _validate_date(start_date)
    end_date = _validate_date(end_date)

    if start_date and end_date and start_date > end_date:
        raise ValueError(
            "La fecha inicial no puede ser posterior a la fecha final."
        )

    query = """
        SELECT
            c.id,
            c.numero_compra,
            p.nombre AS proveedor,
            c.fecha,
            c.subtotal_centavos,
            c.itbis_centavos AS impuesto_centavos,
            c.total_centavos
        FROM compras c
        INNER JOIN proveedores p ON p.id = c.proveedor_id
        WHERE 1 = 1
    """
    
    params = []

    if start_date:
        query += " AND c.fecha >= ?"
        params.append(start_date)

    if end_date:
        query += " AND c.fecha < date(?, '+1 day')"
        params.append(end_date)

    query += " ORDER BY c.fecha DESC, c.id DESC"

    with _connect() as connection:
        rows = connection.execute(query, params).fetchall()

    return [dict(row) for row in rows]

def get_inventory_report(low_stock_threshold=5):
    if (
        not isinstance(low_stock_threshold, int)
        or isinstance(low_stock_threshold, bool)
        or low_stock_threshold < 0
    ):
        raise ValueError(
            "El límite de existencias debe ser un entero mayor o igual a cero."
        )

    query = """
        SELECT
            id,
            codigo,
            nombre,
            descripcion,
            precio_centavos,
            cantidad_existencias,
            activo,
            CASE
                WHEN cantidad_existencias = 0 THEN 'Sin existencias'
                WHEN cantidad_existencias <= ? THEN 'Stock bajo'
                ELSE 'Disponible'
            END AS estado_inventario
        FROM productos
        ORDER BY nombre ASC
    """

    with _connect() as connection:
        rows = connection.execute(
            query,
            (low_stock_threshold,)
        ).fetchall()

    return [dict(row) for row in rows]



def get_customers_report():
    query = """
        SELECT
            id,
            nombre,
            documento,
            telefono,
            direccion,
            correo,
            activo
        FROM clientes
        ORDER BY nombre ASC
    """

    with _connect() as connection:
        rows = connection.execute(query).fetchall()

    return [dict(row) for row in rows]
