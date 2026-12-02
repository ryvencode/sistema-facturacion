-- Sistema de facturación
-- Esquema inicial de la base de datos

--Tabla de Clientes
CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    documento TEXT UNIQUE,
    telefono TEXT,
    direccion TEXT,
    correo TEXT,
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de proveedores
CREATE TABLE IF NOT EXISTS proveedores (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    documento TEXT UNIQUE,
    telefono TEXT,
    direccion TEXT,
    correo TEXT,
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Tabla de Productos e inventario
CREATE TABLE IF NOT EXISTS categorias (
    id INTEGER PRIMARY KEY,
    nombre TEXT NOT NULL,
    descripcion TEXT,
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_categorias_nombre_nocase
    ON categorias(nombre COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS negocio (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    nombre_comercial TEXT NOT NULL,
    razon_social TEXT,
    rnc TEXT,
    telefono TEXT,
    correo TEXT,
    direccion TEXT,
    ciudad TEXT,
    provincia TEXT,
    pais TEXT,
    logo_path TEXT,
    fecha_actualizacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Semilla idempotente también disponible para consumidores que cargan el
-- esquema directamente; la migración mantiene el backfill heredado.
INSERT OR IGNORE INTO categorias (nombre, descripcion)
VALUES ('Sin categoría', 'Categoría del sistema para productos sin clasificar.');

CREATE TABLE IF NOT EXISTS productos (
    id INTEGER PRIMARY KEY,
    codigo TEXT NOT NULL UNIQUE,
    nombre TEXT NOT NULL,
    descripcion TEXT,
    precio_centavos INTEGER NOT NULL
        CHECK (precio_centavos >= 0),
    cantidad_existencias INTEGER NOT NULL DEFAULT 0
        CHECK (cantidad_existencias >= 0),
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    categoria_id INTEGER REFERENCES categorias(id) ON DELETE RESTRICT,
    -- Nullable temporalmente para poder migrar instalaciones heredadas sin
    -- reconstruir esta tabla; el repositorio exige una categoría activa.
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Tabla cabecera de compras confirmadas
CREATE TABLE IF NOT EXISTS compras (
    id INTEGER PRIMARY KEY,
    numero_compra TEXT NOT NULL UNIQUE,
    proveedor_id INTEGER NOT NULL,
    usuario_id INTEGER NOT NULL,
    fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    subtotal_centavos INTEGER NOT NULL
        CHECK (subtotal_centavos >= 0),
    itbis_basis_points INTEGER NOT NULL DEFAULT 1800
        CHECK (itbis_basis_points >= 0),
    itbis_centavos INTEGER NOT NULL DEFAULT 0
        CHECK (itbis_centavos >= 0),
    total_centavos INTEGER NOT NULL
        CHECK (total_centavos >= 0),

    FOREIGN KEY (proveedor_id)
        REFERENCES proveedores(id)
        ON DELETE RESTRICT,

    FOREIGN KEY (usuario_id)
        REFERENCES usuarios(id)
        ON DELETE RESTRICT,

    CHECK (
        total_centavos =
        subtotal_centavos + itbis_centavos
    )
);

-- Tabla de lineas de compras
CREATE TABLE IF NOT EXISTS detalles_compra (
    id INTEGER PRIMARY KEY,
    compra_id INTEGER NOT NULL,
    producto_id INTEGER NOT NULL,
    cantidad INTEGER NOT NULL
        CHECK (cantidad > 0),
    costo_unitario_centavos INTEGER NOT NULL
        CHECK (costo_unitario_centavos >= 0),
    subtotal_linea_centavos INTEGER NOT NULL
        CHECK (
            subtotal_linea_centavos =
            cantidad * costo_unitario_centavos
        ),

    FOREIGN KEY (compra_id)
        REFERENCES compras(id)
        ON DELETE RESTRICT,

    FOREIGN KEY (producto_id)
        REFERENCES productos(id)
        ON DELETE RESTRICT
);

--Tabla Cabecera de las facturas
CREATE TABLE IF NOT EXISTS facturas (
    id INTEGER PRIMARY KEY,
    numero_factura TEXT NOT NULL UNIQUE,
    cliente_id INTEGER NOT NULL,
    fecha_emision TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado TEXT NOT NULL DEFAULT 'emitida'
        CHECK (estado IN ('borrador', 'emitida', 'anulada')),
    subtotal_centavos INTEGER NOT NULL
        CHECK (subtotal_centavos >= 0),
    impuesto_centavos INTEGER NOT NULL DEFAULT 0
        CHECK (impuesto_centavos >= 0),
    total_centavos INTEGER NOT NULL
        CHECK (total_centavos >= 0),
    observaciones TEXT,

    FOREIGN KEY (cliente_id)
        REFERENCES clientes(id)
        ON DELETE RESTRICT,

    CHECK (
        total_centavos =
        subtotal_centavos + impuesto_centavos
    )
);

-- Tabla Detalles de cada factura
CREATE TABLE IF NOT EXISTS detalles_factura (
    id INTEGER PRIMARY KEY,
    factura_id INTEGER NOT NULL,
    producto_id INTEGER NOT NULL,
    cantidad INTEGER NOT NULL
        CHECK (cantidad > 0),
    precio_unitario_centavos INTEGER NOT NULL
        CHECK (precio_unitario_centavos >= 0),
    subtotal_linea_centavos INTEGER NOT NULL
        CHECK (
            subtotal_linea_centavos =
            cantidad * precio_unitario_centavos
        ),

    FOREIGN KEY (factura_id)
        REFERENCES facturas(id)
        ON DELETE RESTRICT,

    FOREIGN KEY (producto_id)
        REFERENCES productos(id)
        ON DELETE RESTRICT
);

-- Indices para agilizar las consultas frecuentes
CREATE INDEX IF NOT EXISTS idx_facturas_cliente
    ON facturas(cliente_id);

CREATE INDEX IF NOT EXISTS idx_facturas_fecha
    ON facturas(fecha_emision);

CREATE INDEX IF NOT EXISTS idx_detalles_factura
    ON detalles_factura(factura_id);

CREATE INDEX IF NOT EXISTS idx_detalles_producto
    ON detalles_factura(producto_id);

CREATE INDEX IF NOT EXISTS idx_compras_proveedor
    ON compras(proveedor_id);

CREATE INDEX IF NOT EXISTS idx_compras_usuario
    ON compras(usuario_id);

CREATE INDEX IF NOT EXISTS idx_compras_fecha
    ON compras(fecha);

CREATE INDEX IF NOT EXISTS idx_detalles_compra
    ON detalles_compra(compra_id);

CREATE INDEX IF NOT EXISTS idx_detalles_compra_producto
    ON detalles_compra(producto_id);

-- Tabla de usuarios
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY,
    nombre_usuario TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    rol TEXT NOT NULL
        CHECK (rol IN ('admin', 'empleado')),
    activo INTEGER NOT NULL DEFAULT 1
        CHECK (activo IN (0, 1)),
    fecha_creacion TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
