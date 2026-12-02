import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from database import init_db
from database.init_db import initialize_database
from tests.db_test_utils import WorkspaceTemporaryDatabase


class TestMaintainerMigration(unittest.TestCase):
    def setUp(self):
        self.temporary_db = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temporary_db.name)

    def tearDown(self):
        self.temporary_db.cleanup()

    def _legacy_database(self, existing_category=False):
        connection = sqlite3.connect(self.db_path)
        connection.execute("CREATE TABLE productos (id INTEGER PRIMARY KEY, codigo TEXT NOT NULL UNIQUE, nombre TEXT NOT NULL, descripcion TEXT, precio_centavos INTEGER NOT NULL, cantidad_existencias INTEGER NOT NULL DEFAULT 0, activo INTEGER NOT NULL DEFAULT 1, fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        connection.execute("INSERT INTO productos (codigo, nombre, precio_centavos, cantidad_existencias) VALUES ('LEG-1', 'Legado', 100, 1)")
        if existing_category:
            connection.execute("CREATE TABLE categorias (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, descripcion TEXT, activo INTEGER NOT NULL DEFAULT 1, fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            connection.execute("INSERT INTO categorias (id, nombre) VALUES (1, 'Existente')")
        connection.commit(); connection.close()

    def test_migrates_legacy_products_and_is_repeatable(self):
        self._legacy_database()
        initialize_database(db_path=self.db_path)
        initialize_database(db_path=self.db_path)
        connection = sqlite3.connect(self.db_path)
        product = connection.execute("SELECT p.codigo, c.nombre FROM productos p JOIN categorias c ON c.id = p.categoria_id").fetchone()
        self.assertEqual(product, ("LEG-1", "Sin categoría"))
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM categorias WHERE nombre = ? COLLATE NOCASE", ("Sin categoría",)).fetchone()[0], 1)
        self.assertEqual(connection.execute("SELECT COUNT(*) FROM schema_migrations WHERE version = 'maintainer_v1'").fetchone()[0], 1)
        connection.close()

    def test_system_category_is_not_tied_to_id_one(self):
        self._legacy_database(existing_category=True)
        initialize_database(db_path=self.db_path)
        connection = sqlite3.connect(self.db_path)
        system_id = connection.execute("SELECT id FROM categorias WHERE nombre = ?", ("Sin categoría",)).fetchone()[0]
        product_category_id = connection.execute("SELECT categoria_id FROM productos WHERE codigo = 'LEG-1'").fetchone()[0]
        self.assertNotEqual(system_id, 1)
        self.assertEqual(product_category_id, system_id)
        connection.close()

    def test_failure_rolls_back_schema_and_migration_together(self):
        with patch.object(init_db, "_apply_maintainer_migration", side_effect=RuntimeError("fallo simulado")):
            with self.assertRaisesRegex(RuntimeError, "fallo simulado"):
                initialize_database(db_path=self.db_path)
        connection = sqlite3.connect(self.db_path)
        tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        connection.close()
        self.assertEqual(tables, [])

    def test_registered_migration_is_not_reapplied(self):
        initialize_database(db_path=self.db_path)
        with patch.object(init_db, "_apply_maintainer_migration") as migration:
            initialize_database(db_path=self.db_path)
        migration.assert_not_called()
