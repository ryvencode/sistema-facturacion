import tkinter as tk
from tkinter import messagebox, ttk

from repositories.user_repository import authenticate_user

class LoginView(ttk.Frame):

    def __init__(self, master, on_login_success):
        super().__init__(master, padding=30)

        self.on_login_success = on_login_success

        self._build_interface()

    def _build_interface(self):
        self.columnconfigure(0, weight=1)

        ttk.Label(
            self,
            text="Sistema de Facturación",
            font=("Segoe UI", 20, "bold"),
        ).grid(row=0, column=0, pady=(20, 10))

        ttk.Label(
            self,
            text="Inicia sesión para continuar",
        ).grid(row=1, column=0, pady=(0, 25))

        ttk.Label(
            self,
            text="Nombre de usuario",
        ).grid(row=2, column=0, sticky="w", pady=(0, 5))

        self.username_entry = ttk.Entry(self, width=35)
        self.username_entry.grid(
            row=3,
            column=0,
            sticky="ew",
            pady=(0, 15),
        )

        ttk.Label(
            self,
            text="Contraseña",
        ).grid(row=4, column=0, sticky="w", pady=(0, 5))

        self.password_entry = ttk.Entry(self, show="*", width=35)
        self.password_entry.grid(
            row=5,
            column=0,
            sticky="ew",
            pady=(0, 20),
        )

        ttk.Button(
            self,
            text="Iniciar sesión",
            command=self._login,
        ).grid(row=6, column=0, sticky="ew")

        self.username_entry.focus_set()

        self.username_entry.bind(
            "<Return>",
            lambda event: self.password_entry.focus_set(),
        )
        self.password_entry.bind(
            "<Return>",
            lambda event: self._login(),
        )

    def _login(self):
        nombre_usuario = self.username_entry.get()
        password = self.password_entry.get()

        try:
            usuario = authenticate_user(nombre_usuario, password)
        except Exception:
            messagebox.showerror(
                "Error",
                "No se pudo comprobar el acceso. Inténtalo de nuevo.",
                parent=self,
            )
            return

        if usuario is None:
            messagebox.showerror(
                "Acceso denegado",
                "No se pudo iniciar sesión. "
                "Verifica tus credenciales.",
                parent=self,
            )
            self.password_entry.delete(0, tk.END)
            self.password_entry.focus_set()
            return

        self.on_login_success(usuario)
