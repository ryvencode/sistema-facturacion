import sqlite3
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"
_BASIS_POINTS_PER_WHOLE = 10_000


@contextmanager
def _connect():
    """Abre una conexion y revierte la venta completa ante un error."""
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


def _validate_positive_id(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{field_name} debe ser un entero positivo.")
    return value


def _validate_basis_points(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("La tasa de ITBIS debe ser un entero no negativo.")
    return value


def _normalize_items(items):
    """Valida y consolida lineas con claves product_id y quantity."""
    if isinstance(items, (str, bytes)):
        raise ValueError("Los productos de la venta deben ser una coleccion.")

    try:
        iterator = iter(items)
    except TypeError as error:
        raise ValueError("Los productos de la venta deben ser una coleccion.") from error

    quantities = {}
    for item in iterator:
        if not isinstance(item, Mapping):
            raise ValueError("Cada producto debe indicar product_id y quantity.")
        try:
            product_id = item["product_id"]
            quantity = item["quantity"]
        except KeyError as error:
            raise ValueError(
                "Cada producto debe indicar product_id y quantity."
            ) from error

        product_id = _validate_positive_id(product_id, "El identificador del producto")
        quantity = _validate_positive_id(quantity, "La cantidad")
        quantities[product_id] = quantities.get(product_id, 0) + quantity

    if not quantities:
        raise ValueError("La factura debe incluir al menos un producto.")
    return quantities


def _next_invoice_number(connection):
    """Genera FAC-00000001 de forma serializada por BEGIN IMMEDIATE."""
    candidate = connection.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM facturas"
    ).fetchone()[0]
    while True:
        invoice_number = f"FAC-{candidate:08d}"
        exists = connection.execute(
            "SELECT 1 FROM facturas WHERE numero_factura = ?",
            (invoice_number,),
        ).fetchone()
        if exists is None:
            return invoice_number
        candidate += 1


def _insert_invoice_detail(connection, invoice_id, product_id, quantity, price):
    """Inserta una linea conservando el precio vigente al emitir."""
    connection.execute(
        """
        INSERT INTO detalles_factura (
            factura_id, producto_id, cantidad, precio_unitario_centavos,
            subtotal_linea_centavos
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (invoice_id, product_id, quantity, price, quantity * price),
    )


def get_invoice_by_id(invoice_id):
    """Devuelve una factura emitida, o ``None`` si no existe."""
    invoice_id = _validate_positive_id(invoice_id, "El identificador de la factura")
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM facturas WHERE id = ?", (invoice_id,)
        ).fetchone()
    return dict(row) if row is not None else None


def create_invoice(cliente_id, items, itbis_basis_points=1800):
    """Emite una factura y descuenta sus existencias en una transaccion.

    ``items`` debe ser un iterable de diccionarios con ``product_id`` y
    ``quantity``. Devuelve el ID de la factura creada.
    """
    cliente_id = _validate_positive_id(cliente_id, "El identificador del cliente")
    quantities = _normalize_items(items)
    itbis_basis_points = _validate_basis_points(itbis_basis_points)

    with _connect() as connection:
        # Impide que otra venta calcule el mismo consecutivo o stock al mismo
        # tiempo que esta venta antes de finalizar sus descuentos.
        connection.execute("BEGIN IMMEDIATE")

        customer = connection.execute(
            "SELECT activo FROM clientes WHERE id = ?", (cliente_id,)
        ).fetchone()
        if customer is None:
            raise ValueError("El cliente no existe.")
        if customer["activo"] != 1:
            raise ValueError("El cliente esta inactivo.")

        lines = []
        subtotal_centavos = 0
        for product_id, quantity in quantities.items():
            product = connection.execute(
                """
                SELECT precio_centavos, cantidad_existencias, activo
                FROM productos
                WHERE id = ?
                """,
                (product_id,),
            ).fetchone()
            if product is None:
                raise ValueError(f"El producto con ID {product_id} no existe.")
            if product["activo"] != 1:
                raise ValueError(f"El producto con ID {product_id} esta inactivo.")
            if quantity > product["cantidad_existencias"]:
                raise ValueError(
                    f"Existencias insuficientes para el producto con ID {product_id}."
                )

            price = product["precio_centavos"]
            subtotal_centavos += quantity * price
            lines.append((product_id, quantity, price))

        impuesto_centavos = (
            subtotal_centavos * itbis_basis_points + 5_000
        ) // _BASIS_POINTS_PER_WHOLE
        total_centavos = subtotal_centavos + impuesto_centavos
        invoice_number = _next_invoice_number(connection)
        cursor = connection.execute(
            """
            INSERT INTO facturas (
                numero_factura, cliente_id, estado, subtotal_centavos,
                impuesto_centavos, total_centavos
            )
            VALUES (?, ?, 'emitida', ?, ?, ?)
            """,
            (
                invoice_number,
                cliente_id,
                subtotal_centavos,
                impuesto_centavos,
                total_centavos,
            ),
        )
        invoice_id = cursor.lastrowid

        for product_id, quantity, price in lines:
            update = connection.execute(
                """
                UPDATE productos
                SET cantidad_existencias = cantidad_existencias - ?
                WHERE id = ?
                  AND activo = 1
                  AND cantidad_existencias >= ?
                """,
                (quantity, product_id, quantity),
            )
            if update.rowcount != 1:
                raise ValueError(
                    f"Existencias insuficientes para el producto con ID {product_id}."
                )
            _insert_invoice_detail(
                connection, invoice_id, product_id, quantity, price
            )

        return invoice_id
