# CTA de me gusta, comentar y seguir — plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cada short que edita «Editar con Claude» lleva tres CTA animados con sonido (me gusta, comentar con pregunta polémica, Sígueme), diseño B.

**Architecture:** Nuevo módulo `videopipeline/edicion/cta.py` con los fotogramas, el hueco de me gusta y los sonidos. `plan.py` añade el tipo `comenta` (lo elige Claude) y las reservas de me gusta y seguir (las pone el código). `renderizar.derivar` crea las tres piezas. `preparar` pasa a Claude el público (contexto de marca), que llega por `trabajo.json`.

**Tech Stack:** Python 3.11, Pillow, numpy/scipy (sonidos), ffmpeg (ProRes 4444 con alfa vía `rotulos.render_slot`), pytest.

**Spec:** `docs/superpowers/specs/2026-12-02-cta-shorts-design.md` (léelo entero antes de cada tarea). Prototipo visual del diseño B: `frames_b` en
`/private/tmp/claude-501/-Users-albercv-Documents-autoeditor-ClearerVoice-Studio-clearvoice/6babd38e-d200-4539-9fcb-de644849bcd7/scratchpad/cta/cta_demo.py`
(referencia de la animación, no se copia tal cual al repo).

## Global Constraints

- Repo: `/Users/albercv/Documents/personalProjects/tsots-cta-shorts` (worktree, rama `feature/cta-shorts`). Python: `.venv-clearvoice/bin/python` (enlace al del checkout principal).
- Tests: `QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -q`; commit solo con la suite en verde.
- Código, comentarios y textos en español; mensajes de commit en inglés; **sin atribución de IA** en commits ni PR (`CLAUDE.md` del repo).
- Nunca push a `develop` ni `main`. Nada de cambios en `~/Documents/personalProjects/limpiadorVideo` (es la app instalada).
- Textos fijos (exactos): botones «Me gusta», «Comentar», «Sígueme» (pulsado: mismo texto); burbujas «¡Gracias!» y «Para más vídeos como este»; pregunta genérica «¿Tú qué opinas?». Siempre en español, sea cual sea `idioma`.
- Valores: `DURACION_CTA = 3.3`, `MAX_PREGUNTA = 45`, `MIN_DUR_MEGUSTA = 20.0`, ventana de me gusta 25 %–60 % de la duración, centro de los CTA x = 540 y ≈ 450, rojo de me gusta (255, 48, 82).
- Sonidos de cada CTA (mismos en todos los estilos), `t` = inicio del CTA: `whoosh_b` −18 dB en t; `pop` num 2 −14 dB en t+0.08; `tap` freq 850 −12 dB en t+0.9; luego `pop` num 4 −16 dB en t+1.02, o `ding` −16 dB en t+0.95 si es seguir.

## Review Focus

1. **Plan antiguo sin `comenta`** (trabajos ya validados que se vuelven a renderizar): `derivar` y `renderizar` funcionan; salen me gusta y seguir, comentar no. → test en Tarea 3.
2. **Pregunta de 45 caracteres sin espacios o con palabras largas:** la burbuja no se sale de x ∈ [60, 1020]; se reduce la fuente si hace falta. → test en Tarea 1.
3. **Estilo formal (fondo claro):** la burbuja usa `paleta.fondo` y el texto `paleta.texto`, así que se lee. → test en Tarea 1.
4. **El emoji de la mano no se puede dibujar** (fuera de macOS o falla `emojis._imagen`): la pieza se omite, sus sonidos también y el short sale. → test en Tarea 3.
5. **Trabajo sin `marca`** (trabajos encolados antes de este cambio): `preparar` escribe «- sin contexto de marca» y no falla. → test en Tarea 4.

---

### Task 1: Módulo `cta.py` (fotogramas, hueco de me gusta y sonidos)

**Files:**
- Create: `videopipeline/edicion/cta.py`
- Test: `tests/test_edicion_cta.py`

