import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import purchase_repository as purchases
from tests.db_test_utils import WorkspaceTemporaryDatabase


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"


class TestPurchaseRepository(unittest.TestCase):
    def setUp(self):
        self.temporary_db = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temporary_db.name)
        self.connection = sqlite3.connect(self.db_path)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.connect_patch = patch.object(purchases, "DB_PATH", self.db_path)
        self.connect_patch.start()

    def tearDown(self):
        self.connect_patch.stop()
        self.connection.close()
        self.temporary_db.cleanup()

    def _supplier(self, active=1):
        cursor = self.connection.execute(
            "INSERT INTO proveedores (nombre, activo) VALUES (?, ?)",
            ("Proveedor", active),
        )
        self.connection.commit()
        return cursor.lastrowid

    def _user(self, active=1):
        cursor = self.connection.execute(
            """
            INSERT INTO usuarios (nombre_usuario, password_hash, rol, activo)
            VALUES (?, 'hash', 'empleado', ?)
            """,
            (f"usuario_{active}_{self.connection.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0]}", active),
        )
        self.connection.commit()
        return cursor.lastrowid

    def _product(self, price=1_000, stock=2, active=1, code="PROD-1"):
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

    def _purchase(self, purchase_id):
        return self.connection.execute(
            "SELECT * FROM compras WHERE id = ?", (purchase_id,)
        ).fetchone()

    def test_registra_compra_con_usuario_numero_itbis_e_historial(self):
        supplier_id = self._supplier()
        user_id = self._user()
        product_id = self._product(price=3_000, stock=2)
        purchase_id = purchases.create_purchase(supplier_id, user_id, [{
            "product_id": product_id, "quantity": 2, "unit_cost_centavos": 1_250,
        }])
        purchase = self._purchase(purchase_id)
        detail = self.connection.execute(
            "SELECT * FROM detalles_compra WHERE compra_id = ?", (purchase_id,)
        ).fetchone()
        self.assertEqual(purchases.get_purchase_by_id(purchase_id)["numero_compra"], "COM-00000001")
        self.assertEqual(purchase["proveedor_id"], supplier_id)
        self.assertEqual(purchase["usuario_id"], user_id)
        self.assertEqual(purchase["subtotal_centavos"], 2_500)
        self.assertEqual(purchase["itbis_basis_points"], 1800)
        self.assertEqual(purchase["itbis_centavos"], 450)
        self.assertEqual(purchase["total_centavos"], 2_950)
        self.assertEqual(detail["costo_unitario_centavos"], 1_250)
        self.assertEqual(detail["subtotal_linea_centavos"], 2_500)
        self.assertEqual(
            self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (product_id,)).fetchone()[0], 4
        )
        self.assertEqual(
            self.connection.execute("SELECT precio_centavos FROM productos WHERE id = ?", (product_id,)).fetchone()[0], 3_000
        )

    def test_registra_varios_productos_y_consolida_repetidos(self):
        supplier_id = self._supplier()
        user_id = self._user()
        first_id = self._product(stock=1)
        second_id = self._product(code="PROD-2", stock=1)
        purchase_id = purchases.create_purchase(supplier_id, user_id, [
            {"product_id": first_id, "quantity": 2, "unit_cost_centavos": 100},
            {"product_id": first_id, "quantity": 3, "unit_cost_centavos": 100},
            {"product_id": second_id, "quantity": 1, "unit_cost_centavos": 250},
        ], itbis_basis_points=0)
        details = self.connection.execute(
            "SELECT producto_id, cantidad FROM detalles_compra WHERE compra_id = ? ORDER BY producto_id", (purchase_id,)
        ).fetchall()
        self.assertEqual([(row["producto_id"], row["cantidad"]) for row in details], [(first_id, 5), (second_id, 1)])
        self.assertEqual(self._purchase(purchase_id)["subtotal_centavos"], 750)

    def test_tasa_alternativa_y_redondeo(self):
        supplier_id = self._supplier()
        user_id = self._user()
        product_id = self._product()
        purchase_id = purchases.create_purchase(supplier_id, user_id, [{
            "product_id": product_id, "quantity": 1, "unit_cost_centavos": 110,
        }], itbis_basis_points=500)
        purchase = self._purchase(purchase_id)
        self.assertEqual(purchase["itbis_centavos"], 6)
        self.assertEqual(purchase["total_centavos"], 116)

    def test_rechaza_producto_repetido_con_costos_distintos(self):
        supplier_id = self._supplier()
        user_id = self._user()
        product_id = self._product()
        with self.assertRaises(ValueError):
            purchases.create_purchase(supplier_id, user_id, [
                {"product_id": product_id, "quantity": 1, "unit_cost_centavos": 100},
                {"product_id": product_id, "quantity": 1, "unit_cost_centavos": 101},
            ])

    def test_rechaza_proveedor_usuario_o_producto_no_disponible(self):
        active_supplier = self._supplier()
        active_user = self._user()
        active_product = self._product()
        item = [{"product_id": active_product, "quantity": 1, "unit_cost_centavos": 100}]
        with self.assertRaises(ValueError):
            purchases.create_purchase(999, active_user, item)
        with self.assertRaises(ValueError):
            purchases.create_purchase(self._supplier(active=0), active_user, item)
        with self.assertRaises(ValueError):
            purchases.create_purchase(active_supplier, 999, item)
        with self.assertRaises(ValueError):
            purchases.create_purchase(active_supplier, self._user(active=0), item)
        with self.assertRaises(ValueError):
            purchases.create_purchase(active_supplier, active_user, [{"product_id": 999, "quantity": 1, "unit_cost_centavos": 100}])
        with self.assertRaises(ValueError):
            purchases.create_purchase(active_supplier, active_user, [{"product_id": self._product(active=0, code="INACT"), "quantity": 1, "unit_cost_centavos": 100}])

    def test_rechaza_lineas_y_tasas_invalidas(self):
        supplier_id = self._supplier()
        user_id = self._user()
        product_id = self._product()
        invalid_items = (
            [],
            [{"product_id": product_id, "quantity": 0, "unit_cost_centavos": 1}],
            [{"product_id": product_id, "quantity": -1, "unit_cost_centavos": 1}],
            [{"product_id": product_id, "quantity": 1, "unit_cost_centavos": -1}],
            [{"product_id": product_id, "quantity": True, "unit_cost_centavos": 1}],
            [{"product_id": product_id, "quantity": 1, "unit_cost_centavos": True}],
        )
        for items in invalid_items:
            with self.subTest(items=items):
                with self.assertRaises(ValueError):
                    purchases.create_purchase(supplier_id, user_id, items)
        for rate in (-1, 1.5, "1800", True):
            with self.subTest(rate=rate):
                with self.assertRaises(ValueError):
                    purchases.create_purchase(supplier_id, user_id, [{"product_id": product_id, "quantity": 1, "unit_cost_centavos": 1}], rate)

    def test_rechaza_identificadores_booleanos_y_enteros_fuera_de_rango(self):
        supplier_id = self._supplier()
        user_id = self._user()
        product_id = self._product()
        item = [{"product_id": product_id, "quantity": 1, "unit_cost_centavos": 1}]
        for supplier, user, items in (
            (True, user_id, item),
            (supplier_id, True, item),
            (supplier_id, user_id, [{"product_id": True, "quantity": 1, "unit_cost_centavos": 1}]),
            (supplier_id, user_id, [{"product_id": product_id, "quantity": 1, "unit_cost_centavos": 9_223_372_036_854_775_808}]),
        ):
            with self.subTest(supplier=supplier, user=user, items=items):
                with self.assertRaises(ValueError):
                    purchases.create_purchase(supplier, user, items)

    def test_numeros_de_compra_son_consecutivos(self):
        supplier_id = self._supplier()
        user_id = self._user()
        product_id = self._product()
        first_id = purchases.create_purchase(supplier_id, user_id, [{
            "product_id": product_id, "quantity": 1, "unit_cost_centavos": 100,
        }], 0)
        second_id = purchases.create_purchase(supplier_id, user_id, [{
            "product_id": product_id, "quantity": 1, "unit_cost_centavos": 100,
        }], 0)
        self.assertEqual(
            [self._purchase(first_id)["numero_compra"], self._purchase(second_id)["numero_compra"]],
            ["COM-00000001", "COM-00000002"],
        )

    def test_rollback_si_falla_un_detalle(self):
        supplier_id = self._supplier()
        user_id = self._user()
        first_id = self._product(stock=2)
        second_id = self._product(code="PROD-2", stock=2)
        original_insert = purchases._insert_purchase_detail

        def fail_on_second_detail(connection, purchase_id, product_id, quantity, cost):
            if product_id == second_id:
                raise sqlite3.IntegrityError("fallo simulado")
            original_insert(connection, purchase_id, product_id, quantity, cost)

        with patch.object(purchases, "_insert_purchase_detail", fail_on_second_detail):
            with self.assertRaises(sqlite3.IntegrityError):
                purchases.create_purchase(supplier_id, user_id, [
                    {"product_id": first_id, "quantity": 1, "unit_cost_centavos": 100},
                    {"product_id": second_id, "quantity": 1, "unit_cost_centavos": 100},
                ])
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM compras").fetchone()[0], 0)
        self.assertEqual(self.connection.execute("SELECT COUNT(*) FROM detalles_compra").fetchone()[0], 0)
        self.assertEqual(self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (first_id,)).fetchone()[0], 2)
        self.assertEqual(self.connection.execute("SELECT cantidad_existencias FROM productos WHERE id = ?", (second_id,)).fetchone()[0], 2)


