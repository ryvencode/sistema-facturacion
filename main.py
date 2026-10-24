import tkinter as tk
from tkinter import messagebox, ttk

from database.init_db import initialize_database
from ui.customers_view import CustomersView


def main():
    root = tk.Tk()
    root.title("Sistema de Facturacion")
    root.geometry("1050x700")
    root.minsize(850, 550)

    style = ttk.Style(root)

    if "vista" in style.theme_names():
        style.theme_use("vista")
    elif "clam" in style.theme_names():
        style.theme_use("clam")

    try:
        initialize_database()
    except Exception as error:
        messagebox.showerror(
            "Error de inicialización",
            f"No se pudo inicializar la base de datos.\n\n{error}",
            parent=root,
        )
        root.destroy()
        return

    CustomersView(root).pack(fill="both", expand=True)

    root.mainloop()


if __name__ == "__main__":
    main()