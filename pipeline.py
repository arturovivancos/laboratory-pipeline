"""Pipeline local de seguridad de la TiendaAPI.

Hace en su equipo lo mismo que haria un servidor de CI/CD (GitHub Actions, GitLab CI,
Jenkins...): ejecuta las etapas en orden y decide si el cambio PASA o NO PASA.

    1. pruebas    pytest           Pruebas automaticas (TDD)
    2. sast       Bandit           Analisis estatico del codigo fuente
    3. sca        pip-audit        Vulnerabilidades conocidas en las dependencias
    4. secretos   detect-secrets   Credenciales olvidadas en el repositorio
    5. dast       dast_mini.py     Ataques a la aplicacion en marcha

Uso:
    python pipeline.py            ejecuta todas las etapas
    python pipeline.py sast       ejecuta solo una (pruebas, sast, sca, secretos, dast)
    python pipeline.py sast sca   ejecuta varias

Codigo de salida: 0 si todas las etapas pasan, 1 si alguna no pasa. Ese numero es la
"puerta": con un 1, un pipeline real detiene el despliegue.
"""

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PYTHON = sys.executable
PUERTO_DAST = "3999"
TIEMPO_MAXIMO = 180  # segundos por herramienta

# Carpetas que no son codigo del proyecto y que el buscador de secretos debe saltarse.
EXCLUIR_SECRETOS = r"(^|[\\/])(\.venv|venv|\.git|__pycache__|\.pytest_cache)([\\/]|$)"


