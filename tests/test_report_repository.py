import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import repositories.report_repository as report_repository
from repositories.report_repository import (
    get_sales_report,
    get_sales_summary,
    get_purchases_report,
    get_inventory_report,
    get_customers_report,
)

class TestSalesReport(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_reports.db"

        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute("PRAGMA foreign_keys = ON")

            connection.execute("""
                CREATE TABLE clientes (
                    id INTEGER PRIMARY KEY,
                    nombre TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE facturas (
                    id INTEGER PRIMARY KEY,
                    numero_factura TEXT NOT NULL,
                    cliente_id INTEGER NOT NULL,
                    fecha_emision TEXT NOT NULL,
                    estado TEXT NOT NULL,
                    subtotal_centavos INTEGER NOT NULL,
                    impuesto_centavos INTEGER NOT NULL,
                    total_centavos INTEGER NOT NULL,
                    FOREIGN KEY (cliente_id) REFERENCES clientes(id)
                )
            """)

            connection.execute("""
                INSERT INTO clientes (id, nombre)
                VALUES (1, 'Cliente de prueba')
            """)

            facturas = [
                (1, "FAC-00000001", 1, "2026-11-01 10:00:00", "emitida", 10000, 1800, 11800),
                (2, "FAC-00000002", 1, "2026-11-15 14:30:00", "emitida", 20000, 3600, 23600),
                (3, "FAC-00000003", 1, "2026-11-22 18:45:00", "anulada", 5000, 900, 5900),
                (4, "FAC-00000004", 1, "2026-11-25 09:00:00", "borrador", 8000, 1440, 9440),
                (5, "FAC-00000005", 1, "2026-12-01 11:00:00", "emitida", 15000, 2700, 17700),
            ]

            connection.executemany("""
                INSERT INTO facturas (
                    id,
                    numero_factura,
                    cliente_id,
                    fecha_emision,
                    estado,
                    subtotal_centavos,
                    impuesto_centavos,
                    total_centavos
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, facturas)

            connection.commit()

        finally:
            connection.close()

        self.db_patcher = patch.object(
            report_repository,
            "DB_PATH",
            self.db_path
        )
        self.db_patcher.start()

    def tearDown(self):
        if hasattr(self, "db_patcher"):
            self.db_patcher.stop()

        self.temp_dir.cleanup()

    def test_returns_only_issued_invoices(self):
        results = report_repository.get_sales_report()

        self.assertEqual(len(results), 3)

        invoice_numbers = [
            invoice["numero_factura"]
            for invoice in results
        ]

        self.assertIn("FAC-00000001", invoice_numbers)
        self.assertIn("FAC-00000002", invoice_numbers)
        self.assertIn("FAC-00000005", invoice_numbers)

        self.assertNotIn("FAC-00000003", invoice_numbers)
        self.assertNotIn("FAC-00000004", invoice_numbers)

    def test_filters_by_date_range(self):
        results = report_repository.get_sales_report(
            start_date="2026-11-01",
            end_date="2026-11-30"
        )

        self.assertEqual(len(results), 2)

        invoice_numbers = [
            invoice["numero_factura"]
            for invoice in results
        ]

        self.assertIn("FAC-00000001", invoice_numbers)
        self.assertIn("FAC-00000002", invoice_numbers)

    def test_end_date_includes_entire_day(self):
        results = report_repository.get_sales_report(
            end_date="2026-11-22"
        )

        invoice_numbers = [
            invoice["numero_factura"]
            for invoice in results
        ]

        self.assertIn("FAC-00000002", invoice_numbers)

    def test_filters_from_start_date(self):
        results = report_repository.get_sales_report(
            start_date="2026-11-15"
        )

        invoice_numbers = [
            invoice["numero_factura"]
            for invoice in results
        ]

        self.assertNotIn("FAC-00000001", invoice_numbers)
        self.assertIn("FAC-00000002", invoice_numbers)
        self.assertIn("FAC-00000005", invoice_numbers)

    def test_rejects_invalid_date_format(self):
        with self.assertRaises(ValueError):
            report_repository.get_sales_report(
                start_date="15-11-2026"
            )

    def test_rejects_inverted_date_range(self):
        with self.assertRaises(ValueError):
            report_repository.get_sales_report(
                start_date="2026-11-30",
                end_date="2026-11-01"
            )

    def test_returns_correct_sales_summary(self):
        summary = report_repository.get_sales_summary()

        self.assertEqual(summary["cantidad_facturas"], 3)
        self.assertEqual(summary["subtotal_centavos"], 45000)
        self.assertEqual(summary["impuesto_centavos"], 8100)
        self.assertEqual(summary["total_centavos"], 53100)

    def test_sales_summary_respects_date_range(self):
        summary = report_repository.get_sales_summary(
            start_date="2026-11-01",
            end_date="2026-11-30"
        )

        self.assertEqual(summary["cantidad_facturas"], 2)
        self.assertEqual(summary["subtotal_centavos"], 30000)
        self.assertEqual(summary["impuesto_centavos"], 5400)
        self.assertEqual(summary["total_centavos"], 35400)

    def test_sales_summary_returns_zero_when_no_sales(self):
        summary = report_repository.get_sales_summary(
            start_date="2027-01-01",
            end_date="2027-01-31"
        )

        self.assertEqual(summary["cantidad_facturas"], 0)
        self.assertEqual(summary["subtotal_centavos"], 0)
        self.assertEqual(summary["impuesto_centavos"], 0)
        self.assertEqual(summary["total_centavos"], 0)


class TestPurchasesReport(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_purchases.db"

        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute("PRAGMA foreign_keys = ON")

            connection.execute("""
                CREATE TABLE proveedores (
                    id INTEGER PRIMARY KEY,
                    nombre TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE compras (
                    id INTEGER PRIMARY KEY,
                    numero_compra TEXT NOT NULL,
                    proveedor_id INTEGER NOT NULL,
                    usuario_id INTEGER NOT NULL,
                    fecha TEXT NOT NULL,
                    subtotal_centavos INTEGER NOT NULL,
                    itbis_basis_points INTEGER NOT NULL,
                    itbis_centavos INTEGER NOT NULL,
                    total_centavos INTEGER NOT NULL,
                    FOREIGN KEY (proveedor_id) REFERENCES proveedores(id)
                )
            """)

            connection.execute("""
                INSERT INTO proveedores (id, nombre)
                VALUES (1, 'Proveedor de prueba')
            """)

            compras = [
                (1, "COM-00000001", 1, 1, "2026-11-01 10:00:00", 10000, 1800, 1800, 11800),
                (2, "COM-00000002", 1, 1, "2026-11-15 14:30:00", 20000, 1800, 3600, 23600),
                (3, "COM-00000003", 1, 1, "2026-11-22 23:45:00", 5000, 1800, 900, 5900),
                (4, "COM-00000004", 1, 1, "2026-12-01 11:00:00", 15000, 1800, 2700, 17700),
            ]

            connection.executemany("""
                INSERT INTO compras (
                    id,
                    numero_compra,
                    proveedor_id,
                    usuario_id,
                    fecha,
                    subtotal_centavos,
                    itbis_basis_points,
                    itbis_centavos,
                    total_centavos
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, compras)

            connection.commit()

        finally:
            connection.close()

        self.db_patcher = patch.object(
            report_repository,
            "DB_PATH",
            self.db_path
        )
        self.db_patcher.start()

    def tearDown(self):
        if hasattr(self, "db_patcher"):
            self.db_patcher.stop()

        self.temp_dir.cleanup()

    def test_returns_all_purchases(self):
        results = report_repository.get_purchases_report()

        self.assertEqual(len(results), 4)

        self.assertEqual(
            results[0]["numero_compra"],
            "COM-00000004"
        )

        self.assertEqual(
            results[0]["proveedor"],
            "Proveedor de prueba"
        )

    def test_filters_by_date_range(self):
        results = report_repository.get_purchases_report(
            start_date="2026-11-01",
            end_date="2026-11-30"
        )

        self.assertEqual(len(results), 3)

        invoice_numbers = [
            purchase["numero_compra"]
            for purchase in results
        ]

        self.assertIn("COM-00000001", invoice_numbers)
        self.assertIn("COM-00000002", invoice_numbers)
        self.assertIn("COM-00000003", invoice_numbers)
        self.assertNotIn("COM-00000004", invoice_numbers)

    def test_end_date_includes_entire_day(self):
        results = report_repository.get_purchases_report(
            end_date="2026-11-22"
        )

        purchase_numbers = [
            purchase["numero_compra"]
            for purchase in results
        ]

        self.assertIn("COM-00000003", purchase_numbers)

    def test_filters_from_start_date(self):
        results = report_repository.get_purchases_report(
            start_date="2026-11-15"
        )

        purchase_numbers = [
            purchase["numero_compra"]
            for purchase in results
        ]

        self.assertNotIn("COM-00000001", purchase_numbers)
        self.assertIn("COM-00000002", purchase_numbers)
        self.assertIn("COM-00000003", purchase_numbers)
        self.assertIn("COM-00000004", purchase_numbers)

    def test_returns_empty_list_when_no_purchases(self):
        results = report_repository.get_purchases_report(
            start_date="2027-01-01",
            end_date="2027-01-31"
        )

        self.assertEqual(results, [])

    def test_rejects_inverted_date_range(self):
        with self.assertRaises(ValueError):
            report_repository.get_purchases_report(
                start_date="2026-11-30",
                end_date="2026-11-01"
            )


class TestInventoryReport(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_inventory.db"

        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute("PRAGMA foreign_keys = ON")

            connection.execute("""
                CREATE TABLE productos (
                    id INTEGER PRIMARY KEY,
                    codigo TEXT NOT NULL UNIQUE,
                    nombre TEXT NOT NULL,
                    descripcion TEXT,
                    precio_centavos INTEGER NOT NULL,
                    cantidad_existencias INTEGER NOT NULL DEFAULT 0,
                    activo INTEGER NOT NULL DEFAULT 1
                )
            """)

            productos = [
                (1, "PROD-001", "Producto sin stock", "Producto de prueba", 10000, 0, 1),
                (2, "PROD-002", "Producto stock bajo", "Producto de prueba", 20000, 3, 1),
                (3, "PROD-003", "Producto disponible", "Producto de prueba", 30000, 10, 1),
                (4, "PROD-004", "Producto inactivo", "Producto de prueba", 40000, 8, 0),
            ]

            connection.executemany("""
                INSERT INTO productos (
                    id,
                    codigo,
                    nombre,
                    descripcion,
                    precio_centavos,
                    cantidad_existencias,
                    activo
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, productos)

            connection.commit()

        finally:
            connection.close()

        self.db_patcher = patch.object(
            report_repository,
            "DB_PATH",
            self.db_path
        )
        self.db_patcher.start()

    def tearDown(self):
        if hasattr(self, "db_patcher"):
            self.db_patcher.stop()

        self.temp_dir.cleanup()

    def test_returns_all_products(self):
        results = report_repository.get_inventory_report()

        self.assertEqual(len(results), 4)

        product_codes = [
            product["codigo"]
            for product in results
        ]

        self.assertIn("PROD-001", product_codes)
        self.assertIn("PROD-004", product_codes)

    def test_identifies_inventory_status(self):
        results = report_repository.get_inventory_report()

        products = {
            product["codigo"]: product
            for product in results
        }

        self.assertEqual(
            products["PROD-001"]["estado_inventario"],
            "Sin existencias"
        )

        self.assertEqual(
            products["PROD-002"]["estado_inventario"],
            "Stock bajo"
        )

        self.assertEqual(
            products["PROD-003"]["estado_inventario"],
            "Disponible"
        )

    def test_includes_inactive_products(self):
        results = report_repository.get_inventory_report()

        inactive_products = [
            product for product in results
            if product["activo"] == 0
        ]

        self.assertEqual(len(inactive_products), 1)
        self.assertEqual(
            inactive_products[0]["codigo"],
            "PROD-004"
        )

    def test_custom_low_stock_threshold(self):
        results = report_repository.get_inventory_report(
            low_stock_threshold=10
        )

        products = {
            product["codigo"]: product
            for product in results
        }

        self.assertEqual(
            products["PROD-003"]["estado_inventario"],
            "Stock bajo"
        )

    def test_rejects_invalid_threshold(self):
        with self.assertRaises(ValueError):
            report_repository.get_inventory_report(
                low_stock_threshold=-1
            )

        with self.assertRaises(ValueError):
            report_repository.get_inventory_report(
                low_stock_threshold=2.5
            )

class TestCustomersReport(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_customers.db"

        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute("""
                CREATE TABLE clientes (
                    id INTEGER PRIMARY KEY,
                    nombre TEXT NOT NULL,
                    documento TEXT UNIQUE,
                    telefono TEXT,
                    direccion TEXT,
                    correo TEXT,
                    activo INTEGER NOT NULL DEFAULT 1
                        CHECK (activo IN (0, 1))
                )
            """)

            connection.executemany("""
                INSERT INTO clientes (
                    id, nombre, documento, telefono,
                    direccion, correo, activo
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [
                (1, "Carlos Pérez", "001-1234567-8",
                 "8091111111", "Santo Domingo",
                 "carlos@email.com", 1),

                (2, "Ana Rodríguez", "001-9876543-2",
                 "8092222222", "Santiago",
                 "ana@email.com", 1),

                (3, "Pedro Gómez", "001-5555555-5",
                 "8093333333", "La Vega",
                 "pedro@email.com", 0),
            ])

            connection.commit()

        finally:
            connection.close()

        self.patcher = patch(
            "repositories.report_repository.DB_PATH",
            self.db_path
        )
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.temp_dir.cleanup()

    def test_returns_all_customers(self):
        result = get_customers_report()

        self.assertEqual(len(result), 3)

    def test_returns_customer_information(self):
        result = get_customers_report()

        customer = next(
            item for item in result if item["id"] == 1
        )

        self.assertEqual(customer["nombre"], "Carlos Pérez")
        self.assertEqual(customer["documento"], "001-1234567-8")
        self.assertEqual(customer["telefono"], "8091111111")
        self.assertEqual(customer["direccion"], "Santo Domingo")
        self.assertEqual(customer["correo"], "carlos@email.com")

    def test_includes_inactive_customers(self):
        result = get_customers_report()

        inactive_customer = next(
            item for item in result if item["id"] == 3
        )

        self.assertEqual(inactive_customer["activo"], 0)

    def test_orders_customers_alphabetically(self):
        result = get_customers_report()

        names = [item["nombre"] for item in result]

        self.assertEqual(
            names,
            ["Ana Rodríguez", "Carlos Pérez", "Pedro Gómez"]
        )

    def test_returns_empty_list_without_customers(self):
        connection = sqlite3.connect(self.db_path)

        try:
            connection.execute("DELETE FROM clientes")
            connection.commit()
        finally:
            connection.close()

        result = get_customers_report()

        self.assertEqual(result, [])

if __name__ == "__main__":
    unittest.main()