<p align="center"><img src="docs/img/logo.png" alt="The Silence of the Shorts" width="560"></p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

<p align="center"><b>Drop in a talking-head video, get it back ready to publish: clean voice, no silences, subtitles and captions, all on your Mac. English and Spanish.</b></p>

<p align="center">
<a href="https://github.com/albercv/tsots/actions/workflows/tests.yml"><img src="https://github.com/albercv/tsots/actions/workflows/tests.yml/badge.svg?branch=develop" alt="Tests"></a>
<a href="https://github.com/albercv/tsots/releases/latest"><img src="https://img.shields.io/github/v/release/albercv/tsots" alt="Release"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/albercv/tsots" alt="Apache-2.0"></a>
</p>

<p align="center"><img src="docs/img/demo.en.gif" alt="Demo: a video is cleaned, cut, subtitled and captioned" width="880"></p>

# The Silence of the Shorts

A Mac desktop app that gets a talking-head video ready to publish: it
cleans the noise out of the voice, cuts the silences, burns Reels-style
subtitles and writes an SEO title, caption and hashtags with a local AI
model. It can also prepare a blog article draft and a LinkedIn post from
the video. Everything runs on your Mac; nothing is uploaded anywhere unless
you publish it or tick **Blog** (see
[Blog and LinkedIn](#blog-and-linkedin)).

| Input | Output |
|---|---|
| `talk.mov` (any video with speech) | `talk_limpio.mp4` (clean voice, no silences, optional subtitles) |
| | `talk_limpio.srt` (subtitles, if enabled) |
| | `talk_limpio.md` (SEO title, caption and hashtags, if enabled) |
| | `talk_limpio.linkedin.md` and `talk_limpio.linkedin/` (LinkedIn post and its photos, if **LinkedIn** is on) |
| | `~/TSOTS/blog/pendientes/<date>-talk/` (hand-off folder for the blog draft, if **Blog** is on) |

## Requirements

- Mac with **Apple Silicon** (M1, M2, M3, M4…). Intel Macs are not supported.
- **macOS 13** Ventura or later.
- **10 GB free** on disk: Python environment (2.5 GB), audio models
  (0.7 GB) and, if you want the SEO caption, the language model (6 GB).
- Internet during installation (downloads) and the first time you use
  subtitles. After that it works offline.
- Only for **Edit with Claude** (optional): Claude Code (`claude`) installed
  and logged in with your own account. No other new dependency.
- Memory: 16 GB is enough for everything except large language models;
  the app tells you which ones fit on your Mac.
- Only for the blog draft (**Blog**): the
  [Claude Code](https://claude.com/claude-code) `claude` command, logged in
  with an account that has the **claude.ai E2D - Blog** connector. The
  LinkedIn post only needs Ollama.

The installer takes care of Homebrew, Python, ffmpeg, auto-editor and
Ollama. No programming knowledge needed.

## Installation

Paste this in Terminal:

```bash
git clone -b main https://github.com/albercv/tsots.git ~/Documents/tsots && ~/Documents/tsots/instalar.command
```

If macOS offers to install the developer tools, accept and run the command again. To upgrade later, `git pull` in that folder.

### Without Terminal

1. Download the stable version (**`main`** branch): the direct ZIP
   [tsots-main.zip](https://github.com/albercv/tsots/archive/refs/heads/main.zip),
   the [latest Release](https://github.com/albercv/tsots/releases/latest) or
   `git clone -b main https://github.com/albercv/tsots.git`. Unzip it where
   you want to keep it, for example in `~/Documents`. Note: GitHub's
   **Code → Download ZIP** button downloads the `develop` branch, which is
   work in progress and may not work. **Do not move the folder after
   installing**; if you do, run the installer again.
2. Double-click **`instalar.command`**. If macOS says it cannot be opened
   because it is from an unidentified developer: right-click → **Open**
   → **Open**. A Terminal window opens.
3. Follow the Terminal. It will ask for your password once or twice (for
   Homebrew) and take 10 to 30 minutes depending on your connection. When
   it finishes you will see **Installation complete**.

You will end up with the 🐑 **The Silence of the Shorts** icon in the Dock.

If something fails halfway, run `instalar.command` again: it resumes
where it stopped. To uninstall: `desinstalar.command`.

Variants:

```bash
SIN_OLLAMA=1 ./instalar.command   # without SEO caption (saves 6 GB)
SIN_DOCK=1 ./instalar.command     # without the Dock icon
```

## First launch

- The app follows your Mac's language (English or Spanish). You can force
  one with the 🌐 selector at the bottom of the window; the app asks for
  confirmation and restarts (any process in progress is cancelled).
- macOS will ask whether the app may access **Documents** (or wherever
  your videos are). Accept; otherwise it cannot read them. If you
  declined: System Settings → Privacy & Security → Files and Folders →
  The Silence of the Shorts.
- The first time you enable subtitles or the caption it downloads the
  Whisper model (~1.6 GB with turbo, the recommended one). Only once.

## How it works

1. **Drag** one or more videos onto the area on the left (or click to
   choose them). They appear in the queue.
2. **Pick options** on the right. Each group is a collapsible section:
   click its title to open it and the open one closes (**Audio cleaning**
   at startup). If they do not fit, only the options scroll; below them,
   always visible, sit the **Preview** and **Caption** tabs.
   - **Steps**: each section starts with the checkbox of its step (enhance
     audio, cut silences, subtitles, caption, vertical) and they combine
     freely; the header shows ✓ when the step is on. **Full pipeline**, at
     the top, ticks them all at once (or clears them if they were all on).
     Default: audio and silences.
   - **Audio cleaning**: AI model that removes noise. The default
     (MossFormer2 48 kHz) is the best for voice.
   - **Silence cutting**: margin kept around each sentence and volume
     threshold. "Speed up" plays the silences faster instead of cutting
     them.
   - **Subtitles**: style (8 to choose from: Reels bold, karaoke, green
     karaoke, Impact, yellow, minimal, black box and white box), position,
     size, language and Whisper model size. The **Preview** tab shows how they
     look on a real frame of the selected video, with sample text in the app's language.
   - **Opening title** (checkbox in the Subtitles section, on by default):
     3 to 5 keywords from the video, large at the top during its first 5
     seconds. Ollama writes them from the transcript, with the caption's
     model; without Ollama the video is saved with no title, and the row
     shows a warning. The font, Titan One, is bundled under the SIL Open Font
     License (`videopipeline/fuentes/OFL.txt`). It has a cost: even with
     subtitles off the box still transcribes the video (the first time it may
     download the Whisper model) and re-encodes it; untick it to avoid that.
   - **SEO caption**: writes `name_limpio.md` with a title, caption and
     the 5 hashtags that best describe what is said in the video. The caption
     and the X post are written by the model with your own words: it reuses what
     you say in the video, and the app checks the text for the tells of AI
     writing (stock phrases, “not only… but”, filler, a uniform rhythm, little
     taken from the video) and asks for it again up to twice. A part that
     still sounds like AI is replaced by your own sentences, word for word.
     So the text keeps the way you talk and any transcription mistakes (fix
     those with **Terms…**). The title and the hashtags are always the
     model's. No detector can promise a text passes as human: check yours. **Brand…** stores two
     texts: who you are and who you talk to (guides the title) and the
     **closing**, pasted as written at the end of the caption and the
     LinkedIn post (put your call to action there). Hashtags come only from
     what is said in the video: fixed hashtags in the brand text are left out
     unless the video mentions them. **Model** lists the Ollama models
     installed on your Mac; the ones that do not fit in memory appear disabled
     and the tooltip says why. The title is written in the subtitle language.
   - **Blog** and **LinkedIn** (two independent checkboxes in the SEO
     caption section): at the end, **Blog** prepares a folder for a blog
     article draft and **LinkedIn** a post with photos (see
     [Blog and LinkedIn](#blog-and-linkedin)). Each is done **once per
     video**. To publish the LinkedIn post from
     **Publish…**, tick the SEO caption too: Publish… needs it to open.
   - **Vertical format**: also saves `name_limpio_vertical.mp4` (9:16,
     1080x1920) for Reels and TikTok; without audio or silences selected,
     only `name_vertical.mp4` is written. Framings: centre crop (default),
     blurred background (16:9), black bars or **follow the face (4:3)** (slower; the
     first time it downloads the detector, ~90 MB). It is unticked when the
     app reopens: it is an occasional step.
   - **Shorts**: **Create shorts** cuts the best 1 to 3 minute stretches of
     the selected video (the local AI model picks them and scores them,
     best first) into vertical clips with subtitles, in a folder named
     after the video next to its outputs, each with its own caption
     (`.md`, if the SEO caption is on). **Create shorts when processing**
     does it at the end of every run. Doing it again replaces only the
     shorts the app made. From 1 to 3 shorts for every 10 minutes of video,
     built from whole topics; a stretch with no topic good enough gets
     none. A decision model in Ollama
     scores them: `tev1:4b-nvfp4` and, if it fails,
     `pplx-decider-flash:4b-nvfp4` or `nimble-v3:9b-nvfp4`
     (`ollama pull <model>`); with none of them no shorts are created. To
     try only the selection, without cutting
     anything: `python -m videopipeline.shorts_prueba <card> <output.json>`.
     **Banner** burns an image you choose with the button next to it (a
     strip on a transparent background, such as a 1920-pixel-wide PNG)
     across the full width, without its transparent part, just below the
     subtitles; if it does not fit there, at the bottom. Ticking it with no
     image asks for one; the app remembers the file, not a copy of it.
   - **Terms…**: your brands and proper names, one per line, so Whisper
     spells them right in the subtitles and the caption. After `=`, the
     ways Whisper gets them wrong; they are fixed automatically:

     ```
     Claude Code = Cloud Code, Claus Code
     Anthropic
     ```
3. **Output**: next to the original as `name_limpio.mp4` by default;
   **Change…** picks another folder.
4. **▶ Process**. The queue advances one video at a time, showing the
   step (extracting audio, cleaning, cutting, transcribing…). It takes
   roughly as long as the video lasts. The Mac will not sleep while the
   app is open.
5. When done, **double-click** a finished video to open it. If you
   generated a caption, selecting the video opens the **Caption** tab with
   buttons to copy the title, caption, hashtags or everything, and
   **Publish…** (see
   [Publish to social networks](#publish-to-social-networks)).

You can keep using the Mac while it processes. Locking the screen does
not stop anything; closing the lid without an external display does.

### From the terminal

```bash
./TheSilenceOfTheShorts.command                              # the same app
.venv-clearvoice/bin/python limpiarVideo.py video.mov        # no GUI
.venv-clearvoice/bin/python limpiarVideo.py video.mov --caption --marca "I am…"
TSOTS_LANG=en ./TheSilenceOfTheShorts.command                # force a language
```

## Process a video again

You can add steps to a video you already processed (say, the silence
cutting you forgot) without losing what it already has and without ending
up with `x_limpio_limpio.mp4`. There are two ways to repeat a video:

- **Process again**: select one or more finished videos in the queue and
  press the button. They go back to "waiting"; tick the steps you want in
  the panel and press **▶ Process**.
- **Drag it in again**: either the original or any of its results
  (`_limpio`, `_vertical`) works. The app recognises it is the same video
  and does not add a new row.

**What the app remembers.** For each video it keeps a *record* in the
app's `fichas/` folder, holding what is costly to redo: the cleaned audio,
the video without subtitles (only when the result has subtitles burned
in), the transcript, the caption and the face tracking, plus the settings
each one was made with. Your videos are not stored there, with one
exception: when the app overwrites an old result for the first time (see
"Videos processed before this feature"), it keeps the previous version in
the record. Each queue row shows the steps the video already has (for
example "✓ audio · silences · subtitles · caption") and how much its data
takes up.

**What is not repeated.**

- A result is reused as long as what it depends on has not changed: the
  audio cleaning, the transcript, the caption or the face tracking are not
  computed again if they are still valid.
- Results are always the same files and are replaced: `name_limpio.mp4`,
  `name_limpio_vertical.mp4` (or `name_vertical.mp4` if there is only a
  vertical), `.md` and `.srt`. `name` is always the original's.
- Unticking **Subtitles** or **Caption** does not delete the ones that
  already exist.
- Subtitles are never burned on top of other subtitles: they are always
  burned onto the version without subtitles. So cutting silences in a
  video that already has subtitles transcribes and burns them again; the
  caption is kept.
- **Caption only** can be requested on an already processed video: it uses
  whatever transcript exists and does not touch the picture.
- **Blog** and **LinkedIn** are done once per video each: ticking one on
  an already processed video runs it (if the video already has its blog
  draft and you tick LinkedIn, only the post is made), but processing the
  video again does not create another draft or post, even if you deleted
  them. If it failed, it is tried again the next time you process the
  video with the box ticked.
- **Publish…** works with any video that has a result and a caption. If the
  `.md` next to the video is missing, the app writes it again from the
  record.
- If a pass is cancelled or fails, the previous results stay as they were.

**Warnings.** When you press **▶ Process**, the app checks each video and,
if it already has something you ticked, opens **Steps already done**
before starting:

- *"x" already has subtitles*: it is kept as it is. Tick **Redo** if you
  do not like the result. If what exists was made with other settings than
  the panel's, the warning says what changes (for example, "style X → Y").
- A step that changes the timing (cutting silences, cleaning the audio)
  explains what will be redone and what is kept.
- **Also regenerate the vertical version**: if what you change affects the
  vertical and you do not regenerate it, it stays as it is and the row
  marks it "vertical out of date".
- **Apply to all videos** copies your ticks from the first video to the
  rest.
- If nothing is left to do, the app says so and does not start the
  process. If the original is missing and needed, it warns you with its
  path and touches nothing.

What gets redone without you asking (the subtitles after cutting, an
outdated vertical) uses the settings saved for that video: style,
language, Whisper model and framing. The terms list, the brand context and
the closing are always the current ones.

**Forget this video** deletes the record of the selected row (base, cleaned
audio, transcript, tracking and the caption copy) and frees its space. It
never touches the current results or their `.md` and `.srt`, but if the
record holds the previous version of an old result that was overwritten,
that version is deleted with it (the app tells you when it asks for
confirmation). A record's data is kept until you forget it;
`desinstalar.command` deletes the whole `fichas/` folder, that version
included.

**A video that was changed or moved.** The app recognises a file by its
path, size and date. If you edit it outside the app, it warns you and stops
using what was made from it, but deletes nothing from its record. An edited
original stays in its record: the caption and the results are kept, and the
rest is redone from the new original. An edited result starts a new record,
and the earlier one keeps everything else (a saved previous version too).
If you move or rename it, it no longer recognises it.
It never overwrites or deletes a file it did not write or that you have
changed: it tells you which one, so you can move or delete it. The output
folder you change in the app only applies to videos without results; the
others keep writing where they already are.

**Videos processed before this feature.** They have no record, so the app
does not know which steps were done and ticks none with ✓, except caption
when it found its `.md` next to the video.

- If you drag in the original of a video whose result is already next to
  it (`x_limpio.mp4`), the app adopts that result: it will overwrite it
  instead of creating a copy, and uses its `.md` and `.srt`, if they exist,
  as the caption and transcript. An older `x_limpio_vertical.mp4` is also
  adopted (even when the `x_limpio.mp4` is gone), marked out of date
  because nobody knows how it was made. An original with no earlier result
  is a new video, like any other.
- That result may belong to another video with the same name (cameras
  reuse names), so the app warns that it will use its caption. If it is
  not from this video, move it to another folder and use **Forget this
  video**. A result longer than the original (by more than a second) cannot
  be its own: it is not adopted, and the new video is named `x (2)` so it
  does not overwrite it.
- If you drag in an old result without its original (`x_limpio.mp4`,
  `x_vertical.mp4`, `x_limpio_limpio.mp4`…), it becomes that video's result
  and overwrites itself; it never writes into another old version. The
  first time it overwrites it, it keeps the previous version in the record
  (the exception above).
- In that case, if there is an `.srt` next to the result, the app assumes
  the subtitles are burned in and that no version without them exists: it
  cannot redo them or make a vertical with subtitles until you drag in the
  original ("Drag in the original to redo them"). Everything else is
  allowed; cutting silences cuts the picture and the subtitles together. If
  you later drag in the real original, it joins that result instead of
  creating another one, even after the app has overwritten it, and then it
  can redo them. The saved previous version stays in the record. What was
  computed from the old result (cleaned audio, cut, transcript, face
  tracking) has its timing and is redone from the original; the caption is
  kept.
- The duplicate copies you already have (`x_limpio_limpio.mp4`…) are not
  deleted: delete them yourself.

## Blog and LinkedIn

The two checkboxes are independent. With either of them ticked, after the
video the app picks six sharp frames spread over the video (preferring ones
with your whole face) from the version without subtitles and composes a
cover with the short title.

With **LinkedIn** it also asks the local model (Ollama) to write the post
with your own words, checked and repeated like the caption (and with your
own sentences if it still sounds like AI), in paragraphs and up to 2,500
characters (a short video gives a short post),
followed by the closing from **Brand…** and 3 to 5 hashtags. Separately it
writes up to three key ideas, each as a short headline, for the cards. Next
to the video it leaves:

- `name_limpio.linkedin.md`: the text of the LinkedIn post.
- `name_limpio.linkedin/`: the 4:5 cover, one 4:5 card per key idea, up
  to two frames in which you do not appear (screen shares, demos:
  talking-head frames are left out because they are nearly identical) and
  `candidatos/` (all the frames, to swap them in **Publish…**). Only the
  cover shows your face: each card puts the idea in large type over one of
  those frames without you, blurred and darkened, or over the brand
  background if the video is all on camera.

With **Blog** it writes a folder to `~/TSOTS/blog/pendientes/` with the
video, the transcript, the 16:9 cover, the frames and their data. The app
hands the pending folders to the blog agent when it finishes a video and
when it opens (folders left from an earlier session), so they are only
picked up while the app is running; there is nothing to install or allow
in the macOS settings. For each folder the agent runs `claude` in the
background to write the article in the evolve2digital.com style, following
an SEO guide (`lanzador/blog/guia_seo.md`: one search keyword, a title of
60 characters at most, a direct-answer lead, an FAQ when the video covers
it, image alt texts and links to related published posts), and to upload
the cover, the video and the frames that show content (screen, demo): it
looks at each frame and leaves out the ones of you talking to camera. It never adds facts that are not in the video. It needs `claude` logged in with the
**claude.ai E2D - Blog** connector. The article is always created as a **draft**: the agent cannot publish
or delete posts. Review and publish it yourself on the blog. Each folder
then moves to:

- `~/TSOTS/blog/hechos/`: done, with `resultado.json` holding the draft's
  link. Its copy of the video is deleted (the draft already has it).
- `~/TSOTS/blog/errores/`: failed, with the reason in `motivo.txt`. To try
  again, move the folder back to `pendientes/` (it is retried on the next
  processed video or the next time the app opens); if `motivo.txt` says the
  draft was already created, check it first, because a retry creates
  another one.

The agent's log is `~/TSOTS/blog/agente.log`. A failure in this step
never stops the video: it is saved anyway, with a warning.

## Edit shorts and vertical videos with Claude

Claude can edit each short, or a video's own final when it is vertical
1080×1920: camera moves, giant phrases, comparisons, lists, B-roll, emojis,
transitions and sounds, in the style you choose. The untouched original stays where it is.

- In the Shorts panel tick **Edit with Claude** and pick a **Style**
  (Fun / Formal / Academic). It is one setting for the whole batch of
  shorts you create. It is disabled (hover for the reason) when the
  `claude` command is not found.
- **Videos that come out vertical:** the same **Edit with Claude** checkbox
  also edits, when you process with **Process**, each video whose final
  comes out vertical 1080×1920. It is queued when that video's processing
  ends, and the agent starts when the queue ends. It is not repeated if
  nothing was processed for that video or an up-to-date edited file already
  exists. With **Create shorts when processing** also on, both the video
  and its shorts are edited.
- **Shorts or videos you already have:** select the video in the queue,
  pick the **Style** and click **Edit with Claude…**. If it has shorts it
  edits them (using the framing, subtitle and banner settings of the panel, so keep
  the ones you created them with; the video uses the ones saved with it); if it has none and its final is vertical
  1080×1920 it edits the video itself; if it has both it asks which
  (**All N shorts** / **The video**); if neither, it warns that a vertical
  1080×1920 final or shorts are needed. Editing starts right away and you do
  not need to tick **Edit with Claude**; use it to re-edit on purpose. Each
  short or video is one Claude run on your account. A short or video that
  already has an up-to-date job waiting is not queued twice (a waiting job
  whose original has changed since does not count).
- One job per short (or video) is queued in `~/TSOTS/edicion/pendientes/`. When the
  processing queue ends (and when the app opens) TSOTS launches
  `lanzador/edicion/procesar_pendientes.sh`. It runs `claude -p --model
  claude-sonnet-5-6` once per job, one after another, with a 1200 s limit
  per job (`TSOTS_EDICION_LIMITE`). Claude only decides the moments, looks at
  contact sheets of the result and corrects its plan; everything on screen
  comes from code, and the code renders. The result is checked and saved as
  `NN - title.editado.mp4` next to the original; for a video, it is
  `<final>.editado.mp4` next to the final (the clean final is never
  touched). Shorts of 60-75 s took 3-4 minutes each.
- **Progress in the queue:** under the video's row (also for a video's own edit) a bar shows how many
  shorts are done, which step the current one is in (preparing, Claude
  decides, validating, checking, rendering) and the estimated time left,
  based on how long the finished ones took. When the batch ends it shows how
  many were edited and how many failed; hover the row to see which.
- **Red cross and transitions:** the ❌ with the error buzzer only shows when
  the video talks about an error, something wrong or something that cannot
  be done ("no funciona", "no se puede"); a plain negation does not get it
  (otherwise the plan is rejected). Each short starts the transition
  rotation (and its whooshes) at a different one.
- **Calls to action:** every edited short carries three animated calls to
  action: like, comment (with a question about the most controversial
  moment) and Follow.
- **Camera:** each short is rebuilt from the clean video, without subtitles,
  so the camera can go from a wide shot to a close-up of whoever is speaking,
  move aside for a graphic and go back, and the subtitles stay sharp on top.
  If the processed video is no longer there or was processed again after the
  short was made (or the video is loose), the finished short is edited as it is: no camera moves, giant phrases or
  magnified text.
- **Visuals:** Claude picks the best one for each moment: giant phrases that
  appear word by word, "this vs that" comparisons, lists that fill up,
  animated figures, labels, titles behind the speaker's head, icons, emojis,
  text on screen pointed at (circle, arrow or underline) or magnified, and free
  Pixabay B-roll, full screen or on the top half with the speaker below.
  - **Pixabay key (free):** for B-roll, click the **Pixabay…** button in the
    settings and paste your key (sign in and copy it at
    https://pixabay.com/api/docs/). Pixabay content is free to use, commercial
    use included; credits are written to `broll.json`. Without a key, B-roll is
    simply not used.
  - **Screen reading** needs `pyobjc-framework-Vision` (macOS, already in
    `requirements.txt`). If you are updating from an earlier version, run
    `instalar.command` again (or `pip install -r requirements.txt` in the
    app's environment, `.venv-clearvoice`) to install it. Without it the
    screen is not read, Claude cannot point at text or magnify it, and the
    camera does not know where the faces are. If Vision does not answer within
    30 s, that short is edited without it instead of stalling the queue.
  - **B-roll credits:** the clips used are saved in the job's `broll.json`.
- **Background music:** off by default; turn it on with the **Background
  music** box in the Shorts section. Put royalty-free tracks in
  `~/TSOTS/musica/divertido/`, `formal/` and `academico/` (mp3, wav, m4a,
  aac, flac or ogg). Each short takes the next track of its style in turn, so
  two shorts in a row never share a track, looped or trimmed to the short's
  length and evened out in volume. With no tracks for a style, TSOTS
  synthesizes the music, with a different chord progression, key and tempo
  per short. Only use music whose license allows it in your videos.
- Finished jobs go to `~/TSOTS/edicion/hechos/`; failed ones to
  `errores/` with a `motivo.txt`. Log: `~/TSOTS/edicion/agente.log`.
- **When your Claude usage limit runs out**, no short fails: the job stays in
  the queue, the agent tries again every 10 minutes and carries on when the
  limit resets. The pause is noted in `agente.log`.
- **Publish shorts…** uploads the edited file when it exists and marks it
  "(edited)". There is still one publication record per short.
  **Publish…** on a video uploads its edited file when it is newer than the
  final, shown as "(edited)" in the dialog; the caption, the LinkedIn post
  and the published record stay the final's.
- Creating the shorts again deletes the old `.editado.mp4` files, and
  reprocessing a video that rebuilds its final deletes its old edited file.
- **Limits:** only finals of exactly 1080×1920 are edited; the
  `_limpio_vertical.mp4` that comes with a horizontal final is not. A pending
  job whose original changed ends in `errores/` with "origen cambiado".
- **Retry a failed job:** move its folder from `errores/` back to
  `pendientes/` (it keeps `video.mp4`), then reopen the app or finish
  another batch.
- Needs Claude Code logged in **with the account of the person using
  TSOTS**. The usage counts against that account's plan. TSOTS never reads
  or stores Claude credentials.
- **From the chat (optional):** `ln -s <repo>/lanzador/edicion
  ~/.claude/skills/editar-short`, then ask Claude Code "edita este vídeo en
  estilo divertido".

## Publish to social networks

From a finished video with a caption, **Publish…** sends it to **TikTok →
YouTube → Instagram → X → Facebook → LinkedIn**, in that order. Nothing is published
automatically: you review the title, caption, hashtags and the texts for
X and LinkedIn, tick the platforms, press **Publish** and confirm. A failure on one platform does not stop the
others; each row shows its progress and, at the end, a link or the error.

TikTok and YouTube only let audited apps post publicly, so TSOTS publishes
through a service that already has that approval: **Upload-Post**
([upload-post.com](https://www.upload-post.com), free plan with 10
uploads a month). Requirements:

1. An Upload-Post account.
2. In Upload-Post, a **profile** with your networks connected (TikTok,
   YouTube, Instagram, X, Facebook, LinkedIn: the ones you use). Instagram
   must be a **professional** account (Business or Creator). On Facebook
   you can only post to a **Page**, not to a personal profile. LinkedIn
   posts go to your **personal profile**, not to a company page.
3. Your Upload-Post **API key**.

It is not clear whether X and Facebook are part of Upload-Post's free
plan: if they are not, that platform's row shows the service's error and
the others carry on.

Save them once in **Networks…** (bottom bar, next to the language; always
visible, also reachable from Publish…): the profile name and
the API key. The key goes straight to the **macOS Keychain** (service
`tsots-upload_post`); the app never shows it or writes it to disk. To
remove it: **Forget key** in the same dialog, or delete the entry in
Keychain Access.

**Several profiles.** One API key can serve several Upload-Post profiles
(for example one per brand). The **Profile:** selector in the window header
switches between them, and Networks…, Publish… and Scheduled… have their
own. In Networks…, **Find profiles** asks Upload-Post which profiles your
account has, and **Remove profile** deletes one from TSOTS (its settings
here; nothing changes in Upload-Post). Each profile keeps its own location,
Facebook Page, ticked networks, modes, X Premium, YouTube category, saved
accounts and brand context. Publish… suggests the profile the video was
processed for and lets you change it; the caption is not regenerated.
The last profile you used is remembered.

**Check connection** (in Networks…) asks Upload-Post which accounts you
have connected and which Facebook Pages you can post to: pick the Page
there (if there is only one, it is picked for you). When Publish… opens
it checks again in the background: a network that is not connected is
disabled ("Not connected in Upload-Post") and one that needs
reconnecting shows a warning. Offline, the last known result is used.

**X limits.** An X post takes **280 characters** (a URL counts 23 and an
emoji 2). Along with the caption, the model writes an X post (a hook,
2-3 ideas from the video and a question or call to action) and Publish…
suggests it with the hashtags that fit. If the model writes too much,
sentences from the middle are dropped (never the first or the last); an
old caption without that post uses the title. You can edit it and the
counter shows its length. Without
Premium, X only accepts videos up to **2:20** and **512 MB**. With a
longer or heavier video that has a LinkedIn post, X publishes a **photo
post** instead: "Photos for X" appears with the first 4 LinkedIn photos
(cover and ideas), which you can change; X takes at most 4. Without a
LinkedIn post, X is disabled with the reason. If your account
has Premium, tick it in Networks… ("My X account has Premium"): long
videos and long texts in a single post are then allowed. If Upload-Post
reports the account as Premium, the box is ticked for you when you check
the connection.

What each mode does:

| Platform | Mode | Result |
|---|---|---|
| TikTok | **Draft** (default) | The video lands in your TikTok drafts; you finish and publish it in the app. |
| TikTok | **Public** | Published directly with the privacy you choose (everyone, followers, friends or only you). |
| YouTube | **Public Short** | Published as a public Short in the category chosen in Networks… (People & Blogs by default). |
| Instagram | **Trial reel** (default) | Shown to non-followers first; Instagram shares it with your followers only if it performs. |
| Instagram | **Regular reel** | A normal reel, also shown in your feed. |
| X | **Public post** | A post with the video and the text for X; never a thread. |
| X | **Photo post** | Only when X does not accept the video (without Premium: over 2:20 or 512 MB): up to 4 photos and the text for X. |
| Facebook | **Reel** (default) | A reel published on your Page. |
| Facebook | **Regular video** | A video published on your Page. |
| Facebook | **Draft** | An unpublished reel; you finish it in Facebook. |
| LinkedIn | **Photo post** | A post on your personal profile with the text and the photos. |

**LinkedIn.** It only appears enabled when the video has its LinkedIn post
(**LinkedIn**). It publishes **photos and text, not the video**
(LinkedIn does not mix them in one post), with no link to the blog. You
can edit the text (up to **3,000 characters**; an empty one disables
LinkedIn) and change the photos: **Remove** one, **Add…** another frame
(or **Another image…** from disk), or drag an image onto the strip.
What you edit is published but not saved to `.linkedin.md`.

**Location.** Posts are tagged with **Madrid** unless you choose otherwise
in Networks… (**Location** row under "When publishing", **Change…**
button). For a single video, press **Change…** next to "Location" in the
Publish dialog: the usual one stays as it is.

You pick the **city** from a list (or "No location"); you never see or type
IDs. Only TikTok, Instagram and X support a location:

- **Instagram and X:** each city in the list comes with its place IDs.
  They belong to the place, not to your account: they work the same for
  anyone posting there. The list has the 15 biggest Spanish cities:
  Madrid, Barcelona, Valencia, Sevilla, Zaragoza, Málaga, Murcia, Palma,
  Las Palmas de Gran Canaria, Alicante, Bilbao, Córdoba, Valladolid, Vigo
  and Granada. All of them carry Instagram and X except Murcia, which only
  carries X. Adding another city is a change in the app (see
  `docs/DEVELOPMENT.md`, "Location").
- **TikTok:** its place belongs to your account, so it is not in the list.
  When publishing, the place named like the city is looked up; to use a
  specific one, press **Search TikTok** and pick it. That place is private
  data: it is only stored in the macOS Keychain, never in the settings, the
  logs or any repository. Your TikTok account needs the location
  permission: if it lacks it, TSOTS asks you to reconnect it in
  Upload-Post.

If anything about the location fails, the post goes ahead without it.

TSOTS writes `name_limpio.publicado.json` next to the video (platform,
date, link, service). If you open Publish again for that video, it warns
you that it was already published.

**Scheduling.** In the **When** row of the Publish dialog, choose **Now**
(as before) or **Schedule** with a date and time in your Mac's time zone.
The same time applies to every ticked network: at least 15 minutes from
now and at most a year ahead. The button becomes **Schedule**. When you
press it, the video is uploaded to Upload-Post right away and Upload-Post
publishes it at the chosen time, so afterwards you can quit the app or
turn off the Mac. Each network keeps its mode (a TikTok draft reaches your
drafts at that time). Upload-Post spends the credit when you schedule and
refunds it if you cancel before the time.

**Scheduled…** (bottom bar, next to Networks…) opens a month calendar with
everything pending in Upload-Post, including what you schedule on its
website. Each day shows the time, the networks' initials (TT, YT, IG, X,
FB, LI) and the title. Click a label to see each network with its **Cancel**
button (and **Cancel all**). Cancelling asks for confirmation; if the video
was scheduled from TSOTS, Publish stops warning that it is already
scheduled. To change the time, cancel and schedule again.

**What TSOTS declares for you, and what you choose.** On your behalf,
TSOTS tells YouTube that the video is not made for kids and the language
it was processed in, and tells TikTok, YouTube, Instagram, X and Facebook that it is not AI-generated.
A direct TikTok post starts with "Everyone" selected (if your account
offers it) and comments, duets and stitch ticked (except the ones your
account turns off); you can change them, as well as commercial content, and
changes are not remembered. TikTok's
[guidelines for posting apps](https://developers.tiktok.com/doc/content-sharing-guidelines)
ask for those values not to be preselected: bear that in mind if you connect
TSOTS to a TikTok app of your own. If TikTok does
not let the account post at that moment, the error arrives on upload. Music
you put in `~/TSOTS/musica` must be licensed for social networks (the music
TSOTS synthesizes is fine). The paid-partnership label on Instagram and
Facebook is set in their app. The YouTube thumbnail needs a verified
channel. The cover is the sharpest frame of the first 5 seconds, where the
title shows.

## If something goes wrong

- A **red** row in the queue is a failed video. **Double-click** it: you
  get the cause, what to do, and an **Open log** button with the full
  detail. Logs live in `logs/`.
- A row with **⚠** finished, but with a warning (for example, subtitles
  or the caption failed and the video was saved without them). Hover to
  read it.
- "**Missing dependencies**" on launch: run `instalar.command` again.
- No blog draft: look in `~/TSOTS/blog/errores/<folder>/motivo.txt` and in
  `~/TSOTS/blog/agente.log`. Check that `claude` is logged in and has the
  **claude.ai E2D - Blog** connector. A folder still in `pendientes/` is
  sent to the agent again the next time you open the app.
- An edited short does not appear: look in
  `~/TSOTS/edicion/errores/<folder>/motivo.txt` and in
  `~/TSOTS/edicion/agente.log`. Check that `claude` is logged in. A folder
  still in `pendientes/` is processed the next time a batch ends or you
  open the app.
- The **caption** is not generated: check that the Ollama app is open
  (menu bar icon) and press ↻ next to the model selector. To add models:
  `ollama pull name` in Terminal, then ↻.
- After a Homebrew (Python) upgrade the app rebuilds itself on launch (a
  few seconds longer that one time). If it still does not open, run
  `instalar.command` again.

## What is inside

[ClearVoice](https://github.com/modelscope/ClearerVoice-Studio) (voice
cleaning, Apache-2.0), [auto-editor](https://auto-editor.com) (silences),
[mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper)
(transcription on the Apple GPU; faster-whisper on macOS 13), ffmpeg (video), [Ollama](https://ollama.com) (local
language model), [Upload-Post](https://www.upload-post.com) (publishing,
optional), [Claude Code](https://claude.com/claude-code) (blog drafts,
optional), PySide6 (interface). Technical docs in
`docs/DEVELOPMENT.md`; translations live in `locale/` (add a language by
adding a `.po` file — see the development docs).

License: Apache-2.0 (see `LICENSE`). Includes code from
ClearerVoice-Studio, © Alibaba, under the same license.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and the [changelog](CHANGELOG.md).
