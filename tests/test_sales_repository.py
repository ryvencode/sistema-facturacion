import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import sales_repository as sales


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"


class TestSalesRepository(unittest.TestCase):
    def setUp(self):
        self.database_uri = (
            f"file:sales-{self._testMethodName}?mode=memory&cache=shared"
        )
        original_connect = sqlite3.connect
        self.connection = original_connect(self.database_uri, uri=True)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.connect_patch = patch.object(
            sales.sqlite3,
            "connect",
            lambda _path: original_connect(self.database_uri, uri=True),
        )
        self.connect_patch.start()

    def tearDown(self):
        self.connect_patch.stop()
        self.connection.close()

    def _customer(self, active=1):
        cursor = self.connection.execute(
            "INSERT INTO clientes (nombre, activo) VALUES (?, ?)",
            ("Cliente", active),
        )
        self.connection.commit()
        return cursor.lastrowid

    def _product(self, price=100, stock=10, active=1, code="PROD-1"):
        cursor = self.connection.execute(
            """
            INSERT INTO productos (
                codigo, nombre, precio_centavos, cantidad_existencias, activo
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (code, code, price, stock, active),
        )
        self.connection.commit()
        return cursor.lastrowid

    def _invoice(self, invoice_id):
        return self.connection.execute(
            "SELECT * FROM facturas WHERE id = ?", (invoice_id,)
        ).fetchone()

    def test_registra_factura_y_conserva_precio_historico(self):
        customer_id = self._customer()
        product_id = self._product(price=1_250, stock=4)
        invoice_id = sales.create_invoice(customer_id, [{"product_id": product_id, "quantity": 2}])
        invoice = self._invoice(invoice_id)
        self.assertEqual(
            sales.get_invoice_by_id(invoice_id)["numero_factura"],
            "FAC-00000001",
        )
        detail = self.connection.execute(
            "SELECT * FROM detalles_factura WHERE factura_id = ?", (invoice_id,)
        ).fetchone()
        self.assertEqual(invoice["numero_factura"], "FAC-00000001")
        self.assertEqual(invoice["estado"], "emitida")
        self.assertEqual(invoice["subtotal_centavos"], 2_500)
        self.assertEqual(invoice["impuesto_centavos"], 450)
        self.assertEqual(invoice["total_centavos"], 2_950)
        self.assertEqual(detail["precio_unitario_centavos"], 1_250)
        self.assertEqual(detail["subtotal_linea_centavos"], 2_500)

    def test_registra_varios_productos_y_descuenta_existencias(self):
        customer_id = self._customer()
        first_id = self._product(price=100, stock=5)
        second_id = self._product(price=250, stock=6, code="PROD-2")
        invoice_id = sales.create_invoice(customer_id, [
            {"product_id": first_id, "quantity": 2},
            {"product_id": second_id, "quantity": 3},
        ])
        self.assertEqual(self._invoice(invoice_id)["subtotal_centavos"], 950)
        self.assertEqual(
            self.connection.execute("SELECT COUNT(*) FROM detalles_factura").fetchone()[0], 2
        )
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (first_id,)).fetchone()[0], 3
        )
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (second_id,)).fetchone()[0], 3
        )

    def test_consolida_lineas_repetidas(self):
        customer_id = self._customer()
        product_id = self._product(price=100, stock=10)
        invoice_id = sales.create_invoice(customer_id, [
            {"product_id": product_id, "quantity": 2},
            {"product_id": product_id, "quantity": 3},
        ], itbis_basis_points=0)
        detail = self.connection.execute(
            "SELECT cantidad FROM detalles_factura WHERE factura_id = ?", (invoice_id,)
        ).fetchone()
        self.assertEqual(detail["cantidad"], 5)
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (product_id,)).fetchone()[0], 5
        )

    def test_calcula_itbis_con_tasa_distinta_y_redondea(self):
        customer_id = self._customer()
        product_id = self._product(price=110)
        invoice_id = sales.create_invoice(customer_id, [{"product_id": product_id, "quantity": 1}], 500)
        invoice = self._invoice(invoice_id)
        self.assertEqual(invoice["impuesto_centavos"], 6)
        self.assertEqual(invoice["total_centavos"], 116)

    def test_rechaza_cliente_inexistente_o_inactivo(self):
        product_id = self._product()
        with self.assertRaises(ValueError):
            sales.create_invoice(999, [{"product_id": product_id, "quantity": 1}])
        inactive_customer_id = self._customer(active=0)
        with self.assertRaises(ValueError):
            sales.create_invoice(inactive_customer_id, [{"product_id": product_id, "quantity": 1}])

    def test_rechaza_producto_inexistente_o_inactivo(self):
        customer_id = self._customer()
        with self.assertRaises(ValueError):
            sales.create_invoice(customer_id, [{"product_id": 999, "quantity": 1}])
        inactive_product_id = self._product(active=0)
        with self.assertRaises(ValueError):
            sales.create_invoice(customer_id, [{"product_id": inactive_product_id, "quantity": 1}])

    def test_rechaza_cantidades_ids_y_tasas_invalidas(self):
        customer_id = self._customer()
        product_id = self._product()
        invalid_items = (
            [], [{"product_id": product_id, "quantity": 0}],
            [{"product_id": product_id, "quantity": -1}],
            [{"product_id": product_id, "quantity": 1.5}],
            [{"product_id": True, "quantity": 1}],
        )
        for items in invalid_items:
            with self.subTest(items=items):
                with self.assertRaises(ValueError):
                    sales.create_invoice(customer_id, items)
        for rate in (-1, 1.5, "1800", True):
            with self.subTest(rate=rate):
                with self.assertRaises(ValueError):
                    sales.create_invoice(customer_id, [{"product_id": product_id, "quantity": 1}], rate)

    def test_existencias_insuficientes_no_deja_cambios(self):
        customer_id = self._customer()
        product_id = self._product(stock=1)
        with self.assertRaises(ValueError):
            sales.create_invoice(customer_id, [{"product_id": product_id, "quantity": 2}])
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (product_id,)).fetchone()[0], 1
        )
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM facturas").fetchone()[0], 0)

    def test_rollback_si_falla_un_detalle(self):
        customer_id = self._customer()
        first_id = self._product(stock=4)
        second_id = self._product(stock=4, code="PROD-2")
        original_insert = sales._insert_invoice_detail

        def fail_on_second_detail(connection, invoice_id, product_id, quantity, price):
            if product_id == second_id:
                raise sqlite3.IntegrityError("fallo simulado")
            original_insert(connection, invoice_id, product_id, quantity, price)

        with patch.object(sales, "_insert_invoice_detail", fail_on_second_detail):
            with self.assertRaises(sqlite3.IntegrityError):
                sales.create_invoice(customer_id, [
                    {"product_id": first_id, "quantity": 1},
                    {"product_id": second_id, "quantity": 1},
                ])
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM facturas").fetchone()[0], 0)
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM detalles_factura").fetchone()[0], 0)
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (first_id,)).fetchone()[0], 4
        )
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (second_id,)).fetchone()[0], 4
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
