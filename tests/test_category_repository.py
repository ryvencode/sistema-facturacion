import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import category_repository as categories
from tests.db_test_utils import WorkspaceTemporaryDatabase

SCHEMA = (Path(__file__).resolve().parent.parent / "database" / "schema.sql").read_text(encoding="utf-8")


class TestCategoryRepository(unittest.TestCase):
    def setUp(self):
        self.temporary_db = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temporary_db.name)
        connection = sqlite3.connect(self.db_path)
        connection.executescript(SCHEMA)
        self.admin_id = connection.execute("INSERT INTO usuarios (nombre_usuario, password_hash, rol) VALUES ('admin', 'hash', 'admin')").lastrowid
        self.employee_id = connection.execute("INSERT INTO usuarios (nombre_usuario, password_hash, rol) VALUES ('employee', 'hash', 'empleado')").lastrowid
        connection.commit(); connection.close()
        self.patch = patch.object(categories, "DB_PATH", self.db_path); self.patch.start()

    def tearDown(self):
        self.patch.stop(); self.temporary_db.cleanup()

    def test_create_update_deactivate_and_reactivate(self):
        category_id = categories.create_category(self.admin_id, "  Oficina  ", " Útiles ")
        self.assertEqual(categories.get_category_by_id(category_id)["nombre"], "Oficina")
        self.assertTrue(categories.update_category(self.admin_id, category_id, "Papelería"))
        self.assertTrue(categories.deactivate_category(self.admin_id, category_id))
        self.assertEqual(categories.list_categories(), [{"id": 1, "nombre": "Sin categoría", "descripcion": "Categoría del sistema para productos sin clasificar.", "activo": 1, "fecha_creacion": categories.list_categories()[0]["fecha_creacion"]}])
        self.assertTrue(categories.reactivate_category(self.admin_id, category_id))

    def test_duplicate_permissions_and_system_protection(self):
        category_id = categories.create_category(self.admin_id, "Tecnología")
        with self.assertRaises(ValueError): categories.create_category(self.admin_id, "tecnología")
        with self.assertRaises(PermissionError): categories.create_category(self.employee_id, "No permitido")
        system = next(item for item in categories.list_categories() if item["nombre"] == "Sin categoría")
        with self.assertRaises(ValueError): categories.update_category(self.admin_id, system["id"], "Otro")
        with self.assertRaises(ValueError): categories.deactivate_category(self.admin_id, system["id"])
        self.assertEqual(categories.get_category_by_id(category_id)["activo"], 1)
