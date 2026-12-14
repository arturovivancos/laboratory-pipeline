# Punto de entrada de la TiendaAPI.
# AVISO: esta API contiene vulnerabilidades a proposito, con fines docentes.
# Ejecutela solo en su propio equipo (escucha unicamente en 127.0.0.1).
#
# Uso:  python app.py

from tienda import crear_app
from tienda.config import Config
from werkzeug.serving import WSGIRequestHandler

app = crear_app()


class GestorPeticionesSeguro(WSGIRequestHandler):
    def version_string(self):
        return Config.NOMBRE


if __name__ == "__main__":
    print(f"{Config.NOMBRE} (vulnerable) escuchando en http://localhost:{Config.PUERTO}")
    app.run(
        host=Config.HOST,
        port=Config.PUERTO,
        debug=False,
        request_handler=GestorPeticionesSeguro,
    )
