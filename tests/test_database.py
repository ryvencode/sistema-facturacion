import sqlite3
from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"


def test_base_de_datos():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        # se inicia una transaccion para no conservar datos de prueba
        connection.execute("BEGIN")

        # 1. se registra un cliente
        cursor = connection.execute("""
            INSERT INTO clientes (nombre, telefono, correo)
            VALUES (?, ?, ?)
        """, ("Cliente de prueba", "8095550101",
              "prueba@example.com"))

        cliente_id = cursor.lastrowid

        # 2. se registra un producto
        cursor = connection.execute("""
            INSERT INTO productos (
                codigo, nombre, precio_centavos,
                cantidad_existencias
            )
            VALUES (?, ?, ?, ?)
        """, ("MOU-TEST", "Mouse de prueba", 150000, 5))

        producto_id = cursor.lastrowid

        # 3. se crea una factura asociada al cliente
        connection.execute("""
            INSERT INTO facturas (
                numero_factura, cliente_id, estado,
                subtotal_centavos, impuesto_centavos,
                total_centavos
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, ("FAC-TEST-001", cliente_id, "emitida",
              150000, 0, 150000))

        factura_id = connection.execute("""
            SELECT id
            FROM facturas
            WHERE numero_factura = ?
        """, ("FAC-TEST-001",)).fetchone()[0]

        # 4. se asocia el producto a la factura
        connection.execute("""
            INSERT INTO detalles_factura (
                factura_id, producto_id, cantidad,
                precio_unitario_centavos,
                subtotal_linea_centavos
            )
            VALUES (?, ?, ?, ?, ?)
        """, (factura_id, producto_id, 1, 150000, 150000))

        # 5. se comprueba que el total de la factura sea correcto
        factura = connection.execute("""
            SELECT total_centavos
            FROM facturas
            WHERE id = ?
        """, (factura_id,)).fetchone()

        assert factura is not None
        assert factura[0] == 150000

        # 6. se comprueba que la base de datos rechaza una factura asociada a un cliente 
        # inexistente
        try:
            connection.execute("""
                INSERT INTO facturas (
                    numero_factura, cliente_id, estado,
                    subtotal_centavos, impuesto_centavos,
                    total_centavos
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, ("FAC-INVALIDA", -999, "emitida",
                  100, 0, 100))

            raise AssertionError(
                "Se acepto una factura con un cliente inexistente."
            )

        except sqlite3.IntegrityError:
            pass

        print("OK: cliente registrado")
        print("OK: producto registrado")
        print("OK: factura y detalle relacionados")
        print("OK: total de factura verificado")
        print("OK: clave foranea comprobada")
        print("Todas las pruebas finalizaron correctamente")

    finally:
        # se deshacen las operaciones de prueba
        connection.rollback()
        connection.close()


if __name__ == "__main__":
    test_base_de_datos()
