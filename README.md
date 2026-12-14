# Laboratorio: un pipeline de seguridad para la TiendaAPI

**Duración:** 100 minutos, en parejas. **Requisitos:** Python 3.10 o superior y conexión a Internet.
No hace falta Docker, ni Java, ni ninguna cuenta.

En el laboratorio anterior usted atacó la TiendaAPI a mano y encontró 8 fallos. Hoy va a
conseguir que los encuentre una máquina: montará un **pipeline** que revisa el código en
cinco etapas y decide, sin intervención humana, si un cambio **pasa** o **no pasa**.

> **Regla del laboratorio.** Estas herramientas solo se usan contra esta API, en su
> propio equipo. Escanear o atacar sistemas ajenos sin autorización escrita es ilegal.

## Qué va a construir

```
  código  ->  1. Pruebas  ->  2. SAST  ->  3. SCA  ->  4. Secretos  ->  5. DAST  ->  ¿pasa?
```

| Etapa | Qué revisa | Herramienta del laboratorio | Equivalente habitual en empresa |
| --- | --- | --- | --- |
| 1. Pruebas | Que la API hace lo que debe y **no** hace lo que no debe | pytest | pytest, JUnit, Jest |
| 2. SAST | El código fuente, sin ejecutarlo | Bandit | SonarQube, Semgrep, CodeQL |
| 3. SCA | Las librerías de terceros | pip-audit | Snyk, OWASP Dependency-Check, Dependabot |
| 4. Secretos | Contraseñas y claves olvidadas en el repositorio | detect-secrets | Gitleaks, GitHub secret scanning |
| 5. DAST | La aplicación en marcha, atacándola desde fuera | `dast_mini.py` | OWASP ZAP, Burp Suite |

Las herramientas del laboratorio son gratuitas y se instalan con `pip`. Hacen el mismo
tipo de trabajo que las de la columna derecha; lo que cambia es el tamaño, no la idea.

## Contenido de la carpeta

```
laboratorio-pipeline/
├── app.py, tienda/              La TiendaAPI vulnerable (la misma del laboratorio anterior)
├── verificar.py                 Los 8 ataques del laboratorio anterior, automatizados
├── tests/                       Pruebas automáticas (pytest)
├── requirements.txt             Dependencias de la aplicación
├── requirements-dev.txt         Herramientas del pipeline
├── requirements-produccion.txt  Versiones exactas desplegadas en producción
├── despliegue/produccion.env    Configuración de producción
├── openapi.json                 Definición de la API (la lee el escáner dinámico)
├── dast_mini.py                 Escáner dinámico didáctico
├── pipeline.py                  El pipeline: ejecuta las 5 etapas
├── revision/                    Un cambio propuesto por un compañero (paso 7)
└── .github/workflows/           El mismo pipeline, escrito para GitHub Actions
```

---

## Paso 0. Puesta en marcha y primer pipeline (10 min)

Abra una terminal **dentro de la carpeta `laboratorio-pipeline`** y ejecute:

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt -r requirements-dev.txt
```

- En macOS o Linux la segunda línea es `source .venv/bin/activate`.
- Si `python` no se reconoce en Windows, use `py`.
- Si PowerShell responde que «la ejecución de scripts está deshabilitada», ejecute
  `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y repita la activación.
  Si aun así no puede activar el entorno, sáltese las dos primeras líneas: el
  laboratorio funciona igual instalando sin entorno virtual.

Ahora lance el pipeline completo:

```
python pipeline.py
```

Tarda unos 30 segundos. Al final verá el resumen:

```
 [ PASA  ] 1. Pruebas   8 passed
 [NO PASA] 2. SAST      2 hallazgos de severidad media o alta
 [NO PASA] 3. SCA       30 avisos en 4 de 9 paquetes
 [NO PASA] 4. Secretos  4 posibles secretos en 1 archivo
 [NO PASA] 5. DAST      alertas: 3 de riesgo alto, 1 medio, 3 bajo
 RESULTADO: NO PASA. 4 de 5 etapas en rojo. Codigo de salida: 1
```

