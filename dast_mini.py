"""Mini-DAST didactico: un escaner dinamico en pocas lineas.

Hace, en pequeno, lo mismo que OWASP ZAP:

  1. DESCUBRIR   Lee openapi.json para saber que rutas existen y ademas prueba rutas
                 tipicas que nadie documento (/api/debug, /.env ...).
  2. PASIVO      Mira respuestas normales: cabeceras que faltan o que cuentan de mas.
  3. ACTIVO      Envia entradas maliciosas y observa como reacciona la aplicacion.
  4. INFORMAR    Lista de alertas con riesgo ALTO, MEDIO o BAJO.

Es una prueba de caja negra: NO lee el codigo. Solo habla HTTP con la aplicacion en
marcha, igual que un atacante.

Uso:
    python app.py                      (en una terminal)
    python dast_mini.py                (en otra; escanea http://127.0.0.1:3000)
    python dast_mini.py http://127.0.0.1:3005

Codigo de salida: 1 si hay alguna alerta de riesgo ALTO, 0 si no.
Uselo solo contra esta API, en su propio equipo.
"""

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ALTO, MEDIO, BAJO = "ALTO", "MEDIO", "BAJO"

# Rutas que un atacante prueba "por si acaso" (ZAP lo llama navegacion forzada).
RUTAS_TIPICAS = [
    "/api/debug", "/debug", "/api/config", "/api/env", "/.env", "/api/admin",
    "/admin", "/api/docs", "/swagger.json", "/api/backup", "/api/test",
]
ERROR_SQL = re.compile(r"sqlite3|SQL syntax|syntax error|unrecognized token|OperationalError", re.I)
TRAZA = re.compile(r"Traceback \(most recent call last\)|site-packages|File \\?\"")
DATOS_SENSIBLES = re.compile(r"password|clave|secret|tarjeta", re.I)
TOKEN_FALSO = "esto-no-es-un-token"


