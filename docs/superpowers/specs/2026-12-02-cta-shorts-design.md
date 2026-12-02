# CTA de me gusta, comentar y seguir en los shorts editados

Fecha: 2026-12-02 · Estado: aprobado
Repo: `~/Documents/personalProjects/limpiadorVideo` (TSOTS), sobre `develop` (fbd0a23, v1.16.0).
Se apoya en la edición con Claude (`docs/superpowers/specs/2026-11-17-edicion-shorts-design.md`):
`lanzador/edicion/SKILL.md`, `videopipeline/edicion/{preparar,plan,validar_plan,renderizar,verificar}.py`.

## 1. Intención

Cada short que edita «Editar con Claude» lleva tres llamadas a la acción
(CTA) animadas y con sonido: **me gusta**, **comentar** y **seguir**. Sirven
para pedir interacción, que es lo que mueve los shorts en TikTok, Reels y
YouTube Shorts.

El CTA de comentar no es genérico: sale justo después del momento más
polémico del short y hace una pregunta sobre ello, pensada para que la gente
quiera responder.

El usuario vio tres diseños montados sobre un short real
(`~/Downloads/CTA_demo/`, prototipo en
`scratchpad/cta/cta_demo.py` de la sesión) y eligió el **B**.

## 2. Objetivos, no objetivos y anti-objetivos

**Objetivos**
- Los tres CTA salen en **todos** los shorts editados con Claude, en los
  tres estilos (divertido, formal y académico).
- Todo en español y genérico: nada de «Suscríbete» ni marcas de una red.
- El de comentar va ligado a un momento polémico y lleva una pregunta
  escrita para ese short.

**No objetivos**
- Ninguna casilla ni ajuste nuevo en el panel: los CTA siempre van.
- Nada en los shorts que no se editan con Claude.
- No se tocan el caption ni el texto de la publicación.

**Anti-objetivos (sería un fracaso aunque funcione)**
- Que la pregunta mienta, prometa algo falso o diga algo que el vídeo no dice.
- Que un CTA tape los subtítulos, el título quemado o la zona que tapa la
  interfaz de las apps (abajo y a la derecha).
- Que un CTA tumbe el render: si algo falla al dibujarlo, se omite y el short
  sale igual.

## 3. Cómo se ve: diseño B

Centro horizontal (x = 540), **arriba, en la franja de gráficos**
(`zonas["graficos_hasta"]`, 0–656 px), centrado en y ≈ 450. Abajo no: ahí
los tapan el texto del post y los botones de las apps.

Cada CTA dura **3,3 s**:
1. **0–0,4 s.** Un botón redondeado blanco (icono a la izquierda y texto
   negro en negrita) baja con rebote desde arriba y entra con fundido.
2. **0,3–0,9 s.** Una mano 👆 (emoji de Apple, como `emojis._imagen`) entra
   desde la derecha y abajo hasta el botón.
3. **0,9 s.** La mano lo pulsa: el botón se hunde un poco y cambia de estado
   (fondo de color, texto e icono en blanco). La mano se va.
4. **1,0–1,3 s.** Encima del botón aparece una burbuja oscura con borde de
   acento y un texto corto.
5. **Los últimos 0,25 s.** Todo se desvanece.

| CTA | Botón antes | Botón pulsado | Burbuja |
|---|---|---|---|
| me gusta | ♡ `favorite_border` «Me gusta» | ♥ `favorite`, fondo rojo (255, 48, 82) | «¡Gracias!» |
| comentar | `chat_bubble_outline` «Comentar» | `chat_bubble`, fondo de acento | **la pregunta** (sección 5) |
| seguir | `person_add` «Sígueme» | `check`, fondo de acento, **mismo texto** | «Para más vídeos como este» |

«Sígueme» no pasa a «Siguiendo»: al usuario le suena raro.

- **Iconos:** Material Icons, como `graficos.py`.
- **Fuente:** la de la paleta del estilo (`rotulos._fuente`).
- **Colores:** el botón sin pulsar es siempre blanco con tinta oscura. El
  pulsado usa el acento del estilo (el rojo solo para me gusta). La burbuja
  usa el `fondo`, el `texto` y el `acento` de la paleta, así que en formal
  sale clara.
- **Burbuja con la pregunta:** cabe en 2 líneas de unos 900 px de ancho
  como mucho. Si no cabe en una, se parte por palabras en dos.

**Sonido**, el mismo en los tres estilos (no depende de `estilo.sfx`):
- `whoosh_b` a −18 dB al entrar;
- `pop` (num 2) a −14 dB a los 0,08 s;
- `tap` (freq 850) a −12 dB al pulsar;
- después, `pop` (num 4) a −16 dB, o `ding` a −16 dB en seguir.

## 4. Cuándo sale cada uno (enfoque mixto)

| CTA | Quién decide el momento | Dónde |
|---|---|---|
| me gusta | el código | primer hueco libre de 3,3 s en la franja de gráficos entre el 25 % y el 60 % de la duración, y nunca antes de `desde` (fin del título quemado) |
| comentar | Claude | justo al acabar la frase polémica que elija (sección 5) |
| seguir | el código | los últimos 3,3 s del short |

