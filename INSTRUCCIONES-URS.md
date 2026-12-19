# Cómo se actualizan los URs del panel

La página de URs es `docs/urs.html` y sus datos `docs/urs-datos.json`. Los datos no los
produce el escáner: se leen del editor de Waze con el navegador y se suben a mano por la
ruta de subida de GitHub. Toda la corrida toma unos cuatro minutos.

Para pedirlo basta con decir «actualiza los URs». Lo único que hace falta del lado tuyo es
que en el Chrome donde vive la extensión estén vivas dos sesiones: la del WME y la de
GitHub (la cuenta `velezsan`). Si la de GitHub se cae, la página de subida dice «Uploads
are disabled» y hay que volver a firmar; es lo único que no se puede hacer por ti.

Este archivo existe para que cualquier sesión nueva pueda repetir el proceso sin volver a
investigarlo, porque la mitad del trabajo fue entender la API del editor.

## Reglas que no se rompen

Del editor **solo se lee**. Nunca se llama `setReadMapUpdateRequest`, ni se responde ni se
cierra un UR: eso lo sigues haciendo tú. Tampoco se le da clic a un renglón de la lista del
editor, porque con eso el WME marca el UR como leído.

El `git push` a `velezsan/panel-velezss-waze` está bloqueado (el proxy responde 403), así
que todo se publica por el navegador. Los commits locales son nada más una copia de
trabajo.

**Nada de archivos nuestros dentro de `docs/data/`.** El escáner publica con
`git add -A docs/data`, y como el runner no tiene esos archivos en su copia, los ve como
borrados y los quita en su siguiente publicación. Así desapareció `docs/data/urs.json` el 12
de octubre. Por eso los datos viven en `docs/urs-datos.json`, fuera de esa carpeta.

## 1. Capturar el filtro

Se abre el editor en `https://www.waze.com/es-419/editor?env=row&lat=19.4326&lon=-99.1332&zoomLevel=16&tab=issue_tracker`,
se instala un hook de `fetch` que guarde el cuerpo de las llamadas a
`/row-Descartes/grpc/com.waze.mapeditor.web.api.MapEditorWebServer/searchMapUpdateRequests`,
se elige el filtro guardado en el desplegable y se pica refrescar. El cuerpo que no trae
bbox (unos 80 a 90 caracteres en base64) es la base de todas las peticiones.

Los filtros guardados que se usan son **TodoMX** para los abiertos y **TodoMX (Con
Cerrados)** cuando además se quieren los reportes de los champs.

## 2. Barrer el país

Las incidencias ya no viven en el JSON viejo: los URs, los MP y los MS se movieron a gRPC y
solo los PUR siguen en `Issues/Search/List`. El transporte es gRPC-web-text: el cuerpo va en
base64 y la respuesta vuelve en binario, así que se lee con `arrayBuffer`, no con `text`.
Las cabeceras son `content-type: application/grpc-web-text`, `x-grpc-web: 1` y
`x-user-agent: grpc-web-javascript/0.1`, y cada trama lleva un byte de bandera y cuatro de
largo.

En la petición, el campo 1 es el filtro, el 2 el límite (el servidor topa en **500** aunque
se le pida más), el 3 el offset (**lo ignora**, por eso no sirve paginar) y el 5 el orden.
Dentro del filtro, `1.1.1` y `1.1.2` son las esquinas del bbox como `{101: lon×1e6,
102: lat×1e6}` —varint con signo, los negativos en complemento a dos—, `1.1.5` es el país
(México es **145**) y `1.2` el filtro de URs: si trae `1.2.5` con valor 1 son solo abiertos,
y si no viene trae abiertos y cerrados.

Como el offset no sirve, la cobertura se hace por mosaico: celdas de 2° sobre longitud −118
a −86 y latitud 14 a 33, y la celda que devuelva 500 se parte en cuatro y se vuelve a pedir.
Con cuatro peticiones en paralelo son unos 15 segundos y 160 peticiones para los abiertos
(cerca de mil URs), y unos 50 segundos y 280 peticiones para abiertos más cerrados (cerca de
veinte mil, que es el histórico de unos ocho meses).

De cada registro se usan: el campo 1 (id), el 2.2 (el punto, dos dobles con longitud y
latitud), el 4 (tipo), el **6 (1 si está abierto, 2 si está cerrado)**, el 8 (quien reportó,
con id y usuario), el 9 (último editor), el 10 y el 11 (creado y actualizado, en segundos) y
el 20, que trae país, estado y ciudad ya resueltos por Waze.

