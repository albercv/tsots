# The Silence of the Shorts — development notes

Desktop app (PySide6) that cleans a video's audio with ClearVoice
(MossFormer2_SE_48K), cuts silences with auto-editor, optionally
transcribes/burns subtitles with Whisper and writes an SEO caption
with a local LLM through Ollama. User docs: `README.md` / `README.es.md`.

## Running

Double-click `TheSilenceOfTheShorts.command`, or from a terminal:

```bash
./TheSilenceOfTheShorts.command
```

CLI without GUI:

```bash
source .venv-clearvoice/bin/activate
python limpiarVideo.py input.mov output.mp4 [--caption --marca "…"]
```

## System requirements (Homebrew)

```bash
brew install python@3.11 ffmpeg ffmpeg-full auto-editor gettext
brew install --cask ollama-app && ollama pull qwen3.5:9b   # SEO caption
```

- `ffmpeg` / `ffprobe`: audio extraction and remux.
- `ffmpeg-full`: the only build with the `ass` filter (libass) needed to
  burn subtitles. Looked up at `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg`
  (see `videopipeline/steps.py`).
- `auto-editor`: silence cutting.

`instalar.command` does all of this idempotently; `lanzador/construir_app.sh`
rebuilds the app bundle.

## Python environment (recreate if the folder moves)

The venv bakes absolute paths. If you move the folder, delete and recreate:

```bash
rm -rf .venv-clearvoice
/opt/homebrew/opt/python@3.11/bin/python3.11 -m venv .venv-clearvoice
.venv-clearvoice/bin/python -m pip install -r requirements.txt
.venv-clearvoice/bin/python -m pip install -e .
```

`requirements.txt` pins arm64 wheels (torch, PySide6): Apple Silicon only.

## Models

- `checkpoints/MossFormer2_SE_48K/` (221 MB) is NOT in git; the installer
  downloads it from HuggingFace. If missing, ClearVoice downloads it on
  first use.
- Whisper runs on two engines with the same model names (`small`, `medium`,
  `turbo`; default `turbo` = large-v3-turbo). `mlx-whisper` uses the Apple
  GPU and needs macOS 14+ (`mlx-community/whisper-*` repos, ~10x faster
  than CPU). On macOS 13 mlx is not installed (marker in
  `requirements.txt`) and `faster-whisper` on CPU is used instead. The
  choice is automatic (`subtitles.usa_mlx()`). Models live in the global
  cache `~/.cache/huggingface/hub/` and are downloaded on first use
  (turbo ~1.6 GB).
- Ollama models are managed by Ollama (`ollama list`). The GUI lists them
  from `GET /api/tags` and disables the ones that exceed the GPU memory
  budget (75 % of RAM minus 1.5 GB of context, see `videopipeline/ollama.py`).

## Branches and releases

**Nobody pushes to `develop` or `main`. Every change goes in through a
pull request.** The repository ruleset requires it; as an admin GitHub lets
you bypass it and warns "Bypassed rule violations". Treat that warning as a
mistake, never as a shortcut.

- `main`: stable. Only receives PRs from `develop`, once the full test suite
  passes and the app has been smoke-tested. Every release is an annotated tag
  `vX.Y.Z` on `main`. Users install from here. A PR opened against `main`
  from any other branch is moved to `develop` automatically
  (`.github/workflows/retarget-pr.yml`).
- `develop`: integration branch and GitHub default. Receives PRs from
  short-lived branches.
- `feature/*`, `fix/*`, `docs/*`: branches off `develop`, one per change.

Day to day:

```bash
git checkout develop && git pull
git checkout -b feature/my-change
# ...commits...
git push -u origin feature/my-change
gh pr create --base develop --fill
```

Merge the PR on GitHub with **Create a merge commit**, then delete the
branch.

To cut a release:

```bash
gh pr create --base main --head develop --title "Release vX.Y.Z" --body "..."
# after merging it on GitHub:
git checkout main && git pull
git tag -a vX.Y.Z -m "vX.Y.Z: summary"
git push origin vX.Y.Z
gh release create vX.Y.Z --title "vX.Y.Z" --notes "..."
```

## Tests

```bash
QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -m "not slow and not lenta"
```

Add `-m slow` for the integration tests that load the real models (and
call the real Ollama if it is running; they skip otherwise).

Tests never reach the Internet or the real Keychain: an autouse fixture in
`tests/conftest.py` blocks outbound `httpx` traffic and routes every
`security` call to an in-memory Keychain (`tests/redes_falsos.py`); `slow`
tests may only reach Hugging Face (Whisper model). Another autouse fixture
makes every real modal dialog (`exec()`, the `QMessageBox`/`QFileDialog`/
`QInputDialog` statics) raise instead of blocking the offscreen run forever;
tests that need one replace it with `monkeypatch`. The only
exception to the network rule is the `lenta` marker, for tests that use the
real account: `tests/test_redes_real.py` uploads a 5 s test video to **TikTok
as a draft only**, and `tests/test_redes_real_programar.py` schedules one 30
days ahead and cancels it. Both use the key in the Keychain and the profile
from Networks… (or `TSOTS_PERFIL_REDES`), and skip when there is no key.

`pytest.ini` deselects them by default, but any `-m` on the command line
replaces that filter (`-m "not slow"` selects them too). So `tests/conftest.py`
also skips every `lenta` test unless `TSOTS_REAL_NETWORK_TESTS=1` is set. Set
it only for that one command; never export it in your shell:

```bash
TSOTS_REAL_NETWORK_TESTS=1 QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -m lenta tests/test_redes_real.py -s
```

## Claude Code

`.claude/` holds the setup for Claude Code sessions opened in this repository
(it does not reach the headless `claude -p` agents, which run in their own
job folders):

- `hooks/guardia_git.py` (PreToolUse on Bash, wired in `settings.json`),
  only for git/gh commands on this repository:
  - denies pushes that write or delete `develop`/`main` in the forms its
    tests cover: explicit refspecs (`HEAD:main`, `+x:develop`,
    `refs/heads/…`), `--all`/`--mirror`/`--delete`, a bare `git push` while
    on them, behind `cd …&&`, `git -C`, redirections and pipes;
  - denies commits, PRs and releases with AI attribution;
  - runs `pytest -q` (slow tests included, about 100 s) before every
    `git commit` and denies it when the suite fails. In a worktree it uses
    the main checkout's `.venv-clearvoice`.

  It is a safety net, not a parser of every shell form. Tests:
  `tests/test_guardia_git.py`.
- Skills, invoked only by the user: `/release [vX.Y.Z]` (release PR, tag,
  GitHub release, cleanup) and `/pr` (checks, tests, push, PR against
  `develop` with the usual body).
- Subagents: `test-runner` (runs the suite, reports only failures) and
  `revisor-credenciales` (read-only review of Keychain/publishing changes).

## Architecture

```
app/                 PySide6 GUI (main window, queue model, worker, widgets)
videopipeline/       pipeline (steps, subtitles, caption, opening title,
                     glossary, ollama client, errors → diagnostics, runner
                     subprocess, i18n)
videopipeline/redes/ publishing to TikTok, YouTube, Instagram, X, Facebook
clearvoice/          ClearVoice library (upstream, Apache-2.0)
lanzador/            native launcher + build script for the .app bundle
lanzador/blog/       agent the app starts to draft blog posts (see Blog agent)
locale/              gettext catalogs (see Translations)
tests/               pytest + pytest-qt
```

Main window (`app/main.py`): header on top; drop zone and queue on the
left; on the right, the option sections (`PanelOpciones`, one
`SeccionPlegable` per group from `app/widgets/seccion_plegable.py`, joined
by an `Acordeon` that keeps exactly one open) inside a `QScrollArea`, and
below it, outside the scroll and with a fixed height, a `QTabWidget` with
`VistaPrevia` and `PanelCaption`. Controls live in each section's
`contenido`, so enable/disable logic never touches the headers, and
`valores()` does not depend on which section is open.

The GUI never runs the pipeline in-process: `app/worker.py` launches
`python -m videopipeline.runner --config <json>` and parses JSON progress
lines (`step/total/label/percent`, `warning`, `error` + `diagnostico`,
`done`). Heavy imports (torch, mlx, faster-whisper) therefore only happen in
the subprocess.

### Fichas y reproceso

A *ficha* (record) remembers what was done to one video so a later pass
reuses it instead of starting over. Design:
`docs/superpowers/specs/2026-11-01-reprocesar-design.md`. The CLI
(`limpiarVideo.py`, `limpiarAudio.py`) does not use records.

