# Caption, X y LinkedIn con las frases del vídeo: plan de implementación

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** El caption, el post de X y el de LinkedIn se componen con frases literales de la transcripción.

**Architecture:** El modelo de Ollama recibe las frases numeradas y devuelve bloques `{desde, hasta}`. Un módulo puro nuevo, `videopipeline/frases.py`, parte la transcripción, valida los bloques y compone el texto. `caption.generar` y `linkedin.generar` lo usan sin cambiar lo que devuelven.

**Tech Stack:** Python 3.11, Ollama (`chat_json`), PySide6, pytest, gettext.

**Spec:** `docs/superpowers/specs/2026-12-20-texto-con-mis-frases-design.md`

## Global Constraints

- Rama `feature/texto-con-mis-frases`; PR contra `develop`. Nunca push a `develop` ni `main`.
- Commits en inglés, sin atribución de IA. PR en español con qué cambia, por qué, cómo se ha verificado y qué hay que saber.
- Código, comentarios y textos de interfaz en español. Cadenas nuevas: `lanzador/traducir.sh` y `locale/en/LC_MESSAGES/tsots.po`.
- Antes de cada commit, suite completa en verde: `QT_QPA_PLATFORM=offscreen /Users/albercv/Documents/personalProjects/limpiadorVideo/.venv-clearvoice/bin/python -m pytest -q`, desde el worktree `tsots-lanzamiento`. Si falta `checkpoints`, enlace temporal al de `limpiadorVideo` y quitarlo al acabar.
- No hacer `checkout` ni `pull` en `limpiadorVideo` (es la app instalada).
- Límites: caption 200 palabras, X 250 caracteres, LinkedIn 2500 caracteres.
- `Caption`, `escribir_md`, `leer_md` y los `.md` no cambian.
- Español e inglés.

## Review Focus

1. Transcripción sin puntuación: el caption no puede salir vacío (tarea 1).
2. Bloques disparatados del modelo (texto, booleanos, al revés, fuera de rango): se usan las primeras frases (tarea 1).
3. Puntos dentro de números («Fable 5.2»): no parten la frase (tarea 1).
4. Vídeo de una sola frase: caption y LinkedIn son esa frase, sin error (tareas 2 y 3).
5. Cierre con «enlace en bio»: se pega tal cual (tarea 3).

---

### Task 1: Módulo `frases`

**Files:**
- Create: `videopipeline/frases.py`, `tests/test_frases.py`

**Interfaces (Produces):**
- `MAX_FRASE = 400`
- `ESQUEMA_BLOQUES: dict`: array de objetos con `desde` y `hasta` enteros, ambos obligatorios.
- `partir(transcripcion: str, max_palabras: int) -> list[str]`
- `numerar(frases: list[str]) -> str`: líneas `"0. …"`.
- `componer(frases: list[str], bloques: object, cabe: Callable[[str], bool]) -> str`

- [ ] **Step 1: Tests que fallan**

```python
from videopipeline.frases import MAX_FRASE, componer, numerar, partir

F = ["Uno.", "¿Dos?", "¡Tres!", "Cuatro."]
TODO = lambda t: True

def test_parte_por_puntuacion_y_no_por_los_decimales():
    assert partir("Desde Fable 5.2 cambia. ¿Y tú? Sí", 100) == ["Desde Fable 5.2 cambia.", "¿Y tú?", "Sí"]

def test_el_recorte_no_deja_media_frase():
    assert partir("Uno dos. Tres cuatro cinco. Seis.", 4) == ["Uno dos."]

def test_sin_puntuacion_se_trocea_por_debajo_del_maximo():
    texto = " ".join(["palabra"] * 300)
    trozos = partir(texto, 1000)
    assert len(trozos) > 1 and all(len(t) <= MAX_FRASE and t in texto for t in trozos)

def test_numerar():
    assert numerar(["a.", "b."]) == "0. a.\n1. b."

def test_cada_bloque_es_un_parrafo_en_el_orden_original():
    bloques = [{"desde": 2, "hasta": 3}, {"desde": 0, "hasta": 0}]
    assert componer(F, bloques, TODO) == "Uno.\n\n¡Tres! Cuatro."

def test_los_solapes_no_repiten_y_hasta_se_recorta():
    bloques = [{"desde": 0, "hasta": 1}, {"desde": 1, "hasta": 99}]
    assert componer(F, bloques, TODO) == "Uno. ¿Dos?\n\n¡Tres! Cuatro."

def test_la_que_no_cabe_se_salta():
    assert componer(["Corta.", "Muy muy larga.", "Fin."], [{"desde": 0, "hasta": 2}],
                    lambda t: len(t) <= 12) == "Corta. Fin."

@pytest.mark.parametrize("bloques", [None, "x", [], [1], [{"desde": "0", "hasta": 1}],
    [{"desde": True, "hasta": 1}], [{"desde": 3, "hasta": 1}], [{"desde": 9, "hasta": 12}],
    [{"desde": -2, "hasta": 0}]])
def test_seleccion_invalida_usa_las_primeras_frases(bloques):
    assert componer(F, bloques, lambda t: len(t) <= 10) == "Uno. ¿Dos?"

def test_si_no_cabe_ninguna_sale_vacio():
    assert componer(["Demasiado larga."], [], lambda t: False) == ""
```

