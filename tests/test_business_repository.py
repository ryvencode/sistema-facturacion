import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import business_repository as business
from tests.db_test_utils import WorkspaceTemporaryDatabase

SCHEMA = (Path(__file__).resolve().parent.parent / "database" / "schema.sql").read_text(encoding="utf-8")


class TestBusinessRepository(unittest.TestCase):
    def setUp(self):
        self.temporary_db = WorkspaceTemporaryDatabase(); self.db_path = Path(self.temporary_db.name)
        connection = sqlite3.connect(self.db_path); connection.executescript(SCHEMA)
        self.admin_id = connection.execute("INSERT INTO usuarios (nombre_usuario, password_hash, rol) VALUES ('admin', 'hash', 'admin')").lastrowid
        connection.commit(); connection.close()
        self.patch = patch.object(business, "DB_PATH", self.db_path); self.patch.start()

    def tearDown(self): self.patch.stop(); self.temporary_db.cleanup()

    def test_upsert_and_single_record(self):
        first = business.save_business(self.admin_id, " Mi negocio ", rnc="131-12345-6", telefono="809-555-0101", correo="ventas@example.com")
        second = business.update_business(self.admin_id, "Nuevo nombre")
        self.assertEqual(first["id"], 1); self.assertEqual(second["nombre_comercial"], "Nuevo nombre")
        self.assertEqual(business.get_business()["id"], 1)
        connection = sqlite3.connect(self.db_path); self.assertEqual(connection.execute("SELECT COUNT(*) FROM negocio").fetchone()[0], 1); connection.close()

    def test_permissions_and_optional_format_validation(self):
        with self.assertRaises(PermissionError): business.save_business(999, "Negocio")
        for field, value in (("correo", "incorrecto"), ("telefono", "abc"), ("rnc", "123")):
            with self.subTest(field=field):
                with self.assertRaises(ValueError): business.save_business(self.admin_id, "Negocio", **{field: value})