- **El `final` se adelanta.** El rótulo de cierre (`plan.final`) hoy ocupa
  los últimos 3,7 s (`DURACION_FINAL`). Pasa a acabar donde empieza seguir:
  `[dur − 3,3 − 3,7, dur − 3,3]`. Esto afecta al validador, a `derivar` y a
  `verificar._tiempos`.
- **Hueco libre** quiere decir que no se solapa con ningún momento que ocupe
  la zona superior (`_VISUALES`, B-roll incluido), ni con comentar, ni con el
  `final`. Los zooms no cuentan, porque son de la franja del vídeo.
- **Si no hay hueco para me gusta,** el validador da error: «No queda un
  hueco de 3,3 s libre en la zona superior entre el segundo X y el Y para el
  CTA de me gusta; quita o mueve un momento de ese tramo». Claude lo corrige
  con el bucle de corrección que ya existe. `derivar` usa la misma función,
  así que lo validado siempre encuentra hueco.
- **Shorts muy cortos:** por debajo de 20 s (`MIN_DUR_MEGUSTA`) no se pone
  me gusta. `comenta` es obligatorio solo si su ventana de inicio, calculada
  como si hubiera `final` (`plan.ventana_comenta`: de `desde` a
  `dur − 3,3 − 3,7 − 3,3`), mide al menos 2 s (`MIN_VENTANA_COMENTA`). Si no,
  el contexto dice «no cabe» y el validador no lo pide; si aun así lo pone,
  el error le sugiere quitarlo. Seguir va siempre. Los shorts que salen de un vídeo largo duran al
  menos 60 s, así que esto solo afecta a «Editar con Claude» de un vídeo
  suelto.
- Los CTA **no cuentan para la densidad máxima** del estilo.

## 5. El momento polémico y la pregunta

Nuevo tipo de momento en `plan.json`, **obligatorio y único**:

```json
{"t": 41.2, "palabra": "inteligente", "tipo": "comenta", "pregunta": "¿Dejarías que una IA mande en tu empresa?"}
```

- `t` y `palabra` funcionan como en el resto de tipos: `palabra` es la
  última palabra de la frase polémica, y el CTA empieza en `t`.
- **Los tres CTA ocupan la zona superior en exclusiva:** no pueden coincidir
  con ningún tipo de `_VISUALES` (emoji e icono laterales incluidos, porque la
  burbuja llega a x ≈ 950) ni con un B-roll. La única excepción es `senalar`,
  que se dibuja en la franja del vídeo. En `derivar`, los CTA entran en la
  lista `ocupado`.

**Reglas de la pregunta.** Van en `SKILL.md`, en una sección propia, con los
tres ejemplos de abajo:
1. Sale de algo discutible que **se dice** en el vídeo.
2. Apunta al **deseo o problema que le quita el sueño al público** del
   canal, según `## Público` del contexto (sección 6): dinero, en qué confiar,
   tiempo, privacidad…
3. **Siempre polémica, cuanto más mejor:** toma una postura fuerte o enfrenta
   dos bandos.
4. **No miente ni promete nada falso,** y no ataca a personas ni a colectivos
   (sí a ideas, herramientas o hábitos).
5. Se responde fácil: sí o no, o uno u otro.
6. Como mucho 45 caracteres, empieza por «¿» y acaba en «?», sin emojis.
7. Si de verdad no hay nada discutible: «¿Tú qué opinas?».

**Ejemplos** (de los shorts de neuralColiseo):
- 0:48, «¿estamos midiendo su inteligencia o su capacidad para resolver un
  examen que ya conocen?» → «¿Los rankings de IA son una estafa?»
- 0:41, Nimble ha sido el más inteligente en la partida → «¿Dejarías que una
  IA mande en tu empresa?»
- 0:24, «qué modelos de IA local merecen realmente la pena» → «¿Pagar IA en
  la nube es tirar el dinero?»

**El validador comprueba lo que se puede comprobar:**
- hay exactamente un `comenta`;
- `palabra` está a menos de `TOLERANCIA_PALABRA` de `t`;
- la pregunta empieza por «¿», acaba en «?», tiene 45 caracteres como mucho,
  no lleva emojis y tiene glifos de la fuente (`rotulos.glifos_validos`);
- no se solapa con nada de la zona superior;
- no empieza antes de `desde` ni dentro de los últimos 3,3 + 3,7 s si hay
  `final` (o de los últimos 3,3 s si no lo hay).

La polémica y la verdad no se pueden validar por código: dependen de
`SKILL.md`.

## 6. El público llega a Claude

Hoy el trabajo de edición no sabe a quién se dirige el canal. Cambios:
- `edicion.encolar(...)` recibe `marca: str` y lo guarda en `trabajo.json`
  como `"marca"`.
- Los dos que llaman en `shorts.py` (`_encolar_edicion` y `editar_video`)
  le pasan `config.contexto_marca`.
