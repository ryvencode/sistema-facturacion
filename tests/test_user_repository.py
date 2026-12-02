import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import user_repository
from tests.db_test_utils import WorkspaceTemporaryDatabase


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"


class TestUserRepository(unittest.TestCase):

    def setUp(self):
        self.temp_dir = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temp_dir.name)

        connection = sqlite3.connect(self.db_path)
        try:
            schema = SCHEMA_PATH.read_text(encoding="utf-8")
            connection.executescript(schema)
        finally:
            connection.close()

        self.db_patcher = patch.object(
            user_repository,
            "DB_PATH",
            self.db_path,
        )
        self.db_patcher.start()

    def tearDown(self):
        self.db_patcher.stop()
        self.temp_dir.cleanup()

    def test_crear_administrador_inicial(self):
        user_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        usuario = user_repository.authenticate_user(
            "admin",
            "ClaveSegura123!",
        )

        self.assertGreater(user_id, 0)
        self.assertIsNotNone(usuario)
        self.assertEqual(usuario["rol"], "admin")
        self.assertNotIn("password_hash", usuario)

    def test_no_permitir_segundo_administrador_inicial(self):
        user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        with self.assertRaises(ValueError):
            user_repository.create_initial_admin(
                "otro_admin",
                "OtraClave123!",
            )

    def test_administrador_inicial_rechazado_si_ya_existe_un_usuario(self):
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
                ("empleado_existente", "hash_de_prueba", "empleado"),
            )
            connection.commit()
        finally:
            connection.close()

        with self.assertRaises(ValueError):
            user_repository.create_initial_admin(
                "admin",
                "ClaveSegura123!",
            )

    def test_crear_empleado_requiere_administrador_activo(self):
        with self.assertRaises(PermissionError):
            user_repository.create_employee(
                None,
                "empleado1",
                "ClaveEmpleado123!",
            )

        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        employee_id = user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )

        usuario = user_repository.authenticate_user(
            "empleado1",
            "ClaveEmpleado123!",
        )

        self.assertGreater(employee_id, 0)
        self.assertIsNotNone(usuario)
        self.assertEqual(usuario["rol"], "empleado")
        with self.assertRaises(PermissionError):
            user_repository.set_employee_active(None, employee_id, False)

    def test_rechazar_contrasena_incorrecta(self):
        user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        usuario = user_repository.authenticate_user(
            "admin",
            "ClaveIncorrecta123!",
        )

        self.assertIsNone(usuario)

    def test_rechazar_usuario_inexistente(self):
        usuario = user_repository.authenticate_user(
            "desconocido",
            "CualquierClave123!",
        )

        self.assertIsNone(usuario)

    def test_rechazar_usuario_inactivo(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )
        employee_id = user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )

        user_repository.set_employee_active(admin_id, employee_id, False)

        usuario = user_repository.authenticate_user(
            "empleado1",
            "ClaveEmpleado123!",
        )

        self.assertIsNone(usuario)

    def test_rechazar_nombre_usuario_vacio(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )
        with self.assertRaises(ValueError):
            user_repository.create_employee(
                admin_id,
                "   ",
                "ClaveEmpleado123!",
            )

    def test_rechazar_contrasena_vacia(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )
        with self.assertRaises(ValueError):
            user_repository.create_employee(
                admin_id,
                "empleado1",
                "",
            )

    def test_rechazar_nombre_usuario_duplicado(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        with self.assertRaises(ValueError):
            user_repository.create_employee(
                admin_id,
                "admin",
                "OtraClave123!",
            )

    def test_administrador_lista_usuarios_sin_hashes(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )
        user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )

        usuarios = user_repository.list_users(admin_id)

        self.assertEqual(
            [usuario["nombre_usuario"] for usuario in usuarios],
            ["admin", "empleado1"],
        )
        self.assertTrue(all("password_hash" not in usuario for usuario in usuarios))

    def test_administrador_puede_crear_empleado(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        employee_id = user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )

        usuario = user_repository.authenticate_user(
            "empleado1",
            "ClaveEmpleado123!",
        )
        self.assertGreater(employee_id, 0)
        self.assertEqual(usuario["rol"], "empleado")

    def test_creacion_administrativa_valida_campos_y_duplicados(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        with self.assertRaises(ValueError):
            user_repository.create_employee(admin_id, "", "ClaveEmpleado123!")
        with self.assertRaises(ValueError):
            user_repository.create_employee(admin_id, "empleado1", "")

        user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )
        with self.assertRaises(ValueError):
            user_repository.create_employee(
                admin_id,
                "empleado1",
                "OtraClave123!",
            )

    def test_administrador_activa_y_desactiva_empleado(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )
        employee_id = user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )

        self.assertTrue(
            user_repository.set_employee_active(admin_id, employee_id, False)
        )
        self.assertIsNone(
            user_repository.authenticate_user(
                "empleado1",
                "ClaveEmpleado123!",
            )
        )
        self.assertTrue(
            user_repository.set_employee_active(admin_id, employee_id, True)
        )
        self.assertIsNotNone(
            user_repository.authenticate_user(
                "empleado1",
                "ClaveEmpleado123!",
            )
        )

    def test_no_permitir_modificar_cuentas_administradoras(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )

        with self.assertRaises(ValueError):
            user_repository.set_employee_active(admin_id, admin_id, False)

        usuario = user_repository.authenticate_user("admin", "ClaveSegura123!")
        self.assertIsNotNone(usuario)
        self.assertEqual(usuario["activo"], 1)

    def test_empleado_no_puede_gestionar_usuarios(self):
        admin_id = user_repository.create_initial_admin(
            "admin",
            "ClaveSegura123!",
        )
        employee_id = user_repository.create_employee(
            admin_id,
            "empleado1",
            "ClaveEmpleado123!",
        )

        with self.assertRaises(PermissionError):
            user_repository.list_users(employee_id)
        with self.assertRaises(PermissionError):
            user_repository.create_employee(
                employee_id,
                "empleado2",
                "ClaveEmpleado456!",
            )
        with self.assertRaises(PermissionError):
            user_repository.set_employee_active(
                employee_id,
                employee_id,
                False,
            )

if __name__ == "__main__":
    unittest.main()
