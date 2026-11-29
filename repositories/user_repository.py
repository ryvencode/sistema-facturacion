import hashlib
import hmac
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "facturacion.db"

HASH_ALGORITHM = "sha256"
HASH_ITERATIONS = 600_000
SALT_BYTES = 16

@contextmanager
def _connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

def _normalize_username(nombre_usuario):
    if not isinstance(nombre_usuario, str) or not nombre_usuario.strip():
        raise ValueError("El nombre de usuario es obligatorio")

    return nombre_usuario.strip()

def _hash_password(password):
    if not isinstance(password, str) or not password:
        raise ValueError("La contraseña es obligatoria")

    salt = secrets.token_bytes(SALT_BYTES)

    password_hash = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM,
        password.encode("utf-8"),
        salt,
        HASH_ITERATIONS,
    )

    return (
        f"pbkdf2_{HASH_ALGORITHM}"
        f"${HASH_ITERATIONS}"
        f"${salt.hex()}"
        f"${password_hash.hex()}"
    )

def _verify_password(password, stored_hash):
    try:
        algorithm, iterations, salt_hex, hash_hex = stored_hash.split("$")

        if algorithm != f"pbkdf2_{HASH_ALGORITHM}":
            return False

        iterations = int(iterations)
        if iterations <= 0:
            return False

        salt = bytes.fromhex(salt_hex)
        expected_hash = bytes.fromhex(hash_hex)

        actual_hash = hashlib.pbkdf2_hmac(
            HASH_ALGORITHM,
            password.encode("utf-8"),
            salt,
            iterations,
        )

        return hmac.compare_digest(actual_hash, expected_hash)

    except (AttributeError, TypeError, ValueError):
        return False

def create_initial_admin(nombre_usuario, password):
    """Crea el único administrador inicial en una operación atómica."""
    nombre_usuario = _normalize_username(nombre_usuario)
    password_hash = _hash_password(password)

    with _connect() as connection:
        # Reservar la escritura antes de comprobar la tabla evita que dos
        # procesos observen una base vacía y creen dos administradores.
        connection.execute("BEGIN IMMEDIATE")
        total_usuarios = connection.execute(
            "SELECT COUNT(*) FROM usuarios"
        ).fetchone()[0]

        if total_usuarios > 0:
            raise ValueError(
                "La cuenta inicial solo puede crearse "
                "cuando no existen usuarios"
            )

        try:
            cursor = connection.execute(
                """
                INSERT INTO usuarios (
                    nombre_usuario,
                    password_hash,
                    rol
                )
                VALUES (?, ?, 'admin')
                """,
                (nombre_usuario, password_hash),
            )
        except sqlite3.IntegrityError as error:
            if "usuarios.nombre_usuario" in str(error):
                raise ValueError(
                    "Ese nombre de usuario ya esta registrado"
                ) from error
            raise

        return cursor.lastrowid

def _require_active_admin(connection, administrator_id):
    """Comprueba los permisos contra la base de datos, no contra la vista."""
    if not isinstance(administrator_id, int):
        raise PermissionError("No tiene permisos para gestionar usuarios")

    administrator = connection.execute(
        """
        SELECT rol, activo
        FROM usuarios
        WHERE id = ?
        """,
        (administrator_id,),
    ).fetchone()

    if (
        administrator is None
        or administrator["rol"] != "admin"
        or administrator["activo"] != 1
    ):
        raise PermissionError("No tiene permisos para gestionar usuarios")


def list_users(administrator_id):
    """Devuelve usuarios visibles para un administrador, sin hashes."""
    with _connect() as connection:
        _require_active_admin(connection, administrator_id)
        rows = connection.execute(
            """
            SELECT id, nombre_usuario, rol, activo
            FROM usuarios
            ORDER BY nombre_usuario COLLATE NOCASE
            """
        ).fetchall()

    return [dict(row) for row in rows]


def create_employee(administrator_id, nombre_usuario, password):
    """Crea empleados únicamente cuando lo solicita un administrador activo."""
    nombre_usuario = _normalize_username(nombre_usuario)

    try:
        with _connect() as connection:
            _require_active_admin(connection, administrator_id)
            password_hash = _hash_password(password)
            cursor = connection.execute(
                """
                INSERT INTO usuarios (
                    nombre_usuario,
                    password_hash,
                    rol
                )
                VALUES (?, ?, 'empleado')
                """,
                (nombre_usuario, password_hash),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError as error:
        if "usuarios.nombre_usuario" in str(error):
            raise ValueError(
                "Ese nombre de usuario ya esta registrado"
            ) from error
        raise


def set_employee_active(administrator_id, user_id, active):
    """Activa o desactiva empleados; las cuentas admin no son modificables."""
    if active not in (True, False):
        raise ValueError("El estado indicado no es valido")

    with _connect() as connection:
        _require_active_admin(connection, administrator_id)
        user = connection.execute(
            """
            SELECT rol, activo
            FROM usuarios
            WHERE id = ?
            """,
            (user_id,),
        ).fetchone()

        if user is None:
            raise ValueError("El usuario no existe")

        if user["rol"] != "empleado":
            raise ValueError(
                "Las cuentas de administrador no se pueden modificar"
            )

        if user["activo"] == int(active):
            return False

        cursor = connection.execute(
            """
            UPDATE usuarios
            SET activo = ?
            WHERE id = ?
            """,
            (int(active), user_id),
        )
        return cursor.rowcount > 0


def authenticate_user(nombre_usuario, password):
    if not isinstance(password, str) or not password:
        return None

    try:
        nombre_usuario = _normalize_username(nombre_usuario)
    except ValueError:
        return None

    with _connect() as connection:
        usuario = connection.execute(
            """
            SELECT id, nombre_usuario, password_hash, rol, activo
            FROM usuarios
            WHERE nombre_usuario = ?
            """,
            (nombre_usuario,),
        ).fetchone()

    if usuario is None or usuario["activo"] != 1:
        return None

    if not _verify_password(password, usuario["password_hash"]):
        return None

    return {
        "id": usuario["id"],
        "nombre_usuario": usuario["nombre_usuario"],
        "rol": usuario["rol"],
        "activo": usuario["activo"],
    }
