import sqlite3
import tkinter as tk
from decimal import Decimal, InvalidOperation
from tkinter import messagebox, ttk

from repositories import product_repository as products


def format_price(centavos):
    """Muestra un precio almacenado en centavos como pesos dominicanos."""
    return f"RD$ {centavos // 100:,}.{centavos % 100:02d}"


def parse_price_centavos(value):
    """Convierte un precio textual a centavos sin redondear importes."""
    text = value.strip()
    if not text:
        raise ValueError("El precio es obligatorio.")

    try:
        amount = Decimal(text.replace(",", "."))
    except InvalidOperation as error:
        raise ValueError("El precio debe ser un numero valido.") from error

    if not amount.is_finite() or amount <= 0:
        raise ValueError("El precio debe ser mayor que cero.")

    if amount.as_tuple().exponent < -2:
        raise ValueError("El precio admite como maximo dos decimales.")

    return int(amount * 100)


def parse_stock(value):
    """Convierte existencias textuales a un entero no negativo."""
    text = value.strip()
    if not text:
        raise ValueError("Las existencias son obligatorias.")

    try:
        stock = int(text)
    except ValueError as error:
        raise ValueError(
            "Las existencias deben ser un numero entero."
        ) from error

    if stock < 0:
        raise ValueError("Las existencias no pueden ser negativas.")

    return stock


