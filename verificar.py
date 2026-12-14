# Verificador del laboratorio TiendaAPI.
# Uso:  python verificar.py                        (comprueba http://127.0.0.1:3000)
#       python verificar.py http://127.0.0.1:3001
# Lanza cada ataque contra la API e indica si el reto sigue VULNERABLE o esta CORREGIDO.
# Reinicie el servidor antes de verificar: asi se restauran los datos de ejemplo.

import base64
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

# Se usa 127.0.0.1 en lugar de localhost: en Windows, localhost prueba antes IPv6 y
# cada peticion tarda un par de segundos mas.
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000").rstrip("/")
BASE = BASE.replace("://localhost", "://127.0.0.1")


class Respuesta:
    def __init__(self, estado, texto, cabeceras):
        self.estado = estado
        self.texto = texto
        self.cabeceras = cabeceras
        try:
            self.json = json.loads(texto)
        except ValueError:
            self.json = None

    def campo(self, nombre):
        return self.json.get(nombre) if isinstance(self.json, dict) else None


def pedir(metodo, ruta, token=None, cuerpo=None, crudo=None):
    cabeceras = {}
    datos = None
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"
    if crudo is not None:
        datos = crudo.encode()
    elif cuerpo is not None:
        datos = json.dumps(cuerpo).encode()
    if datos is not None:
        cabeceras["Content-Type"] = "application/json"
    peticion = urllib.request.Request(BASE + ruta, data=datos, headers=cabeceras, method=metodo)
    try:
        with urllib.request.urlopen(peticion, timeout=10) as r:
            return Respuesta(r.status, r.read().decode("utf-8", "replace"), r.headers)
    except urllib.error.HTTPError as e:
        return Respuesta(e.code, e.read().decode("utf-8", "replace"), e.headers)


def iniciar_sesion(usuario, password):
    r = pedir("POST", "/api/login", cuerpo={"usuario": usuario, "password": password})
    return r.campo("token") if r.estado == 200 else None


