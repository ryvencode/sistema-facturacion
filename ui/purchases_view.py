import sqlite3
import tkinter as tk
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from tkinter import messagebox, ttk

from repositories import product_repository as products
from repositories import purchase_repository as purchases
from repositories import supplier_repository as suppliers


ITBIS_BASIS_POINTS = 1800


def format_price(centavos):
    """Muestra importes en pesos dominicanos."""
    return f"RD$ {centavos // 100:,}.{centavos % 100:02d}"


def parse_money(value):
    """Convierte un importe decimal a centavos sin usar float."""
    try:
        amount = Decimal(value.strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        raise ValueError("Introduce un costo válido.")

    if not amount.is_finite() or amount < 0:
        raise ValueError("El costo debe ser un importe no negativo.")

    amount = amount.quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )

    return int(amount * 100)


def parse_tax_rate(value):
    """Convierte un porcentaje a puntos básicos."""
    try:
        rate = Decimal(value.strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        raise ValueError("Introduce una tasa de ITBIS válida.")

    if not rate.is_finite() or rate < 0:
        raise ValueError("La tasa de ITBIS no puede ser negativa.")

    basis_points = rate * 100

    if basis_points != basis_points.to_integral_value():
        raise ValueError(
            "La tasa admite como máximo dos decimales."
        )

    return int(basis_points)


class PurchasesView(ttk.Frame):
    """Interfaz para registrar compras e incrementar inventario."""

    def __init__(self, master, usuario):
        super().__init__(master, padding=16)

        self.usuario_id = usuario["id"]

        self.supplier_id = None
        self.supplier_name = None
        self.product_id = None

        self.cart = {}

        self.supplier_search_var = tk.StringVar()
        self.product_search_var = tk.StringVar()
        self.cost_var = tk.StringVar()
        self.quantity_var = tk.StringVar(value="1")
        self.tax_rate_var = tk.StringVar(value="18")

        self.selected_supplier_var = tk.StringVar(
            value="Proveedor: sin seleccionar"
        )

        self.subtotal_var = tk.StringVar()
        self.tax_var = tk.StringVar()
        self.total_var = tk.StringVar()

        self._build_interface()
        self._connect_events()

        self.refresh_suppliers()
        self.refresh_products()
        self._refresh_totals()

    def _build_interface(self):
        """Construye la interfaz de registro de compras."""

        # Encabezado
        ttk.Label(
            self,
            text="Compras y abastecimiento",
            font=("Segoe UI", 18, "bold")
        ).pack(anchor="w", pady=(0, 15))

        # Selección de proveedor
        supplier_frame = ttk.LabelFrame(
            self,
            text="Proveedor",
            padding=10
        )
        supplier_frame.pack(fill="x", pady=(0, 12))

        ttk.Label(
            supplier_frame,
            text="Buscar proveedor:"
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))

        ttk.Entry(
            supplier_frame,
            textvariable=self.supplier_search_var,
            width=35
        ).grid(row=0, column=1, sticky="ew")

        self.suppliers_tree = ttk.Treeview(
            supplier_frame,
            columns=("nombre", "documento", "telefono"),
            show="headings",
            height=3
        )

        self.suppliers_tree.heading("nombre", text="Nombre")
        self.suppliers_tree.heading("documento", text="Documento")
        self.suppliers_tree.heading("telefono", text="Teléfono")

        self.suppliers_tree.column("nombre", width=250)
        self.suppliers_tree.column("documento", width=150)
        self.suppliers_tree.column("telefono", width=130)

        self.suppliers_tree.grid(
            row=1,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=8
        )

        ttk.Label(
            supplier_frame,
            textvariable=self.selected_supplier_var,
            font=("Segoe UI", 10, "bold")
        ).grid(row=2, column=0, columnspan=2, sticky="w")

        supplier_frame.columnconfigure(1, weight=1)

        # Área principal
        content = ttk.Frame(self)
        content.pack(fill="both", expand=True)

        content.columnconfigure(0, weight=1)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)

        # Productos disponibles
        products_frame = ttk.LabelFrame(
            content,
            text="Productos disponibles",
            padding=10
        )
        products_frame.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 6)
        )

        ttk.Label(
            products_frame,
            text="Buscar producto:"
        ).pack(anchor="w")

        ttk.Entry(
            products_frame,
            textvariable=self.product_search_var
        ).pack(fill="x", pady=(4, 8))

        self.products_tree = ttk.Treeview(
            products_frame,
            columns=("codigo", "nombre", "existencias"),
            show="headings",
            height=7
        )

        self.products_tree.heading("codigo", text="Código")
        self.products_tree.heading("nombre", text="Producto")
        self.products_tree.heading(
            "existencias",
            text="Existencias"
        )

        self.products_tree.column("codigo", width=90)
        self.products_tree.column("nombre", width=190)
        self.products_tree.column(
            "existencias",
            width=90,
            anchor="center"
        )

        self.products_tree.pack(fill="both", expand=True)

        # Datos de la línea de compra
        product_input = ttk.Frame(products_frame)
        product_input.pack(fill="x", pady=(10, 0))

        ttk.Label(
            product_input,
            text="Costo unitario (RD$):"
        ).grid(row=0, column=0, sticky="w")

        ttk.Entry(
            product_input,
            textvariable=self.cost_var,
            width=14
        ).grid(row=0, column=1, padx=5)

        ttk.Label(
            product_input,
            text="Cantidad:"
        ).grid(row=0, column=2, sticky="w")

        ttk.Entry(
            product_input,
            textvariable=self.quantity_var,
            width=8
        ).grid(row=0, column=3, padx=5)

        ttk.Button(
            product_input,
            text="Agregar",
            command=self.add_product
        ).grid(row=0, column=4, padx=(5, 0))

        # Carrito de compra
        cart_frame = ttk.LabelFrame(
            content,
            text="Detalle de la compra",
            padding=10
        )
        cart_frame.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(6, 0)
        )

        self.cart_tree = ttk.Treeview(
            cart_frame,
            columns=(
                "codigo",
                "nombre",
                "costo",
                "cantidad",
                "subtotal"
            ),
            show="headings",
            height=7
        )

        headings = {
            "codigo": "Código",
            "nombre": "Producto",
            "costo": "Costo unit.",
            "cantidad": "Cantidad",
            "subtotal": "Subtotal"
        }

        for column, heading in headings.items():
            self.cart_tree.heading(column, text=heading)

        self.cart_tree.column("codigo", width=75)
        self.cart_tree.column("nombre", width=150)
        self.cart_tree.column("costo", width=95, anchor="e")
        self.cart_tree.column("cantidad", width=65, anchor="center")
        self.cart_tree.column("subtotal", width=105, anchor="e")

        self.cart_tree.pack(fill="both", expand=True)

        cart_actions = ttk.Frame(cart_frame)
        cart_actions.pack(fill="x", pady=(10, 0))

        ttk.Button(
            cart_actions,
            text="Actualizar línea",
            command=self.update_cart_item
        ).pack(side="left", padx=(0, 5))

        ttk.Button(
            cart_actions,
            text="Eliminar línea",
            command=self.remove_cart_item
        ).pack(side="left")

        # Resumen de compra
        summary = ttk.LabelFrame(
            self,
            text="Resumen de compra",
            padding=10
        )
        summary.pack(fill="x", pady=(12, 0))

        ttk.Label(
            summary,
            text="ITBIS (%):"
        ).grid(row=0, column=0, sticky="w")

        ttk.Entry(
            summary,
            textvariable=self.tax_rate_var,
            width=8
        ).grid(row=0, column=1, padx=(5, 20), sticky="w")

        ttk.Label(
            summary,
            text="Subtotal:"
        ).grid(row=0, column=2, sticky="e")

        ttk.Label(
            summary,
            textvariable=self.subtotal_var,
            font=("Segoe UI", 10, "bold")
        ).grid(row=0, column=3, padx=(5, 20), sticky="w")

        ttk.Label(
            summary,
            text="ITBIS:"
        ).grid(row=0, column=4, sticky="e")

        ttk.Label(
            summary,
            textvariable=self.tax_var
        ).grid(row=0, column=5, padx=(5, 20), sticky="w")

        ttk.Label(
            summary,
            text="Total:"
        ).grid(row=0, column=6, sticky="e")

        ttk.Label(
            summary,
            textvariable=self.total_var,
            font=("Segoe UI", 11, "bold")
        ).grid(row=0, column=7, padx=(5, 0), sticky="w")

        # Acciones principales
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(12, 0))

        ttk.Button(
            actions,
            text="Limpiar compra",
            command=self.clear_purchase
        ).pack(side="left")

        ttk.Button(
            actions,
            text="Registrar compra",
            command=self.confirm_purchase
        ).pack(side="right")

    def _connect_events(self):
        """Conecta los eventos de búsqueda y selección."""

        self.supplier_search_var.trace_add(
            "write",
            lambda *_: self.refresh_suppliers()
        )

        self.product_search_var.trace_add(
            "write",
            lambda *_: self.refresh_products()
        )

        self.suppliers_tree.bind(
            "<<TreeviewSelect>>",
            self._on_supplier_select
        )

        self.products_tree.bind(
            "<<TreeviewSelect>>",
            self._on_product_select
        )

        self.cart_tree.bind(
            "<<TreeviewSelect>>",
            self._on_cart_select
        )

        self.tax_rate_var.trace_add(
            "write",
            lambda *_: self._refresh_totals()
        )

    def refresh_suppliers(self):
        """Carga los proveedores activos."""

        term = self.supplier_search_var.get().strip()

        try:
            if term:
                records = suppliers.search_suppliers(term)
            else:
                records = suppliers.list_suppliers()

            self.suppliers_tree.delete(
                *self.suppliers_tree.get_children()
            )

            self.supplier_id = None
            self.supplier_name = None

            self.selected_supplier_var.set(
                "Proveedor: sin seleccionar"
            )

            for supplier in records:
                self.suppliers_tree.insert(
                    "",
                    "end",
                    iid=str(supplier["id"]),
                    values=(
                        supplier["nombre"],
                        supplier["documento"] or "",
                        supplier["telefono"] or ""
                    )
                )

        except sqlite3.Error as error:
            self._show_database_error(error)

    def refresh_products(self):
        """Carga los productos activos."""

        term = self.product_search_var.get().strip()

        try:
            if term:
                records = products.search_products(term)
            else:
                records = products.list_products()

            self.products_tree.delete(
                *self.products_tree.get_children()
            )

            self.product_id = None

            for product in records:
                self.products_tree.insert(
                    "",
                    "end",
                    iid=str(product["id"]),
                    values=(
                        product["codigo"],
                        product["nombre"],
                        product["cantidad_existencias"]
                    )
                )

        except sqlite3.Error as error:
            self._show_database_error(error)

    def _on_supplier_select(self, _event=None):
        """Establece el proveedor seleccionado."""

        selection = self.suppliers_tree.selection()

        if not selection:
            return

        supplier_id = int(selection[0])

        try:
            supplier = suppliers.get_supplier_by_id(supplier_id)

            if not supplier or not supplier["activo"]:
                self.supplier_id = None
                self.supplier_name = None

                self.selected_supplier_var.set(
                    "Proveedor: sin seleccionar"
                )
                return

            self.supplier_id = supplier["id"]
            self.supplier_name = supplier["nombre"]

            self.selected_supplier_var.set(
                f"Proveedor: {self.supplier_name}"
            )

        except sqlite3.Error as error:
            self._show_database_error(error)

    def _on_product_select(self, _event=None):
        """Establece el producto seleccionado."""

        selection = self.products_tree.selection()

        if not selection:
            return

        self.product_id = int(selection[0])

    def _on_cart_select(self, _event=None):
        """Carga los datos de una línea seleccionada del carrito."""

        selection = self.cart_tree.selection()

        if not selection:
            return

        product_id = int(selection[0])
        item = self.cart.get(product_id)

        if not item:
            return

        centavos = item["unit_cost_centavos"]

        self.cost_var.set(
            f"{centavos // 100}.{centavos % 100:02d}"
        )

        self.quantity_var.set(str(item["quantity"]))

    def add_product(self):
        """Agrega un producto al carrito de compra."""

        if self.product_id is None:
            self._show_error(
                "Selecciona un producto de la lista."
            )
            return

        try:
            quantity = int(self.quantity_var.get().strip())

            if quantity <= 0:
                raise ValueError(
                    "La cantidad debe ser mayor que cero."
                )

            unit_cost = parse_money(self.cost_var.get())

            product = products.get_product_by_id(self.product_id)

            if not product or not product["activo"]:
                raise ValueError(
                    "El producto ya no está disponible."
                )

            product_id = product["id"]

            if product_id in self.cart:
                existing = self.cart[product_id]

                if existing["unit_cost_centavos"] != unit_cost:
                    raise ValueError(
                        "El producto ya está en el carrito con otro "
                        "costo. Elimina la línea anterior para "
                        "utilizar un costo diferente."
                    )

                existing["quantity"] += quantity

            else:
                self.cart[product_id] = {
                    "code": product["codigo"],
                    "name": product["nombre"],
                    "unit_cost_centavos": unit_cost,
                    "quantity": quantity
                }

            self._refresh_cart()

            self.cost_var.set("")
            self.quantity_var.set("1")

        except ValueError as error:
            self._show_error(str(error))

        except sqlite3.Error as error:
            self._show_database_error(error)

    def update_cart_item(self):
        """Actualiza el costo y la cantidad de una línea."""

        selection = self.cart_tree.selection()

        if not selection:
            self._show_error(
                "Selecciona una línea del carrito para actualizarla."
            )
            return

        try:
            product_id = int(selection[0])

            if product_id not in self.cart:
                raise ValueError(
                    "La línea seleccionada ya no existe."
                )

            quantity = int(self.quantity_var.get().strip())

            if quantity <= 0:
                raise ValueError(
                    "La cantidad debe ser mayor que cero."
                )

            unit_cost = parse_money(self.cost_var.get())

            self.cart[product_id]["quantity"] = quantity
            self.cart[product_id]["unit_cost_centavos"] = unit_cost

            self._refresh_cart()

        except ValueError as error:
            self._show_error(str(error))

    def remove_cart_item(self):
        """Elimina una línea seleccionada del carrito."""

        selection = self.cart_tree.selection()

        if not selection:
            self._show_error(
                "Selecciona una línea del carrito para eliminarla."
            )
            return

        product_id = int(selection[0])

        self.cart.pop(product_id, None)

        self._refresh_cart()

        self.cost_var.set("")
        self.quantity_var.set("1")

    def _refresh_cart(self):
        """Actualiza las filas del carrito."""

        self.cart_tree.delete(
            *self.cart_tree.get_children()
        )

        for product_id, item in self.cart.items():
            subtotal = (
                item["unit_cost_centavos"] * item["quantity"]
            )

            self.cart_tree.insert(
                "",
                "end",
                iid=str(product_id),
                values=(
                    item["code"],
                    item["name"],
                    format_price(item["unit_cost_centavos"]),
                    item["quantity"],
                    format_price(subtotal)
                )
            )

        self._refresh_totals()

    def _refresh_totals(self):
        """Calcula subtotal, ITBIS y total de la compra."""

        subtotal = sum(
            item["unit_cost_centavos"] * item["quantity"]
            for item in self.cart.values()
        )

        try:
            itbis_basis_points = parse_tax_rate(
                self.tax_rate_var.get()
            )

            tax = (
                subtotal * itbis_basis_points + 5000
            ) // 10000

            total = subtotal + tax

            self.subtotal_var.set(format_price(subtotal))
            self.tax_var.set(format_price(tax))
            self.total_var.set(format_price(total))

        except ValueError:
            self.subtotal_var.set(format_price(subtotal))
            self.tax_var.set("—")
            self.total_var.set("—")

    def clear_purchase(self):
        """Limpia el carrito y las selecciones de la compra."""

        if self.cart:
            confirm = messagebox.askyesno(
                "Limpiar compra",
                "¿Deseas eliminar todos los productos del carrito?"
            )

            if not confirm:
                return

        self.cart.clear()

        self._refresh_cart()

        self.supplier_id = None
        self.supplier_name = None
        self.product_id = None

        self.suppliers_tree.selection_remove(
            self.suppliers_tree.selection()
        )

        self.products_tree.selection_remove(
            self.products_tree.selection()
        )

        self.cart_tree.selection_remove(
            self.cart_tree.selection()
        )

        self.selected_supplier_var.set(
            "Proveedor: sin seleccionar"
        )

        self.cost_var.set("")
        self.quantity_var.set("1")

        self._refresh_totals()

    def confirm_purchase(self):
        """Valida y registra la compra en la base de datos."""

        if self.supplier_id is None:
            self._show_error(
                "Selecciona un proveedor antes de registrar la compra."
            )
            return

        if not self.cart:
            self._show_error(
                "Agrega al menos un producto al carrito."
            )
            return

        try:
            itbis_basis_points = parse_tax_rate(
                self.tax_rate_var.get()
            )

        except ValueError as error:
            self._show_error(str(error))
            return

        subtotal = sum(
            item["unit_cost_centavos"] * item["quantity"]
            for item in self.cart.values()
        )

        tax = (
            subtotal * itbis_basis_points + 5000
        ) // 10000

        total = subtotal + tax

        confirm = messagebox.askyesno(
            "Confirmar compra",
            (
                f"Proveedor: {self.supplier_name}\n"
                f"Subtotal: {format_price(subtotal)}\n"
                f"ITBIS: {format_price(tax)}\n"
                f"Total: {format_price(total)}\n\n"
                "¿Deseas registrar esta compra?"
            )
        )

        if not confirm:
            return

        items = [
            {
                "product_id": product_id,
                "quantity": item["quantity"],
                "unit_cost_centavos": item["unit_cost_centavos"]
            }
            for product_id, item in self.cart.items()
        ]

        try:
            purchase_id = purchases.create_purchase(
                self.supplier_id,
                self.usuario_id,
                items,
                itbis_basis_points
            )

        except (sqlite3.Error, ValueError) as error:
            self._show_error(
                f"No se pudo registrar la compra:\n{error}"
            )
            return

        purchase_number = None

        try:
            purchase = purchases.get_purchase_by_id(purchase_id)

            if purchase:
                purchase_number = purchase["numero_compra"]

        except sqlite3.Error:
            pass

        if purchase_number:
            success_message = (
                f"Compra {purchase_number} registrada correctamente."
            )
        else:
            success_message = (
                f"Compra registrada correctamente. ID: {purchase_id}"
            )

        # Limpiar y actualizar después del registro exitoso.
        self.cart.clear()
        self._refresh_cart()

        self.cost_var.set("")
        self.quantity_var.set("1")

        self.refresh_suppliers()
        self.refresh_products()

        self.supplier_id = None
        self.supplier_name = None

        self.selected_supplier_var.set(
            "Proveedor: sin seleccionar"
        )

        self._refresh_totals()

        messagebox.showinfo(
            "Compra registrada",
            success_message
        )

    def _show_error(self, message):
        """Muestra un mensaje de validación."""
        messagebox.showwarning(
            "Compras",
            message
        )

    def _show_database_error(self, error):
        """Muestra un error relacionado con la base de datos."""
        messagebox.showerror(
            "Error de base de datos",
            f"Ocurrió un error al consultar la base de datos:\n{error}"
        )