| Module | Role |
|---|---|
| `videopipeline/ficha.py` | `Ficha`, `Artefacto`, `Huella`; storage (`guardar`, `cargar`, `olvidar`, `ocupa`) and recognition (`reconocer`). No Qt. |
| `videopipeline/reproceso_plan.py` | Pure logic, writes nothing: `revisar` (what to ask before Process), `planificar` (ordered list of `Accion`s). Rules R0–R10. |
| `videopipeline/reproceso.py` | `ejecutar`: runs a plan, one method per `Accion`, saving the record after each. |
| `videopipeline/runner.py` | The `reproceso` key (below). |
| `app/queue_model.py`, `app/widgets/dialogo_reproceso.py`, `app/main.py` | Queue summary and size, "Process again", "Forget this video", the "Steps already done" dialog. |

**Where records live.** `fichas/<id>/` in the app folder, next to
`audio_procesado/` (`DIR_FICHAS = BASE_DIR / "fichas"`; both gitignored).
`<id>` is `uuid4().hex[:12]`. `desinstalar.command` deletes the folder;
"Forget this video" deletes one record (`olvidar`) and never touches the
outputs. The folder holds:

- `ficha.json`: original, outputs, artifacts and their settings, and the
  fingerprint (`Huella`: real path, size, mtime) of every file it
  recognises. Written atomically: hidden temp file, then `replace`.
  `cargar` returns `None` for a missing file, and for a damaged one
  (type-checked, so a valid JSON that is not a record counts too) with a
  log warning; it never breaks the queue. `perfil` is the publishing
  profile the video was processed for (the Publish dialog preselects it).
- the artifact files below, and `tmp/` for the pass in progress (emptied
  at the start, deleted at the end, whatever the outcome).
- `original.<ext>`: only for an old output that has no known original and
  is about to be overwritten; it is moved here first. It stays when the
  real original is adopted later, and "Forget this video" names any
  `original.*` it is about to delete.

**Artifacts and keys.** `Ficha.artefactos` maps a key to an `Artefacto`
(`clave`, `archivo`, `ajustes`, `linea_tiempo`). An artifact is valid if
its file exists and its `clave` (and `linea_tiempo`, where it applies)
equals what the planner computes now. `clave()` is a short hash of the
settings that matter. The timeline of the base is `clave(audio, silencios)`
when it was cut and, uncut, `Ficha.linea_original()`: `"original"` with a
real original, `"legado"` when the old final (or its copy in the record)
stands in for it. Planner and executor use the same helper.

| Key | File in `fichas/<id>/` | `clave` hashes | `ajustes` holds |
|---|---|---|---|
| `audio` | `audio_limpio.flac` | task + model | `tarea`, `modelo`; `linea_tiempo` is that of the video it was cleaned from (R9) |
| `base` | `base.mp4`, or none when the final is the base (R3) | settings of the steps applied + timeline | `{"audio": …, "silencios": …}`, only the steps applied |
| `transcripcion` | `transcripcion.json` | language, Whisper model, glossary key | the same; `linea_tiempo` is that of the base it came from |
| `titulo` | none: the text is the whole artifact | `clave(texto)` | `{"texto": …}`, from the transcript (action `TITULO`); no timeline, so valid while present |
| `horizontal` | none: the final `.mp4` is in `ficha.final` | timeline + subtitle settings + title text | `{"subtitulos": …}` if burned, `"titulo"` if it has a title |
| `caption` | `caption.md` (the `.md` next to the final is a copy) | `modelo_caption` | `{"caption": …}` |
| `seguimiento` | `cara.cmd` | timeline of the base only: the picture depends on the cuts, not the audio | `x_inicial` |
| `vertical` | none: `ficha.vertical`, or `ficha.final` if it is the only output | timeline + framing (+ subtitle and title settings) | `{"vertical": …}`, `{"subtitulos": …}` if burned, `"titulo"` if it has a title |

`Ficha.pasos_hechos()` derives the ✓ in the queue from these.
`ficha.desactualizado` (`{"vertical"}`) marks an output that no longer
matches its base.

**Opening title in a record.** `TITULO` is an internal action, not a
panel step, and asks nothing in the reprocess dialog. It runs between
`TRANSCRIBIR` and `QUEMAR` (progress label "Generando título"). The text
is generated when it is missing (box just ticked, new video, or a new
subtitle transcript, e.g. "redo the subtitles"), reused when only the cut
changes and no subtitles are burned (with subtitles, a new cut means a new
transcript, hence a new title), and not touched by redoing the caption. If
regenerating fails, the previous title stays and is the one burned. Ticking
or unticking the box re-burns only the outputs the app made, still on disk
and unchanged since (its `Huella` matches the file), whose base still holds,
and only on a record with a true original (`Ficha.original_verdadero()`):
horizontal and vertical, without the R7 question. An output the user edited
or deleted outside the app is never touched for the title alone. It does not
transcribe again when the record already has a transcript; with none (e.g. a
video processed without subtitles or caption), ticking the box transcribes
first. On legacy or adopted outputs, or when no base can be rebuilt, the title
is only added when that output is rebuilt for another reason. Without a true
original the old final stands in for it and may already carry subtitles or a
title, so no title is burned on it at all (R2, wider than
`subs_quemados_sin_base`). With the box on and the model
unavailable, each "Process again" retries the title and burns it again.
The title text is part of the `clave` of the burned outputs, so a different
title re-burns them.

**Rules.** Implemented in `reproceso_plan.py` (the executor only does what
the plan says); numbers match comments in the code.

| Rule | In short |
|---|---|
| R0 | An artifact is reused if its `clave` matches; otherwise it is redone from the nearest valid ancestor, never further back. Redoing it invalidates what depends on it, nothing it depends on. |
| R1 | Unticking a step keeps what exists (caption, subtitles). |
| R2 | Subtitles are never burned over a video that has them: always onto the base. |
| R3 | The base is kept apart (`base.mp4`) only if the final has subtitles; without them the final is the base. |
| R4 | The caption depends on the text, not the timing: cutting silences or redoing subtitles does not touch it. |
| R5 | Any transcript serves the caption, whatever its timeline; with none, only the final's audio is transcribed (no video encode). |
| R6 | A step already done with other settings is "done, with other settings": ask, and keep by default. |
| R7 | If the base, transcript or subtitle design changes and a vertical exists, offer to regenerate it; if declined, mark it `desactualizado`. |
| R8 | What is redone unasked (subtitles after a cut, an outdated vertical) uses the settings saved in the record: subtitle design, language, Whisper model, framing. Glossary and brand context are the current ones. |
| R9 | Cleaned audio is tied to its timeline. If it was cleaned from an already-cut base and the cut changes, the audio is cleaned again from the whole original (the only case). |
| R10 | The app replaces its own outputs instead of duplicating them: when a vertical-only video gains a horizontal, `x_vertical.mp4` is deleted and `x_limpio.mp4` + `x_limpio_vertical.mp4` are written; the `.md` and `.srt` move with the final. Only files the record lists, with a matching fingerprint, are ever deleted. |

**Recognition (`reconocer`).** A dragged file belongs to a record if its
real path is the original's or an output's and size and mtime match. If
the path matches but the fingerprint does not (edited outside the app),
the user is warned and the record drops that fingerprint and what only
described that file (`_soltar`); nothing else is deleted. An edited
original is adopted back into its record; an edited output starts a new
legacy record. Outputs written before records existed (`*_limpio.mp4`,
`*_vertical.mp4`) become a *legacy* record: the file is its own final and
overwrites itself, and a `.md` / `.srt` next to it are imported as caption
and transcript (an `.srt` also sets `subs_quemados_sin_base`, which blocks
subtitles and subtitled verticals until the original is dragged in).

