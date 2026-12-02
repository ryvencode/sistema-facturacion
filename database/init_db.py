import sqlite3
from pathlib import Path

# Ubicación de la carpeta del proyecto
PROJECT_DIR = Path(__file__).resolve().parent.parent

# Archivo donde se guardarán los datos
DB_PATH = PROJECT_DIR / "facturacion.db"

# Archivo que define las tablas
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

def _table_columns(connection, table_name):
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table_name})")}


def _execute_schema(connection, schema):
    """Ejecuta cada sentencia del esquema dentro de la transacción existente."""
    statement = ""
    for line in schema.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            if statement.strip():
                connection.execute(statement)
            statement = ""
    if statement.strip():
        raise ValueError("El esquema contiene una sentencia SQL incompleta.")


def _migration_applied(connection, version):
    return connection.execute(
        "SELECT 1 FROM schema_migrations WHERE version = ?", (version,)
    ).fetchone() is not None


def _apply_maintainer_migration(connection):
    """Aplica de forma atómica y repetible la migración del Mantenedor."""
    connection.execute(
        "INSERT OR IGNORE INTO categorias (nombre, descripcion) VALUES (?, ?)",
        ("Sin categor\u00eda", "Categor\u00eda del sistema para productos sin clasificar."),
    )
    if "categoria_id" not in _table_columns(connection, "productos"):
        connection.execute("ALTER TABLE productos ADD COLUMN categoria_id INTEGER REFERENCES categorias(id) ON DELETE RESTRICT")
    uncategorized_id = connection.execute(
        "SELECT id FROM categorias WHERE nombre = ? COLLATE NOCASE", ("Sin categor\u00eda",)
    ).fetchone()[0]
    connection.execute("UPDATE productos SET categoria_id = ? WHERE categoria_id IS NULL", (uncategorized_id,))
    connection.execute("CREATE INDEX IF NOT EXISTS idx_productos_categoria ON productos(categoria_id)")
    connection.execute(
        "INSERT OR IGNORE INTO schema_migrations (version) VALUES ('maintainer_v1')"
    )


def initialize_database(db_path=None):
    """Crea las tablas si todavía no existen."""

    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    database_path = DB_PATH if db_path is None else db_path
    connection = sqlite3.connect(database_path)
    try:
        # Activar la comprobación de claves foráneas
        connection.execute("PRAGMA foreign_keys = ON")

        try:
            # No usamos executescript: SQLite haría un COMMIT implícito antes
            # de ejecutarlo. Esquema y migración quedan así en una transacción.
            connection.execute("BEGIN IMMEDIATE")
            _execute_schema(connection, schema)
            if not _migration_applied(connection, "maintainer_v1"):
                _apply_maintainer_migration(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise

        # Comprobar qué tablas existen
        cursor = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """)

        tables = cursor.fetchall()
    finally:
        connection.close()

    print(f"Base de datos creada en: {database_path}")
    print("Tablas encontradas:")

    for table in tables:
        print(f"- {table[0]}")

if __name__ == "__main__":
    initialize_database()
