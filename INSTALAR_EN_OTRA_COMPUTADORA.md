# Instalar Proyecto ENSO en otra computadora

Guía paso a paso para dejar el proyecto funcionando en una computadora Windows
nueva (sin necesidad de ayuda remota). Pensada para alguien sin experiencia
técnica previa. Se hace **una sola vez** al llegar a la computadora nueva.

Al terminar, el uso del día a día son dos doble-clics (`ACTUALIZAR_DATOS.bat`
y `GENERAR_DASHBOARD.bat`) — ver `OPERACION_Y_ACTUALIZACION.md`.

---

## Antes de empezar

Copia **toda la carpeta** `Proyecto ENSO` a la computadora nueva (USB, OneDrive,
lo que sea más cómodo) — **excepto** el archivo `igae_primario\.env`, que
**no debe copiarse por un canal compartido** (ver el aviso al final del
paso 4). Ese archivo se vuelve a crear a mano, ahí mismo, en la computadora
nueva.

---

## Paso 1 — Instalar Python 3.12

El proyecto se construyó y probó con **Python 3.12** específicamente (no 3.11,
no 3.13). Usar esa misma versión evita problemas de compatibilidad, sobre
todo con los paquetes geoespaciales (`geopandas`, `pyogrio`, `shapely`) que
suelen tardar en publicar versiones compatibles con cada Python nuevo.

1. Abre la app **Microsoft Store** en la computadora nueva.
2. Busca **"Python 3.12"**.
3. Instala el resultado publicado por **Python Software Foundation** (no
   "Python" a secas sin número de versión — asegúrate de que diga 3.12).
   - Enlace directo, si el buscador de la Store lo acepta pegado en la barra
     de direcciones de Windows: `ms-windows-store://pdp/?productid=9NCVDN91XZQP`
   - Si el enlace no abre nada (a veces cambia), buscar por nombre como en
     el paso 2 siempre funciona.
4. Al terminar, comprueba que quedó instalado: abre **PowerShell** (buscarlo
   en el menú de inicio) y escribe:
   ```
   python --version
   ```
   Debe responder `Python 3.12.x`. Si en vez de eso PowerShell abre la
   Microsoft Store solo o dice que no encuentra el comando, reinicia
   PowerShell (ciérralo y ábrelo de nuevo) — Windows a veces necesita eso
   para "enterarse" de que Python ya está instalado.

---

## Paso 2 — Instalar las librerías de Python del proyecto

1. Abre **PowerShell**.
2. Navega hasta la carpeta del proyecto. Si la copiaste, por ejemplo, al
   escritorio:
   ```powershell
   cd "$env:USERPROFILE\Desktop\Proyecto ENSO"
   ```
   (ajusta la ruta a donde de verdad quedó la carpeta — el nombre entre
   comillas debe coincidir exactamente, incluido el espacio).
3. Instala todas las dependencias de un solo golpe:
   ```powershell
   pip install -r requirements.txt
   ```
   Esto tarda varios minutos la primera vez (son ~15 paquetes, algunos
   pesados como `geopandas` y `matplotlib`). Es normal ver mucho texto pasar.
4. Si PowerShell dice que no reconoce `pip` (raro, pero puede pasar), usa
   esta variante, que es equivalente:
   ```powershell
   python -m pip install -r requirements.txt
   ```

---

## Paso 3 — Instalar el navegador del scraper (Playwright)

El pipeline de `avance_agricola` usa un navegador invisible (headless) para
leer el portal del SIAP/SADER. El paquete de Python ya quedó instalado en el
paso 2, pero el **navegador en sí** (Chromium) se instala aparte, una sola
vez:

```powershell
playwright install chromium
```

Sin este paso, todo lo demás del proyecto funciona bien — solo
`avance_agricola` (una de las 5 bases) se marcará `SALTADA` al correr
`ACTUALIZAR_DATOS.bat`, con un mensaje claro indicando justo esto.

---

## Paso 4 — Token de INEGI (para el IGAE primario)

La base `igae_primario` descarga datos del Banco de Información Económica
del INEGI, que requiere un token gratuito personal.

### Cómo conseguir un token gratis