**Este es su punto de partida.** Lea la salida completa de cada etapa: en los pasos
siguientes irá poniendo las etapas en verde, una a una.

> **Idea clave.** El pipeline termina con un número, el *código de salida*: 0 significa
> «pasa» y cualquier otro valor, «no pasa». Un servidor de CI/CD solo mira ese número
> para decidir si el cambio sigue adelante. Compruébelo: justo después de ejecutar el
> pipeline, escriba `echo $LASTEXITCODE` (PowerShell) o `echo $?` (macOS/Linux).

✍️ **Hoja de resultados, fila 0.** La inyección SQL aparece en dos etapas distintas.
¿En cuáles? ¿Qué dato le da cada una?

---

## Paso 1. TDD: primero la prueba, luego la corrección (15 min)

**Qué es.** En el desarrollo guiado por pruebas (TDD) se escribe **primero** una prueba
que falla y **después** el código que la hace pasar. El ciclo es *rojo → verde → refactor*.
Aplicado a seguridad: antes de corregir un fallo, escriba la prueba que lo demuestra.

La etapa 1 está en verde, pero eso solo significa que las pruebas que existen pasan.
Abra `tests/test_funcional.py`: ninguna comprueba lo que la API **no debe** permitir.

**1. Rojo.** Cree el archivo `tests/test_seguridad.py` con esta prueba. El pedido 3 es
de `luis`; `ana` no debería poder leerlo (reto 1 del laboratorio anterior):

```python
def test_ana_no_puede_leer_el_pedido_de_luis(cliente, ana):
    respuesta = cliente.get("/api/pedidos/3", headers=ana)
    assert respuesta.status_code in (403, 404)
```

`cliente` y `ana` están definidos en `tests/conftest.py`: no hace falta arrancar el servidor.

```
python -m pytest
```

Resultado esperado: `1 failed, 8 passed`. La prueba falla porque el fallo existe. Bien.

**2. Verde.** Abra `tienda/rutas/pedidos.py`, función `ver_pedido`. La consulta busca el
pedido solo por su `id`. Haga que busque también por su dueño:

```python
    filas = consulta(
        "SELECT * FROM pedidos WHERE id = ? AND usuario_id = ?", [id, request.usuario["id"]]
    )
```

Ejecute de nuevo `python -m pytest`. Resultado esperado: `9 passed`.

**3. Refactor.** El código ya es claro; no hay nada que limpiar. Lo importante es lo
que ha ganado: esa prueba se queda en el pipeline **para siempre**. Si dentro de seis
meses alguien quita el `AND usuario_id = ?`, el pipeline se pondrá en rojo.

✍️ **Fila 1.** ¿Por qué se escribe la prueba antes de corregir y no después?

---

## Paso 2. SAST: analizar el código sin ejecutarlo (20 min)

**Qué es.** El análisis estático de seguridad (SAST) lee el código fuente y busca
patrones peligrosos. No arranca la aplicación. Señala **archivo y línea**.

```
python -m bandit -r app.py tienda
```

Verá dos hallazgos como este:

```
>> Issue: [B608:hardcoded_sql_expressions] Possible SQL injection vector through
   string-based query construction.
   Severity: Medium   Confidence: Low
   CWE: CWE-89
   Location: tienda\rutas\productos.py:22:10
```

Cómo se lee un hallazgo:

| Campo | Significado |
| --- | --- |
| `B608` | Identificador de la regla de Bandit que saltó |
| `Severity` | Gravedad si el fallo es real |
| `Confidence` | Seguridad de la herramienta en que es un fallo real y no una falsa alarma |
| `CWE-89` | Tipo de debilidad en el catálogo CWE (89 = inyección SQL) |
| `Location` | Archivo, línea y columna |