**Interfaces:**
- Consumes: `estilos.Paleta`; `rotulos._fuente`, `rotulos._tam_texto`, `rotulos._ease_out_cubic`; `emojis._imagen`, `emojis._ease_out_back`; `graficos._codepoints`, `graficos._fuente_iconos`; `sonidos.EventoSfx`.
- Produces:
  - `TIPOS_CTA = ("megusta", "comenta", "sigue")`
  - `DURACION_CTA = 3.3`, `MAX_PREGUNTA = 45`, `MIN_DUR_MEGUSTA = 20.0`, `VENTANA_MEGUSTA = (0.25, 0.60)`, `PULSA = 0.9`
  - `BURBUJA = {"megusta": "¡Gracias!", "sigue": "Para más vídeos como este"}`
  - `frames_cta(tipo: str, burbuja: str, dur: float, paleta: Paleta, fps: int) -> Iterator[Image.Image]` (RGBA 1080×1920)
  - `hueco_megusta(ocupados: list[tuple[float, float]], dur: float, desde: float) -> float | None`
  - `eventos(tipo: str, t: float) -> tuple[EventoSfx, ...]`

- [ ] **Step 1: Write the failing tests** en `tests/test_edicion_cta.py`:

```python
from videopipeline.edicion import cta, estilos
D, F = estilos.cargar("divertido").paleta, estilos.cargar("formal").paleta

def frames(tipo="megusta", burbuja="¡Gracias!", paleta=D, fps=10):
    return list(cta.frames_cta(tipo, burbuja, cta.DURACION_CTA, paleta, fps))

def test_frames_tamano_y_numero():
    fr = frames()
    assert len(fr) == 33 and all(f.size == (1080, 1920) and f.mode == "RGBA" for f in fr)

def test_todo_en_la_franja_superior():
    for f in frames("comenta", "¿Dejarías que una IA mande en tu empresa?"):
        bb = f.getchannel("A").getbbox()
        assert bb is None or bb[3] <= 656 + 200  # la mano puede asomar al entrar

def test_boton_pulsado_cambia_de_color():
    fr = frames("megusta")
    antes, despues = fr[5], fr[14]  # 0,5 s y 1,4 s
    assert antes.getpixel((540, 450))[:3] != despues.getpixel((540, 450))[:3]

def test_burbuja_solo_tras_pulsar():
    fr = frames()
    assert fr[5].crop((0, 230, 1080, 360)).getchannel("A").getbbox() is None
    assert fr[14].crop((0, 230, 1080, 360)).getchannel("A").getbbox() is not None

def test_pregunta_larga_sin_espacios_no_se_sale():
    f = frames("comenta", "¿" + "A" * 43 + "?")[20]
    bb = f.crop((0, 0, 1080, 420)).getchannel("A").getbbox()
    assert bb[0] >= 60 and bb[2] <= 1020

def test_burbuja_formal_usa_la_paleta():
    f = frames("sigue", cta.BURBUJA["sigue"], paleta=F)[20]
    assert F.fondo[:3] in {f.getpixel((x, 310))[:3] for x in range(300, 780, 4)}

def test_hueco_megusta_primer_hueco_libre():
    assert cta.hueco_megusta([], 60.0, 5.0) == 15.0
    assert cta.hueco_megusta([(14.0, 18.0)], 60.0, 5.0) == 18.0

def test_hueco_megusta_sin_hueco_o_corto():
    assert cta.hueco_megusta([(10.0, 40.0)], 60.0, 5.0) is None
    assert cta.hueco_megusta([], 19.9, 0.0) is None

def test_hueco_respeta_desde():
    assert cta.hueco_megusta([], 40.0, 12.0) == 12.0

def test_eventos():
    assert [e.tipo for e in cta.eventos("megusta", 10.0)] == ["whoosh_b", "pop", "tap", "pop"]
    sig = cta.eventos("sigue", 10.0)
    assert sig[-1].tipo == "ding" and abs(sig[-1].t - 10.95) < 1e-9 and sig[2].freq == 850
```

- [ ] **Step 2: Run** `QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -q tests/test_edicion_cta.py` → FAIL (`ModuleNotFoundError: cta`).

