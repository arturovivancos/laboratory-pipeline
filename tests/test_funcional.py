"""Pruebas funcionales: comprueban que la API hace lo que promete.

Estas pruebas ya pasan. Son la red de seguridad: si al corregir un fallo rompe algo
que funcionaba, una de estas pruebas se pondra en rojo.

Ejecutar:  python -m pytest
"""


def test_la_api_responde(cliente):
    respuesta = cliente.get("/api/salud")
    assert respuesta.status_code == 200
    assert respuesta.get_json()["estado"] == "ok"


def test_login_correcto_devuelve_un_token(cliente):
    respuesta = cliente.post("/api/login", json={"usuario": "ana", "password": "ana123"})
    assert respuesta.status_code == 200
    assert respuesta.get_json()["token"]


def test_login_con_clave_incorrecta_responde_401(cliente):
    respuesta = cliente.post("/api/login", json={"usuario": "ana", "password": "otra"})
    assert respuesta.status_code == 401


def test_la_busqueda_de_productos_funciona(cliente):
    respuesta = cliente.get("/api/productos?buscar=Teclado")
    productos = respuesta.get_json()
    assert respuesta.status_code == 200
    assert len(productos) == 1
    assert productos[0]["nombre"] == "Teclado mecanico"


def test_el_catalogo_se_puede_ordenar_y_limitar(cliente):
    respuesta = cliente.get("/api/productos?orden=precio&limite=2")
    productos = respuesta.get_json()
    assert respuesta.status_code == 200
    assert [p["nombre"] for p in productos] == ["Raton inalambrico", "Auriculares USB"]


def test_ana_ve_su_propio_pedido(cliente, ana):
    respuesta = cliente.get("/api/pedidos/1", headers=ana)
    assert respuesta.status_code == 200
    assert respuesta.get_json()["producto"] == "Teclado mecanico"


def test_ana_puede_cambiar_su_email(cliente, ana):
    respuesta = cliente.put("/api/perfil", headers=ana, json={"email": "ana.nueva@tienda.test"})
    assert respuesta.status_code == 200
    assert respuesta.get_json()["email"] == "ana.nueva@tienda.test"


def test_ana_puede_crear_un_pedido(cliente, ana):
    pedido = {"producto_id": 2, "cantidad": 2, "direccion": "Calle Mayor 1, Madrid"}
    respuesta = cliente.post("/api/pedidos", headers=ana, json=pedido)
    assert respuesta.status_code == 201
    assert respuesta.get_json()["total"] == 49.0
