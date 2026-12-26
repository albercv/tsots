<p align="center"><img src="docs/img/logo.png" alt="The Silence of the Shorts" width="560"></p>

<p align="center"><a href="README.md">English</a> · <b>Español</b></p>

<p align="center"><b>Suelta un vídeo hablando a cámara y recíbelo listo para publicar: voz limpia, sin silencios, con subtítulos y caption, todo en tu Mac. En español e inglés.</b></p>

<p align="center">
<a href="https://github.com/albercv/tsots/actions/workflows/tests.yml"><img src="https://github.com/albercv/tsots/actions/workflows/tests.yml/badge.svg?branch=develop" alt="Tests"></a>
<a href="https://github.com/albercv/tsots/releases/latest"><img src="https://img.shields.io/github/v/release/albercv/tsots" alt="Release"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/albercv/tsots" alt="Apache-2.0"></a>
</p>

<p align="center"><img src="docs/img/demo.es.gif" alt="Demo: un vídeo se limpia, se recorta, se subtitula y recibe su caption" width="880"></p>

# The Silence of the Shorts

App de escritorio para Mac que deja un vídeo hablado listo para publicar:
limpia el ruido de la voz, recorta los silencios, quema subtítulos estilo
Reels y genera título, caption y hashtags con un modelo de IA local.
También puede preparar el borrador de un artículo de blog y un post de
LinkedIn a partir del vídeo. Todo en tu Mac, sin subir nada a ningún
servicio salvo que lo publiques o marques **Blog** (ver
[Blog y LinkedIn](#blog-y-linkedin)).

| Entrada | Salida |
|---|---|
| `charla.mov` (cualquier vídeo con voz) | `charla_limpio.mp4` (voz limpia, sin silencios, subtítulos opcionales) |
| | `charla_limpio.srt` (subtítulos, si los activas) |
| | `charla_limpio.md` (título SEO, caption y hashtags, si lo activas) |
| | `charla_limpio.linkedin.md` y `charla_limpio.linkedin/` (post de LinkedIn y sus fotos, si activas **LinkedIn**) |
| | `~/TSOTS/blog/pendientes/<fecha>-charla/` (carpeta para el borrador del blog, si activas **Blog**) |

## Requisitos

- Mac con **Apple Silicon** (M1, M2, M3, M4…). Los Mac Intel no están soportados.
- **macOS 13** Ventura o posterior.
- **10 GB libres** en disco: entorno Python (2,5 GB), modelos de audio
  (0,7 GB) y, si quieres el caption SEO, el modelo de lenguaje (6 GB).
- Conexión a internet durante la instalación (descargas) y la primera vez
  que uses subtítulos. Después funciona sin conexión.
- Solo para **Editar con Claude** (opcional): Claude Code (`claude`)
  instalado y con la sesión iniciada con tu propia cuenta. Ninguna otra
  dependencia nueva.
- Memoria: 16 GB es suficiente para todo salvo modelos de lenguaje grandes;
  la app te avisa de cuáles caben en tu Mac.
- Solo para el borrador del blog (**Blog**): el comando `claude`
  de [Claude Code](https://claude.com/claude-code), con la sesión iniciada
  en una cuenta que tenga el conector **claude.ai E2D - Blog**. El post de
  LinkedIn solo necesita Ollama.

El instalador se ocupa de Homebrew, Python, ffmpeg, auto-editor y Ollama.
No hace falta saber programar.

## Instalación

Pega esto en la Terminal:

```bash
git clone -b main https://github.com/albercv/tsots.git ~/Documents/tsots && ~/Documents/tsots/instalar.command
```

Si macOS ofrece instalar las herramientas de desarrollo, acepta y vuelve a ejecutar el comando. Para actualizar más tarde, `git pull` en esa carpeta.

### Sin Terminal

1. Descarga la versión estable (rama **`main`**): el ZIP directo
   [tsots-main.zip](https://github.com/albercv/tsots/archive/refs/heads/main.zip),
   la [última Release](https://github.com/albercv/tsots/releases/latest) o
   `git clone -b main https://github.com/albercv/tsots.git`. Descomprímelo
   donde quieras dejarlo, por ejemplo en `~/Documents`. Ojo: el botón
   **Code → Download ZIP** de GitHub descarga la rama `develop`, que es
   trabajo en curso y puede no funcionar. **No muevas la carpeta después
   de instalar**; si lo haces, vuelve a ejecutar el instalador.
2. Doble clic en **`instalar.command`**. Si macOS dice que no se puede
   abrir porque es de un desarrollador no identificado: clic derecho →
   **Abrir** → **Abrir**. Se abre una ventana de Terminal.
3. Sigue lo que diga la Terminal. Pedirá tu contraseña una o dos veces
   (para Homebrew) y tardará entre 10 y 30 minutos según tu conexión.
   Cuando termine verás **Instalación completa**.

Al acabar tendrás el icono 🐑 **The Silence of the Shorts** en el Dock.

Si algo falla a mitad, vuelve a ejecutar `instalar.command`: retoma donde
lo dejó. Para desinstalar: `desinstalar.command`.

Variantes:

```bash
SIN_OLLAMA=1 ./instalar.command   # sin caption SEO (ahorra 6 GB)
SIN_DOCK=1 ./instalar.command     # sin icono en el Dock
```

## Primer arranque

- La app sigue el idioma del Mac (español o inglés). Puedes forzarlo con
  el selector 🌐 de abajo; pide confirmación y se reinicia (cancela
  cualquier proceso en marcha).
- macOS preguntará si la app puede acceder a **Documentos** (o a la
  carpeta donde tengas los vídeos). Acepta; si no, no podrá leerlos. Si
  lo negaste: Ajustes del Sistema → Privacidad y seguridad → Archivos y
  carpetas → The Silence of the Shorts.
- La primera vez que actives subtítulos o el caption descarga el modelo
  Whisper (~1,6 GB con turbo, el recomendado). Solo esa vez.

## Cómo funciona

1. **Arrastra** uno o varios vídeos a la zona de la izquierda (o haz clic
   para elegirlos). Aparecen en la cola.
2. **Elige opciones** a la derecha. Cada grupo es una sección plegable:
   pulsa su título para abrirla y se cierra la que estaba abierta (al
   arrancar, **Limpieza de audio**). Si no caben, solo las opciones hacen
   scroll; debajo, siempre a la vista, quedan las pestañas
   **Previsualización** y **Caption**.
   - **Pasos**: cada sección empieza con la casilla de su paso (mejorar
     audio, recortar silencios, subtítulos, caption, vertical) y se
     combinan como quieras; la cabecera lleva ✓ cuando el paso está activo.
     **Pipeline completo**, arriba, los marca todos de una vez (o los
     desmarca si ya estaban todos). Por defecto: audio y silencios.
   - **Limpieza de audio**: modelo de IA para quitar ruido. El de defecto
     (MossFormer2 48 kHz) es el mejor para voz.
   - **Corte de silencios**: margen que se deja alrededor de cada frase y
     umbral de volumen. "Acelerar" en vez de cortar los silencios los
     reproduce a la velocidad que indiques.
   - **Subtítulos**: diseño (8 a elegir: Reels bold, karaoke, karaoke
     verde, Impacto, amarillo, minimalista, caja negra y caja blanca),
     posición, tamaño, idioma y tamaño del modelo Whisper. La pestaña
     **Previsualización** te enseña cómo quedan sobre un fotograma real del
     vídeo seleccionado, con texto de ejemplo en el idioma de la aplicación.
   - **Título al inicio** (casilla de la sección Subtítulos, activada por
     defecto): 3 a 5 palabras clave del vídeo, grandes y arriba, durante sus
     5 primeros segundos. Las escribe Ollama, con el mismo modelo del caption,
     a partir de la transcripción; sin Ollama el vídeo sale sin título y la
     fila muestra un aviso. La fuente, Titan One, va incluida con licencia OFL
     (`videopipeline/fuentes/OFL.txt`). Tiene un coste: aunque los subtítulos
     estén desactivados, la casilla sigue transcribiendo el vídeo (la primera
     vez puede descargar el modelo Whisper) y lo recodifica; desmárcala para
     evitarlo.
   - **Caption SEO**: genera `nombre_limpio.md` con título, caption y
     los 5 hashtags que mejor describen lo que se dice en el vídeo. El caption
     y el post de X los redacta el modelo con tus palabras: reutiliza lo que
     dices en el vídeo, y la app revisa que el texto no tenga los rasgos de la
     escritura de una IA (frases de plantilla, «no solo… sino», relleno, ritmo
     uniforme, poco sacado del vídeo) y se lo pide otra vez hasta dos veces.
     Lo que aun así suena a IA se sustituye por frases tuyas, literales. Así
     que arrastra tu forma de hablar y las erratas de la transcripción (se
     corrigen con **Términos…**). El título y los hashtags son siempre del
     modelo. Ningún detector puede prometer que un texto pase por humano:
     compruébalo con el tuyo.
     **Marca…** guarda dos textos: quién eres y a quién hablas (orienta el
     título) y el **cierre**, que se pega tal cual al final del caption y del
     post de LinkedIn (aquí va tu llamada a la acción). Los hashtags salen
     solo de lo que se dice en el vídeo: aunque la marca pida hashtags fijos,
     no se ponen si el vídeo no los menciona. **Modelo** lista los modelos de
     Ollama instalados en tu Mac; los que no caben en memoria aparecen
     deshabilitados y el tooltip dice por qué.
   - **Blog** y **LinkedIn** (dos casillas en la sección Caption SEO, una
     independiente de la otra): al terminar, **Blog** prepara una carpeta
     para el borrador de un artículo del blog y **LinkedIn** un post con
     fotos (ver [Blog y LinkedIn](#blog-y-linkedin)). Cada uno se hace
     **una vez por vídeo**. Para publicar el post de LinkedIn desde
     **Publicar…**, marca también el caption: Publicar… lo necesita para
     abrirse.
   - **Formato vertical**: guarda además `nombre_limpio_vertical.mp4`
     (9:16, 1080x1920) para Reels y TikTok; si no marcas audio ni
     silencios, solo sale `nombre_vertical.mp4`. Encuadres: recorte central
     (por defecto), fondo difuminado (16:9), barras negras o **seguir la cara (4:3)**
     (más lento; la primera vez descarga el detector, ~90 MB). Se desmarca
     al reabrir la app: es un paso ocasional.
   - **Shorts**: **Crear shorts** saca los mejores trozos de 1 a 3 minutos
     del vídeo elegido (el modelo de IA local los elige y los puntúa, de
     mejor a peor) en clips verticales con subtítulos, en una carpeta con
     el nombre del vídeo junto a sus salidas, cada uno con su propio
     caption (`.md`, si el caption SEO está activo). **Crear shorts al
     procesar** lo hace al final de cada procesado. Volver a crearlos
     sustituye solo los shorts que hizo la app. De 1 a 3 shorts por cada
     10 minutos de vídeo, con temas completos; un tramo sin ningún tema
     lo bastante bueno se queda sin short. Los puntúa un modelo de decisión
     de Ollama: `tev1:4b-nvfp4` y, si falla, `pplx-decider-flash:4b-nvfp4` o
     `nimble-v3:9b-nvfp4` (`ollama pull <modelo>`); sin ninguno no se crean
     shorts. Para probar solo la selección, sin cortar nada:
     `python -m videopipeline.shorts_prueba <ficha> <salida.json>`.
     **Banner** quema la imagen que eliges con el botón de al lado (una
     franja con fondo transparente, como un PNG de 1920 píxeles de ancho)
     a lo ancho, sin su parte transparente, justo debajo de los subtítulos;
     si no cabe, pegada abajo. Marcarlo sin imagen la pide; la app recuerda
     el archivo, no una copia.
   - **Términos…**: tus marcas y nombres propios, uno por línea, para que
     Whisper los escriba bien en los subtítulos y el caption. Después de
     `=`, las formas en que Whisper se equivoca; se corrigen solas:

     ```
     Claude Code = Cloud Code, Claus Code
     Anthropic
     ```
3. **Salida**: por defecto junto al original como `nombre_limpio.mp4`;
   con **Cambiar…** eliges otra carpeta.
4. **▶ Procesar**. La cola avanza de uno en uno mostrando el paso
   (extrayendo audio, limpiando, recortando, transcribiendo…). Tarda
   aproximadamente lo que dura el vídeo. Mientras la app esté abierta el
   Mac no entra en reposo.
5. Al terminar, **doble clic** en un vídeo hecho lo abre. Si generaste
   caption, al seleccionarlo se abre la pestaña **Caption** con botones para
   copiar título, caption, hashtags o todo, y **Publicar…** (ver
   [Publicar en redes](#publicar-en-redes)).

Puedes seguir usando el Mac mientras procesa. Bloquear la pantalla no
detiene nada; cerrar la tapa sin monitor externo sí.

### Desde la terminal

```bash
./TheSilenceOfTheShorts.command                              # la misma app
.venv-clearvoice/bin/python limpiarVideo.py video.mov        # sin interfaz
.venv-clearvoice/bin/python limpiarVideo.py video.mov --caption --marca "Soy…"
```

## Volver a procesar un vídeo

Puedes añadir pasos a un vídeo que ya procesaste (por ejemplo, el recorte
de silencios que se te olvidó) sin perder lo que ya tiene y sin acabar con
`x_limpio_limpio.mp4`. Hay dos formas de repetir un vídeo:

- **Volver a procesar**: selecciona en la cola uno o varios vídeos
  terminados y pulsa el botón. Vuelven a "en espera"; marca los pasos que
  quieras en el panel y pulsa **▶ Procesar**.
- **Arrastrarlo otra vez**: sirve el original o cualquiera de sus
  resultados (`_limpio`, `_vertical`). La app reconoce que es el mismo
  vídeo y no crea una fila nueva.

**Qué recuerda la app.** De cada vídeo guarda una *ficha* en la carpeta
`fichas/` de la app, con lo que cuesta rehacer: el audio limpio, el vídeo
sin subtítulos (solo si el resultado lleva subtítulos quemados), la
transcripción, el caption y el seguimiento de la cara, además de los
ajustes con que se hizo cada cosa. Tus vídeos no se guardan ahí, salvo una
excepción: cuando la app sobrescribe por primera vez un resultado antiguo
(ver «Vídeos procesados antes de esta función»), guarda en la ficha la
versión anterior. Cada fila de la cola muestra los pasos que ya tiene el
vídeo (por ejemplo «✓ audio · silencios · subtítulos · caption») y cuánto
ocupan sus datos.

**Qué no se repite.**

- Un resultado se reutiliza mientras no cambie aquello de lo que depende:
  la limpieza de audio, la transcripción, el caption o el seguimiento de la
  cara no se vuelven a calcular si ya valen.
- Los resultados son siempre los mismos archivos y se sustituyen:
  `nombre_limpio.mp4`, `nombre_limpio_vertical.mp4` (o `nombre_vertical.mp4`
  si solo hay vertical), `.md` y `.srt`. `nombre` es siempre el del
  original.
- Desmarcar **Subtítulos** o **Caption** no borra los que ya existen.
- Los subtítulos nunca se queman encima de otros: se queman siempre sobre
  la versión sin subtítulos. Por eso, recortar silencios en un vídeo que ya
  tiene subtítulos los vuelve a transcribir y quemar; el caption se
  mantiene.
- **Solo caption** se puede pedir sobre un vídeo ya procesado: usa la
  transcripción que haya y no toca la imagen.
- **Blog** y **LinkedIn** se hacen una vez por vídeo cada uno: marcar uno
  en un vídeo ya procesado lo lanza (si el vídeo ya tiene el blog y marcas
  LinkedIn, solo se hace el post), pero volver a procesar el vídeo no crea
  otro borrador ni otro post, aunque los hayas borrado. Si falló, se vuelve
  a intentar la próxima vez que proceses el vídeo con la casilla marcada.
- **Publicar…** funciona con cualquier vídeo que tenga resultado y caption.
  Si falta el `.md` junto al vídeo, la app lo vuelve a escribir desde la
  ficha.
- Si cancelas o falla una pasada, los resultados anteriores quedan como
  estaban.

**Avisos.** Al pulsar **▶ Procesar**, la app revisa cada vídeo y, si ya
tiene algo de lo que marcaste, abre **Pasos ya hechos** antes de empezar:

- *«"x" ya tiene subtítulos»*: se mantiene tal como está. Marca
  **Rehacer** si el resultado no te gusta. Si lo ya hecho tiene otros
  ajustes que los del panel, el aviso dice qué cambia (por ejemplo,
  «estilo X → Y»).
- Un paso que cambia los tiempos (recortar silencios, limpiar el audio)
  explica qué se volverá a hacer y qué se mantiene.
- **Regenerar también el vertical**: si lo que cambias afecta al vertical y
  no lo regeneras, se queda como está y la fila lo marca como «vertical
  desactualizado».
- **Aplicar a todos los vídeos** copia tus marcas del primero al resto.
- Si no queda nada que hacer, la app lo dice y no lanza el proceso. Si
  falta el original y hace falta, avisa con su ruta y no toca nada.

Los ajustes de lo que se rehace sin que lo pidas (los subtítulos tras
recortar, un vertical desactualizado) son los guardados para ese vídeo:
estilo, idioma, modelo de Whisper y encuadre. El glosario, el contexto de
marca y el cierre son siempre los de ahora.

**Olvidar este vídeo** borra la ficha de la fila seleccionada (base, audio
limpio, transcripción, seguimiento y copia del caption) y libera su
espacio. Nunca toca los resultados actuales ni sus `.md` y `.srt`, pero si
la ficha guarda la versión anterior de un resultado antiguo que se
sobrescribió, esa versión se borra con ella (la app te lo dice al pedir
confirmación). Los datos de una ficha se guardan hasta que la olvidas;
`desinstalar.command` borra `fichas/` entera, con esa versión incluida.

**Un vídeo cambiado o movido.** La app reconoce un archivo por su ruta,
tamaño y fecha. Si lo editas fuera de la app, te avisa y deja de usar lo
que se hizo a partir de él, pero no borra nada de su ficha. Un original
editado sigue en su ficha: se mantienen el caption y los resultados, y lo
demás se rehace desde el original nuevo. Un resultado editado empieza una
ficha nueva, y la anterior conserva todo lo demás (también una versión
anterior guardada). Si lo mueves o lo renombras, ya no lo reconoce. Nunca sobrescribe ni
borra un archivo que no escribió ella o que has cambiado: te dice cuál es
para que lo muevas o lo borres. La carpeta de salida que cambies en la app
solo se aplica a los vídeos sin resultados; los demás siguen escribiendo
donde ya están.

**Vídeos procesados antes de esta función.** No tienen ficha, así que la
app no sabe qué pasos se hicieron y no marca ninguno con ✓, salvo caption si
encontró su `.md` junto al vídeo.

- Si arrastras el original de un vídeo cuyo resultado ya está junto a él
  (`x_limpio.mp4`), la app adopta ese resultado: lo sobrescribirá en vez de
  crear una copia, y usa su `.md` y su `.srt`, si existen, como caption y
  transcripción. Un `x_limpio_vertical.mp4` de antes también se adopta
  (aunque ya no esté el `x_limpio.mp4`), marcado como desactualizado porque
  no se sabe cómo se hizo. Un original sin resultado previo es un vídeo
  nuevo, igual que cualquier otro.
- Ese resultado puede ser de otro vídeo con el mismo nombre (las cámaras
  repiten nombres), así que la app avisa de que usará su caption. Si no es
  de este vídeo, muévelo a otra carpeta y usa **Olvidar este vídeo**. Un
  resultado que dura más que el original (más de un segundo) no puede ser
  suyo: no se adopta y el vídeo nuevo se llama `x (2)` para no pisarlo.
- Si arrastras un resultado antiguo sin su original (`x_limpio.mp4`,
  `x_vertical.mp4`, `x_limpio_limpio.mp4`…), pasa a ser el resultado de ese
  vídeo y se sobrescribe a sí mismo; nunca escribe en otra versión antigua.
  La primera vez que lo sobrescribe, guarda su versión anterior en la
  ficha (es la excepción de arriba).
- En ese caso, si junto al resultado hay un `.srt`, la app da por hecho que los
  subtítulos están quemados y que no existe una versión sin ellos: no puede
  rehacerlos ni hacer un vertical con subtítulos hasta que arrastres el
  original («Arrastra el original para rehacerlos»). Lo demás sí se
  permite; recortar silencios corta imagen y subtítulos a la vez. Si luego
  arrastras el original verdadero, se une a ese resultado en vez de crear
  otro, aunque la app ya lo haya sobrescrito, y entonces sí puede
  rehacerlos. La versión anterior guardada se queda en la ficha. Lo que se
  calculó a partir del resultado antiguo (audio limpio, recorte,
  transcripción, seguimiento de la cara) tiene sus tiempos y se rehace
  desde el original; el caption se mantiene.
- Las copias duplicadas que ya tengas (`x_limpio_limpio.mp4`…) no se
  borran: bórralas tú.

## Blog y LinkedIn

Las dos casillas son independientes. Con cualquiera de ellas marcada, al
terminar el vídeo la app elige seis fotogramas nítidos repartidos por el
vídeo (mejor si se te ve la cara entera) de la versión sin subtítulos y
compone una portada con el título corto.

Con **LinkedIn** pide además al modelo local (Ollama) que redacte el post
con tus palabras, revisado y repetido como el caption (y con frases tuyas si
aun así suena a IA), en párrafos y de hasta 2500 caracteres (un vídeo corto da un post corto), con el cierre de
**Marca…** y 3 a 5 hashtags. Aparte escribe hasta tres ideas clave, cada una
como un titular corto, para las tarjetas. Junto al vídeo deja:

- `nombre_limpio.linkedin.md`: el texto del post de LinkedIn.
- `nombre_limpio.linkedin/`: la portada 4:5, una tarjeta 4:5 por idea
  clave, hasta dos fotogramas en los que no sales (pantalla compartida,
  demos: los de cara a cámara no se añaden porque son casi iguales) y
  `candidatos/` (todos los fotogramas, para cambiarlos en **Publicar…**).
  Solo la portada lleva tu cara: cada tarjeta pone la idea en grande sobre
  uno de esos fotogramas sin ti, desenfocado y oscurecido, o sobre el fondo
  de la marca si el vídeo es todo a cámara.

Con **Blog** escribe una carpeta en `~/TSOTS/blog/pendientes/` con el
vídeo, la transcripción, la portada 16:9, los fotogramas y sus datos. La
app pasa las carpetas pendientes al agente del blog al terminar un vídeo y
al abrirse (las que quedaron de otra sesión), así que solo se recogen con
la app abierta; no hay nada que instalar ni que permitir en los ajustes de
macOS. Por cada carpeta, el agente lanza `claude` en segundo plano para
escribir el artículo con el estilo de evolve2digital.com, siguiendo una
guía SEO (`lanzador/blog/guia_seo.md`: una palabra clave de búsqueda, título
de 60 caracteres como mucho, entradilla que responde directamente,
preguntas frecuentes si el vídeo da para ellas, textos alternativos en las
imágenes y enlaces a posts publicados relacionados), y subir la portada,
el vídeo y los fotogramas que enseñan contenido (pantalla, demo): mira
cada fotograma y deja fuera los tuyos hablando a cámara. Nunca añade datos que no estén en el vídeo. Necesita `claude` con la sesión
iniciada y el conector **claude.ai E2D - Blog**. El artículo se crea siempre como **borrador**: el agente no puede
publicar ni borrar posts. Revísalo y publícalo tú en el blog. Después,
cada carpeta pasa a:

- `~/TSOTS/blog/hechos/`: terminada, con `resultado.json` y el enlace del
  borrador. Su copia del vídeo se borra (el borrador ya lo tiene).
- `~/TSOTS/blog/errores/`: ha fallado, con el motivo en `motivo.txt`. Para
  reintentarlo, vuelve a moverla a `pendientes/` (se reintenta con el siguiente vídeo
  procesado o la próxima vez que abras la app); si `motivo.txt` dice que
  el borrador ya está creado, revísalo antes, porque reintentar crea otro.

El registro del agente es `~/TSOTS/blog/agente.log`. Un fallo de este paso
nunca hace fallar el vídeo: se guarda igual, con un aviso.

## Editar shorts y vídeos verticales con Claude

Claude puede editar cada short, o el propio final de un vídeo cuando es
vertical 1080×1920: movimientos de cámara, frases gigantes, comparaciones,
listas, B-roll, emojis, transiciones y sonidos, en el estilo que elijas. El original queda intacto donde estaba.

- En el panel de Shorts marca **Editar con Claude** y elige el **Estilo**
  (Divertido / Formal / Académico). Es un único ajuste para todo el lote de
  shorts que crees. Aparece desactivado (con un aviso al pasar el ratón)
  cuando no se encuentra el comando `claude`.
- **Vídeos que salen verticales:** la misma casilla **Editar con Claude**
  también edita, al procesar con **Procesar**, cada vídeo cuyo final sale
  vertical 1080×1920. Se encola cuando termina su procesamiento y el agente
  arranca cuando termina la cola. No se repite si no se procesó nada de ese
  vídeo o ya existe un editado al día. Con **Crear shorts al procesar**
  también marcado, se editan el vídeo y sus shorts.
- **Shorts o vídeos que ya tienes:** elige el vídeo en la cola, el
  **Estilo** y pulsa **Editar con Claude…**. Si tiene shorts, edita los
  shorts (con el encuadre, los subtítulos y el banner del panel, así que deja los que
  usaste al crearlos; el vídeo usa los que se guardaron con él); si no tiene y su final es vertical 1080×1920, edita
  el propio vídeo; si tiene ambos, pregunta cuál (**Los N shorts** / **El
  vídeo**); si ninguno, avisa de que hace falta un final vertical 1080×1920
  o shorts. Empieza a editar en el momento y no hace falta marcar **Editar
  con Claude**; úsalo para volver a editar a propósito. Cada short o vídeo
  es una ejecución de Claude con tu cuenta. Un short o vídeo que ya tiene en
  cola un trabajo vigente no se repite (si su original cambió después, ese
  trabajo no cuenta).
- Se encola un trabajo por short (o vídeo) en `~/TSOTS/edicion/pendientes/`. Cuando
  termina la cola de procesamiento (y al abrir la app) TSOTS lanza
  `lanzador/edicion/procesar_pendientes.sh`. Este ejecuta `claude -p
  --model claude-sonnet-5-6` una vez por trabajo, uno tras otro, con un
  límite de 1200 s por trabajo (`TSOTS_EDICION_LIMITE`). Claude solo decide
  los momentos, mira hojas de fotogramas del resultado y corrige su plan;
  todo lo que se ve sale de código, y el código renderiza. El resultado se comprueba y se
  guarda como `NN - título.editado.mp4` junto al original; en un vídeo, es
  `<final>.editado.mp4` junto al final (el final limpio nunca se toca). Los
  shorts de 60-75 s tardaron 3-4 minutos cada uno.
- **Avance en la cola:** debajo de la fila del vídeo (también en la edición del propio vídeo) una barra muestra
  cuántos shorts van, en qué paso está el actual (preparando, Claude decide,
  validando, revisando, montando el vídeo) y el tiempo que falta, estimado
  con lo que tardaron los ya hechos. Al terminar la tanda dice cuántos se
  editaron y cuántos fallaron; al pasar el ratón por la fila, cuáles.
- **Cruz roja y transiciones:** la cruz ❌ con el zumbido de error solo sale
  cuando se habla de un error, de algo que está mal o que no se puede hacer
  («no funciona», «no se puede»); una negación normal no la lleva (si no, el
  plan se rechaza). Cada short empieza la rotación de transiciones (y sus
  whooshes) en una distinta.
- **Llamadas a la acción:** cada short editado lleva tres llamadas a la
  acción animadas: me gusta, comentar (con una pregunta sobre el momento más
  polémico) y Sígueme.
- **Cámara:** cada short se monta otra vez desde el vídeo limpio, sin
  subtítulos, así que la cámara puede pasar de un plano abierto a un primer
  plano de quien habla, apartarse para un gráfico y volver, y los subtítulos
  quedan nítidos encima. Si el vídeo procesado ya no está o se volvió a
  procesar después de crear el short (o es un vídeo suelto), se edita el short acabado tal cual: sin movimientos de cámara,
  frases gigantes ni texto ampliado.
- **Recursos visuales:** Claude elige el mejor para cada momento: frases
  gigantes que salen palabra a palabra, comparaciones «esto o aquello»,
  listas que se van llenando, cifras animadas, rótulos, títulos detrás de la
  cabeza de quien habla, iconos, emojis, textos de la pantalla señalados
  (círculo, flecha o subrayado) o ampliados, y B-roll gratuito de Pixabay, a
  pantalla completa o en la mitad de arriba con quien habla debajo.
  - **Clave de Pixabay (gratis):** para el B-roll, pulsa el botón **Pixabay…**
    de los ajustes y pega tu clave (inicia sesión y cópiala en
    https://pixabay.com/api/docs/). El contenido de Pixabay es de uso gratuito,
    comercial incluido; los créditos quedan en `broll.json`. Sin ella, el
    B-roll simplemente no se usa.
  - **Lectura de pantalla:** necesita `pyobjc-framework-Vision` (macOS, ya en
    `requirements.txt`). Si actualizas desde una versión anterior, vuelve a
    ejecutar `instalar.command` (o `pip install -r requirements.txt` en el
    entorno de la app, `.venv-clearvoice`) para instalarlo. Sin él no se lee la
    pantalla, Claude no puede señalar textos ni ampliarlos con la lupa y la
    cámara no sabe dónde están las caras. Si Vision no responde en 30 s, ese
    short se edita sin él en lugar de parar la cola.
  - **Créditos del B-roll:** los clips usados se guardan en el `broll.json`
    del trabajo.
- **Música de fondo:** está apagada; se activa con la casilla **Música de
  fondo** de la sección Shorts. Mete pistas libres de derechos en
  `~/TSOTS/musica/divertido/`, `formal/` y `academico/` (mp3, wav, m4a,
  aac, flac u ogg). Cada short coge la siguiente pista de su estilo por
  turno, así que dos shorts seguidos nunca repiten pista, repetida o
  recortada al largo del short y con el volumen igualado. Sin pistas para un
  estilo, TSOTS sintetiza la música, con otra progresión de acordes, otro
  tono y otro tempo en cada short. Usa solo música cuya licencia permita
  ponerla en tus vídeos.
- Los trabajos terminados van a `~/TSOTS/edicion/hechos/`; los fallidos, a
  `errores/` con un `motivo.txt`. Log: `~/TSOTS/edicion/agente.log`.
- **Si se agota tu cuota de Claude**, ningún short falla: el trabajo sigue en
  la cola, el agente lo reintenta cada 10 minutos y continúa cuando la cuota
  vuelve. La pausa queda anotada en `agente.log`.
- **Publicar shorts…** sube el archivo editado si existe y lo marca
  "(editado)". Sigue habiendo un solo registro de publicación por short.
  **Publicar…** en un vídeo sube su archivo editado si es más nuevo que el
  final, y lo marca "(editado)" en el diálogo; el caption, el post de
  LinkedIn y el registro de publicación siguen siendo los del final.
- Volver a crear los shorts borra los `.editado.mp4` antiguos, y
  reprocesar un vídeo que rehace su final borra su editado anterior.
- **Límites:** solo se editan finales de exactamente 1080×1920; el
  `_limpio_vertical.mp4` que acompaña a un final horizontal no se edita. Un trabajo
  pendiente cuyo original cambió acaba en `errores/` con "origen cambiado".
- **Reintentar un trabajo fallido:** mueve su carpeta de `errores/` de
  vuelta a `pendientes/` (conserva `video.mp4`) y reabre la app o termina
  otro lote.
- Necesita Claude Code con la sesión iniciada **con la cuenta de quien use
  TSOTS**. El consumo cuenta contra el plan de esa cuenta. TSOTS nunca lee
  ni guarda credenciales de Claude.
- **Desde el chat (opcional):** `ln -s <repo>/lanzador/edicion
  ~/.claude/skills/editar-short` y pide a Claude Code "edita este vídeo en
  estilo divertido".

## Publicar en redes

Desde un vídeo terminado con caption, **Publicar…** lo envía a **TikTok →
YouTube → Instagram → X → Facebook → LinkedIn**, en ese orden. Nunca se
publica nada solo: revisas título, caption, hashtags y los textos para X y
LinkedIn, marcas las plataformas, pulsas **Publicar** y confirmas. Si una plataforma falla, las demás siguen; cada fila muestra su
progreso y, al terminar, el enlace o el error.

TikTok y YouTube solo dejan publicar en público a apps auditadas, así que
TSOTS publica a través de un servicio que ya tiene ese permiso:
**Upload-Post** ([upload-post.com](https://www.upload-post.com), plan
gratuito de 10 subidas al mes). Necesitas:

1. Una cuenta en Upload-Post.
2. En Upload-Post, un **perfil** con tus redes conectadas (TikTok,
   YouTube, Instagram, X, Facebook, LinkedIn: las que uses). La cuenta de
   Instagram debe ser **profesional** (empresa o creador). En Facebook solo
   se puede publicar en una **página**, no en un perfil personal. En
   LinkedIn se publica en tu **perfil personal**, no en una página de
   empresa.
3. La **API key** de Upload-Post.

No está claro si X y Facebook entran en el plan gratuito de Upload-Post:
si no, la fila de esa plataforma muestra el error del servicio y las
demás siguen.

Guárdalos una vez en **Redes…** (barra inferior, junto al idioma; siempre
visible, también desde Publicar…): el nombre del perfil
y la API key. La clave va directa al **Llavero de macOS** (servicio
`tsots-upload_post`); la app nunca la muestra ni la escribe en disco. Para
quitarla: **Olvidar clave** en el mismo diálogo, o borra la entrada en
Acceso a Llaveros.

**Varios perfiles.** Una sola API key puede servir a varios perfiles de
Upload-Post (por ejemplo, uno por marca). El selector **Perfil:** de la
cabecera cambia de uno a otro, y Redes…, Publicar… y Programadas… tienen el
suyo. En Redes…, **Buscar perfiles** pregunta a Upload-Post qué perfiles
tiene tu cuenta y **Quitar perfil** borra uno de TSOTS (sus ajustes aquí;
en Upload-Post no cambia nada). Cada perfil guarda su ubicación, página de
Facebook, redes marcadas, modos, X Premium, categoría de YouTube, cuentas
guardadas y contexto de marca. Publicar… propone el perfil con que se
procesó el vídeo y deja cambiarlo; el caption no se regenera. Se recuerda
el último perfil usado.

**Comprobar conexión** (en Redes…) pregunta a Upload-Post qué cuentas
tienes conectadas y en qué páginas de Facebook puedes publicar: elige ahí
la página (si solo hay una, se elige sola). Al abrir Publicar… se vuelve a
comprobar en segundo plano: una red sin conectar aparece deshabilitada
(«No conectada en Upload-Post») y una que hay que reconectar, con un
aviso. Sin conexión se usa lo último que se supo.

**Límites de X.** Un post de X admite **280 caracteres** (una URL cuenta
23 y un emoji, 2). Junto al caption, el modelo escribe un post para X
(gancho, 2-3 ideas del vídeo y una pregunta o llamada a la acción) y
Publicar… lo propone con los hashtags que caben. Si el modelo se pasa,
se quitan frases del medio (nunca la primera ni la última); un caption
antiguo sin ese post usa el título. Puedes editarlo y el contador
muestra cuánto ocupa. Sin Premium,
X solo admite vídeos de hasta **2:20** y **512 MB**. Con un vídeo más
largo o más pesado que tenga post de LinkedIn, X publica en su lugar un
**post con fotos**: aparece «Fotos para X» con las 4 primeras de LinkedIn
(portada e ideas), que puedes cambiar; X admite como mucho 4. Sin post de
LinkedIn, X aparece deshabilitada con el motivo. Si tu cuenta
tiene Premium, márcalo en Redes… («Mi cuenta de X tiene Premium»): se
admiten vídeos largos y textos largos en un solo post. Si Upload-Post
indica que la cuenta es Premium, la casilla se marca sola al comprobar la
conexión.

Qué hace cada modo:

| Plataforma | Modo | Resultado |
|---|---|---|
| TikTok | **Borrador** (por defecto) | El vídeo llega a tus borradores de TikTok; lo terminas y publicas en la app. |
| TikTok | **Público** | Se publica directamente con la privacidad que elijas (todos, seguidores, amigos o solo tú). |
| YouTube | **Short público** | Se publica como Short público en la categoría elegida en Redes… (Personas y blogs por defecto). |
| Instagram | **Reel de prueba** (por defecto) | Se enseña primero a quien no te sigue; Instagram lo comparte con tus seguidores solo si funciona. |
| Instagram | **Reel normal** | Un reel normal, también en tu feed. |
| X | **Post público** | Un post con el vídeo y el texto para X; nunca un hilo. |
| X | **Post con fotos** | Solo si X no admite el vídeo (sin Premium: más de 2:20 o de 512 MB): hasta 4 fotos y el texto para X. |
| Facebook | **Reel** (por defecto) | Un reel publicado en tu página. |
| Facebook | **Vídeo normal** | Un vídeo publicado en tu página. |
| Facebook | **Borrador** | Un reel sin publicar; lo terminas en Facebook. |
| LinkedIn | **Post con fotos** | Un post en tu perfil personal con el texto y las fotos. |

**LinkedIn.** Solo sale habilitado si el vídeo tiene su post de LinkedIn
(**LinkedIn**). Publica **fotos y texto, no el vídeo** (LinkedIn no
deja mezclarlos en un post), sin enlace al blog. Puedes editar el texto
(hasta **3000 caracteres**; si está vacío, LinkedIn se deshabilita) y
cambiar las fotos: **Quitar** una, **Añadir…** otro fotograma (u **Otra
imagen…** del disco) o arrastrar una imagen a la tira. Lo que editas se
publica, pero no se guarda en el `.linkedin.md`.

**Ubicación.** Las publicaciones salen etiquetadas en **Madrid** salvo que
elijas otra cosa en Redes… (fila **Ubicación** de «Al publicar», botón
**Cambiar…**). Para un solo vídeo, pulsa **Cambiar…** junto a «Ubicación»
en el diálogo Publicar: la de siempre no cambia.

Eliges la **ciudad** en una lista (o «Sin ubicación»); nunca ves ni
escribes IDs. Solo TikTok, Instagram y X admiten ubicación:

- **Instagram y X:** cada ciudad de la lista trae sus IDs de lugar. Son del
  lugar, no de tu cuenta: valen igual para cualquiera que publique allí.
  La lista tiene las 15 ciudades más grandes de España: Madrid, Barcelona,
  Valencia, Sevilla, Zaragoza, Málaga, Murcia, Palma, Las Palmas de Gran
  Canaria, Alicante, Bilbao, Córdoba, Valladolid, Vigo y Granada. Todas
  llevan Instagram y X salvo Murcia, que solo lleva X. Añadir otra ciudad
  es un cambio en la app (ver `docs/DEVELOPMENT.md`, «Location»).
- **TikTok:** su lugar es de tu cuenta, así que no viene en la lista. Al
  publicar se busca el que se llame como la ciudad; si quieres uno
  concreto, pulsa **Buscar en TikTok** y elígelo. Ese lugar es un dato
  privado: se guarda solo en el Llavero de macOS, nunca en los ajustes, en
  los registros ni en ningún repositorio. Tu cuenta de TikTok necesita
  permiso para ubicaciones: si no lo tiene, TSOTS te pide reconectarla en
  Upload-Post.

Si algo de la ubicación falla, la publicación sigue adelante sin ella.

TSOTS apunta cada publicación en `nombre_limpio.publicado.json`, junto al
vídeo (plataforma, fecha, enlace, servicio). Si vuelves a abrir Publicar
con ese vídeo, avisa de que ya se publicó.

**Programar.** En la fila **Cuándo** del diálogo Publicar eliges
**Ahora** (lo de siempre) o **Programar** con una fecha y una hora, en la
hora de tu Mac. La misma fecha vale para todas las redes marcadas: al
menos 15 minutos después de ahora y como mucho a un año. El botón pasa a
llamarse **Programar**. Al pulsarlo, el vídeo se sube a Upload-Post en ese
momento y Upload-Post lo publica a la hora elegida, así que después puedes
cerrar la app o apagar el Mac. Cada red respeta su modo (un TikTok en
borrador llega a tus borradores a esa hora). Upload-Post gasta el crédito
al programar y lo devuelve si cancelas antes de la hora.

**Programadas…** (barra inferior, junto a Redes…) abre un calendario del
mes con todo lo pendiente en Upload-Post, también lo que programes desde
su web. Cada día muestra la hora, las siglas de las redes (TT, YT, IG, X,
FB, LI) y el título. Al pulsar una etiqueta ves cada red con su botón
**Cancelar** (y **Cancelar todas**). Cancelar pide confirmación; si el
vídeo se programó desde TSOTS, Publicar deja de avisar de que ya está
programado. Para cambiar la fecha, cancela y vuelve a programar.

**Qué declara TSOTS por ti y qué eliges tú.** En tu nombre, TSOTS dice a
YouTube que el vídeo no es para niños y el idioma con el que se procesó, y
dice a TikTok, YouTube, Instagram, X y Facebook que no está hecho con IA. En cada publicación
directa de TikTok salen ya elegidos «Todo el mundo» (si tu cuenta lo
ofrece) y marcados los comentarios, los dúos y el stitch (salvo los que tu
cuenta desactive); puedes cambiarlos, igual que el contenido comercial, y
los cambios no se recuerdan. Las
[normas de TikTok para apps que publican](https://developers.tiktok.com/doc/content-sharing-guidelines)
piden que esos valores no vengan preseleccionados: si conectas TSOTS a una
app tuya de TikTok, tenlo en cuenta. Si TikTok no
deja publicar a la cuenta en ese momento, el error llega al subir. La
música que pongas en `~/TSOTS/musica` debe tener licencia para redes (la
que sintetiza TSOTS no da problema). La etiqueta de colaboración pagada de
Instagram y Facebook se pone en su app. La miniatura de YouTube necesita un
canal verificado. La portada es el fotograma más nítido de los primeros 5
segundos, donde se ve el título.

## Si algo va mal

- Una fila en **rojo** en la cola es un vídeo que ha fallado. **Doble clic**
  sobre ella: verás la causa, qué hacer y un botón **Abrir log** con todo
  el detalle. Los logs están en `logs/`.
- Una fila con **⚠** ha terminado, pero con un aviso (por ejemplo, los
  subtítulos o el caption fallaron y el vídeo se guardó sin ellos). Pasa
  el ratón por encima para leerlo.
- "**Faltan dependencias**" al abrir: vuelve a ejecutar `instalar.command`.
- No aparece el borrador del blog: mira
  `~/TSOTS/blog/errores/<carpeta>/motivo.txt` y `~/TSOTS/blog/agente.log`.
  Comprueba que `claude` tenga la sesión iniciada y el conector
  **claude.ai E2D - Blog**. Una carpeta que sigue en `pendientes/` vuelve
  al agente la próxima vez que abras la app.
- No aparece un short editado: mira
  `~/TSOTS/edicion/errores/<carpeta>/motivo.txt` y
  `~/TSOTS/edicion/agente.log`. Comprueba que `claude` tenga la sesión
  iniciada. Una carpeta que sigue en `pendientes/` se procesa la próxima
  vez que termine un lote o abras la app.
- El **caption** no se genera: comprueba que la app de Ollama esté abierta
  (icono en la barra de menú) y pulsa ↻ junto al selector de modelo. Para
  añadir modelos: `ollama pull nombre` en Terminal y luego ↻.
- Tras actualizar Homebrew (Python) la app se reconstruye sola al
  arrancar (tarda unos segundos más esa vez). Si aun así no abre, ejecuta
  `instalar.command` de nuevo.

## Qué usa por dentro

[ClearVoice](https://github.com/modelscope/ClearerVoice-Studio) (limpieza de
voz, Apache-2.0), [auto-editor](https://auto-editor.com) (silencios),
[mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper)
(transcripción con la GPU del Mac; faster-whisper en macOS 13),
ffmpeg (vídeo), [Ollama](https://ollama.com) (modelo de lenguaje local),
[Upload-Post](https://www.upload-post.com) (publicar, opcional),
[Claude Code](https://claude.com/claude-code) (borradores del blog,
opcional), PySide6 (interfaz). Documentación técnica en `docs/DEVELOPMENT.md` (en inglés).

Licencia: Apache-2.0 (ver `LICENSE`). Incluye código de ClearerVoice-Studio,
© Alibaba, bajo la misma licencia.

## Contribuir

Mira [CONTRIBUTING.es.md](CONTRIBUTING.es.md) y el [registro de cambios](CHANGELOG.md) (en inglés).