- [ ] **Step 3: Implement `cta.py`** siguiendo la sección 3 del spec y `frames_b` del prototipo, con `CY = 450` y la mano entrando desde la derecha.
  - Botón sin pulsar: blanco con tinta (20, 20, 20). Pulsado: rojo para `megusta` y `paleta.acento` para el resto, con tinta blanca.
  - Iconos: `favorite_border`/`favorite`, `chat_bubble_outline`/`chat_bubble`, `person_add`/`check`. Texto del botón: «Me gusta», «Comentar», «Sígueme».
  - Burbuja: centrada en y ≈ 310, fondo `paleta.fondo` y borde `paleta.acento` de 4 px, texto `paleta.texto`.
  - Partido de la burbuja: si no cabe en 900 px, se parte en 2 líneas por el espacio más cercano al centro; si aun así no cabe, se baja el tamaño de la fuente desde 50 hasta 30 px.
  - `hueco_megusta`: `None` si `dur < MIN_DUR_MEGUSTA`. Si no, los candidatos son el inicio de la ventana (`max(desde, 0.25·dur)`) y cada fin de un ocupado. Devuelve el primero (orden ascendente) que cumpla `t ≤ 0.60·dur` y que `[t, t+DURACION_CTA]` no se solape con ningún ocupado; `None` si ninguno cumple.

- [ ] **Step 4: Run** los mismos tests → PASS.

- [ ] **Step 5: Commit** `git add videopipeline/edicion/cta.py tests/test_edicion_cta.py && git commit -m "feat: CTA frames, like slot and sounds for edited shorts"`

---

### Task 2: El plan: tipo `comenta`, reservas y final adelantado

**Files:**
- Modify: `videopipeline/edicion/plan.py` (`Momento`, `TIPOS`, `DURACION`, `_VISUALES`, `leer`, `validar`, nuevas funciones)
- Modify: `videopipeline/edicion/validar_plan.py` (sin cambios de llamada: usa `cta=True` por defecto)
- Test: `tests/test_edicion_plan.py`

**Interfaces:**
- Consumes: `cta.DURACION_CTA`, `cta.MAX_PREGUNTA`, `cta.hueco_megusta`; `rotulos.glifos_validos`.
- Produces:
  - `Momento.pregunta: str | None = None`; `"comenta"` en `TIPOS` y `_VISUALES`; `DURACION["comenta"] = cta.DURACION_CTA`
  - `inicio_final(dur: float, cta_: bool = True) -> float` = `dur − DURACION_FINAL − (DURACION_CTA si cta_)`
  - `ocupados_superiores(momentos: list[Momento], final: dict | None, dur: float, cta_: bool = True) -> list[tuple[float, float]]`: intervalos de la zona superior de los momentos de `_VISUALES` (salvo `senalar`) y `broll`, más el `final` y la cola de seguir si `cta_`
  - `tiempos_cta(plan: Plan, zonas: dict, dur: float) -> dict[str, float]`: `{"sigue": dur − 3.3}`, más `"comenta": m.t` si hay `comenta`, y `"megusta"` si `hueco_megusta(ocupados_superiores(...), dur, desde)` no es `None` (`desde` = `zonas["titulo"]["hasta"]` o 0)
  - `validar(..., broll_disponible=False, cta: bool = True)`

- [ ] **Step 1: Write the failing tests.**
  - En `tests/test_edicion_plan.py`, los ayudantes `val` y `val2` pasan `cta=False` (las pruebas de siempre no cambian).
  - El fixture `_trabajo` del CLI añade `{"tipo": "comenta", "t": 31.76, "palabra": "melón", "pregunta": "¿Melón o sandía?"}` y quita el `golpe`, porque el CLI valida con `cta=True`. Su test espera `"OK"` y la `t` ajustada.
  - Pruebas nuevas:

