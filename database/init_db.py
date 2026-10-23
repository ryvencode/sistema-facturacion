
import sqlite3
from pathlib import Path


# Ubicación de la carpeta del proyecto
PROJECT_DIR = Path(__file__).resolve().parent.parent

# Archivo donde se guardarán los datos
DB_PATH = PROJECT_DIR / "facturacion.db"

# Archivo que define las tablas
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def initialize_database():
    """Crea las tablas si todavía no existen."""

    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    with sqlite3.connect(DB_PATH) as connection:
        # Activar la comprobación de claves foráneas
        connection.execute("PRAGMA foreign_keys = ON")

        # Ejecutar las instrucciones del esquema
        connection.executescript(schema)

        # Comprobar qué tablas existen
        cursor = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)

        tables = cursor.fetchall()

    print(f"Base de datos creada en: {DB_PATH}")
    print("Tablas encontradas:")

    for table in tables:
        print(f"- {table[0]}")


if __name__ == "__main__":
    initialize_database()