class ProductsView(ttk.Frame):
    """Pantalla administrativa para registrar y mantener productos."""

    def __init__(self, master):
        super().__init__(master, padding=16)

        self.product_id = None
        self.codigo_var = tk.StringVar()
        self.nombre_var = tk.StringVar()
        self.precio_var = tk.StringVar()
        self.existencias_var = tk.StringVar(value="0")
        self.descripcion_var = tk.StringVar()
        self.busqueda_var = tk.StringVar()
        self.incluir_inactivos_var = tk.BooleanVar(value=False)

        self._build_interface()
        self._connect_events()
        self.refresh_products()

    def _build_interface(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(
            self,
            text="Gestion de productos",
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        form = ttk.LabelFrame(self, text="Datos del producto", padding=12)
        form.grid(row=1, column=0, sticky="ew", pady=(0, 16))
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        fields = (
            ("Codigo *", self.codigo_var, 0, 0),
            ("Nombre *", self.nombre_var, 0, 2),
            ("Precio (RD$) *", self.precio_var, 1, 0),
            ("Existencias *", self.existencias_var, 1, 2),
            ("Descripcion", self.descripcion_var, 2, 0),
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
        ttk.Button(buttons, text="Guardar producto", command=self.save_product).pack(
            side="left", padx=(0, 8)
        )
        ttk.Button(
            buttons,
            text="Actualizar seleccionado",
            command=self.update_product,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Limpiar", command=self.clear_form).pack(
            side="left"
        )

        listing = ttk.LabelFrame(self, text="Productos registrados", padding=12)
        listing.grid(row=2, column=0, sticky="nsew")
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(1, weight=1)

        search_frame = ttk.Frame(listing)
        search_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        search_frame.columnconfigure(1, weight=1)
        ttk.Label(search_frame, text="Buscar:").grid(row=0, column=0, padx=(0, 8))
        ttk.Entry(search_frame, textvariable=self.busqueda_var).grid(
            row=0, column=1, sticky="ew"
        )
        ttk.Checkbutton(
            search_frame,
            text="Incluir inactivos",
            variable=self.incluir_inactivos_var,
            command=self.refresh_products,
        ).grid(row=0, column=2, padx=(12, 0))
        ttk.Button(
            search_frame,
            text="Actualizar listado",
            command=self.refresh_products,
        ).grid(row=0, column=3, padx=(12, 0))
        ttk.Button(
            search_frame,
            text="Desactivar seleccionado",
            command=self.deactivate_product,
        ).grid(row=0, column=4, padx=(12, 0))

        columns = ("id", "codigo", "nombre", "precio", "existencias", "estado")
        self.product_table = ttk.Treeview(
            listing, columns=columns, show="headings", selectmode="browse"
        )
        headings = {
            "id": "ID",
            "codigo": "Codigo",
            "nombre": "Nombre",
            "precio": "Precio",
            "existencias": "Existencias",
            "estado": "Estado",
        }
        widths = {
            "id": 55,
            "codigo": 120,
            "nombre": 220,
            "precio": 120,
            "existencias": 100,
            "estado": 90,
        }
        for column in columns:
            self.product_table.heading(column, text=headings[column])
            self.product_table.column(
                column, width=widths[column], minwidth=50, anchor="w"
            )
        self.product_table.grid(row=1, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            listing, orient="vertical", command=self.product_table.yview
        )
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.product_table.configure(yscrollcommand=scrollbar.set)

        self.status_label = ttk.Label(
            listing, text="Selecciona un producto para consultar o editar sus datos."
        )
        self.status_label.grid(row=2, column=0, sticky="w", pady=(10, 0))

    def _connect_events(self):
        self.busqueda_var.trace_add("write", self._on_search_change)
        self.product_table.bind("<<TreeviewSelect>>", self._on_product_select)

    def _on_search_change(self, *_):
        self.refresh_products()

    def refresh_products(self):
        """Carga productos según el término y filtro de estado actuales."""
        try:
            term = self.busqueda_var.get()
            include_inactive = self.incluir_inactivos_var.get()
            if term.strip():
                product_list = products.search_products(term, include_inactive)
            else:
                product_list = products.list_products(include_inactive)

            for item in self.product_table.get_children():
                self.product_table.delete(item)

            for product in product_list:
                self.product_table.insert(
                    "",
                    "end",
                    iid=str(product["id"]),
                    values=(
                        product["id"],
                        product["codigo"],
                        product["nombre"],
                        format_price(product["precio_centavos"]),
                        product["cantidad_existencias"],
                        "Activo" if product["activo"] else "Inactivo",
                    ),
                )

            self.product_id = None
            self.status_label.configure(text=f"Productos encontrados: {len(product_list)}")
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudieron cargar los productos.\n\n{error}",
                parent=self,
            )

    def _selected_product_id(self):
        selection = self.product_table.selection()
        return int(selection[0]) if selection else None

    def _on_product_select(self, _event=None):
        product_id = self._selected_product_id()
        if product_id is None:
            return

        try:
            product = products.get_product_by_id(product_id)
            if product is None:
                self.clear_form()
                self.refresh_products()
                return

            self.product_id = product["id"]
            self.codigo_var.set(product["codigo"])
            self.nombre_var.set(product["nombre"])
            self.precio_var.set(
                f"{product['precio_centavos'] // 100}.{product['precio_centavos'] % 100:02d}"
            )
            self.existencias_var.set(str(product["cantidad_existencias"]))
            self.descripcion_var.set(product["descripcion"] or "")
            self.status_label.configure(text=f"Producto seleccionado: {product['nombre']}")
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Error", f"No se pudo consultar el producto.\n\n{error}", parent=self
            )

    def _form_data(self):
        return {
            "codigo": self.codigo_var.get(),
            "nombre": self.nombre_var.get(),
            "precio_centavos": parse_price_centavos(self.precio_var.get()),
            "cantidad_existencias": parse_stock(self.existencias_var.get()),
            "descripcion": self.descripcion_var.get(),
        }

    def save_product(self):
        try:
            product_id = products.register_product(**self._form_data())
            messagebox.showinfo(
                "Producto registrado",
                f"El producto se registro correctamente.\nID: {product_id}",
                parent=self,
            )
            self.clear_form()
            self.refresh_products()
        except ValueError as error:
            messagebox.showwarning("Datos invalidos", str(error), parent=self)
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Codigo duplicado",
                "Ya existe un producto con ese codigo.",
                parent=self,
            )
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo registrar el producto.\n\n{error}",
                parent=self,
            )

    def update_product(self):
        selected_id = self._selected_product_id()
        if selected_id is None or selected_id != self.product_id:
            messagebox.showwarning(
                "Selecciona un producto",
                "Selecciona un producto de la tabla antes de actualizar.",
                parent=self,
            )
            return

        try:
            updated = products.update_product(selected_id, **self._form_data())
            if not updated:
                messagebox.showwarning(
                    "Producto no encontrado",
                    "El producto que intentas actualizar ya no existe.",
                    parent=self,
                )
                self.clear_form()
                self.refresh_products()
                return

            messagebox.showinfo(
                "Producto actualizado",
                "Los datos se actualizaron correctamente.",
                parent=self,
            )
            self.clear_form()
            self.refresh_products()
        except ValueError as error:
            messagebox.showwarning("Datos invalidos", str(error), parent=self)
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "Codigo duplicado",
                "Otro producto ya tiene ese codigo.",
                parent=self,
            )
        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo actualizar el producto.\n\n{error}",
                parent=self,
            )

    def deactivate_product(self):
        selected_id = self._selected_product_id()
        if selected_id is None or selected_id != self.product_id:
            messagebox.showwarning(
                "Selecciona un producto",
                "Selecciona un producto de la tabla antes de desactivarlo.",
                parent=self,
            )
            return

        confirmed = messagebox.askyesno(
            "Confirmar desactivacion",
            "¿Deseas desactivar este producto?\n\n"
            "No se eliminaran sus datos ni su historial de facturas.",
            parent=self,
        )
        if not confirmed:
            return

        try:
            deactivated = products.deactivate_product(selected_id)
            if deactivated:
                messagebox.showinfo(
                    "Producto desactivado",
                    "El producto se desactivo correctamente.",
                    parent=self,
                )
            else:
                messagebox.showwarning(
                    "Producto no disponible",
                    "El producto ya estaba inactivo o no existe.",
                    parent=self,
                )
            self.clear_form()
            self.refresh_products()
        except (sqlite3.Error, ValueError) as error:
            messagebox.showerror(
                "Error",
                f"No se pudo desactivar el producto.\n\n{error}",
                parent=self,
            )

    def clear_form(self):
        self.product_id = None
        self.codigo_var.set("")
        self.nombre_var.set("")
        self.precio_var.set("")
        self.existencias_var.set("0")
        self.descripcion_var.set("")
        selection = self.product_table.selection()
        if selection:
            self.product_table.selection_remove(*selection)
        self.status_label.configure(
            text="Selecciona un producto para consultar o editar sus datos."
        )
