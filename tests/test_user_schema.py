import sqlite3
import unittest
from pathlib import Path
from tests.db_test_utils import WorkspaceTemporaryDatabase

PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"

class TestUserSchema(unittest.TestCase):

    def setUp(self):
        self.temp_dir = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temp_dir.name)

        connection = sqlite3.connect(self.db_path)
        try:
            schema = SCHEMA_PATH.read_text(encoding="utf-8")
            connection.executescript(schema)
        finally:
            connection.close()

    def tearDown(self):
        self.temp_dir.cleanup()

    def insert_user(
        self,
        nombre_usuario="admin",
        rol="admin",
        activo=1,
    ):
        connection = sqlite3.connect(self.db_path)
        try:
            cursor = connection.execute(
                """
                INSERT INTO usuarios (
                    nombre_usuario,
                    password_hash,
                    rol,
                    activo
                )
                VALUES (?, ?, ?, ?)
                """,
                (nombre_usuario, "hash_de_prueba", rol, activo),
            )
            connection.commit()
            return cursor.lastrowid
        finally:
            connection.close()

    def test_registrar_usuarios_distintos(self):
        primer_id = self.insert_user("admin")
        segundo_id = self.insert_user("empleado1", "empleado")

        self.assertNotEqual(primer_id, segundo_id)

    def test_rechazar_nombre_usuario_duplicado(self):
        self.insert_user("admin")

        with self.assertRaises(sqlite3.IntegrityError):
            self.insert_user("admin", "empleado")

    def test_rechazar_rol_invalido(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert_user("usuario", "supervisor")

    def test_rechazar_estado_invalido(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.insert_user("usuario", "empleado", 2)

    def test_valores_por_defecto(self):
        connection = sqlite3.connect(self.db_path)
        try:
            connection.execute(
                """
                INSERT INTO usuarios (
                    nombre_usuario,
                    password_hash,
                    rol
                )
                VALUES (?, ?, ?)
                """,
                ("nuevo_admin", "hash_de_prueba", "admin"),
            )

            usuario = connection.execute(
                """
                SELECT activo, fecha_creacion
                FROM usuarios
                WHERE nombre_usuario = ?
                """,
                ("nuevo_admin",),
            ).fetchone()
        finally:
            connection.close()

        self.assertEqual(usuario[0], 1)
        self.assertIsNotNone(usuario[1])

if __name__ == "__main__":
    unittest.main()
