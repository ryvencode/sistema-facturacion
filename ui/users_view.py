import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from repositories import user_repository as users


class UsersView(ttk.Frame):
    """Pantalla administrativa para crear y administrar empleados."""

    def __init__(self, master, session_user):
        super().__init__(master, padding=16)

        self.session_user = session_user
        self.users_by_id = {}
        self.username_var = tk.StringVar()
        self.password_var = tk.StringVar()

        self._build_interface()
        self.refresh_users()

    def _build_interface(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(
            self,
            text="Gestión de usuarios",
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        form = ttk.LabelFrame(
            self,
            text="Crear empleado",
            padding=12,
        )
        form.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        form.columnconfigure(1, weight=1)

        ttk.Label(form, text="Nombre de usuario *").grid(
            row=0, column=0, sticky="w", padx=(0, 8), pady=6,
        )
        ttk.Entry(form, textvariable=self.username_var).grid(
            row=0, column=1, sticky="ew", pady=6,
        )

        ttk.Label(form, text="Contraseña *").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=6,
        )
        ttk.Entry(
            form,
            textvariable=self.password_var,
            show="*",
        ).grid(row=1, column=1, sticky="ew", pady=6)

        ttk.Button(
            form,
            text="Crear empleado",
            command=self.create_employee,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 0))

        listing = ttk.LabelFrame(
            self,
            text="Usuarios registrados",
            padding=12,
        )
        listing.grid(row=2, column=0, sticky="nsew")
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(0, weight=1)

        self.user_table = ttk.Treeview(
            listing,
            columns=("nombre_usuario", "rol", "estado"),
            show="headings",
            selectmode="browse",
        )
        for column, heading, width in (
            ("nombre_usuario", "Nombre de usuario", 240),
            ("rol", "Rol", 120),
            ("estado", "Estado", 120),
        ):
            self.user_table.heading(column, text=heading)
            self.user_table.column(column, width=width, anchor="w")
        self.user_table.grid(row=0, column=0, sticky="nsew")
        self.user_table.bind("<<TreeviewSelect>>", self._on_user_select)

        scrollbar = ttk.Scrollbar(
            listing,
            orient="vertical",
            command=self.user_table.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.user_table.configure(yscrollcommand=scrollbar.set)

        controls = ttk.Frame(listing)
        controls.grid(row=1, column=0, sticky="w", pady=(12, 0))
        self.deactivate_button = ttk.Button(
            controls,
            text="Desactivar empleado",
            command=lambda: self._set_selected_active(False),
            state="disabled",
        )
        self.deactivate_button.pack(side="left", padx=(0, 8))
        self.activate_button = ttk.Button(
            controls,
            text="Reactivar empleado",
            command=lambda: self._set_selected_active(True),
            state="disabled",
        )
        self.activate_button.pack(side="left")

        self.status_label = ttk.Label(
            listing,
            text="Selecciona un empleado para cambiar su estado.",
        )
        self.status_label.grid(row=2, column=0, sticky="w", pady=(10, 0))

    def _administrator_id(self):
        return self.session_user.get("id")

    def refresh_users(self):
        try:
            user_list = users.list_users(self._administrator_id())
        except (PermissionError, sqlite3.Error) as error:
            messagebox.showerror(
                "Error",
                "No se pudo cargar la gestión de usuarios.",
                parent=self,
            )
            self.status_label.configure(text=str(error))
            return

        self.users_by_id = {user["id"]: user for user in user_list}
        for item in self.user_table.get_children():
            self.user_table.delete(item)

        for user in user_list:
            estado = "Activo" if user["activo"] else "Inactivo"
            self.user_table.insert(
                "",
                "end",
                iid=str(user["id"]),
                values=(user["nombre_usuario"], user["rol"], estado),
            )

        self._update_controls(None)
        self.status_label.configure(text=f"Usuarios encontrados: {len(user_list)}")

    def create_employee(self):
        try:
            employee_id = users.create_employee(
                self._administrator_id(),
                self.username_var.get(),
                self.password_var.get(),
            )
        except ValueError as error:
            messagebox.showwarning("Datos inválidos", str(error), parent=self)
            return
        except PermissionError:
            messagebox.showerror(
                "Acceso denegado",
                "No tiene permisos para crear empleados.",
                parent=self,
            )
            return
        except sqlite3.Error:
            messagebox.showerror(
                "Error de base de datos",
                "No se pudo crear el empleado.",
                parent=self,
            )
            return

        self.username_var.set("")
        self.password_var.set("")
        self.refresh_users()
        messagebox.showinfo(
            "Empleado creado",
            f"El empleado fue creado correctamente. ID: {employee_id}",
            parent=self,
        )

    def _on_user_select(self, _event=None):
        selection = self.user_table.selection()
        user = self.users_by_id.get(int(selection[0])) if selection else None
        self._update_controls(user)

    def _update_controls(self, user):
        self.deactivate_button.configure(state="disabled")
        self.activate_button.configure(state="disabled")

        if user is None:
            return

        if user["rol"] != "empleado":
            self.status_label.configure(
                text="Las cuentas de administrador no se pueden modificar.",
            )
            return

        if user["activo"]:
            self.deactivate_button.configure(state="normal")
        else:
            self.activate_button.configure(state="normal")

        self.status_label.configure(
            text=f"Empleado seleccionado: {user['nombre_usuario']}",
        )

    def _set_selected_active(self, active):
        selection = self.user_table.selection()
        if not selection:
            messagebox.showwarning(
                "Selecciona un empleado",
                "Selecciona un empleado antes de cambiar su estado.",
                parent=self,
            )
            return

        user_id = int(selection[0])
        try:
            changed = users.set_employee_active(
                self._administrator_id(), user_id, active,
            )
        except ValueError as error:
            messagebox.showwarning("Operación no permitida", str(error), parent=self)
            return
        except PermissionError:
            messagebox.showerror(
                "Acceso denegado",
                "No tiene permisos para modificar empleados.",
                parent=self,
            )
            return
        except sqlite3.Error:
            messagebox.showerror(
                "Error de base de datos",
                "No se pudo actualizar el estado del empleado.",
                parent=self,
            )
            return

        if changed:
            action = "reactivado" if active else "desactivado"
            messagebox.showinfo(
                "Empleado actualizado",
                f"El empleado fue {action} correctamente.",
                parent=self,
            )
        self.refresh_users()
