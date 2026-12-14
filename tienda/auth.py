# Autenticacion: creacion y comprobacion del token de sesion.

import base64
import json
from functools import wraps

from flask import jsonify, request


def crear_token(usuario):
    datos = {"id": usuario["id"], "rol": usuario["rol"]}
    return base64.b64encode(json.dumps(datos).encode()).decode()


def autenticar(funcion):
    """Decorador para las rutas que requieren sesion.

    Deja los datos del usuario en request.usuario (claves: id, rol).
    """

    @wraps(funcion)
    def envoltura(*args, **kwargs):
        cabecera = request.headers.get("Authorization", "")
        if not cabecera.startswith("Bearer "):
            return jsonify(error="Falta el token"), 401
        try:
            texto = base64.b64decode(cabecera[7:]).decode()
            request.usuario = json.loads(texto)
        except Exception:
            return jsonify(error="Token no valido"), 401
        return funcion(*args, **kwargs)

    return envoltura
