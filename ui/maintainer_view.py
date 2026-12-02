import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from repositories import business_repository as businesses
from repositories import category_repository as categories

class MaintainerView(ttk.Frame):
    BUSINESS_FIELDS = {
        "nombre_comercial": "Nombre comercial",
        "razon_social": "Razón social",
        "rnc": "RNC",
        "telefono": "Teléfono",
        "correo": "Correo electrónico",
        "direccion": "Dirección",
        "ciudad": "Ciudad",
        "provincia": "Provincia",
        "pais": "País",
        "logo_path": "Ruta del logo",
    }

    def __init__(self, master, usuario):
        super().__init__(master)

        self.usuario = usuario
        self.administrator_id = usuario.get("id")

        self.category_id = None
        self.business_vars = {}
        self.category_name_var = tk.StringVar()
        self.category_description_var = tk.StringVar()
        self.category_search_var = tk.StringVar()
        self.include_inactive_var = tk.BooleanVar(value=False)

        self._build_interface()
        self.load_business()
        self.load_categories()

    def _build_interface(self):
        title = ttk.Label(
            self,
            text="Mantenedor",
            font=("Segoe UI", 17, "bold"),
        )
        title.pack(anchor="w", padx=15, pady=(10, 5))

        description = ttk.Label(
            self,
            text="Administra los datos del negocio y las categorías de productos.",
        )
        description.pack(anchor="w", padx=15, pady=(0, 10))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=15, pady=10)

        self.business_tab = ttk.Frame(self.notebook, padding=15)
        self.categories_tab = ttk.Frame(self.notebook, padding=15)

        self.notebook.add(
            self.business_tab,
            text="Datos del negocio",
        )
        self.notebook.add(
            self.categories_tab,
            text="Categorías",
        )

        self._build_business_tab()
        self._build_categories_tab()

    # ---------------------------------------------------------
    # DATOS DEL NEGOCIO
    # ---------------------------------------------------------

    def _build_business_tab(self):
        tab = self.business_tab

        tab.columnconfigure(1, weight=1)
        tab.columnconfigure(3, weight=1)

        ttk.Label(
            tab,
            text="Información del negocio",
            font=("Segoe UI", 12, "bold"),
        ).grid(
            row=0,
            column=0,
            columnspan=4,
            sticky="w",
            pady=(0, 15),
        )

        for index, (field, label) in enumerate(
            self.BUSINESS_FIELDS.items()
        ):
            row = index // 2 + 1
            column = (index % 2) * 2

            ttk.Label(
                tab,
                text=label,
            ).grid(
                row=row,
                column=column,
                sticky="w",
                padx=(0, 8),
                pady=7,
            )

            variable = tk.StringVar()
            self.business_vars[field] = variable

            entry = ttk.Entry(
                tab,
                textvariable=variable,
            )
            entry.grid(
                row=row,
                column=column + 1,
                sticky="ew",
                padx=(0, 20),
                pady=7,
            )

        ttk.Button(
            tab,
            text="Seleccionar logo",
            command=self.select_logo,
        ).grid(
            row=6,
            column=2,
            sticky="w",
            pady=7,
        )

        ttk.Label(
            tab,
            text="El nombre comercial es obligatorio.",
            foreground="gray",
        ).grid(
            row=7,
            column=0,
            columnspan=4,
            sticky="w",
            pady=(12, 5),
        )

        ttk.Button(
            tab,
            text="Guardar información",
            command=self.save_business,
        ).grid(
            row=8,
            column=0,
            sticky="w",
            pady=15,
        )

    def select_logo(self):
        path = filedialog.askopenfilename(
            title="Seleccionar logo del negocio",
            filetypes=[
                ("Imágenes", "*.png *.jpg *.jpeg *.gif *.bmp"),
                ("Todos los archivos", "*.*"),
            ],
            parent=self,
        )

        if path:
            self.business_vars["logo_path"].set(path)

    def load_business(self):
        try:
            business = businesses.get_business()

            if not business:
                return

            for field, variable in self.business_vars.items():
                value = business.get(field)

                variable.set(
                    "" if value is None else str(value)
                )

        except Exception as error:
            messagebox.showerror(
                "Error",
                f"No se pudieron cargar los datos del negocio:\n{error}",
                parent=self,
            )

    def save_business(self):
        values = {
            field: variable.get().strip()
            for field, variable in self.business_vars.items()
        }

        try:
            businesses.save_business(
                administrator_id=self.administrator_id,
                **values,
            )

            messagebox.showinfo(
                "Datos del negocio",
                "La información del negocio se guardó correctamente.",
                parent=self,
            )

            self.load_business()

        except (ValueError, PermissionError) as error:
            messagebox.showwarning(
                "Datos inválidos",
                str(error),
                parent=self,
            )

        except Exception as error:
            messagebox.showerror(
                "Error",
                f"No se pudieron guardar los datos:\n{error}",
                parent=self,
            )

    # ---------------------------------------------------------
    # CATEGORÍAS
    # ---------------------------------------------------------

    def _build_categories_tab(self):
        tab = self.categories_tab

        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(2, weight=1)

        form = ttk.LabelFrame(
            tab,
            text="Información de la categoría",
            padding=10,
        )
        form.grid(
            row=0,
            column=0,
            sticky="ew",
            pady=(0, 10),
        )

        form.columnconfigure(1, weight=1)

        ttk.Label(
            form,
            text="Nombre:",
        ).grid(
            row=0,
            column=0,
            sticky="w",
            padx=5,
            pady=5,
        )

        ttk.Entry(
            form,
            textvariable=self.category_name_var,
        ).grid(
            row=0,
            column=1,
            sticky="ew",
            padx=5,
            pady=5,
        )

        ttk.Label(
            form,
            text="Descripción:",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            padx=5,
            pady=5,
        )

        ttk.Entry(
            form,
            textvariable=self.category_description_var,
        ).grid(
            row=1,
            column=1,
            sticky="ew",
            padx=5,
            pady=5,
        )

        buttons = ttk.Frame(form)
        buttons.grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="w",
            padx=5,
            pady=(10, 5),
        )

        ttk.Button(
            buttons,
            text="Guardar categoría",
            command=self.save_category,
        ).pack(side="left", padx=(0, 5))

        ttk.Button(
            buttons,
            text="Limpiar",
            command=self.clear_category,
        ).pack(side="left")

        search_frame = ttk.Frame(tab)
        search_frame.grid(
            row=1,
            column=0,
            sticky="ew",
            pady=5,
        )

        search_frame.columnconfigure(0, weight=1)

        ttk.Entry(
            search_frame,
            textvariable=self.category_search_var,
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=(0, 5),
        )

        ttk.Button(
            search_frame,
            text="Buscar",
            command=self.load_categories,
        ).grid(
            row=0,
            column=1,
            padx=5,
        )

        ttk.Button(
            search_frame,
            text="Mostrar todas",
            command=self.clear_search,
        ).grid(
            row=0,
            column=2,
            padx=5,
        )

        ttk.Checkbutton(
            search_frame,
            text="Incluir inactivas",
            variable=self.include_inactive_var,
            command=self.load_categories,
        ).grid(
            row=0,
            column=3,
            padx=10,
        )

        table_frame = ttk.Frame(tab)
        table_frame.grid(
            row=2,
            column=0,
            sticky="nsew",
            pady=5,
        )

        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = (
            "id",
            "nombre",
            "descripcion",
            "estado",
        )

        self.category_tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        self.category_tree.heading("id", text="ID")
        self.category_tree.heading("nombre", text="Nombre")
        self.category_tree.heading("descripcion", text="Descripción")
        self.category_tree.heading("estado", text="Estado")

        self.category_tree.column("id", width=55, anchor="center")
        self.category_tree.column("nombre", width=180)
        self.category_tree.column("descripcion", width=350)
        self.category_tree.column("estado", width=100, anchor="center")

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.category_tree.yview,
        )

        self.category_tree.configure(
            yscrollcommand=scrollbar.set,
        )

        self.category_tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        self.category_tree.bind(
            "<<TreeviewSelect>>",
            self.select_category,
        )

        actions = ttk.Frame(tab)
        actions.grid(
            row=3,
            column=0,
            sticky="w",
            pady=10,
        )

        ttk.Button(
            actions,
            text="Editar seleccionada",
            command=self.edit_selected_category,
        ).pack(side="left", padx=(0, 5))

        ttk.Button(
            actions,
            text="Desactivar",
            command=lambda: self.change_category_status(False),
        ).pack(side="left", padx=5)

        ttk.Button(
            actions,
            text="Reactivar",
            command=lambda: self.change_category_status(True),
        ).pack(side="left", padx=5)

    def load_categories(self):
        try:
            term = self.category_search_var.get().strip()
            include_inactive = self.include_inactive_var.get()

            if term:
                category_list = categories.search_categories(
                    term,
                    include_inactive=include_inactive,
                )
            else:
                category_list = categories.list_categories(
                    include_inactive=include_inactive,
                )

            for item in self.category_tree.get_children():
                self.category_tree.delete(item)

            for category in category_list:
                status = (
                    "Activa"
                    if category["activo"]
                    else "Inactiva"
                )

                self.category_tree.insert(
                    "",
                    "end",
                    values=(
                        category["id"],
                        category["nombre"],
                        category.get("descripcion") or "",
                        status,
                    ),
                )

        except Exception as error:
            messagebox.showerror(
                "Error",
                f"No se pudieron cargar las categorías:\n{error}",
                parent=self,
            )

    def select_category(self, event=None):
        selected = self.category_tree.selection()

        if not selected:
            return

        values = self.category_tree.item(
            selected[0],
            "values",
        )

        if not values:
            return

        self.category_id = int(values[0])
        self.category_name_var.set(values[1])
        self.category_description_var.set(values[2])

    def edit_selected_category(self):
        selected = self.category_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Categorías",
                "Selecciona una categoría primero.",
                parent=self,
            )
            return

        self.select_category()

        if self.category_name_var.get().strip().casefold() == "sin categoría":
            messagebox.showwarning(
                "Categorías",
                "La categoría del sistema no se puede editar.",
                parent=self,
            )
            return

        self.category_name_var.focus_set()

    def save_category(self):
        name = self.category_name_var.get().strip()
        description = self.category_description_var.get().strip()

        try:
            if self.category_id is None:
                categories.create_category(
                    administrator_id=self.administrator_id,
                    nombre=name,
                    descripcion=description,
                )

                message = "La categoría se creó correctamente."

            else:
                categories.update_category(
                    administrator_id=self.administrator_id,
                    category_id=self.category_id,
                    nombre=name,
                    descripcion=description,
                )

                message = "La categoría se actualizó correctamente."

            messagebox.showinfo(
                "Categorías",
                message,
                parent=self,
            )

            self.clear_category()
            self.load_categories()

        except (ValueError, PermissionError) as error:
            messagebox.showwarning(
                "Datos inválidos",
                str(error),
                parent=self,
            )

        except Exception as error:
            messagebox.showerror(
                "Error",
                f"No se pudo guardar la categoría:\n{error}",
                parent=self,
            )

    def clear_category(self):
        self.category_id = None
        self.category_name_var.set("")
        self.category_description_var.set("")

        for item in self.category_tree.selection():
            self.category_tree.selection_remove(item)

    def clear_search(self):
        self.category_search_var.set("")
        self.load_categories()

    def change_category_status(self, active):
        selected = self.category_tree.selection()

        if not selected:
            messagebox.showwarning(
                "Categorías",
                "Selecciona una categoría primero.",
                parent=self,
            )
            return

        values = self.category_tree.item(
            selected[0],
            "values",
        )

        category_id = int(values[0])
        category_name = values[1]

        if category_name.casefold() == "sin categoría":
            messagebox.showwarning(
                "Categorías",
                "La categoría del sistema no se puede modificar.",
                parent=self,
            )
            return

        action = "reactivar" if active else "desactivar"

        confirmed = messagebox.askyesno(
            "Confirmar acción",
            f"¿Deseas {action} la categoría '{category_name}'?",
            parent=self,
        )

        if not confirmed:
            return

        try:
            if active:
                categories.reactivate_category(
                    administrator_id=self.administrator_id,
                    category_id=category_id,
                )
                status_message = "reactivada"

            else:
                categories.deactivate_category(
                    administrator_id=self.administrator_id,
                    category_id=category_id,
                )
                status_message = "desactivada"

            messagebox.showinfo(
                "Categorías",
                f"La categoría se ha {status_message} correctamente.",
                parent=self,
            )

            self.clear_category()
            self.load_categories()

        except (ValueError, PermissionError) as error:
            messagebox.showwarning(
                "Categorías",
                str(error),
                parent=self,
            )

        except Exception as error:
            messagebox.showerror(
                "Error",
                f"No se pudo {action} la categoría:\n{error}",
                parent=self,
            )