import sqlite3
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"
_BASIS_POINTS_PER_WHOLE = 10_000
_SQLITE_MAX_INTEGER = 9_223_372_036_854_775_807


@contextmanager
def _connect():
    """Abre una conexion y revierte la compra completa ante un error."""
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
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value <= 0
        or value > _SQLITE_MAX_INTEGER
    ):
        raise ValueError(f"{field_name} debe ser un entero positivo.")
    return value


def _validate_nonnegative_integer(value, field_name):
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 0
        or value > _SQLITE_MAX_INTEGER
    ):
        raise ValueError(f"{field_name} debe ser un entero no negativo.")
    return value


def _checked_add(left, right, field_name):
    if left > _SQLITE_MAX_INTEGER - right:
        raise ValueError(f"{field_name} excede el limite de enteros de SQLite.")
    return left + right


def _checked_multiply(left, right, field_name):
    if left and right > _SQLITE_MAX_INTEGER // left:
        raise ValueError(f"{field_name} excede el limite de enteros de SQLite.")
    return left * right


def _normalize_items(items):
    """Valida y consolida lineas con el mismo producto y mismo costo."""
    if isinstance(items, (str, bytes)):
        raise ValueError("Los productos de la compra deben ser una coleccion.")
    try:
        iterator = iter(items)
    except TypeError as error:
        raise ValueError("Los productos de la compra deben ser una coleccion.") from error

    lines = {}
    for item in iterator:
        if not isinstance(item, Mapping):
            raise ValueError(
                "Cada producto debe indicar product_id, quantity y unit_cost_centavos."
            )
        try:
            product_id = item["product_id"]
            quantity = item["quantity"]
            unit_cost = item["unit_cost_centavos"]
        except KeyError as error:
            raise ValueError(
                "Cada producto debe indicar product_id, quantity y unit_cost_centavos."
            ) from error

        product_id = _validate_positive_id(
            product_id, "El identificador del producto"
        )
        quantity = _validate_positive_id(quantity, "La cantidad")
        unit_cost = _validate_nonnegative_integer(
            unit_cost, "El costo unitario"
        )
        previous = lines.get(product_id)
        if previous is not None and previous["unit_cost"] != unit_cost:
            raise ValueError(
                "Un producto repetido debe conservar el mismo costo unitario."
            )
        if previous is None:
            lines[product_id] = {"quantity": quantity, "unit_cost": unit_cost}
        else:
            previous["quantity"] = _checked_add(
                previous["quantity"], quantity, "La cantidad consolidada"
            )

    if not lines:
        raise ValueError("La compra debe incluir al menos un producto.")
    return lines


def _next_purchase_number(connection):
    """Genera COM-00000001 de forma serializada por BEGIN IMMEDIATE."""
    candidate = connection.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM compras"
    ).fetchone()[0]
    while True:
        purchase_number = f"COM-{candidate:08d}"
        exists = connection.execute(
            "SELECT 1 FROM compras WHERE numero_compra = ?", (purchase_number,)
        ).fetchone()
        if exists is None:
            return purchase_number
        candidate += 1


def _insert_purchase_detail(connection, purchase_id, product_id, quantity, cost):
    connection.execute(
        """
        INSERT INTO detalles_compra (
            compra_id, producto_id, cantidad, costo_unitario_centavos,
            subtotal_linea_centavos
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (purchase_id, product_id, quantity, cost, quantity * cost),
    )


def get_purchase_by_id(purchase_id):
    """Devuelve una compra registrada o ``None`` si no existe."""
    purchase_id = _validate_positive_id(
        purchase_id, "El identificador de la compra"
    )
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM compras WHERE id = ?", (purchase_id,)
        ).fetchone()
    return dict(row) if row is not None else None


def create_purchase(proveedor_id, usuario_id, items, itbis_basis_points=1800):
    """Registra una compra confirmada e incrementa el inventario.

    ``items`` debe contener diccionarios con ``product_id``, ``quantity`` y
    ``unit_cost_centavos``. Devuelve el ID de la compra creada.
    """
    proveedor_id = _validate_positive_id(
        proveedor_id, "El identificador del proveedor"
    )
    usuario_id = _validate_positive_id(usuario_id, "El identificador del usuario")
    lines = _normalize_items(items)
    itbis_basis_points = _validate_nonnegative_integer(
        itbis_basis_points, "La tasa de ITBIS"
    )

    with _connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        supplier = connection.execute(
            "SELECT activo FROM proveedores WHERE id = ?", (proveedor_id,)
        ).fetchone()
        if supplier is None:
            raise ValueError("El proveedor no existe.")
        if supplier["activo"] != 1:
            raise ValueError("El proveedor esta inactivo.")

        user = connection.execute(
            "SELECT activo FROM usuarios WHERE id = ?", (usuario_id,)
        ).fetchone()
        if user is None:
            raise ValueError("El usuario no existe.")
        if user["activo"] != 1:
            raise ValueError("El usuario esta inactivo.")

        subtotal_centavos = 0
        for product_id, line in lines.items():
            product = connection.execute(
                "SELECT activo, cantidad_existencias FROM productos WHERE id = ?",
                (product_id,),
            ).fetchone()
            if product is None:
                raise ValueError(f"El producto con ID {product_id} no existe.")
            if product["activo"] != 1:
                raise ValueError(f"El producto con ID {product_id} esta inactivo.")
            line_subtotal = _checked_multiply(
                line["quantity"], line["unit_cost"], "El subtotal de la linea"
            )
            subtotal_centavos = _checked_add(
                subtotal_centavos, line_subtotal, "El subtotal de la compra"
            )

        itbis_centavos = (
            subtotal_centavos * itbis_basis_points + 5_000
        ) // _BASIS_POINTS_PER_WHOLE
        _validate_nonnegative_integer(itbis_centavos, "El ITBIS")
        total_centavos = _checked_add(
            subtotal_centavos, itbis_centavos, "El total de la compra"
        )
        purchase_number = _next_purchase_number(connection)
        cursor = connection.execute(
            """
            INSERT INTO compras (
                numero_compra, proveedor_id, usuario_id, subtotal_centavos,
                itbis_basis_points, itbis_centavos, total_centavos
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                purchase_number,
                proveedor_id,
                usuario_id,
                subtotal_centavos,
                itbis_basis_points,
                itbis_centavos,
                total_centavos,
            ),
        )
        purchase_id = cursor.lastrowid

        for product_id, line in lines.items():
            # La lectura previa fue hecha en la misma transaccion; se vuelve a
            # proteger el limite antes de delegar el incremento a SQLite.
            product = connection.execute(
                "SELECT cantidad_existencias FROM productos WHERE id = ?",
                (product_id,),
            ).fetchone()
            _checked_add(
                product["cantidad_existencias"],
                line["quantity"],
                "Las existencias del producto",
            )
            update = connection.execute(
                """
                UPDATE productos
                SET cantidad_existencias = cantidad_existencias + ?
                WHERE id = ? AND activo = 1
                """,
                (line["quantity"], product_id),
            )
            if update.rowcount != 1:
                raise ValueError(f"El producto con ID {product_id} no esta disponible.")
            _insert_purchase_detail(
                connection,
                purchase_id,
                product_id,
                line["quantity"],
                line["unit_cost"],
            )

        return purchase_id