class TestPurchaseSchema(unittest.TestCase):
    def test_schema_crea_compras_de_forma_idempotente(self):
        temporary_db = WorkspaceTemporaryDatabase()
        connection = sqlite3.connect(temporary_db.name)
        try:
            schema = SCHEMA_PATH.read_text(encoding="utf-8")
            connection.executescript(schema)
            connection.execute(
                """
                INSERT INTO proveedores (nombre) VALUES ('Proveedor persistente')
                """
            )
            connection.execute(
                """
                INSERT INTO usuarios (nombre_usuario, password_hash, rol)
                VALUES ('usuario_persistente', 'hash', 'empleado')
                """
            )
            connection.execute(
                """
                INSERT INTO compras (
                    numero_compra, proveedor_id, usuario_id, subtotal_centavos,
                    itbis_basis_points, itbis_centavos, total_centavos
                ) VALUES ('COM-00000001', 1, 1, 100, 1800, 18, 118)
                """
            )
            connection.executescript(schema)
            columns = connection.execute("PRAGMA table_info(compras)").fetchall()
            self.assertEqual(
                [column[1] for column in columns],
                [
                    "id", "numero_compra", "proveedor_id", "usuario_id", "fecha",
                    "subtotal_centavos", "itbis_basis_points", "itbis_centavos",
                    "total_centavos",
                ],
            )
            self.assertEqual(
                connection.execute("SELECT COUNT(*) FROM compras").fetchone()[0], 1
            )
        finally:
            connection.close()
            temporary_db.cleanup()

    def test_restricciones_y_referencias_de_compras(self):
        temporary_db = WorkspaceTemporaryDatabase()
        connection = sqlite3.connect(temporary_db.name)
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO proveedores (nombre) VALUES ('Proveedor')")
            connection.execute(
                "INSERT INTO usuarios (nombre_usuario, password_hash, rol) VALUES ('usuario', 'hash', 'empleado')"
            )
            connection.execute(
                "INSERT INTO productos (codigo, nombre, precio_centavos) VALUES ('P-1', 'Producto', 1)"
            )
            connection.execute(
                """
                INSERT INTO compras (
                    numero_compra, proveedor_id, usuario_id, subtotal_centavos,
                    itbis_basis_points, itbis_centavos, total_centavos
                ) VALUES ('COM-00000001', 1, 1, 100, 1800, 18, 118)
                """
            )
            invalid_statements = (
                "INSERT INTO compras (numero_compra, proveedor_id, usuario_id, subtotal_centavos, itbis_centavos, total_centavos) VALUES ('COM-00000001', 1, 1, 0, 0, 0)",
                "INSERT INTO compras (numero_compra, proveedor_id, usuario_id, subtotal_centavos, itbis_centavos, total_centavos) VALUES ('COM-00000002', 99, 1, 0, 0, 0)",
                "INSERT INTO compras (numero_compra, proveedor_id, usuario_id, subtotal_centavos, itbis_centavos, total_centavos) VALUES ('COM-00000003', 1, 1, 10, 1, 10)",
                "INSERT INTO detalles_compra (compra_id, producto_id, cantidad, costo_unitario_centavos, subtotal_linea_centavos) VALUES (1, 1, 0, 1, 0)",
                "INSERT INTO detalles_compra (compra_id, producto_id, cantidad, costo_unitario_centavos, subtotal_linea_centavos) VALUES (1, 1, 1, -1, -1)",
                "INSERT INTO detalles_compra (compra_id, producto_id, cantidad, costo_unitario_centavos, subtotal_linea_centavos) VALUES (99, 1, 1, 1, 1)",
                "INSERT INTO detalles_compra (compra_id, producto_id, cantidad, costo_unitario_centavos, subtotal_linea_centavos) VALUES (1, 1, 2, 3, 5)",
            )
            for statement in invalid_statements:
                with self.subTest(statement=statement):
                    with self.assertRaises(sqlite3.IntegrityError):
                        connection.execute(statement)
        finally:
            connection.close()
            temporary_db.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
