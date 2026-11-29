import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from repositories import supplier_repository as suppliers


class SuppliersView(ttk.Frame):
    """Pantalla para registrar y mantener proveedores."""

    def __init__(self, master):
        super().__init__(master, padding=16)

        self.supplier_id = None
        self.nombre_var = tk.StringVar()
        self.documento_var = tk.StringVar()
        self.telefono_var = tk.StringVar()
        self.correo_var = tk.StringVar()
        self.direccion_var = tk.StringVar()
        self.busqueda_var = tk.StringVar()
        self.incluir_inactivos_var = tk.BooleanVar(value=False)

        self._build_interface()
        self._connect_events()
        self.refresh_suppliers()

    def _build_interface(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(
            self,
            text="Gestion de proveedores",
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        form = ttk.LabelFrame(self, text="Datos del proveedor", padding=12)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        fields = (
            ("Nombre *", self.nombre_var, 0, 0),
            ("Documento", self.documento_var, 0, 2),
            ("Telefono", self.telefono_var, 1, 0),
            ("Correo", self.correo_var, 1, 2),
            ("Direccion", self.direccion_var, 2, 0),
        )
        for label, variable, row, column in fields:
            ttk.Label(form, text=label).grid(
                row=row, column=column, sticky="w", padx=(0, 8), pady=6
            )
            ttk.Entry(form, textvariable=variable).grid(
                row=row,
                column=column + 1,
                sticky="ew",
                padx=(0, 16),
                pady=6,
            )

        buttons = ttk.Frame(form)
        buttons.grid(row=3, column=0, columnspan=4, sticky="w", pady=(12, 0))
        ttk.Button(
            buttons, text="Guardar proveedor", command=self.save_supplier
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            buttons,
            text="Actualizar seleccionado",
            command=self.update_supplier,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Limpiar", command=self.clear_form).pack(
            side="left"
        )

        listing = ttk.LabelFrame(self, text="Proveedores registrados", padding=12)
        listing.grid(row=2, column=0, sticky="nsew")
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(1, weight=1)

        search_frame = ttk.Frame(listing)
        search_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        search_frame.columnconfigure(1, weight=1)
        ttk.Label(search_frame, text="Buscar:").grid(
            row=0, column=0, padx=(0, 8)
        )
        ttk.Entry(search_frame, textvariable=self.busqueda_var).grid(
            row=0, column=1, sticky="ew"
        )
        ttk.Button(
            search_frame, text="Limpiar busqueda", command=self.clear_search
        ).grid(row=0, column=2, padx=(12, 0))
        ttk.Checkbutton(
            search_frame,
            text="Incluir inactivos",
            variable=self.incluir_inactivos_var,
            command=self.refresh_suppliers,
        ).grid(row=0, column=3, padx=(12, 0))
        ttk.Button(
            search_frame,
            text="Desactivar seleccionado",
            command=self.deactivate_supplier,
        ).grid(row=0, column=4, padx=(12, 0))

        columns = (
            "id",
            "nombre",
            "documento",
            "telefono",
            "correo",
            "direccion",
            "estado",
        )
        self.supplier_table = ttk.Treeview(
            listing, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "id": "ID",
            "nombre": "Nombre",
            "documento": "Documento",
            "telefono": "Telefono",
            "correo": "Correo",
            "direccion": "Direccion",
            "estado": "Estado",
        }
        widths = {
            "id": 55,
            "nombre": 180,
            "documento": 130,
            "telefono": 120,
            "correo": 190,
            "direccion": 200,
            "estado": 90,
        }
        for column in columns:
            self.supplier_table.heading(column, text=headings[column])
            self.supplier_table.column(
                column, width=widths[column], minwidth=50, anchor="w"
            )
        self.supplier_table.tag_configure("inactive", foreground="gray")
        self.supplier_table.grid(row=1, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            listing, orient="vertical", command=self.supplier_table.yview
        )
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.supplier_table.configure(yscrollcommand=scrollbar.set)

        self.status_label = ttk.Label(
            listing, text="Selecciona un proveedor para consultar o editar sus datos."
        )
        self.status_label.grid(row=2, column=0, sticky="w", pady=(10, 0))

    def _connect_events(self):
        self.busqueda_var.trace_add("write", self._on_search_change)
        self.supplier_table.bind("<<TreeviewSelect>>", self._on_supplier_select)

    def _on_search_change(self, *_):
        self.refresh_suppliers()

    def refresh_suppliers(self):
        """Carga proveedores segun el termino y filtro de estado actuales."""
        try:
            term = self.busqueda_var.get()
            include_inactive = self.incluir_inactivos_var.get()
            if term.strip():
                supplier_list = suppliers.search_suppliers(term, include_inactive)
            else:
                supplier_list = suppliers.list_suppliers(include_inactive)

            for item in self.supplier_table.get_children():
                self.supplier_table.delete(item)

            for supplier in supplier_list:
                tags = ("inactive",) if not supplier["activo"] else ()
                self.supplier_table.insert(
                    "",
                    "end",
                    iid=str(supplier["id"]),
                    values=(
                        supplier["id"],
                        supplier["nombre"],
                        supplier["documento"] or "",
                        supplier["telefono"] or "",
                        supplier["correo"] or "",
                        supplier["direccion"] or "",
                        "Activo" if supplier["activo"] else "Inactivo",
                    ),
                    tags=tags,
                )

            self.supplier_id = None
            self.status_label.configure(
                text=f"Proveedores encontrados: {len(supplier_list)}"
            )
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudieron cargar los proveedores.\n\n{error}",
                parent=self,
            )

    def _selected_supplier_id(self):
        selection = self.supplier_table.selection()
        return int(selection[0]) if selection else None

    def _on_supplier_select(self, _event=None):
        supplier_id = self._selected_supplier_id()
        if supplier_id is None:
            return
        try:
            supplier = suppliers.get_supplier_by_id(supplier_id)
            if supplier is None:
                self.clear_form()
                self.refresh_suppliers()
                return
            self.supplier_id = supplier["id"]
            self.nombre_var.set(supplier["nombre"])
            self.documento_var.set(supplier["documento"] or "")
            self.telefono_var.set(supplier["telefono"] or "")
            self.correo_var.set(supplier["correo"] or "")
            self.direccion_var.set(supplier["direccion"] or "")
            self.status_label.configure(
                text=f"Proveedor seleccionado: {supplier['nombre']}"
            )
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Error", f"No se pudo consultar el proveedor.\n\n{error}", parent=self
            )

    def _form_data(self):
        return {
            "nombre": self.nombre_var.get().strip(),
            "documento": self.documento_var.get().strip(),
            "telefono": self.telefono_var.get().strip(),
            "correo": self.correo_var.get().strip(),
            "direccion": self.direccion_var.get().strip(),
        }

    def save_supplier(self):
        try:
            supplier_id = suppliers.register_supplier(**self._form_data())
            messagebox.showinfo(
                "Proveedor registrado",
                f"El proveedor se registro correctamente.\nID: {supplier_id}",
                parent=self,
            )
            self.clear_form()
            self.refresh_suppliers()
        except ValueError as error:
            messagebox.showwarning("Datos invalidos", str(error), parent=self)
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Documento duplicado",
                "Ya existe un proveedor con ese documento.",
                parent=self,
            )
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo registrar el proveedor.\n\n{error}",
                parent=self,
            )

    def update_supplier(self):
        selected_id = self._selected_supplier_id()
        if selected_id is None or selected_id != self.supplier_id:
            messagebox.showwarning(
                "Selecciona un proveedor",
                "Selecciona un proveedor de la tabla antes de actualizar.",
                parent=self,
            )
            return
        try:
            updated = suppliers.update_supplier(selected_id, **self._form_data())
            if not updated:
                messagebox.showwarning(
                    "Proveedor no encontrado",
                    "El proveedor que intentas actualizar ya no existe.",
                    parent=self,
                )
                self.clear_form()
                self.refresh_suppliers()
                return
            messagebox.showinfo(
                "Proveedor actualizado",
                "Los datos se actualizaron correctamente.",
                parent=self,
            )
            self.clear_form()
            self.refresh_suppliers()
        except ValueError as error:
            messagebox.showwarning("Datos invalidos", str(error), parent=self)
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Documento duplicado",
                "Otro proveedor ya tiene ese documento.",
                parent=self,
            )
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo actualizar el proveedor.\n\n{error}",
                parent=self,
            )

    def deactivate_supplier(self):
        selected_id = self._selected_supplier_id()
        if selected_id is None or selected_id != self.supplier_id:
            messagebox.showwarning(
                "Selecciona un proveedor",
                "Selecciona un proveedor de la tabla antes de desactivarlo.",
                parent=self,
            )
            return
        if not messagebox.askyesno(
            "Confirmar desactivacion",
            "¿Deseas desactivar este proveedor?\n\nNo se eliminaran sus datos.",
            parent=self,
        ):
            return
        try:
            deactivated = suppliers.deactivate_supplier(selected_id)
            if deactivated:
                messagebox.showinfo(
                    "Proveedor desactivado",
                    "El proveedor se desactivo correctamente.",
                    parent=self,
                )
            else:
                messagebox.showwarning(
                    "Proveedor no disponible",
                    "El proveedor ya estaba inactivo o no existe.",
                    parent=self,
                )
            self.clear_form()
            self.refresh_suppliers()
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Error", f"No se pudo desactivar el proveedor.\n\n{error}", parent=self
            )

    def clear_search(self):
        self.busqueda_var.set("")

    def clear_form(self):
        self.supplier_id = None
        self.nombre_var.set("")
        self.documento_var.set("")
        self.telefono_var.set("")
        self.correo_var.set("")
        self.direccion_var.set("")
        selection = self.supplier_table.selection()
        if selection:
            self.supplier_table.selection_remove(*selection)
        self.status_label.configure(
            text="Selecciona un proveedor para consultar o editar sus datos."
        )