```python
def cv(momentos, final=None, dur=60.0, zonas=ZONAS):
    return P.validar(Plan(momentos, final), PAL, zonas, DIV, dur, cta=True)

def com(t=31.76, pregunta="¿Melón o sandía?", palabra="melón"):
    return Momento("comenta", t=t, palabra=palabra, pregunta=pregunta)

def test_comenta_valido_en_todos_los_estilos():
    assert cv([com()])[1] == []
    assert P.validar(Plan([com()]), PAL, ZONAS, FOR, 60.0, cta=True)[1] == []

def test_falta_comenta_o_hay_dos():
    assert any("comenta" in e for e in cv([])[1])
    assert any("comenta" in e for e in cv([com(), com()])[1])

@pytest.mark.parametrize("pregunta", ["Melón o sandía?", "¿Melón o sandía", "¿" + "a" * 45 + "?", "¿Melón 🍉?", None])
def test_pregunta_mala(pregunta):
    assert cv([com(pregunta=pregunta)])[1]

def test_comenta_no_comparte_con_emoji_lateral():
    assert cv([com(), Momento("emoji", t=31.76, palabra="melón", emoji="🍉")])[1]

def test_nada_visual_en_la_cola_de_seguir():
    assert cv([com(), Momento("emoji", t=58.0, palabra="fin", emoji="🍉")])[1]

def test_final_adelantado_por_seguir():
    assert P.inicio_final(60.0) == pytest.approx(60.0 - 3.7 - 3.3)
    assert P.inicio_final(60.0, False) == pytest.approx(56.3)
    assert cv([com(), Momento("emoji", t=53.36, palabra="llama", emoji="🍉")], final={"texto": ["FIN"], "check": False})[1]

def test_sin_hueco_para_me_gusta():
    # 60 s, ventana 15-36 s: tres etiquetas válidas que la cubren entera (palabras en 15, 20, 26, 31 s)
    pal = PAL + [Palabra("uno", 15.0, 15.3), Palabra("dos", 17.5, 17.8), Palabra("tres", 20.0, 20.3),
                 Palabra("cuatro", 22.5, 22.8), Palabra("cinco", 25.0, 25.3), Palabra("seis", 27.5, 27.8),
                 Palabra("siete", 30.0, 30.3), Palabra("ocho", 33.0, 33.3), Palabra("nueve", 35.5, 35.8)]
    ms = [et(t, palabra=w) for t, w in ((15.0, "uno"), (17.5, "dos"), (20.0, "tres"), (22.5, "cuatro"),
                                          (25.0, "cinco"), (27.5, "seis"), (30.0, "siete"), (33.0, "ocho"))]
    errs = P.validar(Plan(ms + [com(t=53.36, palabra="llama")]), sorted(pal, key=lambda p: p.inicio),
                     ZONAS, DIV, 60.0, cta=True)[1]
    assert any("me gusta" in e for e in errs)


def test_comenta_opcional_si_no_cabe():
    assert P.validar(Plan([]), PAL, {**ZONAS, "titulo": {"y": [442, 695], "hasta": 5.0}}, DIV, 10.0, cta=True)[1] == []

def test_tiempos_cta():
    plan, _ = cv([com()])
    t = P.tiempos_cta(plan, ZONAS, 60.0)
    assert t["sigue"] == pytest.approx(56.7) and t["comenta"] == 31.76 and t["megusta"] == 15.0
```

- [ ] **Step 2: Run** `... -m pytest -q tests/test_edicion_plan.py` → FAIL en las nuevas.

- [ ] **Step 3: Implement en `plan.py`.**
  - `leer`: `pregunta` entra en la lista de claves que deben ser texto.
  - `validar`: `comenta` se salta la comprobación de `estilo.tipos`.
  - Errores de `comenta` (con `cta=True`):
    - exactamente uno si cabe; cabe cuando `[desde, dur − cola − 3.3]` tiene longitud ≥ 0, con `cola = 3.3 + (3.7 si hay final)`;
    - pregunta: `str`, empieza por «¿», acaba en «?», ≤ `MAX_PREGUNTA` y `rotulos.glifos_validos(pregunta, False)`;
    - `t + 3.3 ≤ dur − cola`.
  - En el cálculo de solapes:
    - el `final` va en `inicio_final(dur, cta)`;
    - con `cta`, se añade el ítem `("sigue", "comenta", dur − 3.3, dur, None)`, nombrado «el CTA de seguir (últimos 3,3 s)»;
    - `comenta` solo choca con lo visual y no está en `_ZONA_SUP`, así que los laterales chocan con él. Mantén las excepciones de `senalar`.
  - Error de me gusta: si `cta`, `dur ≥ MIN_DUR_MEGUSTA` y `hueco_megusta(...)` es `None`, el texto es «No queda un hueco de 3,3 s libre en la zona superior entre el segundo {a:g} y el {b:g} para el CTA de me gusta; quita o mueve un momento de ese tramo».
  - `comenta` no cuenta para la densidad.