Dragging the real original later adopts (`_adoptar`) the record whose final
is its computed output (horizontal, vertical-only, or else the companion
`x_limpio_vertical.mp4`) when that record has no real original
(`Ficha.original_verdadero()`: `original` missing, `legado`, or the copy in
the record folder), instead of creating a second one with the same
outputs. An output on disk that no record owns is adopted the same way,
with a warning (it may be another video's), unless it is more than 1 s
longer than the original (`duracion_video`; adopted if it cannot be
measured). Adopting drops `audio`, `base`, `seguimiento`, `horizontal`,
`vertical` and any transcript not on the `"legado"` timeline: they were
made from the old final. A dropped horizontal with subtitles sets
`subs_quemados_sin_base`; an existing vertical is marked `desactualizado`.
A record without outputs gets `name (2)` when another record uses its
outputs or a file it does not own is in the way (`_nombre_libre`), both
when it is created and when Process moves it to the current output folder
(`mover_salidas`).

**Writes.** Outputs are written to a hidden temp (`.{stem}_tmp{suffix}`)
and replace the previous file only when complete; moves across folders use
`shutil.move` (the output folder can be on another disk). The record is
saved after each action with only what finished, so a cancelled or failed
pass leaves the earlier outputs and record as they were.
`_comprobar_propio` refuses to replace or delete a file the record does
not list or that changed outside the app; `ejecutar` checks every
destination once before the first action, and again when replacing it. Degradation is unchanged: a
failed caption or vertical leaves a warning, and failed subtitles with
other steps save the video without them.

**Runner protocol.** The job JSON passed with `--config` is a
`PipelineConfig` as before; without the `reproceso` key the runner calls
`pipeline.run` exactly as it always did. The GUI never sends that: a row
without `ficha_id` (e.g. after "Forget this video") is recognised again
with `reconocer` before planning. With it:

```json
{ "video": "…", "caption_seo": true, "…": "…",
  "reproceso": { "ficha": "3f9c1a2b7d40",
                 "rehacer": ["subtitulos"],
                 "regenerar_vertical": false } }
```

- `ficha`: record id. If `fichas/<id>/ficha.json` is missing or damaged
  the job fails with a message telling the user to drag the original in.
- `rehacer`: panel steps (`audio`, `silencios`, `subtitulos`, `caption`,
  `vertical`) the user chose to redo in the dialog; steps not ticked in
  the config are ignored.
- `regenerar_vertical`: the R7 answer.

The runner pops the key before `PipelineConfig.from_datos`, validates with
`validar(exigir_paso_de_video=False)` ("caption only" ticks no video
step), calls `planificar`, and then `ejecutar`. A plan with `error` fails
the job (e.g. the original is missing); an empty plan runs nothing and
returns what already exists. Progress events are the usual
`step/total/label/percent` and `warning`; the final event adds the record
id: `{"done": true, "salida": …, "salida_vertical": …, "ficha": "<id>"}`.
The GUI reads the record again afterwards for the row's ✓ summary, size
and outputs. It evaluates `planificar` itself before launching so that
"nothing to do" never starts a subprocess.

**Strings.** Everything user-facing is marked with `_()` / `N_()`;
translate with `lanzador/traducir.sh` (see Translations). Step names appear
inside sentences ("… already has {paso} …") and in the queue summary, so
their `msgstr`s must work as bare nouns.

**Testing.** No test needs ffmpeg or a model:
`tests/falsos_pipeline.py` replaces the steps in both `pipeline` and
`reproceso`, and `tests/conftest.py` makes `ficha.duracion_video` return
0.0 ("could not measure") unless a test sets durations.

- `tests/test_ficha.py`: storage, damaged files, recognition, legacy
  outputs, same-name originals.
- `tests/test_reproceso_plan.py`: the cases table of the design, rule by
  rule.
- `tests/test_reproceso.py`: the executor (which files it writes, cancel
  and failure, outputs on another disk, files changed outside the app).
- `tests/test_runner.py`, `tests/test_app_queue.py`,
  `tests/test_app_main.py`, `tests/test_app_widgets.py`: protocol, queue,
  dialog and forget.
- `tests/test_cli_compat.py`: the CLI is untouched and the uninstaller
  deletes `fichas/`.

```bash
QT_QPA_PLATFORM=offscreen .venv-clearvoice/bin/python -m pytest -q
```

The `slow` tests (models loaded for real) skip when the checkpoints are
missing. To check by hand with a short clip: process it with audio,
silences, subtitles and caption; look inside `fichas/<id>/` (`ficha.json`,
`audio_limpio.flac`, `base.mp4`, `transcripcion.json`, `caption.md`); drag
`clip_limpio.mp4` in again (same row, back to "waiting", ✓ summary) and
tick only **Vertical** (no new transcription, one video encode); then tick
**Silence cutting** with another margin and read the warning.

### Opening title

The first 5 seconds of the horizontal and the vertical (and, through the
contract below, of the shorts) can carry a title: 3 to 5 keywords in large
type at the top, Titan One, white with a black border and a gold outline
shifted down-right. The checkbox **Título al inicio** (*Opening title* in
the English UI) sits in the Subtitles section and is on by default.
`PipelineConfig.titulo` defaults to `False`, so the CLI (which has no flag
for it) and old runner JSON are unchanged.

- `videopipeline/titulo.py`: `generar_titulo` (never raises: `None` and a
  log warning), `pedir_titulo` (the same, but raises `PasoFallido`), the
  prompt and its validation, and `lineas_titulo`, which turns the text into
  ASS styles and events (`DURACION = 5.0`). The size is fitted to the width
  with the measured per-glyph table `_ANCHOS` (advance of each glyph of
  Titan One per point of font size) and the letter spacing `ESPACIADO`.
- `subtitles.generar_ass(..., extra=(estilos, eventos))` appends those lines
  to the subtitles' `.ass`; `bloques` may be `[]`. The title is burned in the
  same encoding pass as the subtitles (`pipeline._quemar_subs`), or alone
  when there are none.
- `steps.filtro_ass` adds `fontsdir=videopipeline/fuentes/`, so libass finds
  `TitanOne-Regular.ttf` without the font installed. The licence, `OFL.txt`,
  sits next to it.
- The text comes from `pipeline._fase_titulo`: one call to the caption model
  (`modelo_caption`, through `ollama.chat_json`) on the transcript, before
  anything is burned. The JSON is `{"idioma", "titulo"}` with `idioma` first,
  so the model names the transcript's language before writing the title.
  Validation keeps the first 5 words and drops answers with fewer than 3. If
  Ollama fails, the video is saved without a title and the row shows a
  warning. The prompt is not in gettext: it is two fixed texts in `titulo.py`.

**Contract for shorts.** Two public functions are shared with the shorts
branch (`feature/shorts`); keep their names and signatures:

```python
generar_titulo(transcripcion: str, idioma: str, modelo: str, cliente=chat_json) -> str | None
lineas_titulo(texto: str, resolucion: tuple[int, int], inicio: float = 0.0,
              duracion: float = DURACION) -> tuple[list[str], list[str]]
```

`generar_titulo` returns `None` on any failure, and `lineas_titulo` returns
`([], [])` for an empty text. `generar_titulo` does **not** start Ollama: the
caller must run `servidor = asegurar_servidor()` (from `videopipeline.ollama`)
before it and `servidor.cerrar()` after, as `pipeline._fase_titulo` does. With
the server down every title comes back `None` and the only trace is a log
line. Writing a short's `.ass` with its title:

```python
servidor = asegurar_servidor()  # may raise PasoFallido (Ollama missing)
try:
    texto = generar_titulo(tramo_transcripcion, idioma, modelo_caption)  # None on failure
finally:
    servidor.cerrar()
generar_ass(bloques, diseno, posicion, resolucion, ass_path,
            extra=lineas_titulo(texto or "", resolucion))
```

Tests: `tests/test_titulo.py` (validation, ASS lines and width, with the
client passed in as a fake, so no Ollama is needed).

### Shorts

Vertical clips of 1:00 to 2:59 cut from a processed video, best first, in
their own folder. Design: `docs/superpowers/specs/2026-11-05-shorts-design.md`.
All the logic is in `videopipeline/shorts.py`; the GUI only has the
**Shorts** section in `panel_opciones.py` (subtitles, framing, **Create
shorts when processing**, **Create shorts** button).

**Flow (`shorts.crear`).**

1. Checks what it can cut from: shorts are always cut from the base
   (`_Pasada`: the `base` artifact's file, i.e. `base.mp4` or the final
   when the final is the base; with no `base` artifact, because no audio or
   silence step was done, the original), never from a video with burned
   subtitles. A final with them and no base
   (`subs_quemados_sin_base`), or a base that is missing or was edited
   outside the app, is a clear error. Each short's subtitles are made from
   the existing transcript, shifted to the clip's start and laid out for
   vertical; there is no second transcription.
2. Transcribes the base and follows the face if the record lacks them
   (both are recorded in the record like in a normal pass).
3. Splits the word-level transcript into numbered sentences
   (`trocear_frases`: punctuation, a pause over `PAUSA_FRASE`, or
   `MAX_PALABRAS_FRASE` words, because Whisper sometimes omits full stops).
4. Asks the caption model for the video's topics (`segmentar`, windows of
   `MINUTOS_VENTANA` minutes) and builds the candidates from them
   (`candidatos_de_temas`): topics that last 60–179 s, the longest stretch of
   linked topics (`sigue_al_anterior`) that fits, and up to three fragments of
   each longer topic (`fragmentos`, another call). Topics under
   `DURACION_MIN` left over are joined with the short ones right after them,
   even if the subject changes, only until they reach the minimum; the judge
   decides if the result is worth it. Those that still do not reach it are
   dropped as `tema_corto`. The limit is `maximo_shorts`: `MAX_POR_TRAMO` for
   every `MINUTOS_TRAMO` minutes, and 0 under 3 minutes (a clear "too short"
   error before step 2).
5. `validar` discards ranges out of bounds, reversed, outside
   `DURACION_MIN`–`DURACION_MAX` (60–179 s) or repeated, and tolerates
   numbers sent as text. Cuts always fall on a sentence boundary, with
   `MARGEN_CORTE` of air that never crosses a neighbouring sentence and
   never falls inside the short's own first or last sentence (if Whisper
   overlaps neighbouring sentences, the cut steps on the neighbour instead
   of losing words).
