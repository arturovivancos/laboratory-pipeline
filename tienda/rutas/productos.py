# Catalogo de productos (publico, no requiere sesion).

from flask import Blueprint, jsonify, request

from ..config import Config
from ..db import consulta

bp = Blueprint("productos", __name__)
# Lista blanca: las unicas columnas por las que se puede ordenar.
ORDENES_PERMITIDOS = ("id", "nombre", "precio", "stock")

@bp.get("/productos")
def listar_productos():
    """Parametros de consulta:
    buscar  texto que debe contener el nombre del producto
    orden   columna por la que se ordena: id, nombre, precio o stock
    limite  numero maximo de productos devueltos
    """
    buscar = request.args.get("buscar", "")
    orden = request.args.get("orden", Config.ORDEN_POR_DEFECTO)
    if orden not in ORDENES_PERMITIDOS:
        return jsonify(error="Orden no valido"), 400
    try:
        limite = int(request.args.get("limite", Config.PRODUCTOS_POR_PAGINA))
    except ValueError:
        return jsonify(error="Limite no valido"), 400

    sql = (
        "SELECT id, nombre, precio, stock FROM productos "
        f"WHERE nombre LIKE ? ORDER BY {orden} LIMIT ?" # nosec B608: orden sale de ORDENES_PERMITIDOS
    ) 
    return jsonify(consulta(sql, [f"%{buscar}%", limite]))


@bp.get("/productos/<id>")
def ver_producto(id):
    filas = consulta("SELECT id, nombre, precio, stock FROM productos WHERE id = ?", [id]) 
    if not filas:
        return jsonify(error="Producto no encontrado"), 404
    return jsonify(filas[0])