**1. Rojo.** Antes de tocar el código, añada a `tests/test_seguridad.py` las dos pruebas
que demuestran los dos fallos (retos 6 y 4 del laboratorio anterior):

```python
def test_la_busqueda_no_permite_inyeccion_sql(cliente):
    carga = "x' UNION SELECT id, usuario, password, tarjeta FROM usuarios --"
    respuesta = cliente.get("/api/productos", query_string={"buscar": carga})
    assert respuesta.status_code == 200
    assert respuesta.get_json() == []


def test_ana_no_puede_cambiar_su_rol(cliente, ana):
    cliente.put("/api/perfil", headers=ana, json={"rol": "admin"})
    perfil = cliente.get("/api/perfil", headers=ana).get_json()
    assert perfil["rol"] == "cliente"
```

`python -m pytest` → `2 failed, 9 passed`.

**2. Verde, primer hallazgo.** En `tienda/rutas/productos.py`, añada la lista blanca
debajo de la línea `bp = Blueprint(...)`:

```python
# Lista blanca: las unicas columnas por las que se puede ordenar.
ORDENES_PERMITIDOS = ("id", "nombre", "precio", "stock")
```

y sustituya, dentro de `listar_productos`, desde `buscar = ...` hasta el `return` por:

```python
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
        f"WHERE nombre LIKE ? ORDER BY {orden} LIMIT ?"
    )
    return jsonify(consulta(sql, [f"%{buscar}%", limite]))
```

Los datos del usuario (`buscar`, `limite`) viajan ahora como parámetros (`?`): la base
de datos los trata como datos, nunca como SQL.

**3. Verde, segundo hallazgo.** En `tienda/rutas/usuarios.py`, función `cambiar_perfil`,
sustituya el bucle `for campo, valor in datos.items(): ...` (dos líneas) por:

```python
    if "email" not in datos:
        return jsonify(error="Falta el campo email"), 400
    ejecutar("UPDATE usuarios SET email = ? WHERE id = ?", [datos["email"], request.usuario["id"]])
```

`python -m pytest` → `11 passed`.

**4. Vuelva a pasar Bandit.** `python -m bandit -r app.py tienda`. Queda **un** hallazgo,
en la consulta que acaba de escribir en `productos.py`. ¿Es un fallo real?

No. `orden` ya no es un texto libre: solo puede ser uno de los cuatro valores de la lista
blanca. Bandit no puede saberlo; solo ve una variable dentro de un texto SQL. Esto es un
**falso positivo**. No se ignora en silencio: se marca en el código, con el motivo, para
que quien revise lo vea. Añada el comentario al final de la línea del `f"..."`:

```python
        f"WHERE nombre LIKE ? ORDER BY {orden} LIMIT ?"  # nosec B608: orden sale de ORDENES_PERMITIDOS
```

Compruebe la etapa completa: `python pipeline.py sast` → `PASA`.

✍️ **Fila 2.** Bandit no ha dicho nada de `CLAVE_INTERNA = "tienda-clave-interna-2026"`
(en `tienda/config.py`) ni del pedido ajeno que corrigió en el paso 1. ¿Por qué?

---

## Paso 3. SCA: las librerías de terceros (10 min)

**Qué es.** El análisis de composición de software (SCA) compara la lista de librerías
del proyecto con las bases de datos públicas de vulnerabilidades (CVE). No mira su
código: mira el de los demás.

Usted instaló hoy las versiones más recientes. Pero lo que importa es lo que corre en
producción, y eso está en `requirements-produccion.txt`: versiones fijadas hace tiempo.

```
python -m pip_audit -r requirements-produccion.txt --no-deps --disable-pip
```

Verá una tabla con el paquete, su versión, el identificador del aviso y la columna
**Fix Versions**: la versión que lo corrige. El pipeline lo resume así:

```
  flask 3.0.0: 1 aviso (se corrigen todos en 3.1.3)
  pyjwt 2.8.0: 15 avisos (se corrigen todos en 2.15.0)
  werkzeug 3.0.0: 9 avisos (se corrigen todos en 3.1.9)
  jinja2 3.1.2: 5 avisos (se corrigen todos en 3.1.6)
```