class Escaner:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.alertas = []
        self.peticiones = 0

    # ----------------------------------------------------------------- utilidades
    def pedir(self, metodo, ruta, token=None, crudo=None):
        cabeceras = {}
        datos = None
        if token:
            cabeceras["Authorization"] = f"Bearer {token}"
        if crudo is not None:
            datos = crudo.encode()
            cabeceras["Content-Type"] = "application/json"
        peticion = urllib.request.Request(self.base + ruta, data=datos, headers=cabeceras, method=metodo)
        self.peticiones += 1
        try:
            with urllib.request.urlopen(peticion, timeout=10) as r:
                return r.status, r.read().decode("utf-8", "replace"), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace"), e.headers

    def alerta(self, riesgo, titulo, donde, evidencia):
        self.alertas.append({"riesgo": riesgo, "titulo": titulo, "donde": donde, "evidencia": evidencia})

    # ------------------------------------------------------------------ 1. descubrir
    def operaciones(self):
        """Devuelve (metodo, ruta con el ejemplo en lugar de {id}, parametros de consulta, protegida)."""
        definicion = json.loads(Path(__file__).with_name("openapi.json").read_text(encoding="utf-8"))
        for ruta, metodos in definicion["paths"].items():
            for metodo, operacion in metodos.items():
                parametros = operacion.get("parameters", [])
                for p in parametros:
                    if p["in"] == "path":
                        ruta = ruta.replace("{" + p["name"] + "}", str(p.get("example", 1)))
                consulta = [p["name"] for p in parametros if p["in"] == "query"]
                yield metodo.upper(), ruta, consulta, bool(operacion.get("security"))

    # -------------------------------------------------------------------- 2. pasivo
    def escaneo_pasivo(self):
        _, _, cabeceras = self.pedir("GET", "/api/salud")
        for nombre in ("X-Powered-By", "Server"):
            valor = cabeceras.get(nombre, "")
            if re.search(r"\d", valor):
                self.alerta(BAJO, "Una cabecera revela tecnologia y version", "GET /api/salud",
                            f"{nombre}: {valor}")
        if not cabeceras.get("X-Content-Type-Options"):
            self.alerta(BAJO, "Falta la cabecera X-Content-Type-Options", "GET /api/salud",
                        "La respuesta no incluye X-Content-Type-Options: nosniff")

    # -------------------------------------------------------------------- 3. activo
    def inyeccion_sql(self):
        """Mete una comilla simple en cada parametro. Si la base de datos protesta, hay inyeccion."""
        for metodo, ruta, consulta, _ in self.operaciones():
            vulnerables = []
            for parametro in consulta:
                estado, cuerpo, _ = self.pedir(metodo, f"{ruta}?{parametro}=%27")
                if estado >= 500 and ERROR_SQL.search(cuerpo):
                    vulnerables.append(parametro)
            if vulnerables:
                self.alerta(ALTO, "Inyeccion SQL", f"{metodo} {ruta}",
                            "Con una comilla (') en " + ", ".join(vulnerables)
                            + " la respuesta es 500 y muestra un error de la base de datos")

    def token_no_valido(self):
        """Una ruta protegida debe responder 401 si el token es basura."""
        aceptan = []
        for metodo, ruta, _, protegida in self.operaciones():
            if protegida and metodo == "GET":
                estado, _, _ = self.pedir(metodo, ruta, token=TOKEN_FALSO)
                if 200 <= estado < 300:
                    aceptan.append(f"{ruta} -> {estado}")
        if aceptan:
            self.alerta(ALTO, "Rutas protegidas que aceptan un token no valido",
                        "GET " + ", ".join(aceptan),
                        f"Con 'Authorization: Bearer {TOKEN_FALSO}' deberian responder 401")

    def errores_con_traza(self):
        """Un JSON roto no deberia ensenar las tripas del servidor."""
        estado, cuerpo, _ = self.pedir("POST", "/api/login", crudo='{"usuario": ')
        if TRAZA.search(cuerpo):
            self.alerta(MEDIO, "El error muestra la traza interna del servidor", "POST /api/login",
                        f"Un JSON mal formado devuelve {estado} con rutas de archivos y lineas de codigo")

    def rutas_ocultas(self):
        """Prueba rutas tipicas que no estan en la definicion de la API."""
        documentadas = {ruta for _, ruta, _, _ in self.operaciones()}
        for ruta in RUTAS_TIPICAS:
            if ruta in documentadas:
                continue
            estado, cuerpo, _ = self.pedir("GET", ruta)
            if estado == 200:
                sensibles = sorted({m.lower() for m in DATOS_SENSIBLES.findall(cuerpo)})
                if sensibles:
                    self.alerta(ALTO, "Ruta no documentada que expone datos sensibles", f"GET {ruta}",
                                "Responde 200 sin token y el cuerpo contiene: " + ", ".join(sensibles))
                else:
                    self.alerta(MEDIO, "Ruta no documentada accesible", f"GET {ruta}", "Responde 200")

    # ------------------------------------------------------------------ 4. informar
    def escanear(self):
        self.escaneo_pasivo()
        self.inyeccion_sql()
        self.token_no_valido()
        self.errores_con_traza()
        self.rutas_ocultas()
        orden = {ALTO: 0, MEDIO: 1, BAJO: 2}
        self.alertas.sort(key=lambda a: orden[a["riesgo"]])
        return self.alertas


def imprimir(escaner):
    alertas = escaner.alertas
    print(f"\nMini-DAST contra {escaner.base}  ({escaner.peticiones} peticiones enviadas)\n")
    if not alertas:
        print("  Sin alertas.")
    for a in alertas:
        print(f"  [{a['riesgo']:<5}] {a['titulo']}")
        print(f"          Donde:     {a['donde']}")
        print(f"          Evidencia: {a['evidencia']}")
    cuenta = {r: sum(1 for a in alertas if a["riesgo"] == r) for r in (ALTO, MEDIO, BAJO)}
    print(f"\n  Alertas por riesgo: {cuenta[ALTO]} alto, {cuenta[MEDIO]} medio, {cuenta[BAJO]} bajo.")
    print("  Lo que un escaner generico NO comprueba: de quien es cada pedido, que rol puede")
    print("  borrar usuarios o que campos se pueden modificar. Eso es logica de negocio.\n")
    return cuenta


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000"
    escaner = Escaner(base)
    try:
        escaner.escanear()
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        print(f"\nNo se pudo conectar con {base}. Esta el servidor en marcha?  ({e})\n")
        sys.exit(2)
    cuenta = imprimir(escaner)
    sys.exit(1 if cuenta[ALTO] else 0)


if __name__ == "__main__":
    main()
