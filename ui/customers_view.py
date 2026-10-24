import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from repositories import customer_repository as customers


class CustomersView(ttk.Frame):
    """pantalla para administrar los clientes del sistema"""

    def __init__(self, master):
        super().__init__(master, padding=16)

        self.customer_id = None

        self.nombre_var = tk.StringVar()
        self.documento_var = tk.StringVar()
        self.telefono_var = tk.StringVar()
        self.direccion_var = tk.StringVar()
        self.correo_var = tk.StringVar()
        self.busqueda_var = tk.StringVar()

        self._build_interface()
        self._connect_events()
        self.refresh_customers()

    def _build_interface(self):
        """hace los componentes de la pantalla"""
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        #encabezado
        ttk.Label(
            self,
            text="Gestión de clientes",
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        #formulario
        form = ttk.LabelFrame(
            self,
            text="Datos del cliente",
            padding=12,
        )
        form.grid(row=1, column=0, sticky="ew", pady=(0, 16))

        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        fields = [
            ("Nombre *", self.nombre_var, 0, 0),
            ("Documento", self.documento_var, 0, 2),
            ("Teléfono", self.telefono_var, 1, 0),
            ("Correo", self.correo_var, 1, 2),
            ("Dirección", self.direccion_var, 2, 0),
        ]

        for label_text, variable, row, column in fields:
            ttk.Label(
                form,
                text=label_text,
            ).grid(
                row=row,
                column=column,
                sticky="w",
                padx=(0, 8),
                pady=6,
            )

            entry = ttk.Entry(form, textvariable=variable)

            entry.grid(
                row=row,
                column=column + 1,
                sticky="ew",
                padx=(0, 16),
                pady=6,
            )

        #botones del formulario
        buttons = ttk.Frame(form)
        buttons.grid(
            row=3,
            column=0,
            columnspan=4,
            sticky="w",
            pady=(12, 0),
        )

        ttk.Button(
            buttons,
            text="Guardar cliente",
            command=self.save_customer,
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            buttons,
            text="Actualizar seleccionado",
            command=self.update_customer,
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            buttons,
            text="Limpiar",
            command=self.clear_form,
        ).pack(side="left")

        #listado
        listing = ttk.LabelFrame(
            self,
            text="Clientes registrados",
            padding=12,
        )
        listing.grid(row=2, column=0, sticky="nsew")

        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(1, weight=1)

        search_frame = ttk.Frame(listing)
        search_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        search_frame.columnconfigure(1, weight=1)

        ttk.Label(
            search_frame,
            text="Buscar:",
        ).grid(row=0, column=0, padx=(0, 8))

        ttk.Entry(
            search_frame,
            textvariable=self.busqueda_var,
        ).grid(row=0, column=1, sticky="ew")

        ttk.Button(
            search_frame,
            text="Desactivar seleccionado",
            command=self.deactivate_customer,
        ).grid(row=0, column=2, padx=(12, 0))

        #tabla
        columns = (
            "id",
            "nombre",
            "documento",
            "telefono",
            "correo",
        )

        self.customer_table = ttk.Treeview(
            listing,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        headings = {
            "id": "ID",
            "nombre": "Nombre",
            "documento": "Documento",
            "telefono": "Telefono",
            "correo": "Correo",
        }

        widths = {
            "id": 55,
            "nombre": 180,
            "documento": 130,
            "telefono": 120,
            "correo": 200,
        }

        for column in columns:
            self.customer_table.heading(
                column,
                text=headings[column],
            )
            self.customer_table.column(
                column,
                width=widths[column],
                minwidth=50,
                anchor="w",
            )

        self.customer_table.grid(
            row=1,
            column=0,
            sticky="nsew",
        )

        scrollbar = ttk.Scrollbar(
            listing,
            orient="vertical",
            command=self.customer_table.yview,
        )
        scrollbar.grid(row=1, column=1, sticky="ns")

        self.customer_table.configure(
            yscrollcommand=scrollbar.set,
        )

        self.status_label = ttk.Label(
            listing,
            text="Selecciona un cliente para consultar o editar sus datos.",
        )
        self.status_label.grid(
            row=2,
            column=0,
            sticky="w",
            pady=(10, 0),
        )

    def _connect_events(self):
        """conecta los eventos de búsqueda y seleccion"""
        self.busqueda_var.trace_add(
            "write",
            self._on_search_change,
        )

        self.customer_table.bind(
            "<<TreeviewSelect>>",
            self._on_customer_select,
        )

    def _on_search_change(self, *_):
        """actualiza la tabla cuando cambia el texto de busqueda"""
        self.refresh_customers()

    def refresh_customers(self):
        """carga los clientes activos a la tabla"""
        try:
            term = self.busqueda_var.get()

            if term.strip():
                customer_list = customers.search_customers(term)
            else:
                customer_list = customers.list_customers()

            for item in self.customer_table.get_children():
                self.customer_table.delete(item)

            for customer in customer_list:
                self.customer_table.insert(
                    "",
                    "end",
                    iid=str(customer["id"]),
                    values=(
                        customer["id"],
                        customer["nombre"],
                        customer["documento"] or "",
                        customer["telefono"] or "",
                        customer["correo"] or "",
                    ),
                )

            self.status_label.configure(
                text=f"Clientes encontrados: {len(customer_list)}"
            )

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudieron cargar los clientes.\n\n{error}",
                parent=self,
            )

    def _on_customer_select(self, _event=None):
        """carga en el formulario los datos del cliente seleccionado"""
        selection = self.customer_table.selection()

        if not selection:
            return

        try:
            customer = customers.get_customer_by_id(int(selection[0]))

            if customer is None:
                return

            self.customer_id = customer["id"]

            self.nombre_var.set(customer["nombre"])
            self.documento_var.set(customer["documento"] or "")
            self.telefono_var.set(customer["telefono"] or "")
            self.direccion_var.set(customer["direccion"] or "")
            self.correo_var.set(customer["correo"] or "")

            self.status_label.configure(
                text=f"Cliente seleccionado: {customer['nombre']}"
            )

        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Error",
                f"No se pudo consultar el cliente.\n\n{error}",
                parent=self,
            )

    def _form_data(self):
        """obtiene los datos actuales del formulario"""
        return {
            "nombre": self.nombre_var.get(),
            "documento": self.documento_var.get(),
            "telefono": self.telefono_var.get(),
            "direccion": self.direccion_var.get(),
            "correo": self.correo_var.get(),
        }

    def save_customer(self):
        """registra un nuevo cliente"""
        try:
            customer_id = customers.register_customer(
                **self._form_data()
            )

            messagebox.showinfo(
                "Cliente registrado",
                f"El cliente se registro correctamente.\nID: {customer_id}",
                parent=self,
            )

            self.clear_form()
            self.refresh_customers()

        except ValueError as error:
            messagebox.showwarning(
                "Datos incompletos",
                str(error),
                parent=self,
            )

        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Documento duplicado",
                "Ya existe un cliente con ese documento"
                "Verifica el dato o deja el campo vacio si no corresponde",
                parent=self,
            )

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo registrar el cliente.\n\n{error}",
                parent=self,
            )

    def update_customer(self):
        """actualiza el cliente seleccionado"""
        if self.customer_id is None:
            messagebox.showwarning(
                "Selecciona un cliente",
                "Selecciona un cliente de la tabla antes de actualizar",
                parent=self,
            )
            return

        try:
            updated = customers.update_customer(
                self.customer_id,
                **self._form_data(),
            )

            if not updated:
                messagebox.showwarning(
                    "Cliente no encontrado",
                    "No se encontro el cliente que intentas actualizar",
                    parent=self,
                )
                self.clear_form()
                self.refresh_customers()
                return

            messagebox.showinfo(
                "Cliente actualizado",
                "Los datos se actualizaron correctamente",
                parent=self,
            )

            self.clear_form()
            self.refresh_customers()

        except ValueError as error:
            messagebox.showwarning(
                "Datos incompletos",
                str(error),
                parent=self,
            )

        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Documento duplicado",
                "Otro cliente ya tiene ese documento",
                parent=self,
            )

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo actualizar el cliente.\n\n{error}",
                parent=self,
            )

    def deactivate_customer(self):
        """desactiva al cliente seleccionado sin borrar su historial"""
        if self.customer_id is None:
            messagebox.showwarning(
                "Selecciona un cliente",
                "Selecciona un cliente de la tabla antes de desactivarlo",
                parent=self,
            )
            return

        confirmed = messagebox.askyesno(
            "Confirmar desactivacion",
            "¿Deseas desactivar este cliente?\n\n"
            "No se eliminaran sus datos ni su historial de facturas",
            parent=self,
        )

        if not confirmed:
            return

        try:
            deactivated = customers.deactivate_customer(
                self.customer_id
            )

            if not deactivated:
                messagebox.showwarning(
                    "Cliente no disponible",
                    "El cliente ya estaba inactivo o no existe",
                    parent=self,
                )

            else:
                messagebox.showinfo(
                    "Cliente desactivado",
                    "El cliente se desactivo correctamente",
                    parent=self,
                )

            self.clear_form()
            self.refresh_customers()

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo desactivar el cliente.\n\n{error}",
                parent=self,
            )

    def clear_form(self):
        """limpia el formulario y quita la seleccion"""
        self.customer_id = None

        self.nombre_var.set("")
        self.documento_var.set("")
        self.telefono_var.set("")
        self.direccion_var.set("")
        self.correo_var.set("")

        selection = self.customer_table.selection()

        if selection:
            self.customer_table.selection_remove(*selection)

        self.status_label.configure(
            text="Selecciona un cliente para consultar o editar sus datos"
        )
