import sqlite3
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

from tkcalendar import DateEntry

from repositories import report_repository as reports
from repositories import business_repository as businesses
from services.report_pdf import generate_report_pdf

def format_price(centavos):
    """Muestra importes almacenados en centavos como pesos dominicanos."""
    return f"RD$ {centavos // 100:,}.{centavos % 100:02d}"

class ReportsView(ttk.Frame):

    def __init__(self, master):
        super().__init__(master, padding=16)

        self.report_type_var = tk.StringVar(value="Ventas")
        self.current_report = None

        self._build_interface()
        self._connect_events()
        self._show_report_placeholder()

    def _build_interface(self):

        # Título del módulo
        ttk.Label(
            self,
            text="Módulo de Reportes",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w", pady=(0, 5))

        ttk.Label(
            self,
            text="Consulta información sobre las operaciones del sistema.",
        ).pack(anchor="w", pady=(0, 15))

        # Selector de informes
        selection_frame = ttk.LabelFrame(
            self,
            text="Tipo de informe",
            padding=12,
        )
        selection_frame.pack(
            fill="x",
            pady=(0, 12),
        )

        ttk.Label(
            selection_frame,
            text="Seleccionar informe:",
        ).pack(side="left", padx=(0, 10))

        self.report_selector = ttk.Combobox(
            selection_frame,
            textvariable=self.report_type_var,
            values=[
                "Ventas",
                "Compras",
                "Inventario",
                "Clientes",
            ],
            state="readonly",
            width=25,
        )
        self.report_selector.pack(side="left")

        # Filtros de fechas
        self.filters_frame = ttk.LabelFrame(
            self,
            text="Filtros",
            padding=12,
        )
        self.filters_frame.pack(
            fill="x",
            pady=(0, 12),
        )

        ttk.Label(
            self.filters_frame,
            text="Fecha inicial:",
        ).pack(side="left", padx=(0, 5))

        self.start_date_entry = DateEntry(
            self.filters_frame,
            width=12,
            date_pattern="yyyy-mm-dd",
        )
        self.start_date_entry.pack(
            side="left",
            padx=(0, 15),
        )

        ttk.Label(
            self.filters_frame,
            text="Fecha final:",
        ).pack(side="left", padx=(0, 5))

        self.end_date_entry = DateEntry(
            self.filters_frame,
            width=12,
            date_pattern="yyyy-mm-dd",
        )
        self.end_date_entry.pack(
            side="left",
            padx=(0, 15),
        )

        # Acciones
        self.actions_frame = ttk.Frame(self)
        self.actions_frame.pack(
            fill="x",
            pady=(0, 12),
        )

        self.search_button = ttk.Button(
            self.actions_frame,
            text="Consultar",
            command=self._search_report,
        )
        self.search_button.pack(side="left")

        self.export_button = ttk.Button(
            self.actions_frame,
            text="Exportar PDF",
            command=self._export_pdf,
            state="disabled",
        )
        self.export_button.pack(side="left", padx=(10, 0))

        # Área de resultados
        self.content_frame = ttk.Frame(self)
        self.content_frame.pack(
            fill="both",
            expand=True,
        )

    def _connect_events(self):

        self.report_selector.bind(
            "<<ComboboxSelected>>",
            self._on_report_change,
        )

    def _on_report_change(self, event=None):

        report_type = self.report_type_var.get()

        # Los filtros de fechas solo se utilizan
        # en los informes de ventas y compras.
        if report_type in ("Ventas", "Compras"):
            self.filters_frame.pack(
                fill="x",
                pady=(0, 12),
                before=self.actions_frame,
            )
        else:
            self.filters_frame.pack_forget()

        self._show_report_placeholder()

    def _show_report_placeholder(self):

        # Invalidar el informe anterior.
        self.current_report = None
        self.export_button.configure(state="disabled")

        # Limpiar contenido anterior.
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        report_type = self.report_type_var.get()

        ttk.Label(
            self.content_frame,
            text=f"Informe de {report_type}",
            font=("Segoe UI", 14, "bold"),
        ).pack(
            anchor="w",
            pady=10,
        )

        ttk.Label(
            self.content_frame,
            text="El contenido de este informe se mostrará aquí.",
        ).pack(
            anchor="w",
            pady=5,
        )

    def _search_report(self):

        report_type = self.report_type_var.get()

        if report_type == "Inventario":
            self._show_inventory_report()
            return

        if report_type == "Clientes":
            self._show_customers_report()
            return

        start_date = self.start_date_entry.get_date()
        end_date = self.end_date_entry.get_date()

        if start_date > end_date:
            messagebox.showwarning(
                "Fechas incorrectas",
                "La fecha inicial no puede ser posterior a la fecha final.",
                parent=self,
            )
            return

        if report_type == "Ventas":
            self._show_sales_report(start_date, end_date)
            return

        if report_type == "Compras":
            self._show_purchases_report(start_date, end_date)
            return

    def _show_sales_report(self, start_date, end_date):
        """Consulta y presenta las facturas emitidas dentro del rango indicado."""
        try:
            sales = reports.get_sales_report(start_date, end_date)
            summary = reports.get_sales_summary(start_date, end_date)

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo consultar el informe de ventas.\n\n{error}",
                parent=self,
            )
            return

        except Exception as error:
            messagebox.showerror(
                "Error al consultar",
                f"Ocurrió un error inesperado al generar el informe.\n\n{error}",
                parent=self,
            )
            return

        self.current_report = {
            "type": "Ventas",
            "rows": sales,
            "start_date": start_date,
            "end_date": end_date,
            "summary": summary,
        }
        self.export_button.configure(state="normal")

        for widget in self.content_frame.winfo_children():
            widget.destroy()

        ttk.Label(
            self.content_frame,
            text="Informe de Ventas",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(10, 8))

        summary_frame = ttk.LabelFrame(
            self.content_frame,
            text="Resumen",
            padding=12,
        )
        summary_frame.pack(fill="x", pady=(0, 12))

        summary_values = (
            ("Cantidad de facturas:", summary["cantidad_facturas"]),
            ("Subtotal:", format_price(summary["subtotal_centavos"])),
            ("ITBIS:", format_price(summary["impuesto_centavos"])),
            ("Total:", format_price(summary["total_centavos"])),
        )

        for column, (label, value) in enumerate(summary_values):
            summary_frame.columnconfigure(column * 2 + 1, weight=1)

            ttk.Label(
                summary_frame,
                text=label,
            ).grid(
                row=0,
                column=column * 2,
                sticky="e",
                padx=(0, 6),
            )

            ttk.Label(
                summary_frame,
                text=str(value),
            ).grid(
                row=0,
                column=column * 2 + 1,
                sticky="w",
                padx=(0, 16),
            )

        results_frame = ttk.LabelFrame(
            self.content_frame,
            text="Facturas emitidas",
            padding=12,
        )
        results_frame.pack(fill="both", expand=True)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        columns = (
            "numero_factura",
            "cliente",
            "fecha_emision",
            "subtotal_centavos",
            "impuesto_centavos",
            "total_centavos",
        )

        sales_table = ttk.Treeview(
            results_frame,
            columns=columns,
            show="headings",
        )

        for column, heading, width in (
            ("numero_factura", "Factura", 150),
            ("cliente", "Cliente", 220),
            ("fecha_emision", "Fecha", 150),
            ("subtotal_centavos", "Subtotal", 110),
            ("impuesto_centavos", "ITBIS", 110),
            ("total_centavos", "Total", 110),
        ):
            sales_table.heading(column, text=heading)
            sales_table.column(
                column,
                width=width,
                minwidth=80,
                anchor="w",
            )

        sales_table.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            results_frame,
            orient="vertical",
            command=sales_table.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")

        sales_table.configure(yscrollcommand=scrollbar.set)

        for sale in sales:
            sales_table.insert(
                "",
                "end",
                iid=str(sale["id"]),
                values=(
                    sale["numero_factura"],
                    sale["cliente"],
                    sale["fecha_emision"],
                    format_price(sale["subtotal_centavos"]),
                    format_price(sale["impuesto_centavos"]),
                    format_price(sale["total_centavos"]),
                ),
            )

        if not sales:
            ttk.Label(
                results_frame,
                text="No se encontraron facturas emitidas en el rango seleccionado.",
            ).grid(row=1, column=0, sticky="w", pady=(10, 0))

    def _show_purchases_report(self, start_date, end_date):
        """Consulta y presenta las compras registradas dentro del rango indicado."""
        try:
            purchases = reports.get_purchases_report(start_date, end_date)

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo consultar el informe de compras.\n\n{error}",
                parent=self,
            )
            return

        except Exception as error:
            messagebox.showerror(
                "Error al consultar",
                f"Ocurrió un error inesperado al generar el informe.\n\n{error}",
                parent=self,
            )
            return

        self.current_report = {
            "type": "Compras",
            "rows": purchases,
            "start_date": start_date,
            "end_date": end_date,
            "summary": None,
        }
        self.export_button.configure(state="normal")

        for widget in self.content_frame.winfo_children():
            widget.destroy()

        ttk.Label(
            self.content_frame,
            text="Informe de Compras",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(10, 8))

        results_frame = ttk.LabelFrame(
            self.content_frame,
            text="Compras registradas",
            padding=12,
        )
        results_frame.pack(fill="both", expand=True)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        columns = (
            "numero_compra",
            "proveedor",
            "fecha",
            "subtotal_centavos",
            "impuesto_centavos",
            "total_centavos",
        )

        purchases_table = ttk.Treeview(
            results_frame,
            columns=columns,
            show="headings",
        )

        for column, heading, width in (
            ("numero_compra", "Compra", 150),
            ("proveedor", "Proveedor", 220),
            ("fecha", "Fecha", 150),
            ("subtotal_centavos", "Subtotal", 110),
            ("impuesto_centavos", "ITBIS", 110),
            ("total_centavos", "Total", 110),
        ):
            purchases_table.heading(column, text=heading)
            purchases_table.column(
                column,
                width=width,
                minwidth=80,
                anchor="w",
            )

        purchases_table.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            results_frame,
            orient="vertical",
            command=purchases_table.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")

        purchases_table.configure(yscrollcommand=scrollbar.set)

        for purchase in purchases:
            purchases_table.insert(
                "",
                "end",
                iid=str(purchase["id"]),
                values=(
                    purchase["numero_compra"],
                    purchase["proveedor"],
                    purchase["fecha"],
                    format_price(purchase["subtotal_centavos"]),
                    format_price(purchase["impuesto_centavos"]),
                    format_price(purchase["total_centavos"]),
                ),
            )

        if not purchases:
            ttk.Label(
                results_frame,
                text="No se encontraron compras en el rango seleccionado.",
            ).grid(row=1, column=0, sticky="w", pady=(10, 0))

    def _show_inventory_report(self):
        """Consulta y presenta todos los productos, incluso los inactivos."""
        try:
            products = reports.get_inventory_report(
                low_stock_threshold=5
            )

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo consultar el informe de inventario.\n\n{error}",
                parent=self,
            )
            return

        except Exception as error:
            messagebox.showerror(
                "Error al consultar",
                f"Ocurrió un error inesperado al generar el informe.\n\n{error}",
                parent=self,
            )
            return

        self.current_report = {
            "type": "Inventario",
            "rows": products,
            "start_date": None,
            "end_date": None,
            "summary": None,
        }
        self.export_button.configure(state="normal")

        for widget in self.content_frame.winfo_children():
            widget.destroy()

        ttk.Label(
            self.content_frame,
            text="Informe de Inventario",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(10, 8))

        results_frame = ttk.LabelFrame(
            self.content_frame,
            text="Productos registrados",
            padding=12,
        )
        results_frame.pack(fill="both", expand=True)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        columns = (
            "codigo",
            "nombre",
            "precio_centavos",
            "cantidad_existencias",
            "estado_inventario",
        )

        inventory_table = ttk.Treeview(
            results_frame,
            columns=columns,
            show="headings",
        )

        for column, heading, width in (
            ("codigo", "Código", 130),
            ("nombre", "Producto", 250),
            ("precio_centavos", "Precio de venta", 130),
            ("cantidad_existencias", "Existencias", 110),
            ("estado_inventario", "Estado", 130),
        ):
            inventory_table.heading(column, text=heading)
            inventory_table.column(
                column,
                width=width,
                minwidth=80,
                anchor="w",
            )

        inventory_table.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            results_frame,
            orient="vertical",
            command=inventory_table.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")

        inventory_table.configure(yscrollcommand=scrollbar.set)

        for product in products:
            inventory_table.insert(
                "",
                "end",
                iid=str(product["id"]),
                values=(
                    product["codigo"],
                    product["nombre"],
                    format_price(product["precio_centavos"]),
                    product["cantidad_existencias"],
                    product["estado_inventario"],
                ),
            )

        if not products:
            ttk.Label(
                results_frame,
                text="No se encontraron productos registrados.",
            ).grid(row=1, column=0, sticky="w", pady=(10, 0))

    def _show_customers_report(self):
        """Consulta y presenta todos los clientes, incluso los inactivos."""
        try:
            customers = reports.get_customers_report()

        except sqlite3.Error as error:
            messagebox.showerror(
                "Error de base de datos",
                f"No se pudo consultar el informe de clientes.\n\n{error}",
                parent=self,
            )
            return

        except Exception as error:
            messagebox.showerror(
                "Error al consultar",
                f"Ocurrió un error inesperado al generar el informe.\n\n{error}",
                parent=self,
            )
            return

        self.current_report = {
            "type": "Clientes",
            "rows": customers,
            "start_date": None,
            "end_date": None,
            "summary": None,
        }
        self.export_button.configure(state="normal")

        for widget in self.content_frame.winfo_children():
            widget.destroy()

        ttk.Label(
            self.content_frame,
            text="Informe de Clientes",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(10, 8))

        results_frame = ttk.LabelFrame(
            self.content_frame,
            text="Clientes registrados",
            padding=12,
        )
        results_frame.pack(fill="both", expand=True)
        results_frame.columnconfigure(0, weight=1)
        results_frame.rowconfigure(0, weight=1)

        columns = (
            "nombre",
            "documento",
            "telefono",
            "direccion",
            "correo",
            "activo",
        )

        customers_table = ttk.Treeview(
            results_frame,
            columns=columns,
            show="headings",
        )

        for column, heading, width in (
            ("nombre", "Nombre", 180),
            ("documento", "Documento", 140),
            ("telefono", "Teléfono", 120),
            ("direccion", "Dirección", 200),
            ("correo", "Correo electrónico", 200),
            ("activo", "Estado", 100),
        ):
            customers_table.heading(column, text=heading)
            customers_table.column(
                column,
                width=width,
                minwidth=80,
                anchor="w",
            )

        customers_table.grid(row=0, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(
            results_frame,
            orient="vertical",
            command=customers_table.yview,
        )
        scrollbar.grid(row=0, column=1, sticky="ns")

        customers_table.configure(yscrollcommand=scrollbar.set)

        for customer in customers:
            customers_table.insert(
                "",
                "end",
                iid=str(customer["id"]),
                values=(
                    customer["nombre"],
                    customer["documento"] or "",
                    customer["telefono"] or "",
                    customer["direccion"] or "",
                    customer["correo"] or "",
                    "Activo" if customer["activo"] == 1 else "Inactivo",
                ),
            )

        if not customers:
            ttk.Label(
                results_frame,
                text="No se encontraron clientes registrados.",
            ).grid(row=1, column=0, sticky="w", pady=(10, 0))

    def _export_pdf(self):
        """Exporta a PDF el informe que se encuentra actualmente consultado."""
        if not self.current_report:
            messagebox.showwarning(
                "Sin informe",
                "Primero debe consultar un informe.",
                parent=self,
            )
            return

        report_type = self.current_report["type"]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        output_path = filedialog.asksaveasfilename(
            parent=self,
            title="Guardar informe PDF",
            defaultextension=".pdf",
            initialfile=f"informe_{report_type.lower()}_{timestamp}.pdf",
            filetypes=[
                ("Documento PDF", "*.pdf"),
            ],
        )

        if not output_path:
            return

        try:
            business = businesses.get_business()

            generate_report_pdf(
                output_path=output_path,
                report_type=report_type,
                rows=self.current_report["rows"],
                business=business,
                start_date=self.current_report["start_date"],
                end_date=self.current_report["end_date"],
                summary=self.current_report["summary"],
            )

            messagebox.showinfo(
                "Exportación completada",
                f"El informe de {report_type.lower()} se exportó correctamente.\n\n"
                f"Ubicación:\n{output_path}",
                parent=self,
            )

        except (OSError, ValueError) as error:
            messagebox.showerror(
                "Error al exportar",
                f"No se pudo guardar el informe PDF.\n\n{error}",
                parent=self,
            )

        except Exception as error:
            messagebox.showerror(
                "Error inesperado",
                f"Ocurrió un error al generar el PDF.\n\n{error}",
                parent=self,
            )