- [ ] **Step 2:** `pytest tests/test_frases.py -q` → FAIL, no existe el módulo.
- [ ] **Step 3: Implementar.** `partir`: corta en `(?<=[.?!…])\s+`; si el texto supera `max_palabras`, recorta por palabras y descarta el último trozo si no acaba en `.?!…` y queda algún otro; un trozo de más de `MAX_FRASE` caracteres se parte por comas y, si aún no cabe, por palabras. `componer`: prueba las frases una a una con `cabe` sobre el texto resultante; párrafos con `\n\n`, frases con espacio.
- [ ] **Step 4:** `pytest tests/test_frases.py -q` → PASS.
- [ ] **Step 5:** Suite completa y commit (incluye spec y plan): `feat: add transcript sentence picker`

### Task 2: Caption y post de X

**Files:**
- Modify: `videopipeline/caption.py`, `tests/test_caption.py`

**Interfaces:**
- Consumes: todo lo de la tarea 1.
- Produces: `caption.generar(transcripcion, contexto_marca, modelo, cliente=chat_json, idioma="es", terminos=(), cierre="") -> Caption`
- `MAX_PALABRAS_CAPTION = 200`, `MAX_POST_X = 250` (se va `MIN_POST_X`).
- `ESQUEMA["properties"]`, en este orden: `titulo`, `bloques_caption`, `bloques_x`, `palabras_clave`, `hashtags`. Obligatorios: todos.

- [ ] **Step 1: Tests que fallan.** Adaptar `_respuesta_ok()` al esquema nuevo (lo que necesite un `Caption` directo, en un ayudante aparte) y añadir:

```python
T = "Anthropic limita Opus. Ya pasaba desde junio. ¿Quién decide?"

def _gen(datos, **kw):
    base = {"titulo": "T", "palabras_clave": ["opus"], "hashtags": ["#opus"]}
    return cap.generar(kw.pop("transcripcion", T), "", "m", cliente=lambda *a: base | datos, **kw)

def test_caption_y_x_son_frases_literales():
    c = _gen({"bloques_caption": [{"desde": 0, "hasta": 0}, {"desde": 2, "hasta": 2}],
              "bloques_x": [{"desde": 1, "hasta": 1}]})
    assert c.caption == "Anthropic limita Opus.\n\n¿Quién decide?"
    assert c.post_x == "Ya pasaba desde junio."

def test_sin_bloques_usa_las_primeras_frases_y_no_falla():
    assert _gen({}).caption == T

def test_el_cierre_va_al_final_del_caption_y_no_en_x():
    c = _gen({}, cierre="  Sígueme (enlace en bio).  ")
    assert c.caption == f"{T}\n\nSígueme (enlace en bio)."
    assert "bio" not in c.post_x

def test_x_vacio_si_ninguna_frase_cabe():
    larga = "palabra " * 40 + "fin."
    assert _gen({}, transcripcion=larga).post_x == ""

def test_caption_no_pasa_de_200_palabras():
    t = " ".join("Una frase de cinco palabras." for _ in range(80))
    assert len(_gen({"bloques_caption": [{"desde": 0, "hasta": 79}]}, transcripcion=t).caption.split()) == 200

def test_un_solo_video_de_una_frase():
    assert _gen({}, transcripcion="Hola a todos.").caption == "Hola a todos."

@pytest.mark.parametrize("idioma", ["es", "en"])
def test_el_modelo_recibe_las_frases_numeradas(idioma):
    usuario = cap.construir_mensajes(T, "", idioma)[1]["content"]
    assert "0. Anthropic limita Opus." in usuario and "2. ¿Quién decide?" in usuario
```