Los tipos van corridos cinco lugares contra la numeración de i18n: 1 giro incorrecto,
2 dirección incorrecta, 3 ruta incorrecta, 4 falta rotonda, 5 error general, 6 giro no
permitido, 7 cruce incorrecto, 8 puente faltante, 9 sentido de conducción incorrecto,
10 falta salida y 11 falta calle.

## 3. Las descripciones

La lista no trae la descripción: hay que pedir cada UR aparte con `getMapUpdateRequest`,
mandando `{1: id, 2: máscara}` donde la máscara es un repetido de cadenas con `id` y
`comments`. En la respuesta cada campo 17 es un comentario con usuario, fecha y texto, y la
descripción es el del `Reporter`. Con seis en paralelo, mil cien URs salen en un minuto.
Conviene pedirla solo para lo que se va a publicar, y vale saber que apenas una quinta parte
trae texto: el resto nunca contestó la pregunta del Map_Team.

## 4. Los reportes de los champs

La lista de local champs sale de `docs/data/champs.json`, de la llave `totales`, y se cruza
contra el usuario de quien reportó sin distinguir mayúsculas. Esa vista va con los cerrados
incluidos y lleva una columna extra que vale 1 si el UR sigue abierto.

## 5. Publicar

El JSON lo arma la página de Waze, así que hay que cruzarlo a GitHub. Lo único que cruza
orígenes sin pedirte nada es **`postMessage`**: el portapapeles y Ctrl+V no sirven porque
las pestañas de la sesión están en segundo plano. Desde la pestaña del WME, un botón
inyectado abre `window.open('https://github.com/velezsan/panel-velezss-waze/upload/main/docs','svsgh')`
—el clic sintético cuenta como activación de usuario—, se inyecta un
`addEventListener('message', …)` en esa pestaña y se manda el texto con
`postMessage({svs:1, txt:JSON}, 'https://github.com')`.

La página HTML va al revés, de la máquina al navegador, y ahí sale mucho más barato mandar
un parche que el archivo entero: se calculan operaciones de líneas con
`difflib.SequenceMatcher` contra `git show HEAD:docs/urs.html`, se pasan como JSON en dos
trozos de unos 2,500 caracteres, se baja el archivo publicado desde
`raw.githubusercontent.com` (ese sí manda CORS) y se aplican. **Siempre se verifica con
SHA-256** que el viejo era el esperado y que el nuevo coincide con la copia local antes de
subir nada.

La subida es en `/upload/main/<carpeta>`: se arma un `File`, se suelta sobre el elemento
`file-attachment` con `DataTransfer` y los eventos `dragenter`, `dragover` y `drop`, se
escribe el mensaje en `#commit-summary-input` usando el setter nativo de `value` más un
evento `input`, y se pica el último botón «Commit changes» que esté habilitado. Se pueden
soltar varios archivos para que vayan en un mismo commit.

## 6. Comprobar

GitHub Pages tarda cerca de un minuto en reconstruir. Después se abre la página publicada y
se leen las tarjetas y la tabla con JavaScript, porque una captura no alcanza para
verificar. El commit se confirma en
`https://api.github.com/repos/velezsan/panel-velezss-waze/commits`. Al final se deja el
commit local, sin push, y un resumen con los números del día: abiertos, cuántos no ha
contestado nadie, cuántos están por cerrarse solos a los 30 días, cuántos traen descripción
y cuántos reportaron los champs.

## 7. Los reportes de los champs se acumulan

Waze solo deja ver unos treinta días hacia atrás, así que un reporte viejo desaparece de la
lectura aunque haya existido. Para que no se pierdan, antes de subir el archivo se mezcla lo
nuevo con lo que ya estaba publicado: se bajan las versiones anteriores de
`docs/urs-datos.json` (y su gemelo de NA) desde `raw.githubusercontent.com` usando los SHA
de los commits que tocaron ese archivo —la lista sale de
`https://api.github.com/repos/velezsan/panel-velezss-waze/commits?path=docs/urs-datos.json`—
y se agregan los reportes de champs que ya no vienen en la lectura de hoy.

