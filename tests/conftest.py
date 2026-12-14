"""Piezas compartidas por todas las pruebas.

Las pruebas usan el cliente de pruebas de Flask: NO hace falta arrancar el servidor.
Cada prueba recibe una aplicacion nueva, con la base de datos recien creada, asi que
lo que hace una prueba no afecta a la siguiente.
"""

import pytest

from tienda import crear_app


@pytest.fixture
def cliente():
    """Cliente HTTP de pruebas: cliente.get("/api/..."), cliente.post(...), etc."""
    return crear_app().test_client()


def _iniciar_sesion(cliente, usuario, password):
    respuesta = cliente.post("/api/login", json={"usuario": usuario, "password": password})
    assert respuesta.status_code == 200, f"No se pudo iniciar sesion como {usuario}"
    return {"Authorization": "Bearer " + respuesta.get_json()["token"]}


@pytest.fixture
def ana(cliente):
    """Cabeceras con el token de ana (clienta, id 1). Uso: cliente.get(ruta, headers=ana)"""
    return _iniciar_sesion(cliente, "ana", "ana123")


@pytest.fixture
def luis(cliente):
    """Cabeceras con el token de luis (cliente, id 2)."""
    return _iniciar_sesion(cliente, "luis", "luis123")
