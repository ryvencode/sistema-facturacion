import sqlite3
import unittest
from pathlib import Path

from database.init_db import initialize_database
from tests.db_test_utils import WorkspaceTemporaryDatabase


class TestDatabase(unittest.TestCase):
    def test_limpieza_elimina_base_y_auxiliares(self):
        temporary_db = WorkspaceTemporaryDatabase()
        paths = [Path(temporary_db.name + suffix) for suffix in ("", "-wal", "-shm")]
        for path in paths:
            path.touch()
        temporary_db.cleanup()
        self.assertTrue(all(not path.exists() for path in paths))

    def test_base_de_datos_aislada(self):
        temporary_db = WorkspaceTemporaryDatabase()
        db_path = Path(temporary_db.name)
        try:
            initialize_database(db_path=db_path)
            connection = sqlite3.connect(db_path)
            connection.execute("PRAGMA foreign_keys = ON")
            try:
                cliente_id = connection.execute("INSERT INTO clientes (nombre) VALUES (?)", ("Cliente de prueba",)).lastrowid
                category_id = connection.execute("SELECT id FROM categorias WHERE nombre = ?", ("Sin categoría",)).fetchone()[0]
                product_id = connection.execute("INSERT INTO productos (codigo, nombre, precio_centavos, cantidad_existencias, categoria_id) VALUES (?, ?, ?, ?, ?)", ("MOU-TEST", "Mouse de prueba", 150000, 5, category_id)).lastrowid
                factura_id = connection.execute("INSERT INTO facturas (numero_factura, cliente_id, estado, subtotal_centavos, impuesto_centavos, total_centavos) VALUES (?, ?, ?, ?, ?, ?)", ("FAC-TEST-001", cliente_id, "emitida", 150000, 0, 150000)).lastrowid
                connection.execute("INSERT INTO detalles_factura (factura_id, producto_id, cantidad, precio_unitario_centavos, subtotal_linea_centavos) VALUES (?, ?, ?, ?, ?)", (factura_id, product_id, 1, 150000, 150000))
                self.assertEqual(connection.execute("SELECT total_centavos FROM facturas WHERE id = ?", (factura_id,)).fetchone()[0], 150000)
                with self.assertRaises(sqlite3.IntegrityError):
                    connection.execute("INSERT INTO facturas (numero_factura, cliente_id, subtotal_centavos, impuesto_centavos, total_centavos) VALUES (?, ?, ?, ?, ?)", ("FAC-INVALIDA", -999, 100, 0, 100))
            finally:
                connection.close()
        finally:
            temporary_db.cleanup()


if __name__ == "__main__":
    unittest.main(verbosity=2)