- [ ] **Step 2:** `pytest tests/test_caption.py -q` → FAIL.
- [ ] **Step 3: Implementar.** `_SYSTEM_ES` y `_SYSTEM_EN`: `titulo`, `palabras_clave` y `hashtags` como hoy; en lugar de `caption` y `post_x`, `bloques_caption` (2 a 4 bloques de frases consecutivas, el primero engancha y cada uno se entiende solo, unas 8 frases) y `bloques_x` (un bloque de 1 o 2 frases). El contexto de marca pasa a decir que solo afecta al título. `_validar` recibe las frases y el cierre y deja de exigir `caption`. Se borra `_limpiar_post_x` y sus tests. `test_hashtags_se_generan_despues…` compara con `bloques_caption`.
- [ ] **Step 4:** `pytest tests/test_caption.py -q` → PASS.
- [ ] **Step 5:** Suite completa y commit: `feat: build captions from the speaker's own sentences`

### Task 3: Post de LinkedIn

**Files:**
- Modify: `videopipeline/linkedin.py`, `tests/test_linkedin.py`

**Interfaces:**
- Consumes: todo lo de la tarea 1.
- Produces: `linkedin.generar(transcripcion, contexto_marca, modelo, cliente=chat_json, idioma="es", cierre="") -> tuple[str, list[str]]`
- `ESQUEMA`: `bloques`, `hashtags`, `ideas`.

- [ ] **Step 1: Tests que fallan.** Sustituir los tests de texto corto, corte por párrafo, respuesta inválida, ejemplo, «enlace en bio» y hashtags duplicados por:

```python
T = "Gancho claro. Idea principal. ¿Qué opinas?"

def _post(datos, t=T, **kw):
    return generar(t, "", "m", cliente=lambda *a: {"hashtags": ["#ia"]} | datos, **kw)[0]

def test_post_literal_con_hashtags():
    assert _post({"bloques": [{"desde": 0, "hasta": 0}, {"desde": 2, "hasta": 2}]}) == "Gancho claro.\n\n¿Qué opinas?\n\n#ia"

def test_cierre_tal_cual_antes_de_los_hashtags():
    assert _post({}, cierre="Escríbeme (enlace en bio).") == f"{T}\n\nEscríbeme (enlace en bio).\n\n#ia"

def test_video_de_una_frase_no_falla():
    assert _post({}, t="Hola.") == "Hola.\n\n#ia"

def test_el_texto_con_cierre_no_pasa_del_maximo():
    t = " ".join("Una frase de relleno." for _ in range(300))
    texto = _post({"bloques": [{"desde": 0, "hasta": 299}]}, t=t, cierre="Fin.")
    assert len(texto.rsplit("\n\n", 1)[0]) <= MAX_CARACTERES and texto.endswith("Fin.\n\n#ia")

def test_transcripcion_vacia_falla():
    with pytest.raises(PasoFallido):
        _post({}, t="  ")
```

Los tests de hashtags e ideas se quedan, con `bloques` en vez de `texto`.

- [ ] **Step 2:** `pytest tests/test_linkedin.py -q` → FAIL.
- [ ] **Step 3: Implementar.** Prompts nuevos en los dos idiomas: `bloques` (bloques consecutivos que formen el post, el primero engancha), `hashtags` e `ideas` como hoy, incluida la regla de no nombrar lo que no esté en la transcripción. Borrar `EJEMPLO_ES`, `MIN_CARACTERES`, `MIN_ACEPTADO`, `_cortar_por_parrafo`, `_limpiar` y sus expresiones regulares. El hueco para las frases es `MAX_CARACTERES` menos el cierre.
- [ ] **Step 4:** `pytest tests/test_linkedin.py -q` → PASS.
- [ ] **Step 5:** Suite completa y commit: `feat: build LinkedIn posts from the speaker's own sentences`

### Task 4: Campo «Cierre» y documentación

**Files:**
- Modify: `videopipeline/config.py`, `videopipeline/pipeline.py`, `videopipeline/difusion.py`, `videopipeline/reproceso.py`, `app/settings.py`, `app/widgets/dialogo_marca.py`, `app/main.py`, `tests/falsos_pipeline.py`, `locale/`, `README.md`, `README.es.md`
- Test: `tests/test_app_perfiles.py`, `tests/test_app_widgets.py`, `tests/test_pipeline.py`, `tests/test_difusion.py`

**Interfaces:**
- Consumes: el parámetro `cierre` de las tareas 2 y 3.
- Produces: `PipelineConfig.cierre: str = ""`; `Ajustes.cierre` (por perfil, clave global `caption/cierre`); `DialogoMarca(texto_inicial="", parent=None, perfil="", cierre="")` con `texto_cierre() -> str`; `difusion.preparar(..., cierre: str = "")`.