Fíjese: `werkzeug` y `jinja2` no están en `requirements.txt`. Las trae Flask. Son
**dependencias transitivas** y sus vulnerabilidades le afectan igual.

**Corrija.** Sustituya las nueve líneas de versiones de `requirements-produccion.txt` por
un conjunto actualizado y probado:

```
Flask==3.1.3
PyJWT==2.15.1
bcrypt==5.0.0
Werkzeug==3.1.9
Jinja2==3.1.6
itsdangerous==2.2.0
click==8.5.1
blinker==1.9.0
MarkupSafe==3.0.4
```

Compruebe: `python pipeline.py sca` → `PASA`.

> En un proyecto real estas versiones no se escriben a mano: se actualiza, se pasan las
> pruebas (¡por eso van primero!) y se genera el archivo con `python -m pip freeze`.
> Si hoy aparece algún aviso nuevo, no es un error del laboratorio: se publican avisos
> todas las semanas. Suba ese paquete a la versión que indique **Fix Versions**.

✍️ **Fila 3.** El código de la TiendaAPI no ha cambiado en este paso y aun así la etapa
pasó de rojo a verde. ¿Qué le dice eso sobre cada cuánto hay que ejecutar el SCA?

---

## Paso 4. Secretos en el repositorio (10 min)

**Qué es.** Un secreto es cualquier dato que da acceso: contraseñas, claves de API,
tokens, claves de firma. Un buscador de secretos recorre los archivos buscando palabras
delatoras (`password`, `secret`, `token`...), formatos conocidos y cadenas con aspecto
aleatorio.

```
python pipeline.py secretos
```

```
  despliegue/produccion.env:7  Basic Auth Credentials
  despliegue/produccion.env:8  Hex High Entropy String
  despliegue/produccion.env:8  Secret Keyword
  despliegue/produccion.env:9  Secret Keyword
```

Abra `despliegue/produccion.env`. Alguien subió al repositorio la contraseña de la base
de datos, la clave que firma los tokens y la contraseña del correo.

**Corrija, en este orden:**

1. **Rotar.** En un caso real, lo primero es cambiar las tres credenciales en los
   sistemas afectados. Borrar el archivo no basta: sigue en el historial de git y en
   cada copia del repositorio. *Un secreto publicado es un secreto quemado.*
   (Aquí son inventadas: basta con que lo anote en la hoja de resultados.)
2. **Borrar** el archivo `despliegue/produccion.env`.
3. **Evitar que vuelva.** Añada una línea `*.env` al archivo `.gitignore`.
4. **Dejar una plantilla sin valores.** Cree `despliegue/produccion.env.ejemplo`:

   ```
   DATABASE_URL=
   JWT_SECRET=
   SMTP_PASSWORD=
   ```

¿Dónde viven entonces los valores reales? En el **gestor de secretos** del pipeline.
Se guardan cifrados, fuera del código, y el pipeline los entrega a la aplicación como
variables de entorno solo en el momento de usarlos. Lo verá en el paso 6.

Compruebe: `python pipeline.py secretos` → `PASA`.

✍️ **Fila 4.** La herramienta no ha detectado `CLAVE_INTERNA = "tienda-clave-interna-2026"`
en `tienda/config.py`, que también es un secreto escrito en el código. ¿Por qué cree
que se le ha escapado? ¿Quién lo habría visto?

---

## Paso 5. DAST: atacar la aplicación en marcha (15 min)

**Qué es.** El análisis dinámico (DAST) no lee el código: arranca la aplicación y la
ataca desde fuera, por HTTP, como haría un atacante. La herramienta más conocida es
**OWASP ZAP**. Aquí usará `dast_mini.py`, un escáner didáctico que sigue los mismos
cuatro pasos que ZAP: descubrir rutas, escaneo pasivo, escaneo activo e informe.

