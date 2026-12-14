# Pedidos del usuario autenticado.

from flask import Blueprint, jsonify, request

from ..auth import autenticar
from ..db import consulta, insertar

bp = Blueprint("pedidos", __name__)


@bp.get("/pedidos")
@autenticar
def mis_pedidos():
    """Parametro de consulta opcional: estado (pendiente, enviado o entregado)."""
    estado = request.args.get("estado")
    if estado:
        return jsonify(
            consulta(
                "SELECT * FROM pedidos WHERE usuario_id = ? AND estado = ?",
                [request.usuario["id"], estado],
            )
        )
    return jsonify(consulta("SELECT * FROM pedidos WHERE usuario_id = ?", [request.usuario["id"]]))


@bp.get("/pedidos/<id>")
@autenticar
def ver_pedido(id):
    filas = consulta(
        "SELECT * FROM pedidos WHERE id = ? AND usuario_id = ?", [id, request.usuario["id"]]
    )
    if not filas:
        return jsonify(error="Pedido no encontrado"), 404
    return jsonify(filas[0])


@bp.post("/pedidos")
@autenticar
def crear_pedido():
    """Cuerpo: {"producto_id": 2, "cantidad": 1, "direccion": "Calle ..."}"""
    datos = request.get_json()
    productos = consulta("SELECT * FROM productos WHERE id = ?", [datos.get("producto_id")])
    if not productos:
        return jsonify(error="Producto no encontrado"), 404
    producto = productos[0]
    cantidad = datos.get("cantidad", 1)
    total = round(producto["precio"] * cantidad, 2)
    nuevo_id = insertar(
        "INSERT INTO pedidos (usuario_id, producto, cantidad, total, direccion, estado) "
        "VALUES (?, ?, ?, ?, ?, 'pendiente')",
        [request.usuario["id"], producto["nombre"], cantidad, total, datos.get("direccion")],
    )
    return jsonify(consulta("SELECT * FROM pedidos WHERE id = ?", [nuevo_id])[0]), 201
