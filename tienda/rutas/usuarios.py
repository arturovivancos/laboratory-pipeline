# Perfil propio y perfil publico de otros usuarios.

from flask import Blueprint, jsonify, request

from ..auth import autenticar
from ..db import consulta, ejecutar

bp = Blueprint("usuarios", __name__)


@bp.get("/perfil")
@autenticar
def ver_perfil():
    filas = consulta(
        "SELECT id, usuario, email, rol FROM usuarios WHERE id = ?", [request.usuario["id"]]
    )
    if not filas:
        return jsonify(error="Usuario no encontrado"), 404
    return jsonify(filas[0])


@bp.put("/perfil")
@autenticar
def cambiar_perfil():
    """Cuerpo: {"email": "nuevo@correo.test"}"""
    datos = request.get_json()
    if "email" not in datos:
        return jsonify(error="Falta el campo email"), 400
    ejecutar("UPDATE usuarios SET email = ? WHERE id = ?", [datos["email"], request.usuario["id"]])

    filas = consulta(
        "SELECT id, usuario, email, rol FROM usuarios WHERE id = ?", [request.usuario["id"]]
    )
    return jsonify(filas[0])


# Perfil publico de otro usuario (pensado para mostrar solo su nombre).
@bp.get("/usuarios/<id>")
@autenticar
def ver_usuario(id):
    filas = consulta("SELECT * FROM usuarios WHERE id = ?", [id])
    if not filas:
        return jsonify(error="Usuario no encontrado"), 404
    return jsonify(filas[0])