- [ ] **Step 4: Run** `... -m pytest -q tests/test_edicion_plan.py` → PASS.

- [ ] **Step 5: Commit** `git add videopipeline/edicion/plan.py tests/test_edicion_plan.py && git commit -m "feat: comment CTA moment and reserved like/follow slots in the edit plan"`

---

### Task 3: Render y hoja de verificación

**Files:**
- Modify: `videopipeline/edicion/renderizar.py` (`Pieza.sfx`, `derivar`, `_render_pieza`, `renderizar`)
- Modify: `videopipeline/edicion/verificar.py` (`_tiempos`, `hoja`)
- Test: `tests/test_edicion_renderizar.py`, y un test de `verificar._tiempos` en el mismo fichero

**Interfaces:**
- Consumes: `cta.frames_cta`, `cta.eventos`, `cta.BURBUJA`; `plan.tiempos_cta`, `plan.inicio_final`.
- Produces:
  - `Pieza.sfx: tuple[EventoSfx, ...] = ()`: todos los sonidos propios de la pieza; se descartan juntos si se omite.
  - `derivar(..., semilla: int = 0, cta: bool = True) -> Specs`.
  - Pieza `Pieza("cta", t, DURACION_CTA, {"tipo": ..., "texto": ...})`.
  - `verificar._tiempos(plan, dur, zonas: dict | None = None)`.

- [ ] **Step 1: Write the failing tests.** El ayudante `der` pasa `cta=False`; el resto de las pruebas de siempre no cambian. Pruebas nuevas:

```python
def test_derivar_tres_cta():
    s = derivar(Plan([M("comenta", 9.0, pregunta="¿Sí o no?")]), ZONAS, D, 30.0)
    cta_ = {p.params["tipo"]: p for p in s.piezas if p.clase == "cta"}
    assert set(cta_) == {"megusta", "comenta", "sigue"}
    assert cta_["sigue"].t == pytest.approx(26.7) and cta_["comenta"].params["texto"] == "¿Sí o no?"
    assert cta_["megusta"].params["texto"] == "¡Gracias!" and len(cta_["sigue"].sfx) == 4

def test_plan_antiguo_sin_comenta():
    s = derivar(Plan([]), ZONAS, D, 30.0)
    assert {p.params["tipo"] for p in s.piezas if p.clase == "cta"} == {"megusta", "sigue"}

def test_final_adelantado_con_cta():
    s = derivar(Plan([], {"texto": ["FIN"], "check": False}), ZONAS, D, 30.0)
    fin = next(p for p in s.piezas if p.clase == "etiqueta")
    assert fin.t + fin.dur == pytest.approx(26.7)

def test_cta_omitido_quita_sus_sonidos(tmp_path, monkeypatch):
    monkeypatch.setattr(rmod.cta, "frames_cta", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("emoji")))
    p = rmod.Pieza("cta", 1.0, 3.3, {"tipo": "megusta", "texto": "¡Gracias!"})
    ctx = rmod.RenderCtx(tmp_path / "v.mp4", ZONAS, tmp_path / "b", set(), [], None)
    assert rmod._render_pieza(p, D, 10, tmp_path / "s.mov", ctx) is None

def test_verificar_incluye_los_cta():
    from videopipeline.edicion import verificar
    plan = Plan([M("comenta", 9.0, pregunta="¿Sí o no?")])
    ts = verificar._tiempos(plan, 30.0, ZONAS)
    assert any(abs(t - 10.4) < 1e-6 for t in ts) and any(abs(t - 28.1) < 1e-6 for t in ts)
```

  Además, un test de `renderizar()` completo: que no falle cuando `renderizar` lee un `plan.validado.json` sin `comenta`. Puede ser el `test_renderizar_clip` de siempre, que ahora pinta me gusta y seguir con un `render_slot` real.

