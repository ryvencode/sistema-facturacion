import getpass

from database.init_db import initialize_database
from repositories.user_repository import create_initial_admin


def main():
    initialize_database()

    print("Configuracion del administrador inicial")
    nombre_usuario = input("Nombre de usuario: ").strip()
    password = getpass.getpass("Contraseña: ")
    confirmar_password = getpass.getpass("Confirma la contraseña: ")

    if password != confirmar_password:
        print("Las contraseñas no coinciden.")
        return

    try:
        create_initial_admin(nombre_usuario, password)
    except ValueError as error:
        print(f"No se pudo crear el administrador: {error}")
        return

    print("Administrador creado correctamente")

if __name__ == "__main__":
    main()