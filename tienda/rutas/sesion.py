# Inicio de sesion.

from flask import Blueprint, jsonify, request

from ..auth import crear_token
from ..db import consulta

bp = Blueprint("sesion", __name__)


@bp.post("/login")
def login():
    """Cuerpo: {"usuario": "...", "password": "..."}  ->  {"token": "..."}"""
    datos = request.get_json()
    filas = consulta("SELECT * FROM usuarios WHERE usuario = ?", [datos.get("usuario")])
    if not filas or filas[0]["password"] != datos.get("password"):
        return jsonify(error="Credenciales incorrectas"), 401
    return jsonify(token=crear_token(filas[0]))