- `preparar` añade una sección `## Público` al `contexto.md` con ese texto,
  o con «- sin contexto de marca» si está vacío o falta, como pasa en los
  trabajos antiguos.

## 7. Dónde va el código

- **`videopipeline/edicion/cta.py` (nuevo):** los fotogramas del diseño B
  (`frames_cta(tipo, texto_burbuja, dur, paleta, fps)`), el hueco de me gusta
  (`hueco_megusta(momentos, final, dur, desde) -> float | None`), las
  constantes (`DURACION_CTA = 3.3`, `MAX_PREGUNTA = 45`, `MIN_DUR_MEGUSTA = 20`)
  y los eventos de sonido.
- **`plan.py`:**
  - `comenta` en `TIPOS` y `_VISUALES`, con su `DURACION`;
  - el campo `pregunta` en `Momento`, leído y guardado;
  - el adelanto del `final`;
  - los errores de la sección 5;
  - la reserva de los huecos de seguir y me gusta en el cálculo de solapes.
- **`renderizar.derivar`:** las tres piezas (clase `cta`) con sus sonidos, y
  el `final` en su nueva posición.
- **`_render_pieza`:** dibuja la clase `cta`. Si falla, se omite como las
  piezas nuevas (aviso en el log, sin sonido).
- **`verificar._tiempos`:** añade un fotograma de cada CTA, en t + 1,4 s,
  para que Claude vea la burbuja.
- **`estilos`:** `comenta` se permite en todos los estilos, aunque no esté en
  su lista de `tipos`: es parte del flujo, no un recurso del estilo.
- **`preparar.py`:** la sección `## Público` y una línea en `## Estilo` con
  el tramo donde irá me gusta.
- **`SKILL.md`:**
  - la fila `comenta` en la tabla y la sección de reglas de la pregunta;
  - que me gusta y seguir los pone el código, así que hay que dejar libres el
    final y un hueco entre el 25 % y el 60 %;
  - en el paso 5, que compruebe que la pregunta se lee entera y no tapa los
    subtítulos.
- **Tests:**
  - `cta.py`: tamaño y alfa de los fotogramas, botón pulsado desde 0,9 s y
    burbuja partida en dos líneas;
  - `hueco_megusta`: con hueco, sin hueco y vídeo corto;
  - el validador: falta `comenta`, hay dos, pregunta larga, sin «¿», solape y
    `final` adelantado;
  - `derivar`: las tres piezas en su sitio y el `final` adelantado;
  - `preparar`: `## Público` con y sin marca;
  - `encolar`: guarda `marca`.
- **Documentación:** `docs/DEVELOPMENT.md` (edición de shorts) y los dos
  README (una línea).

## 8. Enfoques considerados

| Enfoque | A favor | En contra | Elegido |
|---|---|---|---|
| **1. Claude coloca los tres** | todo ligado a lo que se dice | puede olvidar alguno o colocarlo mal; no se garantiza que salgan los tres | no |
| **2. Mixto** (el código pone me gusta y seguir; Claude elige el momento polémico y la pregunta) | los tres salen siempre; Claude solo hace lo que pide criterio | me gusta no va ligado a una frase concreta | **sí**, lo eligió el usuario |
| 3. Pregunta con un modelo local aparte | no gasta Claude | tendría que elegir también el momento, y peor que Claude, que ya tiene la transcripción | descartado |

## 9. Decidido por el usuario

- Diseño B (botón y mano), con «Sígueme» que no cambia a «Siguiendo» y la
  burbuja «Para más vídeos como este».
- Comentar en el momento polémico, con las reglas de la sección 5:
  polémica siempre, cuanto más mejor; orientada al deseo o problema que le
  quita el sueño al público; sin mentir ni falsas promesas. El clickbait no
  es problema.
- Enfoque 2 (mixto).
- **Siempre en español**, también en los shorts en inglés o con idioma
  «auto»: los textos de los botones, las burbujas y las reglas de la
  pregunta no dependen de `idioma`.
- **«Sígueme» en todos los perfiles,** también en SIXPodcast; no hay
  variante en plural.

## 10. Decisiones mías (se pueden cambiar)

- Arriba en la franja de gráficos, y no abajo, por la interfaz de las apps.
- Me gusta entre el 25 % y el 60 %, en el primer hueco; ninguno en shorts de
  menos de 20 s.
- El mismo sonido en todos los estilos.
- «¡Gracias!» como burbuja de me gusta.
- Los CTA ocupan la zona superior en exclusiva, salvo `senalar` (sección 5).
- En vídeos demasiado cortos, comentar pasa a ser opcional (sección 4).
- 45 caracteres como máximo para la pregunta; «¿Tú qué opinas?» si no hay
  nada discutible.

## 11. Para quien lo construya

- La animación fina (curvas de entrada, recorrido de la mano, tamaños
  exactos), siempre que se parezca al prototipo.
- Cómo se parte la pregunta en dos líneas.
- El texto exacto de los errores del validador, en el tono de los que ya hay.
