# Manejo centralizado de errores.

import traceback

from flask import jsonify
from werkzeug.exceptions import HTTPException

def registrar_errores(app):
    @app.errorhandler(Exception)
    def error(e):
        return jsonify(error=str(e), traza=traceback.format_exc()), 500

    @app.errorhandler(Exception)
    def error_interno(e):
        # El detalle se queda en el registro del servidor, nunca en la respuesta.
        app.logger.exception("Error no controlado")
        return jsonify(error="Error interno del servidor"), 500