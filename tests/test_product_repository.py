import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from repositories import product_repository as products
from tests.db_test_utils import WorkspaceTemporaryDatabase


PROJECT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_DIR / "database" / "schema.sql"


class TestProductRepository(unittest.TestCase):

    def setUp(self):
        self.temp_dir = WorkspaceTemporaryDatabase()
        self.db_path = Path(self.temp_dir.name)

        connection = sqlite3.connect(self.db_path)
        try:
            connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        finally:
            connection.close()

        self.db_patch = patch.object(products, "DB_PATH", self.db_path)
        self.db_patch.start()

    def tearDown(self):
        self.db_patch.stop()
        self.temp_dir.cleanup()

    def _register_product(self, **overrides):
        data = {
            "codigo": "MOU-001",
            "nombre": "Mouse inalambrico",
            "precio_centavos": 150000,
            "cantidad_existencias": 8,
            "descripcion": "Mouse ergonomico",
        }
        data.update(overrides)
        if "categoria_id" not in data:
            data["categoria_id"] = self._category_id()
        return products.register_product(**data)

    def _category_id(self):
        connection = sqlite3.connect(self.db_path)
        try:
            return connection.execute(
                "SELECT id FROM categorias WHERE nombre = ?", ("Sin categoría",)
            ).fetchone()[0]
        finally:
            connection.close()

    def _product_data(self, product_id):
        product = products.get_product_by_id(product_id)
        return {
            key: product[key]
            for key in (
                "codigo",
                "nombre",
                "descripcion",
                "precio_centavos",
                "cantidad_existencias",
                "activo",
            )
        }

    def test_crear_producto_valido_y_persistir_datos(self):
        product_id = self._register_product()

        product = products.get_product_by_id(product_id)

        self.assertEqual(product["codigo"], "MOU-001")
        self.assertEqual(product["nombre"], "Mouse inalambrico")
        self.assertEqual(product["precio_centavos"], 150000)
        self.assertEqual(product["cantidad_existencias"], 8)
        self.assertEqual(product["descripcion"], "Mouse ergonomico")
        self.assertEqual(product["activo"], 1)

    def test_normalizar_textos_y_descripcion_vacia(self):
        product_id = self._register_product(
            codigo="  MOU-001  ",
            nombre="  Mouse inalambrico  ",
            descripcion="   ",
        )

        product = products.get_product_by_id(product_id)

        self.assertEqual(product["codigo"], "MOU-001")
        self.assertEqual(product["nombre"], "Mouse inalambrico")
        self.assertIsNone(product["descripcion"])

    def test_rechazar_codigo_duplicado(self):
        self._register_product()
        with self.assertRaises(sqlite3.IntegrityError):
            self._register_product(nombre="Otro mouse")

    def test_rechazar_nombre_o_codigo_vacios(self):
        with self.assertRaises(ValueError):
            self._register_product(nombre="   ")
        with self.assertRaises(ValueError):
            self._register_product(codigo="")

    def test_rechazar_precios_invalidos(self):
        for price in (0, -1, 12.5, "150000", True):
            with self.subTest(price=price):
                with self.assertRaises(ValueError):
                    self._register_product(precio_centavos=price)

    def test_rechazar_existencias_invalidas(self):
        for stock in (-1, 1.5, "3", True):
            with self.subTest(stock=stock):
                with self.assertRaises(ValueError):
                    self._register_product(cantidad_existencias=stock)

    def test_consultar_producto_y_existencias_por_identificador(self):
        product_id = self._register_product(cantidad_existencias=12)

        self.assertEqual(products.get_available_stock(product_id), 12)
        self.assertIsNone(products.get_product_by_id(9999))
        self.assertIsNone(products.get_available_stock(9999))

    def test_listar_y_buscar_productos(self):
        self._register_product(codigo="MOU-001", nombre="Mouse")
        self._register_product(codigo="TEC-002", nombre="Teclado")

        self.assertEqual(
            [product["codigo"] for product in products.list_products()],
            ["MOU-001", "TEC-002"],
        )
        self.assertEqual(
            [product["codigo"] for product in products.search_products("TEC")],
            ["TEC-002"],
        )
        self.assertEqual(
            [product["codigo"] for product in products.search_products("mouse")],
            ["MOU-001"],
        )

    def test_buscar_caracteres_like_como_texto_literal(self):
        self._register_product(codigo="OF%001", nombre="Oferta porcentaje")
        self._register_product(codigo="OF_002", nombre="Oferta guion bajo")
        self._register_product(codigo="OF\\003", nombre="Oferta barra")
        self._register_product(codigo="NORMAL", nombre="Producto normal")

        self.assertEqual(
            [product["codigo"] for product in products.search_products("%")],
            ["OF%001"],
        )
        self.assertEqual(
            [product["codigo"] for product in products.search_products("_")],
            ["OF_002"],
        )
        self.assertEqual(
            [product["codigo"] for product in products.search_products("\\")],
            ["OF\\003"],
        )

    def test_actualizar_producto(self):
        product_id = self._register_product()

        updated = products.update_product(
            product_id,
            codigo="MOU-010",
            nombre="Mouse vertical",
            precio_centavos=175000,
            cantidad_existencias=3,
            descripcion="Actualizado",
            categoria_id=self._category_id(),
        )

        product = products.get_product_by_id(product_id)
        self.assertTrue(updated)
        self.assertEqual(product["codigo"], "MOU-010")
        self.assertEqual(product["precio_centavos"], 175000)
        self.assertEqual(product["cantidad_existencias"], 3)
        self.assertEqual(product["descripcion"], "Actualizado")

    def test_actualizar_con_codigo_duplicado_hace_rollback(self):
        first_id = self._register_product()
        self._register_product(codigo="TEC-002", nombre="Teclado")
        original_data = self._product_data(first_id)

        with self.assertRaises(sqlite3.IntegrityError):
            products.update_product(
                first_id,
                codigo="TEC-002",
                nombre="Mouse modificado",
                precio_centavos=1,
                cantidad_existencias=0,
                descripcion="No debe persistir",
                categoria_id=self._category_id(),
            )

        self.assertEqual(self._product_data(first_id), original_data)

    def test_rechazar_actualizaciones_invalidas_sin_modificar_producto(self):
        product_id = self._register_product()
        original_data = self._product_data(product_id)
        invalid_updates = (
            {"codigo": "  "},
            {"nombre": "  "},
            {"precio_centavos": 0},
            {"cantidad_existencias": -1},
        )

        for overrides in invalid_updates:
            with self.subTest(overrides=overrides):
                data = {
                    "codigo": "MOU-010",
                    "nombre": "Mouse actualizado",
                    "precio_centavos": 175000,
                    "cantidad_existencias": 3,
                    "descripcion": "Actualizado",
                }
                data.update(overrides)
                with self.assertRaises(ValueError):
                    products.update_product(product_id, **data)
                self.assertEqual(self._product_data(product_id), original_data)

    def test_producto_inexistente_y_identificadores_invalidos(self):
        self.assertFalse(
            products.update_product(
                9999, "MOU-001", "Mouse", 100, 0
            )
        )
        for product_id in (0, -1, 1.5, "1", True):
            with self.subTest(product_id=product_id):
                with self.assertRaises(ValueError):
                    products.get_product_by_id(product_id)

                with self.assertRaises(ValueError):
                    products.get_available_stock(product_id)

                with self.assertRaises(ValueError):
                    products.deactivate_product(product_id)

                with self.assertRaises(ValueError):
                    products.update_product(
                        product_id, "MOU-001", "Mouse", 100, 0
                    )

    def test_desactivar_producto_sin_eliminarlo(self):
        product_id = self._register_product()

        self.assertTrue(products.deactivate_product(product_id))
        self.assertEqual(products.list_products(), [])
        self.assertEqual(
            products.list_products(include_inactive=True)[0]["id"],
            product_id,
        )
        self.assertIsNotNone(products.get_product_by_id(product_id))

    def test_inactivos_se_excluyen_por_defecto_y_se_pueden_actualizar(self):
        active_id = self._register_product(codigo="ACT-001", nombre="Activo")
        inactive_id = self._register_product(
            codigo="INA-001", nombre="Inactivo"
        )
        products.deactivate_product(inactive_id)

        self.assertEqual(
            [product["id"] for product in products.list_products()],
            [active_id],
        )
        self.assertEqual(products.search_products("Inactivo"), [])
        self.assertEqual(
            [product["id"] for product in products.list_products(True)],
            [active_id, inactive_id],
        )
        self.assertEqual(
            [product["id"] for product in products.search_products(
                "Inactivo", include_inactive=True
            )],
            [inactive_id],
        )

        self.assertTrue(products.update_product(
            inactive_id, "INA-002", "Inactivo editado", 200, 2
        ))
        self.assertEqual(products.get_product_by_id(inactive_id)["activo"], 0)

    def test_desactivar_producto_inactivo_o_inexistente(self):
        product_id = self._register_product()

        self.assertTrue(products.deactivate_product(product_id))
        self.assertFalse(products.deactivate_product(product_id))
        self.assertFalse(products.deactivate_product(9999))

    def test_producto_nuevo_exige_categoria_activa(self):
        with self.assertRaises(ValueError):
            products.register_product("SIN-CAT", "Sin categoría", 100)

        connection = sqlite3.connect(self.db_path)
        connection.execute("INSERT INTO categorias (nombre, activo) VALUES ('Inactiva', 0)")
        inactive_id = connection.execute("SELECT id FROM categorias WHERE nombre = 'Inactiva'").fetchone()[0]
        connection.commit()
        connection.close()
        with self.assertRaises(ValueError):
            products.register_product("INA", "Inactivo", 100, categoria_id=inactive_id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