def main():
    print(f"\nVerificando {BASE}\n")
    funcionales = []
    retos = []

    # --- Comprobaciones funcionales: la API debe seguir funcionando ------------
    token_ana = iniciar_sesion("ana", "ana123")
    token_luis = iniciar_sesion("luis", "luis123")
    funcionales.append(("Inicio de sesion de ana y luis", bool(token_ana and token_luis)))
    if not token_ana or not token_luis:
        print("No se pudo iniciar sesion con ana/ana123 y luis/luis123.")
        print("Reinicie el servidor (o espere un minuto si hay limite de intentos) y repita.\n")
        sys.exit(2)

    r = pedir("GET", "/api/pedidos/1", token=token_ana)
    funcionales.append(("ana puede ver su pedido 1", r.estado == 200))
    r = pedir("GET", "/api/pedidos", token=token_ana)
    funcionales.append(
        ("ana puede listar sus pedidos", r.estado == 200 and isinstance(r.json, list) and len(r.json) == 2)
    )
    r = pedir("GET", "/api/productos?buscar=Teclado")
    funcionales.append(
        ("La busqueda de productos funciona", r.estado == 200 and isinstance(r.json, list) and len(r.json) == 1)
    )
    r = pedir("GET", "/api/perfil", token=token_ana)
    funcionales.append(("ana puede ver su perfil", r.estado == 200 and r.campo("usuario") == "ana"))
    r = pedir("PUT", "/api/perfil", token=token_ana, cuerpo={"email": "ana.nueva@tienda.test"})
    funcionales.append(
        ("ana puede cambiar su email", r.estado == 200 and r.campo("email") == "ana.nueva@tienda.test")
    )

    r = pedir("GET", "/api/productos?orden=precio&limite=2")
    funcionales.append(
        ("Los parametros orden y limite funcionan",
         r.estado == 200 and isinstance(r.json, list) and len(r.json) == 2
         and r.json[0].get("nombre") == "Raton inalambrico")
    )
    r = pedir("GET", "/api/pedidos?estado=pendiente", token=token_ana)
    funcionales.append(
        ("ana puede filtrar sus pedidos por estado",
         r.estado == 200 and isinstance(r.json, list) and len(r.json) == 1)
    )
    r = pedir("POST", "/api/pedidos", token=token_ana,
              cuerpo={"producto_id": 2, "cantidad": 2, "direccion": "Calle Mayor 1, Madrid"})
    funcionales.append(("ana puede crear un pedido", r.estado == 201 and r.campo("total") == 49.0))
    r = pedir("GET", "/api/salud")
    funcionales.append(("La comprobacion de salud responde", r.estado == 200))

    # --- Reto 1: BOLA -----------------------------------------------------------
    r = pedir("GET", "/api/pedidos/3", token=token_ana)
    retos.append((1, "Pedido de otro cliente (BOLA)", r.estado == 200,
                  f"GET /api/pedidos/3 como ana -> {r.estado}"))

    # --- Reto 2: token falsificable ---------------------------------------------
    token_falso = base64.b64encode(json.dumps({"id": 1, "rol": "admin"}).encode()).decode()
    r = pedir("GET", "/api/admin/usuarios", token=token_falso)
    retos.append((2, "Token falsificado con rol admin", r.estado == 200,
                  f"GET /api/admin/usuarios con token inventado -> {r.estado}"))

    # --- Reto 3: exposicion excesiva de datos -----------------------------------
    r = pedir("GET", "/api/usuarios/2", token=token_ana)
    sensibles = [c for c in ("password", "tarjeta", "email") if isinstance(r.json, dict) and c in r.json]
    retos.append((3, "Datos sensibles en la respuesta", bool(sensibles),
                  f"GET /api/usuarios/2 devuelve: {', '.join(sensibles)}" if sensibles
                  else f"GET /api/usuarios/2 -> {r.estado}, sin campos sensibles"))

    # --- Reto 4: asignacion masiva ----------------------------------------------
    pedir("PUT", "/api/perfil", token=token_luis, cuerpo={"rol": "admin"})
    r = pedir("GET", "/api/perfil", token=token_luis)
    rol_luis = r.campo("rol") or "(sin respuesta)"
    retos.append((4, "Cambio de rol por asignacion masiva", rol_luis == "admin",
                  f'PUT /api/perfil {{"rol":"admin"}} como luis -> rol = {rol_luis}'))

    # --- Reto 5: BFLA ------------------------------------------------------------
    r = pedir("DELETE", "/api/admin/usuarios/4", token=token_ana)
    retos.append((5, "Funcion de administrador sin control de rol (BFLA)", r.estado not in (401, 403),
                  f"DELETE /api/admin/usuarios/4 como ana -> {r.estado}"))

    # --- Reto 6: inyeccion SQL ---------------------------------------------------
    carga = "x' UNION SELECT id, usuario, password, tarjeta FROM usuarios --"
    r = pedir("GET", "/api/productos?buscar=" + urllib.parse.quote(carga))
    filtrados = [f for f in r.json if isinstance(f, dict) and f.get("nombre") in ("ana", "luis", "admin")] \
        if isinstance(r.json, list) else []
    retos.append((6, "Inyeccion SQL en la busqueda", bool(filtrados),
                  f"La busqueda devolvio {len(filtrados)} usuarios con sus contrasenas" if filtrados
                  else f"La carga UNION no devolvio usuarios (estado {r.estado})"))

    # --- Reto 7: falla segura ----------------------------------------------------
    basura = pedir("GET", "/api/pedidos", token="esto-no-es-un-token")
    roto = pedir("POST", "/api/login", crudo='{"usuario": ')
    muestra_traza = bool(re.search(r'Traceback|File \\?"|site-packages|"traza"', roto.texto))
    fallos = []
    if basura.estado != 401:
        fallos.append(f"token invalido aceptado ({basura.estado})")
    if muestra_traza:
        fallos.append("el error muestra la traza interna")
    retos.append((7, "Falla insegura", bool(fallos),
                  "; ".join(fallos) if fallos else "token invalido -> 401 y errores sin traza"))

    # --- Reto 8: superficie de ataque --------------------------------------------
    r = pedir("GET", "/api/debug")
    fallos = []
    if r.estado == 200:
        fallos.append("/api/debug esta publicado")
    if r.cabeceras.get("X-Powered-By"):
        fallos.append("cabecera X-Powered-By presente")
    retos.append((8, "Superficie de ataque innecesaria", bool(fallos),
                  "; ".join(fallos) if fallos else "/api/debug eliminado y sin X-Powered-By"))

    # --- Extras: validacion de los demas parametros -------------------------------
    extras = []
    r = pedir("GET", "/api/productos?orden=columna_inexistente")
    extras.append(("Parametro orden validado con lista blanca", r.estado != 500,
                   f"GET /api/productos?orden=columna_inexistente -> {r.estado}"))
    r = pedir("GET", "/api/productos?limite=-1")
    extras.append(("Parametro limite validado", r.estado == 400,
                   f"GET /api/productos?limite=-1 -> {r.estado}"))
    r = pedir("POST", "/api/pedidos", token=token_ana,
              cuerpo={"producto_id": 3, "cantidad": -5, "direccion": "Calle Mayor 1, Madrid"})
    extras.append(("Cantidad negativa rechazada al crear un pedido", r.estado != 201,
                   f'POST /api/pedidos con "cantidad": -5 -> {r.estado}'
                   + (f", total = {r.campo('total')}" if r.estado == 201 else "")))

    # --- Extra: limite de intentos (va el ultimo para no bloquear lo anterior) ---
    bloqueado = False
    for i in range(12):
        r = pedir("POST", "/api/login", cuerpo={"usuario": "victima", "password": f"x{i}"})
        if r.estado == 429:
            bloqueado = True
            break

    # --- Informe -----------------------------------------------------------------
    print("Funcionamiento normal de la API")
    for nombre, ok in funcionales:
        print(f"  {'[ OK ]' if ok else '[ROTO]'} {nombre}")
    print("\nRetos")
    for numero, titulo, vulnerable, detalle in retos:
        print(f"  {'[VULNERABLE]' if vulnerable else '[CORREGIDO ]'} Reto {numero}: {titulo}")
        print(f"               {detalle}")
    print("\nExtras (no cuentan para el resultado)")
    for titulo, corregido, detalle in extras:
        print(f"  {'[CORREGIDO ]' if corregido else '[PENDIENTE ]'} {titulo}")
        print(f"               {detalle}")
    print(f"  {'[CORREGIDO ]' if bloqueado else '[PENDIENTE ]'} "
          "Limite de intentos de inicio de sesion (12 intentos fallidos seguidos)")

    corregidos = sum(1 for r in retos if not r[2])
    rotos = sum(1 for _, ok in funcionales if not ok)
    print(f"\nResultado: {corregidos} de {len(retos)} retos corregidos.")
    if rotos:
        print(f"Atencion: {rotos} comprobaciones funcionales fallan. Corregir no es romper la API.")
    print("")


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        print(f"\nNo se pudo conectar con {BASE}. Esta el servidor en marcha?")
        print(f"Detalle: {e}\n")
        sys.exit(2)
