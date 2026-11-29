import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

from repositories import customer_repository as customers
from repositories import product_repository as products
from repositories import sales_repository as sales


ITBIS_BASIS_POINTS = 1800


def format_price(centavos):
    """Muestra importes en centavos sin usar numeros de punto flotante."""
    return f"RD$ {centavos // 100:,}.{centavos % 100:02d}"


class SalesView(ttk.Frame):
    """Pantalla para preparar y confirmar ventas emitidas."""

    def __init__(self, master):
        super().__init__(master, padding=16)

        self.customer_id = None
        self.customer_name = None
        self.product_id = None
        self.cart = {}
        self.customer_search_var = tk.StringVar()
        self.product_search_var = tk.StringVar()
        self.quantity_var = tk.StringVar(value="1")
        self.selected_customer_var = tk.StringVar(value="Cliente: sin seleccionar")
        self.subtotal_var = tk.StringVar()
        self.tax_var = tk.StringVar()
        self.total_var = tk.StringVar()

        self._build_interface()
        self._connect_events()
        self.refresh_customers()
        self.refresh_products()
        self._refresh_totals()

    def _build_interface(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        ttk.Label(
            self,
            text="Ventas y facturacion",
            font=("Segoe UI", 18, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 16))

        customer_frame = ttk.LabelFrame(
            self, text="Cliente", padding=12
        )
        customer_frame.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        customer_frame.columnconfigure(1, weight=1)
        ttk.Label(customer_frame, text="Buscar:").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        ttk.Entry(
            customer_frame, textvariable=self.customer_search_var
        ).grid(row=0, column=1, sticky="ew")
        self.customer_table = ttk.Treeview(
            customer_frame,
            columns=("id", "nombre", "documento", "telefono"),
            show="headings",
            height=4,
            selectmode="browse",
        )
        for column, heading, width in (
            ("id", "ID", 55),
            ("nombre", "Nombre", 240),
            ("documento", "Documento", 150),
            ("telefono", "Telefono", 130),
        ):
            self.customer_table.heading(column, text=heading)
            self.customer_table.column(column, width=width, minwidth=50, anchor="w")
        self.customer_table.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 6))
        ttk.Label(customer_frame, textvariable=self.selected_customer_var).grid(
            row=2, column=0, columnspan=2, sticky="w"
        )

        content = ttk.Frame(self)
        content.grid(row=2, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.columnconfigure(1, weight=1)
        content.rowconfigure(0, weight=1)

        product_frame = ttk.LabelFrame(
            content, text="Productos disponibles", padding=12
        )
        product_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        product_frame.columnconfigure(1, weight=1)
        product_frame.rowconfigure(1, weight=1)
        ttk.Label(product_frame, text="Buscar:").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        ttk.Entry(
            product_frame, textvariable=self.product_search_var
        ).grid(row=0, column=1, sticky="ew")
        self.product_table = ttk.Treeview(
            product_frame,
            columns=("id", "codigo", "nombre", "precio", "existencias"),
            show="headings",
            selectmode="browse",
        )
        for column, heading, width in (
            ("id", "ID", 50),
            ("codigo", "Codigo", 100),
            ("nombre", "Nombre", 160),
            ("precio", "Precio", 105),
            ("existencias", "Existencias", 90),
        ):
            self.product_table.heading(column, text=heading)
            self.product_table.column(column, width=width, minwidth=45, anchor="w")
        self.product_table.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(8, 8))
        product_actions = ttk.Frame(product_frame)
        product_actions.grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Label(product_actions, text="Cantidad:").pack(side="left")
        ttk.Entry(product_actions, textvariable=self.quantity_var, width=8).pack(
            side="left", padx=(6, 8)
        )
        ttk.Button(
            product_actions, text="Agregar al carrito", command=self.add_product
        ).pack(side="left")

        cart_frame = ttk.LabelFrame(content, text="Carrito", padding=12)
        cart_frame.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        cart_frame.columnconfigure(0, weight=1)
        cart_frame.rowconfigure(0, weight=1)
        self.cart_table = ttk.Treeview(
            cart_frame,
            columns=("codigo", "nombre", "precio", "cantidad", "subtotal"),
            show="headings",
            selectmode="browse",
        )
        for column, heading, width in (
            ("codigo", "Codigo", 100),
            ("nombre", "Nombre", 160),
            ("precio", "Precio unit.", 105),
            ("cantidad", "Cantidad", 80),
            ("subtotal", "Subtotal", 105),
        ):
            self.cart_table.heading(column, text=heading)
            self.cart_table.column(column, width=width, minwidth=45, anchor="w")
        self.cart_table.grid(row=0, column=0, sticky="nsew")
        cart_actions = ttk.Frame(cart_frame)
        cart_actions.grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Button(
            cart_actions,
            text="Actualizar cantidad",
            command=self.update_cart_quantity,
        ).pack(side="left", padx=(0, 8))
        ttk.Button(
            cart_actions,
            text="Eliminar seleccionado",
            command=self.remove_cart_item,
        ).pack(side="left")

        summary = ttk.LabelFrame(self, text="Resumen de venta", padding=12)
        summary.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        for column in range(6):
            summary.columnconfigure(column, weight=1)
        ttk.Label(summary, text="Subtotal:").grid(row=0, column=0, sticky="e")
        ttk.Label(summary, textvariable=self.subtotal_var).grid(row=0, column=1, sticky="w")
        ttk.Label(summary, text="ITBIS (18%):").grid(row=0, column=2, sticky="e")
        ttk.Label(summary, textvariable=self.tax_var).grid(row=0, column=3, sticky="w")
        ttk.Label(summary, text="Total:").grid(row=0, column=4, sticky="e")
        ttk.Label(summary, textvariable=self.total_var).grid(row=0, column=5, sticky="w")
        ttk.Button(
            summary, text="Registrar venta", command=self.confirm_sale
        ).grid(row=1, column=4, columnspan=2, sticky="e", pady=(12, 0))

    def _connect_events(self):
        self.customer_search_var.trace_add("write", self._on_customer_search)
        self.product_search_var.trace_add("write", self._on_product_search)
        self.customer_table.bind("<<TreeviewSelect>>", self._on_customer_select)
        self.product_table.bind("<<TreeviewSelect>>", self._on_product_select)
        self.cart_table.bind("<<TreeviewSelect>>", self._on_cart_select)

    def _on_customer_search(self, *_):
        self.refresh_customers()

    def _on_product_search(self, *_):
        self.refresh_products()

    def refresh_customers(self):
        try:
            term = self.customer_search_var.get()
            customer_list = (
                customers.search_customers(term)
                if term.strip() else customers.list_customers()
            )
            self._replace_rows(self.customer_table)
            for customer in customer_list:
                self.customer_table.insert(
                    "", "end", iid=str(customer["id"]), values=(
                        customer["id"], customer["nombre"],
                        customer["documento"] or "", customer["telefono"] or "",
                    )
                )
        except sqlite3.Error as error:
            self._show_database_error("No se pudieron cargar los clientes.", error)

    def refresh_products(self):
        try:
            term = self.product_search_var.get()
            product_list = (
                products.search_products(term)
                if term.strip() else products.list_products()
            )
            self._replace_rows(self.product_table)
            for product in product_list:
                self.product_table.insert(
                    "", "end", iid=str(product["id"]), values=(
                        product["id"], product["codigo"], product["nombre"],
                        format_price(product["precio_centavos"]),
                        product["cantidad_existencias"],
                    )
                )
        except sqlite3.Error as error:
            self._show_database_error("No se pudieron cargar los productos.", error)

    @staticmethod
    def _replace_rows(table):
        for item in table.get_children():
            table.delete(item)

    def _on_customer_select(self, _event=None):
        selection = self.customer_table.selection()
        if not selection:
            return
        try:
            customer = customers.get_customer_by_id(int(selection[0]))
            if customer is None or customer["activo"] != 1:
                raise ValueError("El cliente seleccionado ya no esta disponible.")
            self.customer_id = customer["id"]
            self.customer_name = customer["nombre"]
            self.selected_customer_var.set(f"Cliente seleccionado: {self.customer_name}")
        except (sqlite3.Error, ValueError) as error:
            self._show_error("Cliente no disponible", str(error))

    def _on_product_select(self, _event=None):
        selection = self.product_table.selection()
        self.product_id = int(selection[0]) if selection else None

    def _on_cart_select(self, _event=None):
        selection = self.cart_table.selection()
        if selection:
            self.quantity_var.set(str(self.cart[int(selection[0])]["quantity"]))

    def _quantity_from_form(self):
        value = self.quantity_var.get().strip()
        try:
            quantity = int(value)
        except ValueError as error:
            raise ValueError("La cantidad debe ser un entero positivo.") from error
        if quantity <= 0:
            raise ValueError("La cantidad debe ser un entero positivo.")
        return quantity

    def add_product(self):
        if self.product_id is None:
            self._show_error("Selecciona un producto", "Selecciona un producto para agregarlo.")
            return
        try:
            quantity = self._quantity_from_form()
            product = products.get_product_by_id(self.product_id)
            if product is None or product["activo"] != 1:
                raise ValueError("El producto seleccionado ya no esta disponible.")
            if product["cantidad_existencias"] <= 0:
                raise ValueError("El producto no tiene existencias disponibles.")
            current_quantity = self.cart.get(product["id"], {}).get("quantity", 0)
            if current_quantity + quantity > product["cantidad_existencias"]:
                raise ValueError("La cantidad supera las existencias disponibles.")
            self.cart[product["id"]] = {
                "code": product["codigo"],
                "name": product["nombre"],
                "price": product["precio_centavos"],
                "stock": product["cantidad_existencias"],
                "quantity": current_quantity + quantity,
            }
            self._refresh_cart()
        except (sqlite3.Error, ValueError) as error:
            self._show_error("No se pudo agregar el producto", str(error))

    def update_cart_quantity(self):
        selection = self.cart_table.selection()
        if not selection:
            self._show_error("Selecciona un producto", "Selecciona una linea del carrito.")
            return
        try:
            quantity = self._quantity_from_form()
            product_id = int(selection[0])
            item = self.cart[product_id]
            product = products.get_product_by_id(product_id)
            if product is None or product["activo"] != 1:
                raise ValueError("El producto ya no esta disponible.")
            if quantity > product["cantidad_existencias"]:
                raise ValueError("La cantidad supera las existencias disponibles.")
            item["quantity"] = quantity
            item["stock"] = product["cantidad_existencias"]
            self._refresh_cart()
        except (sqlite3.Error, ValueError) as error:
            self._show_error("No se pudo actualizar la cantidad", str(error))

    def remove_cart_item(self):
        selection = self.cart_table.selection()
        if not selection:
            self._show_error("Selecciona un producto", "Selecciona una linea del carrito.")
            return
        del self.cart[int(selection[0])]
        self._refresh_cart()

    def _refresh_cart(self):
        self._replace_rows(self.cart_table)
        for product_id, item in self.cart.items():
            subtotal = item["price"] * item["quantity"]
            self.cart_table.insert(
                "", "end", iid=str(product_id), values=(
                    item["code"], item["name"], format_price(item["price"]),
                    item["quantity"], format_price(subtotal),
                )
            )
        self._refresh_totals()

    def _refresh_totals(self):
        subtotal = sum(item["price"] * item["quantity"] for item in self.cart.values())
        tax = (subtotal * ITBIS_BASIS_POINTS + 5_000) // 10_000
        self.subtotal_var.set(format_price(subtotal))
        self.tax_var.set(format_price(tax))
        self.total_var.set(format_price(subtotal + tax))

    def confirm_sale(self):
        if self.customer_id is None:
            self._show_error("Selecciona un cliente", "Selecciona un cliente antes de registrar la venta.")
            return
        if not self.cart:
            self._show_error("Carrito vacio", "Agrega al menos un producto a la venta.")
            return

        subtotal = sum(item["price"] * item["quantity"] for item in self.cart.values())
        tax = (subtotal * ITBIS_BASIS_POINTS + 5_000) // 10_000
        lines = "\n".join(
            f"- {item['name']} x{item['quantity']}: {format_price(item['price'] * item['quantity'])}"
            for item in self.cart.values()
        )
        confirmed = messagebox.askyesno(
            "Confirmar venta",
            f"Cliente: {self.customer_name}\n\n{lines}\n\n"
            f"Subtotal: {format_price(subtotal)}\n"
            f"ITBIS: {format_price(tax)}\n"
            f"Total: {format_price(subtotal + tax)}",
            parent=self,
        )
        if not confirmed:
            return

        items = [
            {"product_id": product_id, "quantity": item["quantity"]}
            for product_id, item in self.cart.items()
        ]
        try:
            invoice_id = sales.create_invoice(
                self.customer_id, items, ITBIS_BASIS_POINTS
            )
            invoice = sales.get_invoice_by_id(invoice_id)
            invoice_number = invoice["numero_factura"] if invoice else str(invoice_id)
            messagebox.showinfo(
                "Venta registrada",
                f"La venta se registro correctamente.\nFactura: {invoice_number}",
                parent=self,
            )
            self.clear_sale()
            self.refresh_customers()
            self.refresh_products()
        except (sqlite3.Error, ValueError) as error:
            self._show_error(
                "No se pudo registrar la venta",
                f"La venta no fue registrada.\n\n{error}",
            )

    def clear_sale(self):
        self.customer_id = None
        self.customer_name = None
        self.product_id = None
        self.cart.clear()
        self.quantity_var.set("1")
        self.selected_customer_var.set("Cliente: sin seleccionar")
        for table in (self.customer_table, self.product_table):
            selection = table.selection()
            if selection:
                table.selection_remove(*selection)
        self._refresh_cart()

    def _show_error(self, title, message):
        messagebox.showwarning(title, message, parent=self)

    def _show_database_error(self, message, error):
        messagebox.showerror(
            "Error de base de datos", f"{message}\n\n{error}", parent=self
        )
