import sqlite3
from contextlib import contextmanager
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"
SYSTEM_CATEGORY = "Sin categoría"

@contextmanager
def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def _text(value, field, required=False):
    if value is None and not required:
        return None
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError(f"El {field} {'es obligatorio' if required else 'debe ser un texto'}.")
    return value.strip() or None

def _id(value, field="identificador"):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"El {field} debe ser un entero positivo.")
    return value

def _require_active_admin(connection, administrator_id):
    administrator_id = _id(administrator_id, "identificador del administrador")
    row = connection.execute("SELECT rol, activo FROM usuarios WHERE id = ?", (administrator_id,)).fetchone()
    if row is None or row["rol"] != "admin" or row["activo"] != 1:
        raise PermissionError("No tiene permisos para administrar categorías.")

def _is_system(row):
    return row is not None and row["nombre"].casefold() == SYSTEM_CATEGORY.casefold()

def create_category(administrator_id, nombre, descripcion=None):
    nombre = _text(nombre, "nombre de la categoría", True)
    descripcion = _text(descripcion, "descripción")
    if nombre.casefold() == SYSTEM_CATEGORY.casefold():
        raise ValueError("La categoría del sistema no se puede crear manualmente.")
    try:
        with _connect() as connection:
            _require_active_admin(connection, administrator_id)
            return connection.execute("INSERT INTO categorias (nombre, descripcion) VALUES (?, ?)", (nombre, descripcion)).lastrowid
    except sqlite3.IntegrityError as error:
        raise ValueError("Ya existe una categoría con ese nombre.") from error

def list_categories(include_inactive=False):
    query = "SELECT * FROM categorias" + ("" if include_inactive else " WHERE activo = 1") + " ORDER BY nombre COLLATE NOCASE"
    with _connect() as connection:
        return [dict(row) for row in connection.execute(query)]

def search_categories(term, include_inactive=False):
    term = _text(term, "término de búsqueda")
    if term is None:
        return list_categories(include_inactive)
    term = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    query = "SELECT * FROM categorias WHERE (nombre LIKE ? ESCAPE '\\' OR descripcion LIKE ? ESCAPE '\\')"
    if not include_inactive:
        query += " AND activo = 1"
    query += " ORDER BY nombre COLLATE NOCASE"
    with _connect() as connection:
        return [dict(row) for row in connection.execute(query, (f"%{term}%", f"%{term}%"))]

def get_category_by_id(category_id):
    with _connect() as connection:
        row = connection.execute("SELECT * FROM categorias WHERE id = ?", (_id(category_id, "identificador de la categoría"),)).fetchone()
    return dict(row) if row else None

def update_category(administrator_id, category_id, nombre, descripcion=None):
    category_id = _id(category_id, "identificador de la categoría")
    nombre = _text(nombre, "nombre de la categoría", True)
    descripcion = _text(descripcion, "descripción")
    with _connect() as connection:
        _require_active_admin(connection, administrator_id)
        existing = connection.execute("SELECT * FROM categorias WHERE id = ?", (category_id,)).fetchone()
        if existing is None:
            return False
        if _is_system(existing):
            raise ValueError("La categoría Sin categoría no se puede modificar.")
        try:
            return connection.execute("UPDATE categorias SET nombre = ?, descripcion = ? WHERE id = ?", (nombre, descripcion, category_id)).rowcount > 0
        except sqlite3.IntegrityError as error:
            raise ValueError("Ya existe una categoría con ese nombre.") from error

def _set_active(administrator_id, category_id, active):
    with _connect() as connection:
        _require_active_admin(connection, administrator_id)
        row = connection.execute("SELECT * FROM categorias WHERE id = ?", (_id(category_id, "identificador de la categoría"),)).fetchone()
        if row is None:
            return False
        if _is_system(row) and not active:
            raise ValueError("La categoría Sin categoría no se puede desactivar.")
        return connection.execute("UPDATE categorias SET activo = ? WHERE id = ? AND activo <> ?", (int(active), category_id, int(active))).rowcount > 0

def deactivate_category(administrator_id, category_id):
    return _set_active(administrator_id, category_id, False)

def reactivate_category(administrator_id, category_id):
    return _set_active(administrator_id, category_id, True)