# Rutas de apoyo para operaciones.

import platform

from flask import Blueprint, jsonify

from ..config import Config
from ..db import consulta

bp = Blueprint("utilidades", __name__)


@bp.get("/salud")
def salud():
    """Comprobacion de que el servicio responde."""
    return jsonify(estado="ok", servicio=Config.NOMBRE)


