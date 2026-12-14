import pytest


@pytest.mark.parametrize(
    ("metodo", "ruta", "datos"),
    [
        ("get", "/api/pedidos", None),
        ("get", "/api/pedidos/1", None),
        ("post", "/api/pedidos", {"producto_id": 1}),
    ],
)
def test_pedidos_requiere_autenticacion(cliente, metodo, ruta, datos):
    respuesta = cliente.open(ruta, method=metodo, json=datos)

    assert respuesta.status_code == 401
    assert respuesta.get_json() == {"error": "Falta el token"}


def test_pedidos_rechaza_un_token_no_valido(cliente):
    respuesta = cliente.get(
        "/api/pedidos",
        headers={"Authorization": "Bearer token-no-valido"},
    )

    assert respuesta.status_code == 401
    assert respuesta.get_json() == {"error": "Token no valido"}


def test_lista_solo_los_pedidos_del_usuario(cliente, ana):
    respuesta = cliente.get("/api/pedidos", headers=ana)

    assert respuesta.status_code == 200
    pedidos = respuesta.get_json()
    assert [pedido["id"] for pedido in pedidos] == [1, 2]
    assert all(pedido["usuario_id"] == 1 for pedido in pedidos)


def test_lista_puede_filtrar_por_estado(cliente, ana):
    respuesta = cliente.get(
        "/api/pedidos",
        headers=ana,
        query_string={"estado": "pendiente"},
    )

    assert respuesta.status_code == 200
    assert [pedido["id"] for pedido in respuesta.get_json()] == [2]


def test_lista_devuelve_lista_vacia_para_un_estado_sin_pedidos(cliente, ana):
    respuesta = cliente.get(
        "/api/pedidos",
        headers=ana,
        query_string={"estado": "enviado"},
    )

    assert respuesta.status_code == 200
    assert respuesta.get_json() == []


def test_detalle_devuelve_un_pedido_del_usuario(cliente, ana):
    respuesta = cliente.get("/api/pedidos/1", headers=ana)

    assert respuesta.status_code == 200
    assert respuesta.get_json() == {
        "id": 1,
        "usuario_id": 1,
        "producto": "Teclado mecanico",
        "cantidad": 1,
        "total": 59.9,
        "direccion": "Calle Mayor 1, Madrid",
        "estado": "entregado",
    }


def test_detalle_no_devuelve_un_pedido_de_otro_usuario(cliente, ana):
    respuesta = cliente.get("/api/pedidos/3", headers=ana)

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Pedido no encontrado"}


def test_detalle_devuelve_404_para_un_pedido_inexistente(cliente, ana):
    respuesta = cliente.get("/api/pedidos/999", headers=ana)

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Pedido no encontrado"}


def test_crea_un_pedido_con_la_cantidad_indicada(cliente, ana):
    respuesta = cliente.post(
        "/api/pedidos",
        headers=ana,
        json={
            "producto_id": 2,
            "cantidad": 2,
            "direccion": "Calle Mayor 1, Madrid",
        },
    )

    assert respuesta.status_code == 201
    assert respuesta.get_json() == {
        "id": 5,
        "usuario_id": 1,
        "producto": "Raton inalambrico",
        "cantidad": 2,
        "total": 49.0,
        "direccion": "Calle Mayor 1, Madrid",
        "estado": "pendiente",
    }


def test_crea_un_pedido_con_cantidad_1_por_defecto(cliente, ana):
    respuesta = cliente.post(
        "/api/pedidos",
        headers=ana,
        json={"producto_id": 1, "direccion": "Avenida de prueba"},
    )

    assert respuesta.status_code == 201
    pedido = respuesta.get_json()
    assert pedido["cantidad"] == 1
    assert pedido["total"] == 59.9


def test_crear_pedido_rechaza_un_producto_inexistente(cliente, ana):
    respuesta = cliente.post(
        "/api/pedidos",
        headers=ana,
        json={"producto_id": 999, "direccion": "Avenida de prueba"},
    )

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Producto no encontrado"}


def test_crear_pedido_rechaza_si_falta_producto_id(cliente, ana):
    respuesta = cliente.post(
        "/api/pedidos",
        headers=ana,
        json={"direccion": "Avenida de prueba"},
    )

    assert respuesta.status_code == 404
    assert respuesta.get_json() == {"error": "Producto no encontrado"}