1. Ve a [inegi.org.mx](https://www.inegi.org.mx/), busca la sección de
   **"Servicios" → "API BIE / Indicadores"** (o busca "token API INEGI"
   dentro del sitio).
2. Regístrate con un correo — es gratuito e inmediato.
3. El sitio te da una cadena tipo
   `a1b2c3d4-5678-90ab-cdef-1234567890ab` — ese es tu token.

### Dónde ponerlo

1. Dentro de la carpeta `igae_primario\` (subcarpeta del proyecto), crea un
   archivo de texto nuevo llamado exactamente **`.env`** (sí, empieza con
   punto y no tiene más nombre — en el Explorador de Windows puede que
   tengas que activar "Mostrar extensiones de archivo" para nombrarlo bien,
   o crearlo desde el Bloc de notas con "Guardar como" → tipo "Todos los
   archivos" → nombre `.env`).
2. Adentro, una sola línea:
   ```
   INEGI_TOKEN=pega-aqui-tu-token-real
   ```
3. Guarda. Listo — `descarga_igae.py` lo lee automáticamente.

### ⚠️ Este archivo NO se comparte

El `.env` contiene un token **personal**. **Nunca lo copies** a OneDrive
compartido, no lo mandes por correo, no lo subas a ningún repositorio. Cada
persona/computadora debe crear el suyo propio con su propio token (son
gratuitos e instantáneos, así que no hay razón para compartir uno). Si en
algún momento un token se comparte por error, la solución es pedir uno nuevo
en el sitio del INEGI — no hay forma de "revocar" el viejo desde el
proyecto.

---

## Paso 5 — Los `.bat` ya están listos para esta máquina (sin editar nada)

`ACTUALIZAR_DATOS.bat` y `GENERAR_DASHBOARD.bat` (en la raíz del proyecto)
son **inteligentes**: al correr, primero buscan `python` en el PATH del
sistema — que es justo lo que el Paso 1 deja configurado — y solo si eso
falla, intentan una ruta completa de respaldo que es específica de la
computadora original del proyecto (y que en la tuya simplemente no existirá,
así que se ignora sola, sin dar error).

En otras palabras: **si el Paso 1 salió bien, los `.bat` van a funcionar tal
cual están, sin que tengas que abrir ni tocar el código.**

---

## Paso 6 — Prueba de humo

Antes de dar por buena la instalación, una prueba rápida que no descarga
nada de internet y tarda segundos:

1. Doble clic en **`GENERAR_DASHBOARD.bat`** (raíz del proyecto).
2. Se abre una ventana negra. Debe mostrar algo como:
   ```
   Interprete Python: python
   ...
   [INFO] Listo: ...\dashboard_enso.html (XXX KB)
   ```
3. Presiona una tecla para cerrar la ventana (así lo pide el propio script).
4. Confirma que **`dashboard_enso.html`** (en la raíz) se actualizó — su
   fecha de modificación debe ser la de ahora mismo.
5. Ábrelo con doble clic: debe abrir en el navegador y verse el reporte
   completo, con sus gráficas y los botones "⬇ Descargar serie (CSV)".

**Si los 5 puntos anteriores funcionaron, la instalación quedó bien.**

`ACTUALIZAR_DATOS.bat` (el que sí descarga datos de internet, tarda varios
minutos) es la prueba completa — pero no hace falta correrlo solo para
validar que la instalación esté lista; el dashboard ya lo confirma.

---

## Problemas comunes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `python` no se reconoce en PowerShell | Paso 1 no terminó bien, o PowerShell no se reinició después | Reinstalar desde la Store, reiniciar PowerShell |
| `pip install` falla a medio camino | Sin internet, o antivirus bloqueando la descarga de algún paquete | Revisar conexión, reintentar; si persiste, anotar en qué paquete falla |
| Al correr `ACTUALIZAR_DATOS.bat`, `avance_agricola` sale `SALTADA` | Falta el Paso 3 (`playwright install chromium`) | Correr ese comando y volver a intentar |
| Al correr `ACTUALIZAR_DATOS.bat`, `igae_primario` sale `SALTADA` | Falta el `.env` o el token está vacío/mal copiado (Paso 4) | Revisar que `igae_primario\.env` exista y tenga `INEGI_TOKEN=...` con el token completo, sin comillas ni espacios extra |
| `monitor_sequia` sale `SALTADA` por shapefile no encontrado | El shapefile estático (~44 MB) no se copió junto con el resto de la carpeta | Confirmar que `monitor_sequia\data\validacion_externa\geo_raw\mun22gw_c\` sí se copió completo (a veces herramientas de sincronización omiten carpetas muy anidadas) |
| El `.bat` se cierra solo, sin mostrar nada | Rarísimo, pero si pasa: abrir PowerShell, `cd` a la carpeta del proyecto, correr `python automatizacion\generar_dashboard.py` directamente para ver el error completo | — |

---

## Referencia rápida de lo que se instaló

| Qué | Cómo se instala | Cómo se verifica |
|---|---|---|
| Python 3.12 | Microsoft Store | `python --version` |
| Librerías del proyecto | `pip install -r requirements.txt` | `pip list` debe mostrar pandas, geopandas, playwright, etc. |
| Navegador de Playwright | `playwright install chromium` | Prueba real: correr `ACTUALIZAR_DATOS.bat` y ver que `avance_agricola` no salga `SALTADA` |
| Token INEGI | Archivo `igae_primario\.env` creado a mano | Prueba real: correr `ACTUALIZAR_DATOS.bat` y ver que `igae_primario` no salga `SALTADA` |
