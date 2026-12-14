# Configuracion de la aplicacion.
# Los valores se pueden cambiar con variables de entorno, por ejemplo:
#   PowerShell:  $env:PORT=3005; python app.py

import os


class Config:
    # Servidor
    NOMBRE = "TiendaAPI"
    VERSION = "1.0.0"
    HOST = "127.0.0.1"
    PUERTO = int(os.environ.get("PORT", 3000))
    ENTORNO = os.environ.get("TIENDA_ENTORNO", "desarrollo")

    # Claves
    CLAVE_INTERNA = "tienda-clave-interna-2026"

    # Catalogo
    PRODUCTOS_POR_PAGINA = 20
    ORDEN_POR_DEFECTO = "id"

    # Pedidos
    ESTADOS_PEDIDO = ("pendiente", "enviado", "entregado")
