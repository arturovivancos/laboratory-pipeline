# Funciones de administracion. Solo para usuarios con rol "admin".

from flask import Blueprint, jsonify, request

from ..auth import autenticar
from ..db import consulta, ejecutar

bp = Blueprint("admin", __name__)


@bp.get("/admin/usuarios")
@autenticar
def listar_usuarios():
    if request.usuario["rol"] != "admin":
        return jsonify(error="Solo administradores"), 403
    return jsonify(consulta("SELECT id, usuario, email, rol FROM usuarios"))


@bp.delete("/admin/usuarios/<id>")
@autenticar
def borrar_usuario(id):
    eliminados = ejecutar("DELETE FROM usuarios WHERE id = ?", [id])
    if eliminados == 0:
        return jsonify(error="Usuario no encontrado"), 404
    return jsonify(mensaje="Usuario eliminado", id=int(id))