- [ ] **Step 1: Tests que fallan.**
  - `test_app_perfiles.py`: `cierre` se guarda por perfil, igual que `contexto_marca`, y vale `""` por defecto.
  - `test_app_widgets.py`: `DialogoMarca("m", cierre="  Sígueme.  ").texto_cierre() == "Sígueme."`.
  - `test_pipeline.py`: con `cierre="Fin."`, `generar_caption` recibe `cierre="Fin."` (el falso de `falsos_pipeline.py` acepta `cierre=""` y lo apunta).
  - `test_difusion.py`: `preparar(..., cierre="Fin.")` deja un `.linkedin.md` con `Fin.` antes de los hashtags.
- [ ] **Step 2:** correr esos cuatro ficheros → FAIL.
- [ ] **Step 3: Implementar** el recorrido `Ajustes` → `PipelineConfig` → `_fase_caption` y `reproceso` → `difusion.preparar` → `_post_linkedin`. Los shorts lo heredan por `_fase_caption`. Textos del diálogo:
  - Ayuda: «Quién eres y a quién hablas. Se envía al modelo para el título; los hashtags salen solo de lo que se dice en el vídeo.»
  - Etiqueta del segundo campo: «Cierre: se pega tal cual al final del caption y del post de LinkedIn.»
- [ ] **Step 4:** `lanzador/traducir.sh`, traducir al inglés las dos cadenas en `tsots.po`, `lanzador/traducir.sh --solo-mo`.
- [ ] **Step 5:** Actualizar en los dos README las secciones de Caption SEO y LinkedIn: frases literales, campo de cierre, y que el contexto de marca ya no redacta el texto. Revisar también la mención a `--marca` de la CLI.
- [ ] **Step 6:** Suite completa → PASS. Commit: `feat: add a fixed closing text and document literal captions`

### Task 5: TikTok con valores por defecto

**Files:**
- Modify: `app/widgets/dialogo_publicar.py` (`_poner_privacidades`, casillas de TikTok, `_al_consultar_ajustes_tiktok`), `tests/test_app_cumplimiento.py`, `README.md`, `README.es.md`, `docs/superpowers/specs/2026-11-18-cumplimiento-redes-design.md`

**Interfaces:** sin cambios. `DialogoPublicarShorts` lo hereda. `Opciones` de `redes/modelo.py` no cambia.

- [ ] **Step 1: Tests que fallan.** Cambiar los que esperan «Elige…» y casillas sin marcar:
  - Con permisos que incluyen `PUBLIC_TO_EVERYONE`: `combo_privacidad_tiktok.currentData() == "PUBLIC_TO_EVERYONE"` y las tres casillas `isChecked()`.
  - Sin `PUBLIC_TO_EVERYONE` (cuenta privada): sigue en «Elige quién puede verlo…».
  - Interacción desactivada en la cuenta: sin marcar y deshabilitada.
  - Un diálogo nuevo vuelve a los valores por defecto aunque el anterior se cambiara.
- [ ] **Step 2:** `pytest tests/test_app_cumplimiento.py -q` → FAIL.
- [ ] **Step 3: Implementar.** Las tres casillas nacen marcadas; `_al_consultar_ajustes_tiktok` hace `setChecked(not apagada)`; `_poner_privacidades` selecciona `PUBLIC_TO_EVERYONE` si está en la lista.
- [ ] **Step 4:** `pytest tests/test_app_cumplimiento.py -q` → PASS.
- [ ] **Step 5:** Actualizar los dos README (publicación directa de TikTok) y anotar en la spec del 18 de noviembre que el antiobjetivo sobre privacidad y permisos queda revocado el 2026-12-20 por decisión del usuario, sabiendo que las normas de TikTok prohíben esos valores por defecto.
- [ ] **Step 6:** Suite completa y commit: `feat: preselect public visibility and interactions for TikTok`

### Task 6: Prueba con vídeos reales y PR

**Files:** ninguno del repo (salidas en el scratchpad).

- [ ] **Step 1:** Comprobar que el glosario se aplica en las rutas de pipeline (`_transcribir`) y reproceso (`_palabras`). Si alguna usa la transcripción sin corregir, arreglarlo con su test.
- [ ] **Step 2:** Con el modelo configurado en la app (`caption/modelo`, por defecto `qwen3.5:9b`), generar caption, X y LinkedIn con los `generar` nuevos para `anthropicNerf` y dos `transcripcion.txt` de `~/TSOTS/blog/hechos/`. Comprobar que cada frase es subcadena de su transcripción.
- [ ] **Step 3:** Enviar los textos al usuario para que los pase por GPTZero. No escribir en el PR que pasan hasta tener sus cifras.
- [ ] **Step 4:** Push de la rama y PR contra `develop`. La descripción avisa de que los valores por defecto de TikTok incumplen sus Content Sharing Guidelines.