Necesita **dos terminales** (active el entorno virtual en las dos).

Terminal 1:

```
python app.py
```

Terminal 2:

```
python dast_mini.py
```

Verá 2 alertas de riesgo alto, 1 de riesgo medio y 3 de riesgo bajo. En el paso 0 había
3 altas: falta la inyección SQL, porque ya la corrigió en el paso 2. **Dos herramientas
vieron el mismo fallo desde lados distintos:** el SAST señaló la línea de código; el
DAST, la URL y el parámetro.

Abra `dast_mini.py` y localice las funciones `inyeccion_sql` y `rutas_ocultas`. Son
cortas: lea cómo decide el escáner que hay un fallo.

**Corrija las dos alertas altas:**

1. *Rutas protegidas que aceptan un token no válido.* En `tienda/auth.py`, dentro del
   `except Exception:`, sustituya la línea `request.usuario = {"id": 0, "rol": "invitado"}` por:

   ```python
            return jsonify(error="Token no valido"), 401
   ```

2. *Ruta no documentada que expone datos sensibles.* En `tienda/rutas/utilidades.py`,
   borre la función `debug` completa, con su línea `@bp.get("/debug")`.

Reinicie el servidor (Ctrl+C en la terminal 1 y `python app.py` otra vez) y repita
`python dast_mini.py`. Resultado esperado: 0 de riesgo alto. Detenga el servidor.

Las alertas de riesgo medio y bajo siguen ahí: en este pipeline **avisan, pero no
bloquean**. Es una decisión del equipo, no de la herramienta.

✍️ **Fila 5.** Lea las dos últimas líneas del informe. ¿Qué tres cosas dice el escáner
que **no** comprueba? ¿A qué retos del laboratorio anterior corresponden?

---

## Paso 6. El pipeline completo y su versión real (10 min)

```
python pipeline.py
```

```
 [ PASA  ] 1. Pruebas   11 passed
 [ PASA  ] 2. SAST      sin hallazgos de severidad media o alta
 [ PASA  ] 3. SCA       9 paquetes sin vulnerabilidades conocidas
 [ PASA  ] 4. Secretos  ningun secreto detectado
 [ PASA  ] 5. DAST      alertas: 0 de riesgo alto, 1 medio, 3 bajo (medio y bajo avisan, no bloquean)
 RESULTADO: PASA. 5 de 5 etapas en verde. Codigo de salida: 0
```

Hasta aquí lo ha lanzado usted a mano. En un equipo real lo lanza un servidor, solo,
cada vez que alguien sube código. Abra `.github/workflows/seguridad.yml`: es este mismo
pipeline escrito para GitHub Actions. Localice en el archivo:

| Busque | Qué significa |
| --- | --- |
| `on:` | Cuándo se ejecuta: en cada `push` y en cada `pull_request` |
| `jobs:` | Las etapas. Cada una arranca en una máquina limpia |
| `run: python pipeline.py sast` | El mismo comando que usted ejecutó |
| `needs: pruebas` | Esta etapa espera a que termine otra |
| `continue-on-error: true` | Esta etapa avisa, pero no bloquea |
| `${{ secrets.SONAR_TOKEN }}` | Un secreto: en el archivo está su **nombre**, nunca su valor |
| `permissions: contents: read` | Privilegio mínimo: el pipeline solo puede leer el repositorio |

✍️ **Fila 6.** En el archivo hay una etapa con OWASP ZAP y dos comentadas (SonarQube
Cloud y Snyk). ¿Qué necesitan estas dos últimas que no necesita Bandit? ¿Dónde se guarda?

---

## Paso 7. Code review: lo que las herramientas no ven (10 min)

**Qué es.** En la revisión de código, otra persona lee el cambio antes de aceptarlo.
Se hace sobre un *pull request*: la propuesta de incorporar un cambio a la rama principal.

