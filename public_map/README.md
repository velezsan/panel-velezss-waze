# Mapa público

Un mapa web aparte, para cualquiera, con tres capas de errores del mapa de Waze en México:
giros en rojo, segmentos desconectados y segmentos en rojo. Se arma solo con datos del panel,
pero **no muestra editores ni apunta hacia este repositorio**.

## Qué hay aquí

| Archivo | Para qué |
|---|---|
| `build_public_map.py` | Arma la carpeta `dist_public/` y revisa que no se fugue nada. Solo usa Python, sin instalar nada. |
| `index.html` | La página del mapa. Se copia tal cual a `dist_public/index.html`. |
| `../.github/workflows/mapa-publico.yml` | Corre lo anterior cada 2 horas y sube `dist_public/` a Cloudflare Pages. |

`dist_public/` no se guarda en el repositorio (está en `.gitignore`); se arma en cada corrida.

## Qué se publica y qué no

De cada segmento sale únicamente: id, latitud, longitud, tipo de vía, metros, estado, ciudad o
zona, nombre de la calle (en los giros, además, si es sin salida, sin entrada o las dos) y la
fecha de su última edición.

No sale nada de: Map Problems, URs, PURs, comentarios, editores, champs, celdas del escáner ni
fechas de escaneo.

Antes de publicar, el programa recorre todo `dist_public/` y **se detiene con error** si encuentra
el usuario o el nombre de los repositorios, la palabra del sitio donde vive el código, o algún
campo que no esté en la lista de arriba. Si se detiene, no se sube nada y en Cloudflare se queda
la versión anterior.

La página solo lee `./datos/…` de su propio sitio. Además lleva una regla del navegador
(Content-Security-Policy) que le impide pedir datos a cualquier otro lado.

## Echarlo a andar (una sola vez)

Hace falta una cuenta gratis de Cloudflare. **No conectes este repositorio a Cloudflare Pages**
(la opción de "conectar con Git"): eso ligaría el sitio con el repositorio. Aquí se sube solo la
carpeta ya armada.

1. **Elige el nombre del proyecto.** Será la dirección pública: `NOMBRE.pages.dev`. Solo letras
   minúsculas, números y guiones. Que no lleve tu usuario ni nada que te identifique.

2. **Crea el token de Cloudflare.** En el panel de Cloudflare: *API Tokens* → **Create Token** →
   en *Custom Token*, **Get started**. Ponle un nombre y en *Permissions* elige
   **Account · Cloudflare Pages · Edit**. Luego **Continue to summary** → **Create Token** y
   copia el token (solo se muestra una vez).

3. **Copia tu Account ID.** Es la cadena larga de letras y números que aparece en la dirección
   del panel de Cloudflare (`dash.cloudflare.com/ESTA-PARTE/…`); también sale como *Account ID*
   en la página *Workers & Pages*.

4. **Pega los tres datos en GitHub.** En este repositorio: *Settings* → *Secrets and variables* →
   *Actions* → **New repository secret**, tres veces:

   | Nombre del secreto | Valor |
   |---|---|
   | `CLOUDFLARE_API_TOKEN` | el token del paso 2 |
   | `CLOUDFLARE_ACCOUNT_ID` | el Account ID del paso 3 |
   | `CF_PAGES_PROJECT` | el nombre del paso 1 |

   Los secretos los pegas tú directo en GitHub; no se los pases a nadie ni los escribas en un chat.

5. **Primera publicación.** En *Actions* → **Mapa público** → **Run workflow**, marca la casilla
   *Crear el proyecto en Cloudflare Pages (solo la primera vez)* y dale **Run workflow**.
   Al terminar, el mapa queda en `https://NOMBRE.pages.dev`.

De ahí en adelante se actualiza solo: cada 2 horas y cada vez que el escáner publica segmentos en
rojo. Mientras falten los secretos, la corrida arma y revisa el mapa pero no publica nada (y no
marca error).

Si prefieres crear el proyecto a mano en vez del paso 5: *Workers & Pages* → **Create
application** → **Get started** → **Drag and drop your files**, con el mismo nombre del paso 1.
Un proyecto creado así no se puede pasar después a "conectar con Git", que es justo lo que se
quiere.

## Probarlo en tu computadora

```
python3 public_map/build_public_map.py
cd dist_public && python3 -m http.server 8000
```

y abre `http://localhost:8000`. Para revisar otra vez una carpeta ya armada:
`python3 public_map/build_public_map.py --solo-validar`.

## Cosas que conviene saber

- El registro de cada corrida en *Actions* es público, igual que este repositorio. GitHub tapa
  con `***` el valor de los secretos, así que el nombre del sitio no queda a la vista ahí.
- Los identificadores de segmento y las fechas de edición son datos que cualquiera ve en el
  editor de Waze; lo que no se publica es quién editó.
- Si algún día cambian los campos de `giros.json` o `desconectados.json`, el programa toma los
  datos por nombre de campo, no por posición; si falta uno indispensable, se detiene sin publicar.
