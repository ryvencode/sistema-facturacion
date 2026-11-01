import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from database import init_db
from repositories import supplier_repository as suppliers


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"


class TestSupplierRepository(unittest.TestCase):
    def setUp(self):
        self.database_uri = (
            f"file:supplier-{self._testMethodName}?mode=memory&cache=shared"
        )
        original_connect = sqlite3.connect
        self.anchor_connection = original_connect(self.database_uri, uri=True)
        self.anchor_connection.executescript(
            SCHEMA_PATH.read_text(encoding="utf-8")
        )
        self.db_patch = patch.object(
            suppliers.sqlite3,
            "connect",
            lambda _path: original_connect(self.database_uri, uri=True),
        )
        self.db_patch.start()

    def tearDown(self):
        self.db_patch.stop()
        self.anchor_connection.close()

    def _register_supplier(self, **overrides):
        data = {
            "nombre": "Distribuidora Central",
            "documento": "131-12345-6",
            "telefono": "8095550101",
            "direccion": "Santo Domingo",
            "correo": "ventas@example.com",
        }
        data.update(overrides)
        return suppliers.register_supplier(**data)

    def test_registrar_y_consultar_proveedor(self):
        supplier_id = self._register_supplier()
        supplier = suppliers.get_supplier_by_id(supplier_id)
        self.assertEqual(supplier["nombre"], "Distribuidora Central")
        self.assertEqual(supplier["activo"], 1)

    def test_listar_y_buscar_por_todos_los_campos(self):
        supplier_id = self._register_supplier()
        for term in ("Distribuidora", "131-12345-6", "8095550101", "Santo", "ventas@example.com"):
            with self.subTest(term=term):
                self.assertEqual([item["id"] for item in suppliers.search_suppliers(term)], [supplier_id])
        self.assertEqual([item["id"] for item in suppliers.list_suppliers()], [supplier_id])

    def test_actualizar_proveedor(self):
        supplier_id = self._register_supplier()
        self.assertTrue(suppliers.update_supplier(supplier_id, "Suplidor Editado", correo="nuevo@example.com"))
        supplier = suppliers.get_supplier_by_id(supplier_id)
        self.assertEqual(supplier["nombre"], "Suplidor Editado")
        self.assertEqual(supplier["correo"], "nuevo@example.com")
        self.assertIsNone(supplier["documento"])

    def test_desactivacion_logica_e_inclusion_opcional(self):
        supplier_id = self._register_supplier()
        self.assertTrue(suppliers.deactivate_supplier(supplier_id))
        self.assertEqual(suppliers.list_suppliers(), [])
        self.assertEqual(suppliers.search_suppliers("Distribuidora"), [])
        self.assertEqual([item["id"] for item in suppliers.list_suppliers(True)], [supplier_id])
        self.assertEqual([item["id"] for item in suppliers.search_suppliers("Distribuidora", True)], [supplier_id])
        self.assertEqual(suppliers.get_supplier_by_id(supplier_id)["activo"], 0)
        self.assertFalse(suppliers.deactivate_supplier(supplier_id))

    def test_campos_opcionales_vacios_se_normalizan(self):
        supplier_id = suppliers.register_supplier("  Proveedor  ", "  ", " ", "\t", "")
        supplier = suppliers.get_supplier_by_id(supplier_id)
        self.assertEqual(supplier["nombre"], "Proveedor")
        for field in ("documento", "telefono", "direccion", "correo"):
            self.assertIsNone(supplier[field])

    def test_rechaza_nombre_e_identificadores_invalidos(self):
        for nombre in (None, "", "   ", 1):
            with self.subTest(nombre=nombre):
                with self.assertRaises(ValueError):
                    suppliers.register_supplier(nombre)
        for supplier_id in (0, -1, 1.5, "1", True):
            with self.subTest(supplier_id=supplier_id):
                for operation in (
                    lambda: suppliers.get_supplier_by_id(supplier_id),
                    lambda: suppliers.update_supplier(supplier_id, "Proveedor"),
                    lambda: suppliers.deactivate_supplier(supplier_id),
                ):
                    with self.assertRaises(ValueError):
                        operation()

    def test_documento_duplicado_hace_rollback(self):
        self._register_supplier()
        with self.assertRaises(sqlite3.IntegrityError):
            self._register_supplier(nombre="Otro proveedor")
        self.assertEqual(len(suppliers.list_suppliers()), 1)

    def test_busqueda_escapa_caracteres_like(self):
        percent_id = self._register_supplier(nombre="Proveedor %")
        underscore_id = self._register_supplier(nombre="Proveedor _", documento="DOC-2")
        slash_id = self._register_supplier(
            nombre="Proveedor " + chr(92), documento="DOC-3"
        )
        self._register_supplier(nombre="Proveedor normal", documento="DOC-4")
        self.assertEqual([item["id"] for item in suppliers.search_suppliers("%")], [percent_id])
        self.assertEqual([item["id"] for item in suppliers.search_suppliers("_")], [underscore_id])
        self.assertEqual([item["id"] for item in suppliers.search_suppliers("\\")], [slash_id])

    def test_actualizar_inactivo_no_lo_reactiva(self):
        supplier_id = self._register_supplier()
        suppliers.deactivate_supplier(supplier_id)
        self.assertTrue(suppliers.update_supplier(supplier_id, "Inactivo editado"))
        supplier = suppliers.get_supplier_by_id(supplier_id)
        self.assertEqual(supplier["nombre"], "Inactivo editado")
        self.assertEqual(supplier["activo"], 0)

    def test_actualizar_inexistente_y_campos_no_texto(self):
        self.assertFalse(suppliers.update_supplier(9999, "No existe"))
        with self.assertRaises(ValueError):
            suppliers.register_supplier("Proveedor", documento=123)
        with self.assertRaises(ValueError):
            suppliers.search_suppliers(123)


class TestSupplierSchema(unittest.TestCase):
    def test_inicializacion_crea_proveedores_y_preserva_datos(self):
        database_uri = "file:supplier-schema?mode=memory&cache=shared"
        original_connect = sqlite3.connect
        anchor_connection = original_connect(database_uri, uri=True)
        connect_patch = patch.object(
            init_db.sqlite3,
            "connect",
            lambda _path: original_connect(database_uri, uri=True),
        )
        try:
            with connect_patch:
                init_db.initialize_database()
                columns = anchor_connection.execute(
                    "PRAGMA table_info(proveedores)"
                ).fetchall()
                self.assertEqual(
                    [column[1] for column in columns],
                    [
                        "id",
                        "nombre",
                        "documento",
                        "telefono",
                        "direccion",
                        "correo",
                        "activo",
                        "fecha_creacion",
                    ],
                )
                anchor_connection.execute(
                    "INSERT INTO proveedores (nombre) VALUES ('Persistente')"
                )
                anchor_connection.commit()
                init_db.initialize_database()
                self.assertEqual(
                    anchor_connection.execute(
                        "SELECT nombre FROM proveedores"
                    ).fetchone()[0],
                    "Persistente",
                )
        finally:
            anchor_connection.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