6. The judge scores each survivor (`puntuar`): probability of "stands
   alone" and interest 0–4, the mean of three questions (`PARTES_INTERES`:
   hook, value and audience; the audience one carries the brand context,
   `PipelineConfig.contexto_marca`, cut at `MAX_MARCA` characters).
   `elegir` drops interest `< UMBRAL_INTERES`
   (2) and stand-alone probability `< UMBRAL_INDEPENDIENTE` (0.3), sorts
   best first, skips anything sharing a sentence with a chosen one, and
   keeps at most `max`.
   If there is a brand context and nothing is chosen, the ones dropped for
   low interest are scored again without it, for the video's own audience,
   and a warning says so: a video off the brand's topic fails the audience
   question on every clip.
7. Each chosen short gets its title (`generar_titulo` on the text of its
   stretch, with `idioma_subs` and `modelo_caption`, while Ollama is still
   up; if it returns `None` the candidate's own title is used). It is
   burned for every short, whatever the panel's **Opening title** checkbox
   says.
8. Each short is encoded with the vertical step (`_fase_vertical`, which
   burns the title at 0-5 s with the subtitles) into `.shorts_tmp/`, plus
   its `.srt` and, with the SEO caption on, its `.md`. With **Banner**,
   `OpcionesShorts.banner` is the image the user picked in the panel
   (setting `shorts_banner_ruta`; the repository ships none).
   `banner_vertical` crops its transparent part, scales it to 1080 wide
   (more than `ALTO_MAXIMO_BANNER`, 480 px, or fully transparent is a
   `ValueError`) and places it 40 px below the subtitles' baseline
   (wherever they would be when they are off), or at the bottom if it
   does not fit. `crear` and `editar_existentes` check the image first
   (`_comprobar_banner`), so a missing file fails before any short is cut.
   It is the second ffmpeg input, overlaid before the `.ass` so the text
   stays on top. `zonas.calcular(banner=<image>)` adds its `banner` band:
   the Claude edit keeps the zoom, graphics and B-roll cover above it, and
   masks it like the subtitles for the screen OCR and the callouts.

Progress is `2 + n` steps (search, scoring and the titles, one per short).
Cancelling kills the runner before its cleanup, so the app deletes
`.shorts_tmp` and, if the folder is then empty, the folder itself
(`limpiar_temporal`).

**Constants to tune** (module level, tune them against real videos):
`DURACION_MIN` / `DURACION_MAX`, `UMBRAL_INTERES`, `UMBRAL_INDEPENDIENTE`,
`PAUSA_FRASE`, `MAX_PALABRAS_FRASE`, `MARGEN_CORTE`, `MINUTOS_VENTANA`,
`MINUTOS_TRAMO`, `MAX_POR_TRAMO`, `JUECES`, `PARTES_INTERES`, `MAX_MARCA`. The prompts and the questions put to the judge
are in Spanish and not translated.

**The judge and its reserves.** `JUECES` holds decision models only:
`tev1:4b-nvfp4`, then `pplx-decider-flash:4b-nvfp4`, then
`nimble-v3:9b-nvfp4`. Each answers `POST /v1/systemone` of the Ollama
server (`ollama.systemone`) with the questions of `preguntas_juez` (three
scores and a choice); `tev1` takes ~1 s per clip and runs with `num_ctx`
2048, beyond which the route answers 400. **That route is undocumented**; it
was checked on Ollama 0.40.14 and may change or disappear, and the installer
does not pull the models. There is no LLM fallback. If a model is missing,
the route fails or the answer has another shape, `puntuar` scores *every*
candidate again with the next one (one scale, never two mixed) and emits a
warning. If all fail, there are no shorts and the job says why, with the
`ollama pull` commands. `UMBRAL_INTERES` and `UMBRAL_INDEPENDIENTE` were
only checked against `tev1`. The judge's name goes in `shorts.json`.

**Output.** `<output folder>/<video name>/` (`carpeta_shorts`):
`NN - <Title>.mp4`, `.srt` and `.md` for each short, and `shorts.json`:

```json
{ "version": 1, "ficha": "a1b2c3", "video": "talk", "juez": "tev1:4b-nvfp4",
  "maximo": 10,
  "archivos": ["01 - Title.mp4", "01 - Title.srt", "01 - Title.md"],
  "candidatos": [ { "frase_inicio": 12, "frase_fin": 31, "titulo": "…",
                    "motivo": "…", "inicio": 63.4, "fin": 171.9,
                    "independiente": 0.92, "interes": 2.7,
                    "descarte": "", "archivo": "01 - Title.mp4",
                    "titulo_video": "…" } ] }
```

`candidatos` lists the chosen ones in order, then the rest with
`descarte` (`fuera_de_rango`, `duracion`, `repetido`, `flojo`,
`no_se_entiende_solo`, `solapa`, `sobra`). `titulo` is the model's
proposal with the stretch and only names the file (decided before encoding,
for the collision check); `titulo_video` is the text burned into the video
(`""` for the discarded).

**Redoing.** (The old shorts' `.publicado.json` registries go with them, see
*Publishing shorts*.) Only the files the previous `shorts.json` lists (`archivos`)
are ever deleted, and only when its `ficha` is the current record's id (a
folder left by a forgotten record, or by another video with the same name,
lists nothing, so nothing is deleted). Nothing else in the folder is
touched: if a file that is not listed already has the name of a new short,
the run stops with a clear error before encoding anything. New shorts are
encoded in the `.shorts_tmp` subfolder and replace the old ones only when
all of them are done. The replacement order is crash-safe: `shorts.json` is
written first listing old ∪ new, then the old files are deleted and the new
ones moved in, and finally `shorts.json` is written again with the new
list. A run cancelled or failed while encoding leaves the previous shorts
and JSON as they were; one cut short while publishing leaves a JSON that
lists both, so the next run still knows what to delete. A damaged
`shorts.json` lists nothing either. The button asks before replacing;
**Create shorts when processing** replaces without asking.

**Runner protocol.** The `shorts` key of the job JSON, popped before
`PipelineConfig.from_datos` like `reproceso`:

```json
{ "video": "…", "…": "…",
  "shorts": { "ficha": "3f9c1a2b7d40", "subtitulos": true, "encuadre": "cara" } }
```

- `shorts` without `reproceso` is the button path (`_shorts_desde_boton`):
  if the video has no final yet the runner processes it first with the
  panel settings, then makes the shorts; a failure of the shorts fails the
  job.
- `shorts` with `reproceso` is the checkbox path (the app always sends
  `reproceso` from **Process**): the shorts run after it, and a failure of
  the shorts is a warning, never a failed job.
- The final event adds `"shorts": {"carpeta": …, "n": …}` when any were
  made (`n > 0`).

**Edit engine** (`videopipeline/edicion/`). When a short is queued,
`fuente.guardar` writes the `montaje` key of `trabajo.json`: which clean base
(cleaned and cut, without subtitles) it comes from, the start second, framing,
face-tracking orders, burned title and banner, plus `subs.ass`. Then:

1. `preparar` reads the screen (`pantalla.py`, OCR) and the faces
   (`personas.py`) and writes `contexto.md`.
2. Claude writes `plan.json`; `validar_plan` checks it (`plan.py`).
3. `renderizar.derivar` turns the plan into pieces, sounds, camera shots and
   transitions; `renderizar.resolver` adds what needs the disk (B-roll, text
   tracking with `rastreo.py`), drops what fails and writes `montaje.json`.
4. `verificar` composes only the frames of the contact sheets, so Claude can
   correct the plan in seconds, before the render.
5. `renderizar` composes the frames in several processes (`montaje.py`:
   camera from `camara.py`, pieces from `piezas.py`, banner, subtitles) and
   muxes them with the audio of `componer.py`.

If the base is missing, changed, shorter than the short or does not sound
like it at that second (`_mismo_corte`: the video was reprocessed after the
short was made), `fuente.abrir` falls back to the burned `video.mp4` (`limpia=False`): no camera, and the
types in `plan.DE_BASE_LIMPIA` are not offered. Old queued jobs, with no
`montaje` key, go that way. A short framed on the face without up-to-date
tracking is rebuilt with the whole picture (`shorts._encuadre_y_cara`). Every call to Vision goes through
`pantalla.con_limite`, because Vision once hung and stopped the queue.