Al mezclar hay que volver a indexar: cada fila guarda posiciones dentro de `editores`,
`reporteros`, `estados` y `ciudades`, y esos arreglos cambian de una corrida a otra, así que
el nombre se resuelve con los arreglos del archivo viejo y se vuelve a dar de alta en los del
nuevo. A un reporte recuperado se le pone la bandera de abierto en 0, porque si ya no aparece
en la lectura es que está cerrado. El archivo lleva `champsAcumulados: true` para dejar claro
que esa lista no es solo la ventana de hoy.

## 8. Los URs que cierran los champs

En la misma lectura vienen los URs cerrados, y cada uno trae a su último editor. Con eso se cuenta cuántos cerró cada Local Champ, que es la columna nueva de la página de champs.

Waze solo devuelve los cerrados de los últimos 30 días, así que el conteo se acumula igual que los reportes: antes de subir, se leen del archivo publicado los ids que ya estaban contados y se les unen los de hoy. Así la cuenta crece corrida tras corrida en vez de reiniciarse cada mes.

En el JSON van tres campos:

- `cerradosChamps`: por cada champ, la lista de ids de URs cerrados que ya se le contaron (la unión de todas las corridas).
- `cerradosPorChamp`: el número, que es el largo de esa lista. Es lo que lee la página.
- `cerradosDesde`: la fecha de la primera corrida que empezó a contar, para que la página pueda decir desde cuándo.

Dos advertencias que conviene repetir cuando se presente el dato: es el **último editor** del UR, no necesariamente quien lo cerró (si alguien comenta después, el crédito se le va a ese), y de los cerrados viejos nunca vamos a saber nada, porque ya no vienen en la lectura.

## 9. El código ya está guardado

Para no reconstruirlo en cada sesión, los tres bloques de JavaScript que hacen todo (capturar el filtro, barrer los dos servidores y armar los archivos) están en `urs-cosecha.js`, en la raíz del repo. Se pegan tal cual con la herramienta de JavaScript del navegador.

Lo que cambió el 20 de noviembre de 2026 y hay que respetar:

- **Una petición a la vez, con pausa de 350 ms.** Nada de ráfagas en paralelo: son 288 peticiones en ROW y 160 en NA, unos cinco minutos y medio en total.
- **La descripción ya viene en la lista**, en el campo 7 del registro, con un prefijo en mayúsculas (`GENERAL_MAP_UPDATE: …`) que se le quita. Ya no hace falta pedir cada UR por separado como dice la sección 3.
- **Waze deja ver 40 días de cerrados, no 30.** La columna «URs cerrados (40 d)» de la página de champs muestra exactamente esa ventana (`cerradosPorChamp`); el histórico sigue acumulándose aparte en `cerradosAcumulados` y en `urs-cerrados-champs.json`.
- **`window.name` no sobrevive** al pasar de waze.com a github.com (sí de velezsan.github.io a github.com). Para cruzar los datos se usa el botón inyectado con clic real y `postMessage`, como dice la sección 5.
- **`generado` va en segundos**, nunca como texto ISO.
- Para enviar el formulario de subida de GitHub sirve `boton.form.requestSubmit(boton)`; el clic por coordenadas dejó de ser confiable.

Lo aprendido el 23 de noviembre de 2026:

- **El WME no deja bajar `urs-cosecha.js` desde raw.githubusercontent.com** (su política de seguridad bloquea ese `fetch`), así que los bloques 1 y 2 se pegan a mano en la herramienta de JavaScript. El bloque 3 también se pega, porque GitHub no permite `eval`.
- **La pestaña de GitHub se abre hasta que la lectura terminó** (`window.H.fase === 'listo'`). Si se abre antes y se queda cinco minutos en segundo plano, Chrome la recarga y se pierden el receptor y la liga con el WME. Los datos no se pierden: siguen en `window.H` de la pestaña del WME, y basta volver a inyectar el botón, abrirla de nuevo y mandar todo enseguida.

Lo que cambió el 4 de diciembre de 2026:

- **Hay un tercer archivo por panel: `urs-cerrados.json`.** Es la lista de URs cerrados de cada editor (id, ubicación, estado y día), que `BUILD` devuelve en `cerr`. La página de Editores la pide cuando alguien da clic en el número de «URs cerrados» de un editor y arma con ella los enlaces al WME. Se sube junto con los otros dos, en el mismo commit de cada panel.
- **Si Waze contesta 429, hay que parar.** Pasó ese día leyendo places sin sesión desde el otro navegador: con una petición cada 4 segundos volvió a cortar a la sexta. No se insiste ni se cambia de navegador para brincarlo; se espera y se sigue después.