- [ ] **Step 2: Run** `... -m pytest -q tests/test_edicion_renderizar.py` → FAIL en las nuevas.

- [ ] **Step 3: Implement.**
  - `derivar`:
    - con `cta`, usa `tiempos_cta(plan, zonas, duracion)` para crear las piezas `cta`; el texto de `comenta` es su `pregunta` y el del resto, `cta.BURBUJA[tipo]`;
    - sus sonidos van en `Pieza.sfx` y en `sfx` con `cta.eventos`;
    - el `final` empieza en `inicio_final(duracion, cta)`;
    - las piezas `cta` entran en `ocupado` para los laterales;
    - `comenta` no pasa por el bucle de visuales.
  - `_render_pieza`: la clase `cta` va por la rama protegida de las piezas nuevas (omitir y borrar el destino si falla).
  - `renderizar`: descarta los `p.sfx` de toda pieza omitida.
  - Uso actual de `piezas[-1].sfx = sfx[-1]`: pasa a `(sfx[-1],)`.
  - `verificar.hoja`: lee `zonas` de `trabajo.json` y `_tiempos` añade `t + 1.4` por cada CTA de `tiempos_cta`.

- [ ] **Step 4: Run** `... -m pytest -q tests/test_edicion_renderizar.py tests/test_edicion_cta.py` → PASS.

- [ ] **Step 5: Commit** `git add videopipeline/edicion/renderizar.py videopipeline/edicion/verificar.py tests/test_edicion_renderizar.py && git commit -m "feat: render like, comment and follow CTAs in edited shorts"`

---

### Task 4: El público llega a Claude

**Files:**
- Modify: `videopipeline/edicion/__init__.py` (`encolar`)
- Modify: `videopipeline/shorts.py` (`_encolar_edicion` ~l.1066 y `editar_video` ~l.1181)
- Modify: `videopipeline/edicion/preparar.py` (`preparar`)
- Test: `tests/test_edicion_encolar.py`, `tests/test_edicion_trabajo.py` (o donde se pruebe `preparar`; búscalo con `grep -l "preparar(" tests`)

**Interfaces:**
- Consumes: `plan.inicio_final`, `cta.DURACION_CTA`, `cta.VENTANA_MEGUSTA`, `cta.MIN_DUR_MEGUSTA`.
- Produces:
  - `encolar(..., grupo: str | None = None, marca: str = "") -> list[Path]`, que guarda `"marca"` en `trabajo.json`;
  - `contexto.md` con `## Público` (el texto de la marca, sin espacios en los extremos, o «- sin contexto de marca»);
  - en `## Estilo`, la línea «- CTA: me gusta lo pone el código en un hueco libre de 3,3 s entre el segundo {a:g} y el {b:g}; seguir ocupa desde el segundo {c:g}; el `final`, si lo pones, acaba en el segundo {c:g}», o «- CTA: sin me gusta (vídeo corto); …» por debajo de 20 s.

- [ ] **Step 1: Write the failing tests.**
  - `test_encolar_guarda_la_marca`: `encolar(..., marca="Hablo a pymes")` → `json.loads(trabajo.json)["marca"] == "Hablo a pymes"`; sin el parámetro, `""`.
  - `test_preparar_seccion_publico`: con `"marca": "Hablo a pymes"` en `trabajo.json`, `contexto.md` contiene `"## Público\nHablo a pymes"`.
  - `test_preparar_sin_marca`: sin la clave, contiene `"## Público\n- sin contexto de marca"`.
  - `test_preparar_linea_cta`: con un vídeo de 60 s, la línea CTA dice `entre el segundo 15 y el 36` y `desde el segundo 56.7`.
  - `test_encolar_edicion_pasa_la_marca`: en `test_shorts.py`, `_encolar_edicion` con `config.contexto_marca = "X"` llega a `encolar(marca="X")` (sustituye `edicion.encolar`).
  - Lo mismo para `editar_video`.