**CTAs.** Every short (or vertical video) edited with Claude gets three
animated calls to action in the graphics band, 3.3 s each
(`videopipeline/edicion/cta.py`: drawing, sounds and `hueco_megusta`). The
code places *like* in the first free 3.3 s gap between 25 % and 60 % of the
duration, never before the burned title ends (none below `MIN_DUR_MEGUSTA`,
20 s), and *follow* («Sígueme») in the last 3.3 s. Claude places *comment*:
the `comenta` moment of `plan.json` (`t`, `palabra`, `pregunta`), required
and unique unless it does not fit, right after the most controversial
sentence, with a question of 45 characters at most that starts with «¿» and
ends with «?». The rules for the question are in `lanzador/edicion/SKILL.md`.
The three CTAs own the top zone (only `senalar` may overlap them), do not
count for the style's density, and the validator rejects a plan that leaves
no gap for *like*. The optional `final` card is moved earlier: it now ends
where *follow* starts, `[dur − 3.3 − DURACION_FINAL, dur − 3.3]`.
`comenta` is required only when its start window, counted as if there were a
`final`, is at least `MIN_VENTANA_COMENTA` (2 s) wide; `preparar` writes that
window, or «no cabe», in the `CTA` line of `## Estilo`.
Re-rendering a plan validated before this change always adds the CTAs, so its
visuals may overlap «Sígueme» or the moved `final`; only a manual re-render
reaches this.
`edicion.encolar(…, marca=…)` stores `config.contexto_marca` as `"marca"` in
`trabajo.json`, and `preparar` writes it under `## Público` in
`contexto.md` (old jobs get «- sin contexto de marca»).

**Testing.** `tests/test_shorts.py` replaces `chat_json`, `systemone`,
`convertir_vertical` and `duracion_video`: no ffmpeg or model. It covers
transcripts with no punctuation, garbage from the model, user files in
the shorts folder, a failure halfway and a base edited outside the app.
To check by hand: **Create shorts** on a 5+ minute video, open
`shorts.json`, then run it again and read the replace prompt.

## Hashtags and the brand context

Hashtags describe the video and nothing else. The brand context («Marca…»,
`PipelineConfig.contexto_marca`) steers the tone, name and call to action of
the caption and the LinkedIn post, never their hashtags:

1. The caption and LinkedIn prompts (`caption.py`, `linkedin.py`, ES and EN)
   ask for hashtags only about the transcript's topics, with no brand,
   channel or company names and no fixed hashtags, even if the brand context
   lists some. The LinkedIn style example carries no hashtags.
2. `caption.es_de_la_marca` drops, whatever the model said, any hashtag or
   keyword whose squashed form (lowercase, no accents, no spaces) appears in
   the brand context (or, for the caption, the glossary terms) but not in
   the transcript. A hashtag the video does say
   (`#iaparapymes` for "IA para pymes") stays. The caption fills up to
   `NUM_HASHTAGS` from the remaining keywords; the keywords are also the
   YouTube and blog tags, so the same filter applies to them.

Captions written before this rule keep their hashtags until the caption is
redone.

## Runaway answers from the caption model

`ollama.chat_json` caps every answer at `MAX_TOKENS` (4096; a LinkedIn post is
~500). Without the cap a model that loops writes until it fills `num_ctx`
(~13k tokens, about 5 minutes) and the 300 s wait runs out. A capped answer
(`done_reason: "length"`) fails at once with «El modelo … se alargó más de
… tokens», and a timeout says «El modelo … no terminó de responder en … s»
instead of blaming Ollama; `errores.py` explains both. The LinkedIn text
(`difusion._post_linkedin`) is asked for twice before giving up, because a
loop is rare and the second attempt usually works.

## Glossary of terms

`videopipeline/glosario.py` (pure, no I/O). The user's text (QSettings key
`transcripcion/glosario`, CLI `--glosario FILE`) travels raw in
`PipelineConfig.glosario` and is applied in `pipeline._transcribir`:

1. The correct forms go to Whisper as `initial_prompt`, capped at
   `MAX_CHARS_PROMPT` (600 chars, below Whisper's 224-token context).
2. Known mishearings (`Term = variant, variant`) are replaced once in the
   word list, keeping timestamps, so subtitles and caption share the fix.
   This also covers long videos, where the prompt leaves Whisper's window.
3. The caption prompt asks the LLM to keep the terms' spelling.

A failing glossary only emits a warning.

## Publishing to social networks

TikTok only lets audited apps post publicly (and rejects "a utility tool to
help upload contents to the account(s) you or your team manages"); YouTube
keeps uploads from unaudited API projects private. So TSOTS publishes
through a third-party service that already has approved apps. Today that is
Upload-Post, but the provider may change: everything provider-specific is
isolated in one module.

Package `videopipeline/redes/`:

| Module | Role | Knows the provider? |
|---|---|---|
| `modelo.py` | Neutral types: `Plataforma` + `ORDEN` (TikTok, YouTube, Instagram, X, Facebook), `Publicacion` (incl. `texto_x`, the reviewed X post), `Opciones` (TikTok draft/public, Instagram trial/regular, Facebook reel/video/draft, YouTube category, `x_premium`, `ubicacion`), `Ciudad` (catalog of cities with their public Instagram and X place ids), `Ubicacion` (a `Ciudad` and the TikTok `Lugar` chosen with the account; `plataformas()` says which networks get it), `Opciones.programada` (aware datetime to schedule, `None` = now), `Programada` (a pending post in the service: opaque reference, aware date, platforms, title, modes when known), `Lugar` (TikTok place from the lookup; its id is private and hidden from `repr`), `elegir_lugar` (exact-name match, accents and case ignored), `UBICACION_POR_DEFECTO` (Madrid), `Resultado` (ok, url, error, pendiente, referencia, `programada` when the service will publish it later), `Cuenta` (connected account: name, handle, reconnect needed, capabilities, Premium if known, TikTok location permission if known), `Pagina` (Facebook Page) | No |
| `textos.py` | Platform limits: YouTube title ≤ 100, text ≤ 2200 (5000 for the YouTube description), ≤ 30 hashtags on Instagram, YouTube tags ≤ 500 chars. The caption is trimmed; hashtags never are. X: `longitud_x` counts like X and the default X text is title + hashtags within 280 (see below) | No |
| `limites.py` | Video limits: X without Premium takes ≤ 140 s (2:20) and ≤ 512 MB; `motivo_no_admite_x` returns the reason shown in the dialog | No |
| `proveedor.py` | `Proveedor` protocol (publish, status, accounts, Facebook Pages, TikTok places, `perfiles()`, `programadas()` and `cancelar()`), `ErrorConsulta`, registry `PROVEEDORES` (id → module), `PROVEEDOR_POR_DEFECTO`, `crear()` | Only its id |
| `upload_post.py` | URLs, `Apikey` header, form fields, response parsing, status polling, account, Facebook Page and TikTok place lookups, `perfiles()` (`GET /api/uploadposts/users`), scheduling (`scheduled_date` in local time + IANA `timezone`, no `async_upload`; list and cancel scheduled jobs) | Yes, the only one |
| `publicador.py` | Fixed order, a failure never stops the rest, polls pending uploads (15 min max), writes the registry. Before TikTok, looks up the place by name when none was chosen (no exact match or a failed lookup: TikTok goes out without a location) | No |
| `registro.py` | `name_limpio.publicado.json` next to the video: platform, date, url, provider id, mode; for a scheduled post also `programada` and `referencia`, and `olvidar()` drops it when cancelled. Never the key | No |

GUI: `app/widgets/dialogo_publicar.py` (texts, the X text with its live
counter, platforms, modes, confirmation, upload in a `QThread`,
per-platform status and links), `app/widgets/dialogo_redes.py` (provider,
profile, API key, **Check connection**, X Premium, Facebook Page, default
modes, location), `app/widgets/selector_ubicacion.py` (the location
selector, opened in its own window from both dialogs; inline it pushed
Networks… past a 14" laptop screen),
`app/widgets/selector_perfil.py` (the profile selector shared by the
header, Publish… and Scheduled…; Networks… has its own editable combo
without autocompletion, since it also creates profiles),
`app/cuentas.py` (account and TikTok place lookups shared by both dialogs,
always in the background through `app/segundo_plano.py`),
the **Publish…** button in `panel_caption.py` and the **Networks…** button
in the bottom bar of `app/main.py`, next to the language selector (app
settings, not per video, so it is always visible; the Publish dialog also
opens it).
Settings (QSettings `redes/*`) store the provider id, the profile, the
default modes, X Premium, the chosen Facebook Page (per provider), the
location city (`redes/ciudad`; the TikTok place lives in the Keychain, see
Location) and the
last successful account lookup (per provider, tied to the profile); never
the key. The checked platforms are remembered; a list saved before X and
Facebook existed keeps working (both stay unchecked), and a new user
starts with TikTok, YouTube and Instagram.

**Profiles.** The profile list is `redes/perfiles/<proveedor>` and the
active one `redes/perfil/<proveedor>` (older versions keep reading that
key, so it always holds the active profile). Each profile's settings live
under `redes/perfil_datos/<proveedor>/<huella>/<clave>` (`huella_perfil`
in `app/credenciales.py`); `Ajustes.de_perfil(proveedor, perfil)` returns
a view over them. With no active profile the original flat `redes/*` keys
are used. On first use the existing flat settings migrate into the first
profile, which keeps them (the first profile inherits them); later
profiles start empty. `Proveedor.perfiles()` lists the profiles in the
service. `Ficha.perfil` records the profile a video was processed for.

### Scheduling

The Publish dialog's **When** row (`radio_ahora` / `radio_programar` +
`campo_fecha`, a `QDateTimeEdit`) sets `Opciones.programada` in the Mac's
zone (`zona_local()`: the IANA name from `QTimeZone.systemTimeZoneId()`; a
fixed-offset fallback is sent as UTC). Allowed range: 15 minutes to 365
days ahead (`MARGEN_MINIMO`, `MAXIMO`); outside it the button is disabled
and the reason shows next to the field. The upload is the same as
publishing now, one request per network, but the service answers 202 with
a `job_id` and stores the video: `Resultado(ok=True, programada=…,
referencia=job_id)`, which the publisher records without polling. With a
`scheduled_date` but no `job_id` the post counts as scheduled without a
reference (it can still be cancelled from the calendar); with only a
`request_id` it is left unconfirmed. The time is checked again after the
confirmation, and the publisher skips a network whose scheduled time is
less than a minute away (uploads run one network after another).

The app keeps `job_id → video + date` in QSettings (`redes/programadas`),
written as each network's result arrives, so that cancelling from the
calendar can also clear the video's record; entries whose date has passed
are pruned each time the calendar loads.

`app/widgets/dialogo_programadas.py` is the **Scheduled…** window opened
from the bottom bar: a 6-week month grid (Monday first) with one label per
video and time (`agrupar`: jobs with the same title and local time are one
label, since the app uploads once per network). It lists and cancels
through `app/cuentas.py` (`programadas`, `cancelar`), in the background,
and cannot be closed while cancelling. `Proveedor.cancelar` returns `False`
on a 404: the post is gone (cancelled before, or already published), so it
leaves the calendar but its record entry stays to keep warning about
duplicates. A 409 `scheduled_post_in_progress` is explained. Not done yet: changing the time (`PATCH`), the outcome after
the time, Upload-Post's queue slots (see `docs/TODO.md`).

### X and Facebook

- **Order:** TikTok → YouTube → Instagram → X → Facebook.
- **X text:** an X post takes 280 characters counted the X way.
  `textos.longitud_x` approximates `twitter-text` v3: NFC first; every URL
  (http(s)://, www., or a domain with a common TLD) counts 23; an emoji,
  including skin tones, ZWJ sequences, flags and keycaps, counts 2; code
  points in the "light" ranges (U+0000–U+10FF, U+2000–U+200D,
  U+2010–U+201F, U+2032–U+2037) count 1 and the rest 2. Rare symbols or
  uncommon TLDs may be off by a few characters. The default text is title +
  hashtags: hashtags are dropped from the end, then the title is shortened.
  The dialog shows it in its own field with a live counter; while the user
  has not edited it, it follows the title and hashtags. Without Premium a
  text over 280 blocks publishing (a longer text would become a thread);
  the provider also trims it as a safety net.
- **X video limits:** without Premium, ≤ 140 s and ≤ 512 MB. The dialog
  measures the duration with `steps.duracion_video` (ffprobe) in the
  background; X stays disabled with "Comprobando…" until it is known, and
  disabled with the reason if the video is too long or too heavy. An
  unreadable duration does not block. With Premium (a user setting in
  Networks…) nothing is checked.
- **Facebook:** Meta only allows posting to Pages. The Page id is a
  non-secret setting passed to the provider as `pagina_facebook` in
  `ajustes_proveedor()`. Modes: reel (default), regular video, draft.

### Connected accounts

`Proveedor.cuentas()` returns one entry per `Plataforma` (`None` = not
connected) and `Proveedor.paginas_facebook()` the Pages the profile can post
to; both raise `ErrorConsulta` (readable, never the key) and nothing else.
The Networks… dialog runs them on **Check connection** (with the key just
typed or the one in the Keychain): it lists each platform as connected
(@handle), not connected or "reconnect", fills the Page list (a single
Page is picked automatically; if the list call fails, a manual id field
appears) and pre-ticks X Premium when the provider reports it. The Publish
dialog repeats the lookup in the background when it opens (and after
Networks… closes): not-connected platforms are disabled, reconnect ones
show a warning, a single Page is stored automatically. If the lookup fails
it keeps the cached result, or leaves everything enabled when there is
none. The publication log records which accounts were used and whether
they came from a live lookup or the cache.

### Location

Every post can carry a location. Through Upload-Post only three networks
take one, and each identifies the place its own way:

| Network | What it needs | Whose id | Lookup in Upload-Post |
|---|---|---|---|
| Instagram | Facebook Places id of the place | Public: the same for every account | No |
| X | X place id (hexadecimal) | Public: the same for every account | No |
| TikTok | Place id **and** name, from TikTok | **Private**: only valid for the connected account that looked it up | Yes: `lugares_tiktok(texto)`, up to 20 places |
| YouTube, Facebook | Nothing: no location field | — | — |

That split drives the design: public ids ship in the code, the TikTok id
never does.

**City catalog** (`videopipeline/redes/modelo.py`). The user picks a city
by name; ids are never shown. `Ciudad` is an Enum whose members carry
`nombre`, `instagram_id` and `x_id` (empty: that network goes without a
location). It holds the 15 biggest Spanish cities with known ids: Madrid,
Barcelona, Valencia, Sevilla, Zaragoza, Málaga, Murcia, Palma, Las Palmas
de Gran Canaria, Alicante, Bilbao, Córdoba, Valladolid, Vigo and Granada
(all with both ids except Murcia, which has no Facebook Places id in
Wikidata, so Instagram goes without a location there). Where the ids come
from, checked on 2026-10-30:

- Instagram: each city's "Facebook location ID" (P1997) in Wikidata; the
  Wikidata item is noted next to each member. Every id was checked:
  `facebook.com/<id>` redirects to that city's page (for example
  `Madrid-106504859386230`, `Córdoba-España-108957072462073`).
- X: there is no public lookup, so the ids come from raw X API data
  published on GitHub (tweet datasets whose `places` objects carry
  `country`, `full_name` and `id`). An id was only accepted from an object
  with country Spain and `full_name` "<City>, Spain"; each name maps to a
  single id across all the files. Madrid, Barcelona, Alicante, Palma and
  Vigo also appear in a second, independent object (`place_type` city,
  country ES). `x.com/search?q=place%3A<id>` lists the posts tagged there.

None of these ids has been confirmed by a real upload yet.

To add a city, add one member to `Ciudad` (`SEVILLA = ("Sevilla",
"<facebook places id>", "<x place id>")`) with a comment saying where each
id comes from. `tests/test_redes_ubicacion.py` checks that every member
has a name and valid ids; nothing else changes. Never add TikTok ids.

Finding the ids of a new city:

- Instagram: search the city on wikidata.org and read "Facebook location
  ID" (P1997), or take the Page id of the place's Facebook page ("Page
  transparency"). Check: `facebook.com/<id>` must open that place.
- X: there is no public lookup. Wikidata's "X place ID" (P12431) is rarely
  filled; otherwise the id has to come from a post geotagged in that place
  (its `place` object), which is how Madrid's was found. Check:
  `x.com/search?q=place%3A<id>` must list posts from there. Without an id,
  leave it empty: X goes out without a location.

**Model.** `Ubicacion(ciudad, tiktok)`: the city, and the TikTok `Lugar`
chosen with the account (or `None`: looked up when publishing). `nombre`,
`instagram_id` and `x_id` come from the city. `plataformas()` lists the
networks that will get it. `Lugar.id` is excluded from `repr`, so it
cannot leak through a printed `Opciones`. `UBICACION_POR_DEFECTO` is
`Ubicacion(Ciudad.MADRID)`.

**Where it is stored.**

- The city: `Ajustes.ciudad` (QSettings `redes/ciudad`, the member name).
  Never saved: Madrid. "No location" is saved as an empty value. A name no
  longer in the catalog falls back to Madrid.
- The TikTok place: only in the macOS Keychain
  (`credenciales.guardar_lugar_tiktok` / `leer_lugar_tiktok`), service
  `tsots-<provider>`, account `tiktok-lugar-<CITY>-<profile hash>`, value
  base64 JSON sent through stdin (never in the `ps` argument list). It is
  per provider, profile and city, so another account never sees it. It is
  never written to QSettings, files, logs or the repository.
- `selector_ubicacion.ubicacion_guardada` / `guardar_ubicacion` join both.
  Reading the place is reading a secret, so it only happens on "Change…"
  or "Publish", never when a dialog opens (the rows only need the city).
  A Keychain failure only loses the chosen place: TikTok then looks it up.

**Logs.** The TikTok id never reaches a log: the upload fields log it as
`(privado)`, the place lookup does not log its response body, the
publisher and the Publish dialog log only the place name, and the Publish
dialog also masks the chosen id in its publication log.

**Screens.** The selector (`app/widgets/selector_ubicacion.py`) opens in
its own window (`DialogoUbicacion`) from both dialogs and only shows
names: a city drop-down (catalog plus "No location"), the TikTok place
("Automatic: the place called «Madrid»" or one picked after "Search
TikTok"), and which networks it will tag. Changing the city drops the TikTok
results.

- Networks… has a "Location: Madrid (TikTok, Instagram, X) · Change…"
  row under "When publishing". Save stores the city and, in the Keychain,
  the TikTok place (none chosen: the stored one for that city is
  forgotten). If the last account lookup says TikTok lacks the `location`
  capability (`Cuenta.ubicacion is False`), the row asks to reconnect it.
- The Publish dialog shows the location and "Change…" sets one for that
  video only; it is never saved. The confirmation and the publication log
  state it.

**Publishing.** With a city but no TikTok place chosen, `publicador` looks
the city up right before TikTok (`_con_lugar_de_tiktok`) and uses the
first exact match (`elegir_lugar`: accents, case and a ", country" suffix
ignored). The other networks get the location unchanged. The provider only
adds the fields that are valid (`tiktok_location_id` +
`tiktok_location_name`, `location_id`, `geo_place_id`). A location never
costs a post: no match, a failed lookup or a missing permission post
TikTok without one, and a field the service refuses is ignored by
Upload-Post, which says so in `warnings` (kept in the publication log).

### Publishing shorts

The **Publish shorts…** button in the Shorts section of the options panel
(`panel_opciones.py`, enabled when the selected queue row has `shorts`)
opens `DialogoPublicarShorts` (`app/widgets/dialogo_publicar_shorts.py`)
with `shorts.listar(<folder>)`: the chosen shorts of `shorts.json`, best
first, that still exist on disk, each with its `.md` caption read by
`caption.leer_md` (`None` without one).

It is a subclass of `DialogoPublicar`, not a second dialog: platforms and
modes, location, account lookup, the Keychain read (`_abrir_servicio`), the
scheduling validation (`_fecha_de`, `_motivo_de`, `MARGEN_MINIMO`/`MAXIMO`)
and the upload thread (`HiloPublicacion`, with its guard against destroying
the dialog mid-upload) are the base's. The subclass hides the text fields
and the **When** row and adds the list: a checkbox, title, duration and its
own date field per short (pre-filled one day apart, from the base's default
date). Shorts without a `.md` are listed disabled with the reason and cannot
be ticked.

- The user picks networks and modes once and confirms once (the
  confirmation lists every short with its date and warns about shorts that
  `registro.ultimas` already knows).
- The shorts go out one after another, each in its own `HiloPublicacion`
  with its own `Opciones.programada` and the texts of its `.md` (loaded into
  the base's hidden fields, so the default X text is the usual
  `texto_x_por_defecto`). Progress shows on the platform rows and the status
  line (`Short 2 of 5: …`); the result of each short stays on its row. One
  log file for the whole batch (named after the shorts folder).
- X without Premium is dropped per short (durations measured with ffprobe
  for all of them when the dialog opens, same `limites.motivo_no_admite_x`),
  with the reason on the row. A short left with no platform blocks the
  button until it is unticked.
- Each short has its own registry `<stem>.publicado.json` next to it,
  written by the publisher as for any video. `shorts.crear` deletes the
  registry of every short the previous `shorts.json` listed when it replaces
  them, so a new short with the same name never inherits a false "already
  published" (`.publicado.json` is not listed in `archivos`).
- Not done: editing a short's texts in the batch dialog, and "Now" (every
  short is scheduled). Tests: `tests/test_app_publicar_shorts.py`.

### Provider interface

```python
class Proveedor(Protocol):
    nombre: str
    def publicar(self, plataforma, publicacion, opciones) -> Resultado: ...
    def estado(self, plataforma, referencia) -> Resultado: ...
    def cuentas(self) -> dict[Plataforma, Cuenta | None]: ...
    def paginas_facebook(self) -> list[Pagina]: ...
    def lugares_tiktok(self, texto) -> list[Lugar]: ...
```

- `publicar` uploads to one platform. It never raises for network or
  service errors: it returns `Resultado(ok=False, error=...)`, or
  `pendiente=True` plus an opaque `referencia` when the service keeps
  processing. Error texts never contain the key.
- `estado` checks a pending upload with that `referencia`, same rules.
- `cuentas`, `paginas_facebook` and `lugares_tiktok` are lookups: they raise `ErrorConsulta`
  with a readable message (never the key) and no other exception.

A provider module exposes `NOMBRE` (display name), `USA_PERFIL` (whether it
needs a profile/account name) and `crear(clave, ajustes, http=None)`, where
`ajustes` holds the non-secret settings (`{"perfil": ..., "pagina_facebook": ...}`) and `http` is an
optional `httpx.Client` that tests replace with `httpx.MockTransport`.

### Adding a provider

1. Write `videopipeline/redes/<id>.py` with `NOMBRE`, `USA_PERFIL` and
   `crear()` returning a `Proveedor`. Map the neutral `Opciones` to the
   service's fields there.
2. Add `"<id>": "videopipeline.redes.<id>"` to `PROVEEDORES`.
3. Run the tests: `tests/test_redes_contrato.py` runs the common contract
   against every registered provider (never raises, never leaks the key,
   uses the injected HTTP client, sends nothing without a video, lookups
   only raise `ErrorConsulta`). Add
   field-level tests like `tests/test_redes_upload_post.py`.

`tests/test_redes_contrato.py` also fails if Upload-Post strings (its name,
domain, `Apikey`, field names such as `post_mode`, `share_mode`,
`privacyStatus`, `x_title`, `facebook_page_id`, `social_accounts`) appear
outside `upload_post.py`; the only allowed mentions
are the registry entry and `PROVEEDOR_POR_DEFECTO` in `proveedor.py`. The
new provider appears in Networks… automatically; its key goes to the
Keychain under `tsots-<id>`.

### Keychain

`app/credenciales.py` wraps macOS `security`: service `tsots-<provider>`,
account `api-key`. `guardar` pipes
`add-generic-password -U -s … -a api-key -w <key>` into `security -i`
through stdin, so the key never shows up in the process list, then reads it
back to confirm. Keys with spaces or quotes are rejected. `leer` uses
`find-generic-password -w`; `hay_clave` checks without `-w` (the Networks…
dialog never reads the secret); `borrar` uses `delete-generic-password`. The
key is read when the user confirms a publication and, in a background
thread, for the account lookups (when the Publish dialog opens and on
**Check connection**). It is never logged, shown, stored in QSettings,
`PipelineConfig` or the registry.

### Upload-Post assumptions to confirm with a real upload

- Multipart arrays go as repeated `platform[]` / `tags[]` fields.
- Uploads longer than ~59 s turn async (`request_id`). The status response
  (`GET /api/uploadposts/status`) follows `openapi.json`
  (`status`: pending/in_progress/completed, `results`: list of
  `{platform, success, message}`), which does not document a post URL; the
  parser also accepts a dict of results and looks for `url`, `post_url`,
  `platform_post_url`, `permalink` or a URL inside `message`.
- A TikTok draft (`MEDIA_UPLOAD`) returns no public URL.
- Each platform is a separate request (to keep the order and isolate
  failures); whether the free plan counts one upload per video or per
  platform is unknown.
- X: `x_title` is the post text; `x_long_text_as_post=true` only with
  Premium and a text over 280, otherwise the text is ≤ 280 so it never
  becomes a thread. Results may come back as `x` or `twitter`. Unused:
  `reply_settings`, `nullcast`, `community_id`, `x_alt_text`,
  `x_paid_partnership`, `x_subtitles_url` (public URL only).
- Facebook: `facebook_page_id`, `facebook_title`, `facebook_description`,
  `facebook_media_type` (`REELS` or `VIDEO`) and `video_state`
  (`PUBLISHED` or `DRAFT`); a draft is sent as a reel in `DRAFT`.
- Whether X and Facebook are in the free plan is unknown; a refusal is
  shown with the service's own reason.
- Accounts: `GET /api/uploadposts/users/{profile}` → `social_accounts` per
  platform (`null`/`""` = not connected; otherwise `display_name`,
  `handle`, `username`, `reauth_required`, `capabilities`), found even
  inside wrappers such as `{"profile": {...}}`. An X capability naming
  Premium or long video/text/post is taken as Premium; otherwise Premium is
  unknown (never assumed false).
- Facebook Pages: `GET /api/uploadposts/facebook/pages?profile=` → list of
  `{page_id, page_name, profile}`, also inside `{"pages": [...]}` or
  `{"data": [...]}`; entries of another profile are dropped.
- Location: TikTok `tiktok_location_id` + `tiktok_location_name` (both or
  none), Instagram `location_id` (numeric Facebook Page/place id), X
  `geo_place_id`; YouTube and Facebook have no field. TikTok places come
  from `GET /api/uploadposts/tiktok/locations?profile=&q=` (`q` ≤ 100,
  up to 20 results, ids valid only for that account); without the
  `location` capability it answers 400 `tiktok_reconnect_required`. A
  location field the service rejects is ignored: it publishes anyway and
  says so in `warnings` (kept in the publication log).

## Blog agent

`lanzador/blog/` turns each hand-off folder that the "Blog" step
writes to `~/TSOTS/blog/pendientes/` into a **draft** on evolve2digital.com.

- The app starts it. `videopipeline.difusion.lanzar_agente()` runs
  `procesar_pendientes.sh ~/TSOTS/blog` detached (`start_new_session`,
  stdin from `/dev/null`, output appended to `~/TSOTS/blog/agente.log`) and
  does not wait for it. `reproceso` calls it right after the step records
  the folder, and the main window calls it once at startup
  (`QTimer.singleShot(0, …)`) for folders left from an earlier session. It
  does nothing when the script is missing or `pendientes/` has no visible
  folder, and never raises (an `OSError` is logged as a warning). So
  folders are only picked up while the app runs.
- No launchd: on the first real run (2026-11-08) launchd could not run the
  script from a project inside `~/Documents` ("Operation not permitted",
  macOS privacy). A process the app starts gets the app's access.
- In tests the `sin_agente_del_blog` fixture (`tests/conftest.py`) points
  `difusion.AGENTE` at a missing file, so no test starts the real agent or
  touches `~/TSOTS/blog`.
- The script takes a lock (`~/TSOTS/blog/.bloqueo/`): a second start while
  one runs logs "bloqueo activo" and exits. A lock left by a killed run is
  taken over once it is older than 180 min (each folder touches it). Both
  cases are logged in `agente.log`.
- After the folders it found, it scans `pendientes/` again until a scan
  finds nothing new, so a folder written meanwhile (whose own start hit the
  lock) is handled in the same run. Each name is handled at most once per
  run, so a folder that could not be moved never loops.
- It skips hidden folders (`.<name>.tmp` is still being written) and runs
  `claude -p` from each folder with `instrucciones.md` followed by
  `guia_seo.md` as the prompt (`@PYTHON@` becomes the install's
  `.venv-clearvoice/bin/python`) and `--setting-sources project,local`, so
  the user's own plugins and hooks (output styles, memory, SessionStart
  context) never reach the article. The claude.ai connector and the
  `--settings` hook stay active without user settings (checked on the real
  CLI). It has a 30 min limit
  (`perl -e 'alarm …'`, since macOS has no `timeout`). Claude's output goes
  to `claude.log` in the folder.
- Allowed tools, nothing else: `posts_create`, `posts_request_upload`,
  `posts_validate`, `posts_set_cover`, `posts_list_media` and the read-only
  `posts_search` from the claude.ai connector "claude.ai E2D - Blog"
  (`mcp__claude_ai_E2D_-_Blog__*`), `Read`, `Write`,
  `WebFetch(domain:evolve2digital.com)` (posts_search also returns drafts,
  which 404 publicly, so each internal link is checked before use) and
  `Bash(<python> -m videopipeline.blog_subida:*)`, which now also gets an
  `--alt` per image. No
  delete or frontmatter tool, so the agent cannot publish or remove an
  existing post. `posts_update_frontmatter`, `posts_delete`,
  `posts_update_body` and `posts_rebuild` also go in `--disallowedTools`:
  deny rules win over allow rules and any permission mode.
- `posts_create` defaults to `published: true`, so the run gets a
  PreToolUse hook (`claude --settings`) running `guarda_borrador.sh`. It
  blocks the call (exit 2) unless `tool_input.published` is the boolean
  `false`.
- Claude writes the article (E2D tone and MDX components), creates it with
  `published: false`, uploads the cover, the video and 2-3 frames with
  `videopipeline.blog_subida`, validates, sets the cover and writes
  `resultado.json` (`slug`, `locale`, `url`). Right after creating the
  draft it writes `borrador.json` (`slug`, `locale`).
- With a `url` in `resultado.json` the folder moves to `hechos/` and its
  `video.mp4` is deleted (the draft holds the video; the file is a hard link
  to the output or a full copy). Otherwise it moves to `errores/`, with
  `motivo.txt` (timeout, the draft's slug if `borrador.json` exists, last 40
  lines of `claude.log`). To retry, move it back to `pendientes/`; if a draft
  was already created, a retry creates another one.
- A folder that cannot be moved (its name already exists in `hechos/` or
  `errores/`) is renamed to `pendientes/.<name>.no-movida`, so it is not run
  again on every start.
- `claude` is looked up in PATH, `~/.local/bin` and `/opt/homebrew/bin`;
  without it every folder goes to `errores/`.
- Run it by hand: `lanzador/blog/procesar_pendientes.sh ~/TSOTS/blog`.
- `desinstalar.command` still unloads and deletes
  `~/Library/LaunchAgents/com.tsots.blog.plist` when an older install left
  it; it keeps `~/TSOTS/blog`.

## App bundle (Dock icon)

`TheSilenceOfTheShorts.app` is a minimal bundle inside the project: a
native launcher (`lanzador/lanzador.c`) that `exec`s a copy of the Python
interpreter with the venv active (`__PYVENV_LAUNCHER__`) plus
`caffeinate -i`. One process with the app's own identity: Dock icon and
macOS permissions (Documents, Desktop) under "The Silence of the Shorts".

- Launched without Terminal; whatever python/Qt print goes to
  `logs/lanzador.log`.
- The main executable must NOT be a script: macOS would attribute it to
  `/bin/bash` and deny Documents without prompting.
- After `brew upgrade python@3.11` the embedded binary stops loading (it
  links the Cellar by absolute path); the launcher detects it
  (`interprete_funciona`) and runs `lanzador/construir_app.sh` itself.
- The icon comes from `docs/img/icon.png` via `lanzador/generar_icono.py`
  (background flood-filled to alpha, padded to Apple's margins).

## Translations (i18n)

gettext, one mechanism for GUI and pipeline (the runner is a subprocess
without Qt). Spanish is the source language: the strings in the code are
the `msgid`s.

- `videopipeline/i18n.py`: `_()` translates at call time, `N_()` marks
  constants for extraction, `instalar(idioma)`, `detectar()`.
- Language: system locale by default; forced with the 🌐 selector in the
  app (QSettings `ui/idioma`), the env var `TSOTS_LANG=es|en`, or the CLI
  locale. The GUI passes `idioma_ui` to the runner in the config so
  progress labels, warnings and diagnostics come back translated.
- Catalogs: `locale/<lang>/LC_MESSAGES/tsots.po` (source) and `tsots.mo`
  (compiled, committed; `construir_app.sh` recompiles).

Update after changing strings:

```bash
lanzador/traducir.sh          # xgettext → locale/tsots.pot, msgmerge → *.po, msgfmt → *.mo
```

Add a language: copy `locale/en/LC_MESSAGES/tsots.po` to
`locale/<lang>/LC_MESSAGES/tsots.po`, translate the `msgstr`s, add the
code to `IDIOMAS` in `videopipeline/i18n.py` and to the 🌐 selector in
`app/main.py`, run `lanzador/traducir.sh`.

The known-error patterns in `videopipeline/errores.py` match messages
raised by our own code, which are translated at raise time, so those
patterns carry both the Spanish and the English wording.

## Errors and logs

- Each job writes `logs/<video>_<date>.log` with the config, timed steps
  and, on failure, the full diagnosis (cause, what to do, raw tool
  output).
- In the queue, a failed row shows the problem title. Double-click opens
  a dialog with cause, solution, technical detail and an "Open log"
  button.
- Each publishing attempt writes `logs/publicacion_<video>_<date>.log`
  (`videopipeline/redes/diario.py`): settings (profile present yes/no,
  never its value), every request with its HTTP status and sanitized
  body, async request ids and each status poll, per-platform results and
  full tracebacks. The `videopipeline.redes` logger never propagates to
  the console, and every line goes through `diario.limpiar`, so the API
  key never reaches disk. The Publish dialog's "Show log" button reveals
  the file in the Finder.
- Known errors are translated into diagnoses in `videopipeline/errores.py`
  (`_CONOCIDOS` table). An error that shows up as "unknown" is a
  candidate for that table.
- auto-editor 31.x fails with "Could not write packet" on the H.264 of
  some exports. The cutting step re-encodes with `h264_videotoolbox` and
  retries by itself; the row gets ⚠.

## Origin

Extracted from a local fork of
https://github.com/modelscope/ClearerVoice-Studio (subfolder
`clearvoice/`). Demos, samples and video outputs were dropped.
