import tkinter as tk
from tkinter import messagebox, ttk

from database.init_db import initialize_database
from repositories import user_repository
from ui.about_view import AboutView
from ui.customers_view import CustomersView
from ui.login_view import LoginView
from ui.maintainer_view import MaintainerView
from ui.products_view import ProductsView
from ui.purchases_view import PurchasesView
from ui.reports_view import ReportsView
from ui.sales_view import SalesView
from ui.suppliers_view import SuppliersView
from ui.users_view import UsersView

ADMIN_OPTIONS = [
    "Usuarios",
    "Mantenedor",
    "Productos",
    "Ventas",
    "Compras",
    "Clientes",
    "Proveedores",
    "Reportes",
    "Acerca de",
]

EMPLOYEE_OPTIONS = [
    "Ventas",
    "Compras",
    "Clientes",
    "Proveedores",
    "Acerca de",
]

def show_login(root):
    login_view = None

    def on_login_success(usuario):
        login_view.destroy()
        show_dashboard(root, usuario)

    login_view = LoginView(root, on_login_success)
    login_view.pack(fill="both", expand=True)

def show_dashboard(root, usuario):
    dashboard = ttk.Frame(root, padding=25)
    dashboard.pack(fill="both", expand=True)

    dashboard.columnconfigure(0, weight=1)

    ttk.Label(
        dashboard,
        text="Sistema de Facturación",
        font=("Segoe UI", 20, "bold"),
    ).grid(row=0, column=0, pady=(20, 5))

    ttk.Label(
        dashboard,
        text=(
            f"Usuario: {usuario['nombre_usuario']}  |  "
            f"Rol: {usuario['rol'].capitalize()}"
        ),
    ).grid(row=1, column=0, pady=(0, 25))

    options = (
        ADMIN_OPTIONS
        if usuario["rol"] == "admin"
        else EMPLOYEE_OPTIONS
    )

    menu_frame = ttk.Frame(dashboard)
    menu_frame.grid(row=2, column=0, sticky="nsew")

    for index, option in enumerate(options):
        row = index // 2
        column = index % 2

        button = ttk.Button(
            menu_frame,
            text=option,
            command=lambda selected=option: open_section(
                root,
                dashboard,
                usuario,
                selected,
            ),
        )
        button.grid(
            row=row,
            column=column,
            padx=8,
            pady=8,
            sticky="ew",
            ipadx=15,
            ipady=12,
        )

    menu_frame.columnconfigure(0, weight=1)
    menu_frame.columnconfigure(1, weight=1)

    ttk.Button(
        dashboard,
        text="Cerrar sesión",
        command=lambda: logout(root, dashboard),
    ).grid(row=3, column=0, pady=(25, 10))

def open_section(root, dashboard, usuario, section):
    if section == "Acerca de":
        dashboard.destroy()
        show_about(root, usuario)
        return

    if section == "Clientes":
        dashboard.destroy()
        show_customers(root, usuario)
        return

    if section == "Mantenedor":
        if usuario["rol"] != "admin":
            messagebox.showerror(
                "Acceso denegado",
                "No tiene permisos para acceder al mantenedor.",
                parent=root,
            )
            return

        dashboard.destroy()
        show_maintainer(root, usuario)
        return

    if section == "Productos":
        if usuario["rol"] != "admin":
            messagebox.showerror(
                "Acceso denegado",
                "No tiene permisos para gestionar productos.",
                parent=root,
            )
            return

        dashboard.destroy()
        show_products(root, usuario)
        return

    if section == "Proveedores":
        dashboard.destroy()
        show_suppliers(root, usuario)
        return

    if section == "Ventas":
        dashboard.destroy()
        show_sales(root, usuario)
        return

    if section == "Compras":
        dashboard.destroy()
        show_purchases(root, usuario)
        return

    if section == "Usuarios":
        try:
            user_repository.list_users(usuario.get("id"))
        except PermissionError:
            messagebox.showerror(
                "Acceso denegado",
                "No tiene permisos para gestionar usuarios.",
                parent=root,
            )
            return

        dashboard.destroy()
        show_users(root, usuario)
        return

    if section == "Reportes":
        dashboard.destroy()
        show_reports(root, usuario)
        return

    messagebox.showinfo(
        section,
        f"El módulo de {section.lower()} todavía está en desarrollo.",
        parent=root,
    )

def show_customers(root, usuario):
    customers_screen = ttk.Frame(root)
    customers_screen.pack(fill="both", expand=True)

    ttk.Button(
        customers_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            customers_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    CustomersView(customers_screen).pack(
        fill="both",
        expand=True,
    )

def show_maintainer(root, usuario):
    maintainer_screen = ttk.Frame(root)
    maintainer_screen.pack(fill="both", expand=True)

    ttk.Button(
        maintainer_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            maintainer_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    MaintainerView(maintainer_screen, usuario).pack(
        fill="both",
        expand=True,
    )

def show_products(root, usuario):
    products_screen = ttk.Frame(root)
    products_screen.pack(fill="both", expand=True)

    ttk.Button(
        products_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            products_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    ProductsView(products_screen).pack(
        fill="both",
        expand=True,
    )

def show_suppliers(root, usuario):
    suppliers_screen = ttk.Frame(root)
    suppliers_screen.pack(fill="both", expand=True)

    ttk.Button(
        suppliers_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            suppliers_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    SuppliersView(suppliers_screen).pack(
        fill="both",
        expand=True,
    )

def show_sales(root, usuario):
    sales_screen = ttk.Frame(root)
    sales_screen.pack(fill="both", expand=True)

    ttk.Button(
        sales_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            sales_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    SalesView(sales_screen).pack(
        fill="both",
        expand=True,
    )

def show_purchases(root, usuario):
    purchases_screen = ttk.Frame(root)
    purchases_screen.pack(fill="both", expand=True)

    ttk.Button(
        purchases_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            purchases_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    PurchasesView(purchases_screen, usuario).pack(
        fill="both",
        expand=True,
    )

def show_reports(root, usuario):
    reports_screen = ttk.Frame(root)
    reports_screen.pack(fill="both", expand=True)

    ttk.Button(
        reports_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            reports_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    ReportsView(reports_screen).pack(
        fill="both",
        expand=True,
    )

def show_about(root, usuario):
    about_screen = ttk.Frame(root)
    about_screen.pack(fill="both", expand=True)

    ttk.Button(
        about_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            about_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    AboutView(about_screen).pack(
        fill="both",
        expand=True,
    )

def show_users(root, usuario):
    users_screen = ttk.Frame(root)
    users_screen.pack(fill="both", expand=True)

    ttk.Button(
        users_screen,
        text="← Volver al menú",
        command=lambda: return_to_dashboard(
            users_screen,
            root,
            usuario,
        ),
    ).pack(anchor="w", padx=10, pady=10)

    UsersView(users_screen, usuario).pack(
        fill="both",
        expand=True,
    )

def return_to_dashboard(screen, root, usuario):
    screen.destroy()
    show_dashboard(root, usuario)

def logout(root, dashboard):
    dashboard.destroy()
    show_login(root)

def main():
    root = tk.Tk()
    root.title("Sistema de Facturación")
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

    show_login(root)
    root.mainloop()

if __name__ == "__main__":
    main()