Lo que cambió el 7 de diciembre de 2026:

- **También se leen los PURs.** Viven en la página `docs/purs.html` (y `docs/na/purs.html`) y sus datos en `purs-datos.json`, junto a los de URs y también fuera de `docs/data/`. Los PURs no están en gRPC: se piden a `/row-Descartes/app/v1/Issues/Search/List` (y `/Descartes/…` para NA) con un POST en JSON que lleva `countryId: 145` y `venueUpdateRequestsFilter.page`. Cada página trae hasta 500 solicitudes y `mapIssues.venueUpdateRequests.hasMore` dice si hay otra. Son 3 peticiones en ROW y 1 en NA.
- **Ese POST pide el token CSRF** en la cabecera `X-CSRF-Token`; sale de la cookie `_csrf_token` y se usa dentro de la página, nunca se imprime ni se guarda.
- **Sin sesión no hay PURs**: la respuesta de `Features` del modo práctica no trae `venueUpdateRequests`, así que el escáner no los puede ver y por eso van con la cosecha de URs.
- Los tipos vienen como `VENUE` (lugar nuevo), `IMAGE` (foto nueva) y `REQUEST` con `subType` `UPDATE`, `DELETE` o `FLAG`.
- **No se abre ningún PUR** ni se le da clic a un renglón de la lista: igual que con los URs, eso lo marca como leído. Tampoco se publica quién mandó cada solicitud.
- El código está en los bloques 4 y 5 de `urs-cosecha.js`.

Lo que cambió el 19 de diciembre de 2026:

- **También se leen los MPs** (problemas del mapa que Waze detecta solo). Viven en `docs/mps.html` (y `docs/na/mps.html`) y sus datos en `mps-datos.json`, junto a los de URs y PURs y también fuera de `docs/data/`. Cuando Santiago pida «actualiza los URs» se leen las tres cosas: URs, PURs y MPs.
- Los MPs están en gRPC, en `searchMapProblems`, con el mismo transporte que los URs. La petición no depende del filtro guardado: lleva el país (145), el bbox y `2:{2:1}`. La respuesta dice en el campo 3.1 cuántos hay en la celda, así que se sabe si vino completa.
- Con celdas de 2° y límite de 500 ninguna celda se llenó: son 160 peticiones por servidor, una a la vez, unos dos minutos cada uno.
- Casi todos son de dos tipos: **sin giros de entrada** (20) y **sin giros de salida** (5), que es lo que se había pensado detectar con un segundo escáner. Los demás: falta dirección (15), segmento torcido (1), flotante (2) y glorieta irregular (16). El título de cada tipo se comprobó contra la lista del editor, menos el 16, que salió de la numeración.
- Unos cuantos traen la marca de un editor (campo 7 = 1, «resuelto», con quién y cuándo) y aun así siguen abiertos; la página los deja en la lista con esa nota.
- El enlace de cada MP abre el **segmento** afectado, no el MP, para no marcarlo como leído.
- El código está en los bloques 6 y 7 de `urs-cosecha.js`.

Ese mismo día se agregaron los MPs cerrados:

- El campo `2:{2:E}` de la petición dice cuáles: **1 los abiertos, 2 los cerrados**. Se hacen dos barridos por servidor.
- El campo 4 del registro es en qué va el MP: 1 abierto, 3 abierto pero ya marcado por un editor, 2 y 4 cerrado. Con el cierre vienen quién (8.2), cuándo (6.1) y cómo (7: 1 resuelto, 2 no identificado).
- Los que se cierran solos traen a la cuenta `map_problems` o a nadie; esos no se le cuentan a ningún editor.
- **Waze guarda todos los cerrados, no una ventana**: en México hay unos 2,600, con cierres desde 2019, y solo unos 700 los cerró un editor. Por eso aquí no hace falta acumular corrida tras corrida como con los URs.
- `mps-datos.json` trae abiertos y cerrados juntos (la columna 11 dice cuál) y la cuenta de cierres por editor del último año (`cerradosPorEditor`, `cerradosPorEditorEstado`) y de todo el histórico (`cerradosHistorico`).
- La página de Editores lee ese archivo para su columna «MPs cerrados» (1 año). No entra en el total, porque el total es de 60 y 40 días.
