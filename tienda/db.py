# Base de datos SQLite en memoria.
# Los datos se restauran cada vez que se reinicia el servidor.
# No es necesario modificar este archivo para resolver el laboratorio.

import sqlite3
import threading

_conexion = None
_candado = threading.Lock()

_ESQUEMA = """
CREATE TABLE usuarios (
    id INTEGER PRIMARY KEY,
    usuario TEXT UNIQUE,
    password TEXT,
    email TEXT,
    rol TEXT,
    tarjeta TEXT
);
CREATE TABLE productos (
    id INTEGER PRIMARY KEY,
    nombre TEXT,
    precio REAL,
    stock INTEGER
);
CREATE TABLE pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER,
    producto TEXT,
    cantidad INTEGER,
    total REAL,
    direccion TEXT,
    estado TEXT
);

INSERT INTO usuarios VALUES
    (1, 'ana',    'ana123',     'ana@tienda.test',    'cliente', '4111-1111-1111-1111'),
    (2, 'luis',   'luis123',    'luis@tienda.test',   'cliente', '5500-0000-0000-0004'),
    (3, 'admin',  'Adm1n!2026', 'admin@tienda.test',  'admin',   NULL),
    (4, 'prueba', 'prueba123',  'prueba@tienda.test', 'cliente', NULL);

INSERT INTO productos VALUES
    (1, 'Teclado mecanico', 59.90, 12),
    (2, 'Raton inalambrico', 24.50, 30),
    (3, 'Monitor 27 pulgadas', 189.00, 5),
    (4, 'Auriculares USB', 35.00, 18);

INSERT INTO pedidos VALUES
    (1, 1, 'Teclado mecanico',    1, 59.90,  'Calle Mayor 1, Madrid',           'entregado'),
    (2, 1, 'Auriculares USB',     1, 35.00,  'Calle Mayor 1, Madrid',           'pendiente'),
    (3, 2, 'Monitor 27 pulgadas', 1, 189.00, 'Avenida del Puerto 22, Valencia', 'enviado'),
    (4, 2, 'Raton inalambrico',   1, 24.50,  'Avenida del Puerto 22, Valencia', 'pendiente');
"""


def iniciar_bd():
    global _conexion
    _conexion = sqlite3.connect(":memory:", check_same_thread=False)
    _conexion.row_factory = sqlite3.Row
    _conexion.executescript(_ESQUEMA)
    _conexion.commit()


def consulta(sql, parametros=()):
    """Ejecuta un SELECT y devuelve las filas como lista de diccionarios.

    Uso parametrizado: consulta("SELECT * FROM productos WHERE id = ?", [id])
    """
    with _candado:
        cursor = _conexion.execute(sql, parametros)
        return [dict(fila) for fila in cursor.fetchall()]


def ejecutar(sql, parametros=()):
    """Ejecuta UPDATE / DELETE y devuelve el numero de filas afectadas."""
    with _candado:
        cursor = _conexion.execute(sql, parametros)
        _conexion.commit()
        return cursor.rowcount


def insertar(sql, parametros=()):
    """Ejecuta un INSERT y devuelve el identificador de la fila creada."""
    with _candado:
        cursor = _conexion.execute(sql, parametros)
        _conexion.commit()
        return cursor.lastrowid