- [ ] **Step 2: Run** los tests → FAIL.

- [ ] **Step 3: Implement.**
  - `marca` en `encolar` y en los dos que lo llaman (`config.contexto_marca`).
  - `preparar`: `## Público` después de `## Zonas`, y la línea CTA calculada con `inicio_final` y `VENTANA_MEGUSTA`.

- [ ] **Step 4: Run** `... -m pytest -q tests/test_edicion_encolar.py tests/test_edicion_trabajo.py tests/test_shorts.py` → PASS.

- [ ] **Step 5: Commit** `git commit -m "feat: pass the brand audience to the short editor"` (con los ficheros tocados).

---

### Task 5: Instrucciones de Claude y documentación

**Files:**
- Modify: `lanzador/edicion/SKILL.md`
- Modify: `docs/DEVELOPMENT.md` (sección de edición de shorts; busca `DURACION_FINAL` o «Editar con Claude»), `README.md`, `README.es.md` (una línea cada uno donde se describe «Editar con Claude»)
- Test: `tests/test_edicion_agente.py` si comprueba el contenido de `SKILL.md` (mira qué afirma). Si no, ninguno.

- [ ] **Step 1: `SKILL.md`.**
  - En el ejemplo de `plan.json`, añade `{"t": 41.20, "palabra": "inteligente", "tipo": "comenta", "pregunta": "¿Dejarías que una IA mande en tu empresa?"}`.
  - En la tabla, la fila `comenta`: «Obligatorio, uno solo, salvo que el contexto diga que no cabe. Justo al acabar la frase más polémica: `palabra` es la última palabra de esa frase. Dura 3,3 s y ocupa la zona superior en exclusiva (ni emojis ni iconos a la vez)».
  - Sección nueva «## La pregunta de comenta», con las 7 reglas y los 3 ejemplos de la sección 5 del spec, copiados.
  - En «Reglas»: me gusta y seguir los pone el código; deja libre el hueco y la cola que indica la línea `CTA` de `## Estilo`; `## Público` dice a quién se dirige el canal.
  - En el paso 5: comprobar que la pregunta se lee entera.

- [ ] **Step 2: Docs.**
  - `DEVELOPMENT.md`: un párrafo «CTAs» (qué pone el código y qué Claude, `cta.py`, el final adelantado, `marca` en `trabajo.json`).
  - En cada README, una línea: «Cada short editado lleva tres llamadas a la acción animadas: me gusta, comentar (con una pregunta sobre el momento más polémico) y Sígueme.» La versión inglesa va en `README.md`.

- [ ] **Step 3: Run** la suite completa `QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -q` → todo PASS (anota el número).

- [ ] **Step 4: Commit** `git commit -m "docs: tell the short editor about the comment CTA"` (con `SKILL.md`, docs y READMEs).

---

### Task 6: Prueba real (la hace la sesión principal, no un subagente)

- [ ] Copia un trabajo hecho (`~/TSOTS/edicion/hechos/neuralColiseo - 02 - Arma legendaria del cofre`) al scratchpad, con `video.mp4` desde `~/Downloads/neuralColiseo/02 - Arma legendaria del cofre.mp4`.
- [ ] Añade `marca` a su `trabajo.json`, y añade un `comenta` en 41,2 s («¿Dejarías que una IA mande en tu empresa?») a su `plan.json`, quitando lo que choque.
- [ ] Ejecuta desde el worktree `validar_plan`, `renderizar` y `verificar`. Revisa la hoja y unos fotogramas: los tres CTA se ven arriba, no tapan subtítulos ni título, el final está adelantado y hay sonido.
- [ ] Pásale al usuario el vídeo resultante antes de abrir la PR.
