# Caption, X y LinkedIn con las frases del vídeo

## Por qué

GPTZero marca como 100 % IA los textos que redacta el modelo local. El
objetivo es publicar texto que sea del autor.

Prueba del 2026-12-20 sobre un vídeo (`anthropicNerf`):

| Texto | GPTZero |
|---|---|
| Reescrito por `gemma4:12b` con reglas anti-IA | 100 % IA |
| Frases literales de la transcripción, elegidas por el modelo | 100 % humano |

`gemma4:12b` usado como detector puntuó 85/100 de IA tanto al caption como a
la transcripción hablada: no sirve.

## Objetivo

El modelo elige; el código escribe. Cada frase del caption, del post de X y del
post de LinkedIn es una subcadena literal de la transcripción.

No entra: detector de IA, bucle de reintentos, GPTZero, el artículo del blog.
Tampoco se corrigen muletillas ni gramática del habla.

## Vías consideradas

1. **Solo frases de la transcripción** (elegida). Sin redacción del modelo.
   Arrastra el estilo oral y las erratas de Whisper.
2. La anterior más comprobación con GPTZero. De pago y el texto sale del Mac.
3. Redactar, humanizar y reintentar con un detector local. Descartada por la
   prueba de arriba.

## Diseño

Cambian `caption.generar` y `linkedin.generar`. No cambian `Caption`, los `.md`
ni las firmas, así que Publicar, redes, ficha y reproceso siguen igual. Los
shorts usan el mismo generador, así que cambian también.

- La transcripción se parte en frases numeradas (puntuación de Whisper). El
  recorte por `MAX_PALABRAS` se hace antes de numerar.
- El modelo devuelve bloques de frases consecutivas (`desde`, `hasta`). Cada
  bloque es un párrafo.
- El código valida índices, quita repetidos, respeta el orden original y
  aplica los límites de longitud.
- Si la selección no vale, se usan las primeras frases. Nunca el redactor de
  antes.
- **Caption:** hasta unas 200 palabras.
- **X:** frases enteras que quepan en 250 caracteres. Si ninguna cabe,
  `post_x` queda vacío y X usa el título, como hoy.
- **LinkedIn:** hasta 2500 caracteres. Desaparecen el post de ejemplo, la
  estructura con flechas y el mínimo de 600 caracteres (un vídeo corto da un
  post corto).
- **Siguen siendo del modelo:** título, palabras clave, hashtags y los
  titulares de las tarjetas de LinkedIn.
- **Cierre:** campo nuevo por perfil en el diálogo de marca. Se pega tal cual
  al final del caption y del post de LinkedIn. Vacío por defecto. No va en X.
- El contexto de marca deja de influir en el texto del caption y de LinkedIn.
  Se corrige la ayuda del diálogo y los dos README.
- Español e inglés igual.

## Erratas

Las corrige el glosario que ya existe (Términos), por ejemplo
`Anthropic = Antrhopic, Antropiq`. Hay que comprobar que se aplica antes en las
tres rutas: pipeline, blog/LinkedIn y reproceso.

## Límites conocidos

- Un bloque puede empezar con una frase que dependía de la anterior.
- La medida de GPTZero es de un solo vídeo y sin cierre.

## Verificación

Tests: cada frase generada está en la transcripción; índices inválidos; X sin
frase que quepa; vídeo corto; cierre pegado tal cual. Después, generar caption
y LinkedIn de tres o cuatro vídeos reales y que el usuario los pase por
GPTZero antes de decir que funciona.

## Añadido: valores por defecto de TikTok

En publicación directa, «Todo el mundo» y comentarios, dúos y stitch marcados
por defecto. Lo que la cuenta tenga desactivado sigue desactivado; sin «Todo el
mundo» disponible, no se elige nada. El borrador no cambia.

Las Content Sharing Guidelines de TikTok (versión del 30 de noviembre de 2026)
prohíben un valor por defecto en la privacidad y casillas premarcadas. El
usuario lo decide sabiéndolo (2026-12-20).

## Revisión 2026-12-23: redactar con revisión, frases solo de respaldo

El usuario descartó que el texto fuera siempre frases pegadas (pueden salir
cosas inconexas) y pidió volver a que lo redacte la IA sin que se detecte
como tal. Cambia el orden de las vías:

- El modelo **redacta** caption, X y post de LinkedIn reutilizando las frases
  del vídeo (`huella.redactar`). El código revisa con reglas fijas (muletillas,
  «no solo… sino», marketing hueco, gerundios de relleno, hashtags y
  exclamaciones dentro del texto, ritmo uniforme, muro de texto, largo, y que
  al menos `MIN_ANCLAJE` de sus trigramas estén en el vídeo) y se lo dice al
  modelo hasta `REINTENTOS` veces. Rayas y emojis se quitan sin reintento.
- Un campo que sigue sonando a IA tras los reintentos se sustituye por las
  frases literales de este documento (la vía elegida el 2026-12-20), que pasa a
  ser el respaldo, no un interruptor. Los campos que ya están bien se quedan.
- Sin GPTZero: la revisión es local y determinista. Mide rasgos, no la
  puntuación de un detector, así que no garantiza nada; el umbral
  `MIN_ANCLAJE` está fijado a ojo con tres vídeos.