Un compañero propone añadir cupones de descuento. Abra `revision/cambio_propuesto.diff`
(las líneas con `+` son código nuevo) y revíselo con esta lista:

- [ ] ¿Quién puede llamar a esta ruta? ¿Comprueba la identidad y el permiso?
- [ ] ¿De quién es el dato que se modifica? ¿Se comprueba?
- [ ] ¿Algún dato que llega en la petición termina dentro de un texto SQL?
- [ ] ¿En qué datos de la petición confía el código? ¿Debería?
- [ ] ¿Qué ocurre cuando algo falla? ¿Falla de forma segura?
- [ ] ¿Hay contraseñas o claves escritas en el código?
- [ ] ¿Se escribe información sensible en los registros (logs)?
- [ ] ¿El cambio trae pruebas?

Encuentre **al menos cinco problemas**. Para cada uno, escriba el comentario que le
dejaría a su compañero: qué línea, qué puede pasar y qué propone.

✍️ **Fila 7.** De los problemas que ha encontrado, ¿cuáles habría detectado también el
pipeline y cuáles solo una persona?

---

## Cierre. Pipeline en verde no significa aplicación segura (5 min)

Su pipeline está en verde. Compruebe ahora con los 8 ataques del laboratorio anterior.

Terminal 1: `python app.py` · Terminal 2: `python verificar.py`

```
Resultado: 3 de 8 retos corregidos.
```

Cinco siguen abiertos con el pipeline en verde. Ninguna herramienta avisó de que
cualquiera puede fabricarse un token de administrador (reto 2) ni de que una clienta
puede borrar usuarios (reto 5).

✍️ **Fila 8.** Para cada reto que sigue abierto, ¿qué habría que añadir al pipeline para
que lo detecte? (Pista: mire qué hizo en el paso 1.)

---

## Hoja de resultados

Complete una fila por paso y entréguela al terminar.

| Fila | Paso | Qué encontró la herramienta | Cómo lo corrigió | Respuesta a la pregunta ✍️ |
| --- | --- | --- | --- | --- |
| 0 | Primer pipeline | | — | |
| 1 | TDD | | | |
| 2 | SAST | | | |
| 3 | SCA | | | |
| 4 | Secretos | | | |
| 5 | DAST | | | |
| 6 | Pipeline | — | — | |
| 7 | Code review | | — | |
| 8 | Cierre | | — | |

---

## Si le sobra tiempo

**A. Cierre los retos abiertos con TDD.** Escriba la prueba y luego la corrección:

| Reto | Prueba que falta | Dónde se corrige |
| --- | --- | --- |
| 5 | `ana` recibe 403 al hacer `DELETE /api/admin/usuarios/4` | `tienda/rutas/admin.py` |
| 3 | `GET /api/usuarios/2` no devuelve `password`, `tarjeta` ni `email` | `tienda/rutas/usuarios.py` |
| 7 | Un JSON mal formado no devuelve la traza | `tienda/errores.py` |
| 2 | Un token fabricado a mano responde 401 | `tienda/auth.py` (firmar el token con PyJWT) |

**B. Ejecute el pipeline en GitHub Actions** (necesita una cuenta gratuita de GitHub y git):

1. Cree un repositorio **nuevo y vacío** en GitHub.
2. Dentro de `laboratorio-pipeline`: `git init`, `git add .`, `git commit -m "Pipeline de seguridad"`.
3. `git branch -M main`, `git remote add origin <URL de su repositorio>`, `git push -u origin main`.
4. En GitHub, abra la pestaña **Actions**: verá las etapas ejecutándose.

**C. Pruebe las herramientas del temario:**

- **SonarQube Cloud** (sonarcloud.io): inicie sesión con GitHub, importe su repositorio y
  active el análisis automático. Verá sus hallazgos clasificados y su *quality gate*.
- **OWASP ZAP** (zaproxy.org): necesita Java 17 o superior. Con la API en marcha, use
  *Import > OpenAPI definition* con `openapi.json` y lance *Active Scan*.
