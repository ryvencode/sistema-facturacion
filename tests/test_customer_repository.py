import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import customer_repository as customers
from tests.db_test_utils import WorkspaceTemporaryDatabase


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"


class TestCustomerRepository(unittest.TestCase):

    def setUp(self):
        # cada prueba tendra una base de datos temporal
        self.temp_dir = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temp_dir.name)

        connection = sqlite3.connect(self.db_path)
        try:
            schema = SCHEMA_PATH.read_text(encoding="utf-8")
            connection.executescript(schema)
        finally:
            connection.close()

        # el repositorio se movera con la base de datos temporal
        self.db_patch = patch.object(
            customers, "DB_PATH", self.db_path
        )
        self.db_patch.start()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def test_registrar_y_consultar_cliente(self):
        customer_id = customers.register_customer(
            nombre="Ana Perez",
            documento="001-1234567-8",
            telefono="8095550101",
            direccion="Santo Domingo",
            correo="ana@example.com",
        )

        customer = customers.get_customer_by_id(customer_id)

        self.assertIsNotNone(customer)
        self.assertEqual(customer["nombre"], "Ana Perez")
        self.assertEqual(customer["documento"], "001-1234567-8")
        self.assertEqual(customer["activo"], 1)

    def test_rechazar_documento_duplicado(self):
        customers.register_customer(
            nombre="Cliente Uno",
            documento="DOC-001",
        )

        with self.assertRaises(sqlite3.IntegrityError):
            customers.register_customer(
                nombre="Cliente Dos",
                documento="DOC-001",
            )

    def test_buscar_cliente(self):
        customers.register_customer(
            nombre="Carlos Gomez",
            telefono="8095552222",
            correo="carlos@example.com",
        )

        resultados = customers.search_customers("Carlos")

        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["nombre"], "Carlos Gomez")

        resultados = customers.search_customers("8095552222")
        self.assertEqual(len(resultados), 1)

    def test_actualizar_cliente(self):
        customer_id = customers.register_customer(
            nombre="Maria",
            telefono="8095551111",
        )

        actualizado = customers.update_customer(
            customer_id,
            nombre="Maria Rodriguez",
            telefono="8095553333",
            correo="maria@example.com",
        )

        customer = customers.get_customer_by_id(customer_id)

        self.assertTrue(actualizado)
        self.assertEqual(customer["nombre"], "Maria Rodriguez")
        self.assertEqual(customer["telefono"], "8095553333")
        self.assertEqual(customer["correo"], "maria@example.com")

    def test_desactivar_cliente_sin_eliminarlo(self):
        customer_id = customers.register_customer(
            nombre="Pedro Lopez",
        )

        desactivado = customers.deactivate_customer(customer_id)

        self.assertTrue(desactivado)

        # los clientes que estan inactivos no aparecen en el listado normal
        self.assertEqual(customers.list_customers(), [])

        # pero siguen activos al incluir los clientes inactivos
        inactivos = customers.list_customers(include_inactive=True)

        self.assertEqual(len(inactivos), 1)
        self.assertEqual(inactivos[0]["id"], customer_id)
        self.assertEqual(inactivos[0]["activo"], 0)

        # tambien se pueden verificar mediante su id
        customer = customers.get_customer_by_id(customer_id)
        self.assertIsNotNone(customer)

    def test_nombre_obligatorio(self):
        with self.assertRaises(ValueError):
            customers.register_customer(nombre="   ")

    def test_actualizar_cliente_inexistente(self):
        actualizado = customers.update_customer(
            9999,
            nombre="Cliente inexistente",
        )

        self.assertFalse(actualizado)


if __name__ == "__main__":
    unittest.main(verbosity=2)
