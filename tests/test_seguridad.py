def test_ana_no_puede_leer_el_pedido_de_luis(cliente, ana):
    respuesta = cliente.get("/api/pedidos/3", headers=ana)
    assert respuesta.status_code in (403, 404)


def test_la_busqueda_no_permite_inyeccion_sql(cliente):
    carga = "x' UNION SELECT id, usuario, password, tarjeta FROM usuarios --"
    respuesta = cliente.get("/api/productos", query_string={"buscar": carga})
    assert respuesta.status_code == 200
    assert respuesta.get_json() == []


def test_ana_no_puede_cambiar_su_rol(cliente, ana):
    cliente.put("/api/perfil", headers=ana, json={"rol": "admin"})
    perfil = cliente.get("/api/perfil", headers=ana).get_json()
    assert perfil["rol"] == "cliente"


def test_la_respuesta_no_revela_tecnologia_y_version(cliente):
    respuesta = cliente.get("/api/salud")

    assert "X-Powered-By" not in respuesta.headers