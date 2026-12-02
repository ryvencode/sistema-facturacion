import tkinter as tk
from tkinter import ttk

class AboutView(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=30)

        self.columnconfigure(0, weight=1)

        content = ttk.Frame(self, padding=30, relief="groove")
        content.grid(row=0, column=0, sticky="nsew", padx=20, pady=20)
        content.columnconfigure(0, weight=1)

        ttk.Label(
            content,
            text="Sistema de Facturación",
            font=("Segoe UI", 24, "bold"),
        ).grid(row=0, column=0, pady=(10, 5))

        ttk.Label(
            content,
            text="Aplicación de escritorio para la gestión comercial",
            font=("Segoe UI", 11),
        ).grid(row=1, column=0, pady=(0, 20))

        ttk.Separator(content).grid(
            row=2,
            column=0,
            sticky="ew",
            pady=10,
        )

        ttk.Label(
            content,
            text="Descripción",
            font=("Segoe UI", 14, "bold"),
        ).grid(row=3, column=0, sticky="w", pady=(15, 5))

        ttk.Label(
            content,
            text=(
                "Sistema diseñado para facilitar la administración "
                "de las operaciones de facturación de un negocio."
            ),
            wraplength=650,
            justify="left",
        ).grid(row=4, column=0, sticky="w")

        ttk.Label(
            content,
            text="Funcionalidades principales",
            font=("Segoe UI", 14, "bold"),
        ).grid(row=5, column=0, sticky="w", pady=(20, 8))

        features = [
            "Gestión de clientes y proveedores.",
            "Administración de productos e inventario.",
            "Registro de ventas y generación de facturas.",
            "Registro y consulta de compras.",
            "Gestión de usuarios y permisos.",
            "Configuración de los datos del negocio.",
            "Generación de informes y exportación a PDF.",
        ]

        for index, feature in enumerate(features):
            ttk.Label(
                content,
                text=f"•  {feature}",
            ).grid(
                row=6 + index,
                column=0,
                sticky="w",
                pady=3,
            )

        ttk.Label(
            content,
            text="Tecnologías utilizadas",
            font=("Segoe UI", 14, "bold"),
        ).grid(
            row=13,
            column=0,
            sticky="w",
            pady=(20, 8),
        )

        ttk.Label(
            content,
            text="Python · Tkinter · SQLite · ReportLab",
        ).grid(row=14, column=0, sticky="w")

        ttk.Separator(content).grid(
            row=15,
            column=0,
            sticky="ew",
            pady=(25, 10),
        )

        ttk.Label(
            content,
            text="Proyecto académico - Programa Emprendedor",
            font=("Segoe UI", 9),
        ).grid(row=16, column=0, pady=(5, 0))