def ejecutar(argumentos):
    """Lanza una herramienta y devuelve (codigo de salida, salida estandar, salida de error).

    Si la herramienta tarda mas de TIEMPO_MAXIMO segundos se corta: un pipeline nunca
    debe quedarse esperando para siempre (por ejemplo, si no hay conexion a Internet).
    """
    entorno = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    proceso = subprocess.run(
        [PYTHON, *argumentos], cwd=RAIZ, env=entorno, timeout=TIEMPO_MAXIMO,
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proceso.returncode, proceso.stdout, proceso.stderr


def falta_herramienta(error):
    return "No module named" in error


def contar(cantidad, singular, plural):
    return f"{cantidad} {singular if cantidad == 1 else plural}"


AVISO_INSTALAR = "Falta la herramienta. Ejecute: python -m pip install -r requirements-dev.txt"


# --------------------------------------------------------------------------- etapas
def etapa_pruebas():
    codigo, salida, error = ejecutar(["-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"])
    if falta_herramienta(error):
        return False, AVISO_INSTALAR
    print(salida.strip())
    lineas = [linea for linea in salida.strip().splitlines() if linea.strip()]
    resumen = lineas[-1].strip("= ") if lineas else "sin salida"
    return codigo == 0, resumen


def etapa_sast():
    # -ll: informa solo de hallazgos de severidad media o alta.
    codigo, salida, error = ejecutar(["-m", "bandit", "-r", "app.py", "tienda", "-ll", "-f", "json", "-q"])
    if falta_herramienta(error):
        return False, AVISO_INSTALAR
    hallazgos = json.loads(salida)["results"]
    for h in hallazgos:
        archivo = h["filename"].replace("\\", "/").removeprefix("./")
        print(f"  {archivo}:{h['line_number']}  [{h['test_id']}] severidad {h['issue_severity']}")
        print(f"      {h['issue_text']}")
    if not hallazgos:
        return True, "sin hallazgos de severidad media o alta"
    return False, contar(len(hallazgos), "hallazgo", "hallazgos") + " de severidad media o alta"


def etapa_sca():
    codigo, salida, error = ejecutar([
        "-m", "pip_audit", "-r", "requirements-produccion.txt",
        "--no-deps", "--disable-pip", "-f", "json", "--progress-spinner", "off",
    ])
    if falta_herramienta(error):
        return False, AVISO_INSTALAR
    try:
        dependencias = json.loads(salida)["dependencies"]
    except (ValueError, KeyError):
        print(error.strip()[-600:])
        return False, "pip-audit no pudo consultar la base de avisos (hay conexion a Internet?)"
    total = 0
    afectados = 0
    for d in dependencias:
        avisos = sorted({v["id"] for v in d.get("vulns", [])})
        if not avisos:
            continue
        afectados += 1
        total += len(avisos)
        arreglos = sorted({x for v in d["vulns"] for x in v.get("fix_versions", [])},
                          key=lambda version: [int(n) if n.isdigit() else 0 for n in version.split(".")])
        corrige = f"se corrigen todos en {arreglos[-1]}" if arreglos else "sin version corregida"
        print(f"  {d['name']} {d['version']}: {contar(len(avisos), 'aviso', 'avisos')} ({corrige})")
    if total == 0:
        return True, f"{len(dependencias)} paquetes sin vulnerabilidades conocidas"
    return False, f"{contar(total, 'aviso', 'avisos')} en {afectados} de {len(dependencias)} paquetes"


def etapa_secretos():
    codigo, salida, error = ejecutar(
        ["-m", "detect_secrets", "scan", "--all-files", "--exclude-files", EXCLUIR_SECRETOS]
    )
    if falta_herramienta(error):
        return False, AVISO_INSTALAR
    resultados = json.loads(salida)["results"]
    total = 0
    for archivo, hallazgos in sorted(resultados.items()):
        for h in hallazgos:
            total += 1
            print(f"  {archivo.replace(chr(92), '/')}:{h['line_number']}  {h['type']}")
    if total == 0:
        return True, "ningun secreto detectado"
    return False, (contar(total, "posible secreto", "posibles secretos")
                   + " en " + contar(len(resultados), "archivo", "archivos"))


def etapa_dast():
    import dast_mini

    base = f"http://127.0.0.1:{PUERTO_DAST}"
    entorno = {**os.environ, "PORT": PUERTO_DAST}
    servidor = subprocess.Popen([PYTHON, "app.py"], cwd=RAIZ, env=entorno,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not _esperar(base + "/api/salud"):
            return False, "la aplicacion no arranco (ejecute python app.py para ver el error)"
        escaner = dast_mini.Escaner(base)
        escaner.escanear()
        cuenta = dast_mini.imprimir(escaner)
    finally:
        servidor.terminate()
        servidor.wait(timeout=10)
    resumen = f"alertas: {cuenta['ALTO']} de riesgo alto, {cuenta['MEDIO']} medio, {cuenta['BAJO']} bajo"
    if cuenta["ALTO"] == 0:
        resumen += " (medio y bajo avisan, no bloquean)"
    return cuenta["ALTO"] == 0, resumen


def _esperar(url, segundos=20):
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except OSError:
            time.sleep(0.4)
    return False


ETAPAS = {
    "pruebas": ("Pruebas", "pytest", etapa_pruebas),
    "sast": ("SAST", "Bandit", etapa_sast),
    "sca": ("SCA", "pip-audit", etapa_sca),
    "secretos": ("Secretos", "detect-secrets", etapa_secretos),
    "dast": ("DAST", "dast_mini.py", etapa_dast),
}


# ----------------------------------------------------------------------- principal
def main():
    pedidas = [a.lower() for a in sys.argv[1:]] or list(ETAPAS)
    desconocidas = [a for a in pedidas if a not in ETAPAS]
    if desconocidas:
        print(f"Etapa desconocida: {', '.join(desconocidas)}. Etapas: {', '.join(ETAPAS)}")
        sys.exit(2)

    resultados = []
    for clave in pedidas:
        nombre, herramienta, funcion = ETAPAS[clave]
        numero = list(ETAPAS).index(clave) + 1
        print(f"\n{'=' * 72}\n ETAPA {numero} - {nombre} ({herramienta})\n{'=' * 72}")
        inicio = time.time()
        try:
            pasa, resumen = funcion()
        except subprocess.TimeoutExpired:
            pasa, resumen = False, f"la herramienta no respondio en {TIEMPO_MAXIMO} s (revise la conexion)"
        except Exception as e:  # una etapa que revienta no puede contar como "pasa"
            pasa, resumen = False, f"la etapa fallo al ejecutarse: {e}"
        resultados.append((numero, nombre, pasa, resumen, time.time() - inicio))

    print(f"\n{'=' * 72}\n RESUMEN DEL PIPELINE\n{'=' * 72}")
    for numero, nombre, pasa, resumen, segundos in resultados:
        print(f" {'[ PASA  ]' if pasa else '[NO PASA]'} {numero}. {nombre:<9} {resumen}  ({segundos:.0f} s)")
    rojas = sum(1 for r in resultados if not r[2])
    print("-" * 72)
    if rojas:
        print(f" RESULTADO: NO PASA. {rojas} de {len(resultados)} etapas en rojo. Codigo de salida: 1\n")
        sys.exit(1)
    print(f" RESULTADO: PASA. {len(resultados)} de {len(resultados)} etapas en verde. Codigo de salida: 0\n")


if __name__ == "__main__":
    main()
