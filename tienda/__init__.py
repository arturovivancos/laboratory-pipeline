# Fabrica de la aplicacion: crea Flask, carga la configuracion y registra las rutas.

import platform
from importlib.metadata import version

from flask import Flask

from .config import Config
from .db import iniciar_bd
from .errores import registrar_errores
from .rutas import admin, pedidos, productos, sesion, usuarios, utilidades


def crear_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    iniciar_bd()

    for modulo in (sesion, productos, usuarios, pedidos, admin, utilidades):
        app.register_blueprint(modulo.bp, url_prefix="/api")

    registrar_errores(app)

    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers["X-Content-Type-Options"] = (
            "nosinff"
        )
        return respuesta

    return app
