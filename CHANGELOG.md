# Changelog

All notable changes, newest first. Same text as the [GitHub Releases](https://github.com/albercv/tsots/releases).

## v1.18.0 — 2026-12-24

### New since v1.17.1

**Edited shorts, rebuilt** (#89)
- **Edit with Claude** now builds each short again from the clean video, so the camera really moves: wide, medium and close-up shots of whoever is speaking.
- New visuals: giant phrases word by word, "this or that" comparisons, lists that fill up and half-screen B-roll. Labels, titles, icons, figures, transitions and calls to action are redesigned.
- Claude Sonnet 5.6 does the editing (it was Haiku 5.5). It checks frames of its own plan before rendering and corrects it. In our tests with 60 to 75 second shorts, each one took 2.5 to 4.5 minutes and used the equivalent of $0.30 to $0.46 at API prices from the Claude plan, clearly more than before.
- If you edit existing shorts again, their framing, subtitles and banner come from the current settings in the panel.
- If the processed video is gone, or was processed again after the short was made, the finished short is edited instead, without camera moves or giant phrases.

**Background music is off by default** (#89)
- Turn it on with **Background music** in the Shorts section.

**Captions, X and LinkedIn posts in the speaker's own words** (#85, #87)
- The local model drafts them reusing sentences from the video. A local reviewer with fixed rules looks for typical AI phrasing and asks for another draft; a text that still fails is replaced with literal sentences from the transcript.
- Texts stay close to the transcript, so they can carry over spoken fillers and transcription errors. They have not been measured with an AI detector.
- New **Closing** field for each profile in **Brand…**: pasted as written at the end of the caption and the LinkedIn post.

**Direct TikTok posts** (#85)
- "Everyone" (if your account offers it) and comments, duets and stitches are now selected from the start. TikTok's Content Sharing Guidelines ask for no preselected options, so this can affect the audit of your own TikTok app.

**Subtitle preview** (#84)
- The sample text follows the app language. Contributed by isboston.

**For contributors** (#88)
- Tests that use the real social media account only run with `TSOTS_REAL_NETWORK_TESTS=1`.

**Upgrading:**
- Download `main` again, or run `git pull`.
- Reopen the app.

## v1.17.1 — 2026-12-14

### New since v1.17.0

**Scheduling many shorts** (#78)
- The **Schedule shorts** confirmation lists at most 10 shorts and keeps the full list under **Show details**, so the buttons stay on screen.

**Blog draft on macOS 15 and earlier** (#79)
- A failed blog draft is now moved to `errores/` with its reason. Before, it could be filed as done and its copy of the video removed.

**Open source** (#79)
- Demo GIFs, one-command install, contributing guide, issue templates and tests on GitHub Actions.

**Upgrading:**
- Download `main` again, or run `git pull`.
- Reopen the app.

## v1.17.0 — 2026-12-02

### New since v1.16.0

**Like, comment and follow buttons in edited shorts** (#75)
- Every short edited with **Edit with Claude** gets three animated calls to action with sound, at the top of the frame: «Me gusta», «Comentar» and «Sígueme».
- «Comentar» appears right after the most debatable moment of the short, with a short question about it that Claude writes for your audience (from your brand context).
- «Me gusta» goes in a free gap in the first half and «Sígueme» in the last 3.3 seconds; the closing title, if any, now ends just before it.
- The calls to action are always in Spanish. Very short stand-alone videos may skip «Me gusta» or «Comentar».

**Hashtags only describe the video** (#74)
- Captions and LinkedIn posts no longer carry your brand's fixed hashtags (for example #evolve2digital) unless the video talks about them.
- The Brand dialog no longer suggests fixed hashtags. Remove any «Hashtags fijos» line from your brand text.
- Captions generated before this version keep their old hashtags until they are generated again.

**Upgrading:**
- Download `main` again, or run `git pull`.
- Reopen the app.


## v1.16.0 — 2026-11-26

### New since v1.15.0

**A better judge for shorts** (#70)
- Shorts are scored by the decision model `tev1:4b-nvfp4`. Interest is the mean of three questions: the hook, the value, and how much it matters to your audience (from your brand context).
- A short video can now give more than one short, and the ones picked are not the same as before.
- The caption model no longer scores shorts.

**Reserve judges** (#71)
- If `tev1` fails, `pplx-decider-flash:4b-nvfp4` scores every clip again and, failing that, `nimble-v3:9b-nvfp4`, with a warning.
- With none of them installed, no shorts are created and the error says which to pull.
- How many shorts each reserve picks has not been measured.

**More clips count as standing alone** (#72)
- The "can it be understood on its own" minimum goes from 0.5 to 0.3, so long videos give a few more shorts.

**Fixes**
- Edit with Claude: a screen reading that never answers no longer stalls the edit queue (#69).
- The shorts publish dialog no longer fails when it is closed while it is still measuring the videos (#68).

**Upgrading:**
- Download `main` again, or run `git pull`.
- Install the judge in Ollama: `ollama pull tev1:4b-nvfp4` (and, for the reserves, `ollama pull pplx-decider-flash:4b-nvfp4` and `ollama pull nimble-v3:9b-nvfp4`).
- Reopen the app.


## v1.15.0 — 2026-11-24

### New since v1.14.1

**Banner on shorts** (#64)
- A new **Banner** checkbox in the Shorts section, with a button to pick the image (PNG or JPG). The choice is remembered between sessions, and the checkbox is off by default.
- Each short gets the image burned in just below the subtitles, under the subtitles and the title.
- **Edit with Claude** keeps zooms, graphics and B-roll off the banner. It does not read the banner's text as on-screen text either.
- Images that would cover the video are refused: a fully transparent one, or one taller than 480 px at 1080 px wide.

**Edit with Claude: the red cross only when the short talks about a mistake** (#66)
- The ❌ with the error buzzer no longer lands on any plain "no". It only shows when the video talks about an error, something wrong, or something that cannot be done ("it doesn't work", "you can't").
- Each short starts its transitions at a different one, so they no longer all look and sound the same.

**Upgrading:**
- Download `main` again, or run `git pull`.
- Reopen the app.


## v1.14.1 — 2026-11-21

### New since v1.14.0

**1 to 3 shorts for every 10 minutes of video** (#61)
- **Create shorts** now picks up to three shorts from each 10-minute stretch, instead of one.
- The best clip of each stretch always goes first. The stretch is then topped up by score, up to three.
- Clips still have to pass the same score. A stretch with no topic good enough gets no short, so weak clips are never added just to fill it.
- On a 2 h 11 min podcast this gives 29 shorts instead of 13. Every full stretch gets between 1 and 3, and the median length is 115 s.
- More shorts means **Create shorts** takes longer. With **Edit with Claude** on, the edit queue grows too. **Publish shorts** spreads them over more days.
- This corrects the v1.14.0 notes, which said "at most one short per 10 minutes".

**Upgrading:**
- Download `main` again, or run `git pull`.
- Reopen the app.


## v1.14.0 — 2026-11-18

### New since v1.13.0

**Shorts by topic: real highlights from the whole video** (#58)
- **Create shorts** now finds complete topics instead of guessing sentence ranges. The local model marks where each topic starts, and TSOTS computes the durations itself.
- Candidates are whole topics, runs of topics from the same conversation, or the most complete clip inside a long topic. All are 60–179 s and none is padded with sentences from another topic.
- Shorts are spread over the whole video. The best clip of each 10-minute stretch comes first. When two overlapping clips score almost the same, the longer one wins.
- At most one short per 10 minutes of video.
- On a 2 h 11 min podcast: 13 shorts between minutes 6 and 128, median 113 s. Before, there were 18 shorts clustered in two areas, with a median of about 80 s.

**Platform compliance and covers that show the title** (#59)
- On vertical videos the burned title now sits at 23 % of the height and is visible from the first frame. It now shows in TikTok and Instagram profile grids.
- Each post gets a cover: the sharpest frame of the first 5 seconds. TikTok and Instagram use that frame. YouTube gets it as a custom thumbnail, which needs a verified channel.
- **TikTok direct posting follows TikTok's posting rules:**
  - you see which account it goes to;
  - you choose who can view it each time;
  - comments, duets and stitch start unticked;
  - you can disclose commercial content («Your brand» / «Branded content») with TikTok's labels and consent text;
  - the account's maximum video length is checked.
  - Nothing of this is remembered between posts, and TikTok is never posted without a privacy choice.
- **YouTube:** posts declare «not made for kids», the video's language, and paid promotion for branded content. **X** also marks the paid partnership. On Instagram and Facebook, add the paid-partnership label in their app.
- The Claude editor no longer zooms over the title in its first 5 seconds.
- The README explains what TSOTS declares for you and what you choose. It also notes that music in `~/TSOTS/musica` must be licensed for social networks.

**Upgrading:**
- Download `main` again, or run `git pull`.
- Reopen the app.


## v1.13.0 — 2026-11-18

### New since v1.12.0

**Explanatory visuals in Claude edits** (#56)

Edit with Claude can now add visuals that follow what you are explaining, not just emojis and text. Claude picks the best option for each moment, choosing between the earlier effects and five new ones:
- **Point at on-screen text:** a circle, arrow or underline drawn on text that appears on screen while you say it. It follows the text if the image moves, for example a monitor filmed with a phone. TSOTS reads the screen locally with Apple's built-in text recognition.
- **Magnifier:** a card with the on-screen text enlarged, linked to where it is.
- **Stock B-roll:** free 2.5-second clips from Pixabay. The clip covers the picture while you talk to camera, or sits in a window in a free spot when there is text on screen. Credits for each clip are saved with the job.
- **Icons:** about 40 vector icons (Material Icons, Apache 2.0), also suitable for the formal and academic styles.
- **Data cards:** a big number that counts up to a value you say in the video, with a bar for percentages.

Subtitles and the title are never covered. If a piece fails (no screen reading, no network, a broken clip), it is left out and the video is still delivered.

**Upgrading:**
- Download `main` again or run `git pull`.
- Run `instalar.command` again (or `pip install -r requirements.txt`) to install the new screen-reading dependency, `pyobjc-framework-Vision` (macOS only). Without it, pointing and the magnifier are turned off.
- For B-roll, get a free Pixabay API key and save it with the new **Pixabay…** button. TSOTS tests it and stores it in the macOS Keychain.
- Reopen the app.

Edits of videos with a lot of on-screen text take longer, about 8 minutes instead of 3 for a 2:13 demo.


## v1.12.0 — 2026-11-17

### New since v1.11.0

**Photo post on X for videos X can't take** (#54)
- Without X Premium, X only accepts videos up to 2:20 and 512 MB. A longer video used to skip X. Now, if it has a LinkedIn post, X gets a post with up to 4 photos instead.
- **Publish…** shows a new **Photos for X** row. It starts with the cover and 3 idea photos from LinkedIn. You can remove photos, or add others from the candidates or by dragging them in. X shows **Post with photos** and the reason.
- If there is no LinkedIn post, X stays off and the dialog tells you how to get one.

**Fuller X posts** (#53)
- X posts used to be just the title and hashtags, about 125 of 280 characters. The caption model now writes a real post: a hook, 2–3 ideas from the video and a closing question or call to action. TSOTS fits it into 280 characters with the hashtags that fit.
- Older captions still work; X falls back to the title.

**Better images in blog posts** (#51)
- The blog agent now looks at each candidate frame before choosing it. It skips shots of the speaker talking to camera, and writes alt text that describes what is actually in the image.
- If no frame shows real content, the post has no images in the body.

**Stricter face check for frames** (#52)
- A frame only counts as having a face when the detector is near-certain (0.99). A finger or on-screen text no longer counts as a face, so covers show the speaker again and LinkedIn gets its screenshots back.

**Upgrading:** download `main` again or run `git pull`, then reopen the app.


## v1.11.0 — 2026-11-17

### New since v1.10.0

**Edit a video that is already a short with Claude** (#49)
- The Shorts panel button is now **Edit with Claude…**. It works on the video chosen in the queue:
  - if the video has shorts, it edits them;
  - if it has no shorts and its final is vertical 1080×1920, it edits the video itself;
  - if it has both, it asks which;
  - if it has neither, it explains what is needed.
- With **Edit with Claude** ticked, **Process** also queues each video whose final comes out vertical 1080×1920. Its edit starts when processing ends. It is not queued again if nothing was processed for that video or if an up-to-date edited file already exists. Use the button to edit it again on purpose.
- The result is `<final>.editado.mp4` next to the final; the clean final is never touched. Progress shows under that video's row in the queue.
- **Publish…** uploads the edited file when it is newer than the final, marked "(edited)". The caption, LinkedIn post and publish record stay the final's.
- Reprocessing a video so that its final is rebuilt deletes its old edited file.

**Queue fixes for Claude edits** (#49)
- Two videos that output to the same folder no longer share a progress bar.
- A video or short that is already waiting is not queued twice. Each queued item is one Claude run on your account.
- An outdated waiting job no longer blocks a new edit of a rebuilt final.
- When a video and its shorts both have edits, the bar shows the one that is still running.

**Limits:** only finals of exactly 1080×1920. The `_limpio_vertical.mp4` that comes with a horizontal final is not edited.

**Upgrading:** download `main` again or run `git pull`, then reopen the app.


## v1.10.0 — 2026-11-17

### New since v1.9.0

**See Claude editing progress in the queue** (#46)
- Under the video's row, a bar shows how many shorts are done, which step the current one is in (preparing, Claude decides, validating, rendering, checking) and the estimated time left.
- When the batch ends it shows how many were edited and how many failed. Hover the row to see which ones failed.

**Fewer failed edits** (#46)
- Claude now runs each step through a short `./tsots` command inside the job folder. It no longer stops on permission prompts that nobody can approve in the background, which used to make some shorts fail.

**Background music that changes** (#47)
- Put royalty-free tracks in `~/TSOTS/musica/divertido/`, `formal/` and `academico/`. Each short takes the next track of its style, so two shorts in a row never share one. Each track is looped or trimmed to the short's length and evened out in volume.
- Without your own tracks, the synthesized music now changes from short to short (chord progression, key and tempo).
- The Academic style now has soft background music.

**Upgrading:** download `main` again or run `git pull`, then reopen the app.
- Only use music whose license allows it in your videos.


## v1.9.0 — 2026-11-17

### New since v1.8.0

**Edit shorts with Claude** (#43)
- **Edited shorts, automatically.** In the Shorts panel tick **Edit with Claude** and pick a **Style** (Fun, Formal or Academic). Every short you create is then edited in the background: on-screen labels, numbered counters, emojis, transitions, zooms, sound effects and background music.
- **Your original stays untouched.** The edited version is saved next to it as `NN - title.editado.mp4`. **Publish shorts…** uploads the edited one and marks it «(edited)».
- **How it works.** Claude Haiku only decides which moments to highlight and when. Everything visual and audible is built by TSOTS itself, so it never covers your subtitles or the title. A 112 s short took about 2–3 minutes.
- **Requirements.** Claude Code (`claude`) installed and logged in with your own account. Each short is one Claude run on your plan, and TSOTS never reads or stores your Claude credentials.

**Edit shorts you already have** (#44)
- Select a video in the queue, choose the style and click **Edit existing shorts**. It uses the framing and subtitle settings in the panel, so keep the ones you created the shorts with.

**Upgrading:** download `main` again or run `git pull`, then reopen the app.
- Without Claude Code the new options stay disabled and nothing else changes.
- Jobs, results and logs live in `~/TSOTS/edicion/`. See «Edit shorts with Claude» in the README.


## v1.8.0 — 2026-11-12

### New since v1.7.0

**LinkedIn photos that show what the video is about** (#41)
- **Key-idea cards.** Along with the post, the local model now returns up to three key ideas from the video. Each one becomes a 4:5 card with the idea in large type.
- **Your face only on the cover.** Each card goes over a frame of the video without you (a screen share, a demo), blurred and darkened. If the video is all on camera, it goes over the brand background.
- **Screenshots only when they add something.** Extra frames are only those in which you do not appear, two at most. Talking-head frames are left out because they are nearly identical.

**Blog and LinkedIn as separate options** (#41)
- The «Blog y LinkedIn» checkbox is now two independent ones, **Blog** and **LinkedIn**.
- Each is still done once per video. If a video already has one of them, ticking the other makes only that one.
- Blog only does not touch an existing LinkedIn post. LinkedIn only creates no blog folder.

**Upgrading:** download `main` again or run `git pull`, then reopen the app.
- If you had «Blog y LinkedIn» ticked, both new checkboxes start ticked.
- Videos that already have their blog draft and LinkedIn post do not repeat them.


## v1.7.0 — 2026-11-09

### New since v1.6.1

**Several publishing profiles** (#37)
- **Settings per profile.** Publish to several profiles of the same service with one API key, for example a personal one and a podcast. Each profile keeps its own:
  - location and TikTok place;
  - Facebook page;
  - ticked networks;
  - TikTok, Instagram and Facebook modes;
  - X Premium;
  - YouTube category;
  - brand context, used to write the caption and the LinkedIn text.
- **Clear from the start.** A **Profile:** selector in the window header shows who you are working for before processing. The last profile used is remembered.
- **Each video remembers its profile.** Publish and Publish shorts open with the profile the video was processed for. You can switch there if it was a mistake, and that profile's data loads at once. The selector is locked while publishing.
- **Scheduled…** has the selector too.
- **Networks…:**
  - pick a profile from the list or type a new one;
  - **Search profiles** asks the service which profiles your account has;
  - **Remove profile** deletes one.

**Fits the screen** (#39)
- **Publish and Publish shorts:** the form scrolls and the buttons stay at the bottom, so the dialogs are never taller than the screen.
- **Main window:** the queue and drop zone take a third of the width and the options two thirds. The drop zone is shorter.
- **Window size:** the window opens at 1200 × 920 once, cut to the screen. At that size every section fits without scrolling.

**Upgrading:** download `main` again or run `git pull`, then reopen the app.
- Your current profile keeps all its settings, brand context included. A new profile starts from the defaults, so set it up once in Networks….
- After switching profile in this version, don't go back to an older version: it doesn't know about profiles and would use the first profile's Facebook page, modes and brand.
- Not yet verified against the real service: the shape of the profile list it returns. If it isn't the expected one, Networks… shows a readable error and you can still type the profile by hand.


## v1.6.1 — 2026-11-09

### New since v1.6.0

**Blog agent**
- **SEO and writing guide.** The blog agent now follows `lanzador/blog/guia_seo.md`:
  - one search keyword in the title, the lead, a heading, the description and an image alt text;
  - a title of 60 characters at most and a description of 130-155;
  - a lead and sections that open with the answer, and an FAQ when the video covers it;
  - alt text on the cover and every frame;
  - 2-3 links to related published posts, each checked before it is used;
  - no typical "AI writing" filler.

  It still never adds facts that are not in the video. (#35)
- **Isolated from personal settings.** The agent runs `claude` without the user's own plugins and hooks, so they no longer leak into the article. The blog connector and the draft-only guard keep working. (#35)

**Upgrading:** download `main` again or run `git pull`. No need to reopen the app: the agent reads its instructions on every run. Saved settings keep working.
- Not yet verified with a real draft: the first video processed with **Blog y LinkedIn** after upgrading will be the first article written with the guide.


## v1.6.0 — 2026-11-09

### New since v1.5.0

**App**
- **Blog and LinkedIn from each video.** A new **Blog y LinkedIn** option in the panel (off by default) runs once per video, after the final cut, and never makes the video fail:
  - it picks sharp frames with a full face and renders E2D-style covers: 16:9 for the blog, 4:5 with the logo for LinkedIn;
  - it writes a long LinkedIn feed post with the local model (Ollama);
  - **Publish…** has LinkedIn as a new network, with an editable text and a photo strip: remove photos, add other candidates or drop your own. **Publish shorts…** leaves LinkedIn out;
  - for the blog, it leaves a folder in `~/TSOTS/blog/pendientes/` and the app starts an agent (`claude -p`) that creates the article as a **draft** on evolve2digital, with cover, images and a 720p web version of the video. A hook blocks any post that is not a draft. (#33)

**Upgrading:** download `main` again or run `git pull`, then reopen the app. The installer does not need to run again, and saved settings keep working.
- The blog agent needs `claude` installed (in PATH, `~/.local/bin` or `/opt/homebrew/bin`) with the claude.ai "E2D - Blog" connector enabled. If it fails, the folder moves to `~/TSOTS/blog/errores/` with a `motivo.txt`, and nothing is published.
- **Publish…** still needs a caption to open: turn on the caption together with **Blog y LinkedIn**.
- The local model can invent facts in the LinkedIn text. Review it before sending.
- Not yet verified: that the agent starts from the installed app, and that it keeps running after the app is closed.


## v1.5.0 — 2026-11-06

### New since v1.4.0

**App**
- **Help on every option.** Each editable option in the panel (14 in all) has an **i** icon. Hover it, or focus it and press Space or Enter, to see a card that explains what the option does and how to tune it. For example, the cards for **Silence threshold** and **Margin** say how much silence is left: the threshold is the peak level per frame (2 % ≈ −34 dBFS), and a pause is only cut when it lasts longer than 2 × margin + 0.2 s. (#30)
- **Publish shorts in a batch.** A new **Publish shorts…** button in the panel opens a dialog that lists the shorts of a long video:
  - choose the networks once for the whole batch;
  - each short gets its own date and time, one day apart by default;
  - only shorts with a caption (`.md`) can be published, and their text comes from that caption;
  - on X without Premium, shorts longer than 140 s are left out.

  The button also finds shorts created in an earlier session. Creating the shorts again removes the publish record of the old ones. (#31)

**Upgrading:** download `main` again or run `git pull`, then reopen the app. The installer does not need to run again, and saved settings keep working.
- Every short in a batch is scheduled: there is no "Now" option, and a short's text can't be edited from the batch.
- Batch publishing has only been tested against a fake provider. Before relying on it, schedule one real short far in the future and check that it shows up in Upload-Post.


## v1.4.0 — 2026-11-05

### New since v1.3.1

**App**
- **Opening title.** Every video, horizontal and vertical, opens with a 3-5 keyword title for 5 seconds, top centre, in Titan One: white, black outline and a gold outer edge. The caption model writes it from the transcript. A new **Opening title** checkbox in the **Subtitles** section turns it off; it is on by default. The font ships with the app (OFL licence). (#27)
- **Shorts from long videos.** A new **Shorts** section with a **Create shorts** button and a **Create shorts when processing** checkbox. The caption model proposes clips of 1:00 to 2:59 and `tev1:0.8b` scores them; at most one short per three minutes of video, best first, and weak clips are left out. Each short is vertical, with subtitles from the existing transcript and its own title, and goes to `<output>/<video name>/` with a `shorts.json` listing scores and discards. (#28)

**Upgrading:** download `main` again or run `git pull`, then reopen the app. The installer does not need to run again, and saved settings keep working.
- Shorts need `tev1:0.8b` in Ollama (`ollama pull tev1:0.8b`) and an Ollama server 0.40 or newer. Without it, the caption model scores the clips, which is slower.
- With the title checkbox on, reprocessing an older video adds the title and re-encodes its outputs, and an audio-only job also transcribes the video. Untick the box if you don't want that.


## v1.3.1 — 2026-11-05

### New since v1.3.0

**App**
- **Follow the face** in the vertical shows more of the scene. The window that follows the face is now 4:3 instead of 9:16, with a blurred background above and below, so the face no longer fills the screen. If no face is found, the same window stays centred. (#25)
- The framing selector shows the window shape: **Follow the face (4:3)** and **Blurred background (16:9)**. (#25)

**Upgrading:** download `main` again or run `git pull`, then reopen the app. The installer does not need to run again, and saved settings keep working. Old vertical videos are not redone; a vertical made again with Follow the face recalculates the face tracking for the new window.


## v1.3.0 — 2026-11-03

### New since v1.2.1

**App**
- Schedule a post for a date and time from **Publish…** (When: Now / Schedule), and see or cancel what is scheduled in a monthly calendar (**Scheduled…**, in the bottom bar). Upload-Post keeps the video and posts it at that time, so the app can be closed; cancelling refunds the credit. (#23)
- Processing a video again reuses what already exists instead of making another copy (`_limpio_limpio`). Each video keeps a record in `fichas/` with its clean audio, transcript, caption and outputs. New **Process again** and **Forget this video** buttons, a warning before redoing a step that is already done, and **Publish** on any video that has a caption. (#22)

**Upgrading:** download `main` again or run `git pull`, then reopen the app. The installer does not need to run again, and saved settings keep working.


## v1.2.1 — 2026-11-01

### New since v1.2.0

**App**
- Native macOS dialogs show the app logo instead of Python's rocket when the app is started without the `.app` bundle. (#20)
- Standard dialog buttons follow the interface language: "Sí" and "Cancelar" in Spanish instead of "Yes" and "Cancel". (#20)

**Upgrading:** download `main` again or run `git pull`, then reopen the app. The installer does not need to run again, and saved settings keep working.


## v1.2.0 — 2026-10-30

### New since v1.1.0

**Publishing**
- Tag posts with a location on TikTok, Instagram and X. Madrid is the default; pick another city from a catalog of the 15 biggest Spanish cities, which carry their public Instagram and X place ids. YouTube and Facebook have no location field. (#18)
- The TikTok place is looked up automatically for your account and kept only in the macOS Keychain, never in settings or logs. (#18)
- Change the location for a single video from Publish… without touching the saved one. (#18)

**App**
- Networks… scrolls instead of being cut off on a laptop screen. (#18)

**Upgrading:** download `main` again or run `git pull`. The installer does not need to run again, and saved settings keep working; the location starts as Madrid until you choose another city.


## v1.1.0 — 2026-10-27

### New since v1.0.0

**Video**
- Combinable steps instead of fixed modes: enhance audio, cut silences, subtitles, caption and vertical, each with its own checkbox. "Full pipeline" ticks them all. (#16)
- Vertical 9:16 (1080x1920) for Reels and TikTok, with four framings: centre crop, blurred background, black bars and follow the face. It is produced alongside the clean horizontal video or on its own. (#16)
- Audio stays in sync with iPhone videos: gaps in the audio are filled, the output is AAC and has an integer frame rate. (#15)
- GPU transcription with Whisper large-v3-turbo, a glossary of your own terms, 5 relevant hashtags and 8 subtitle styles.

**Publishing**
- Publish to TikTok, YouTube, Instagram, X and Facebook (#5, #14).
- Results are always visible, every attempt is logged and an upload is never sent twice (#13).

**App**
- Header with the app logo, collapsible option sections and fixed preview and caption tabs (#4, #10/#11).
- Networks… moved to the bottom bar (#7).
- The caption model is released from memory as soon as it answers (#15).

**Upgrading:** download `main` again or run `git pull`. The installer does not need to run again, and saved settings keep working. "Follow the face" downloads its detector (~90 MB) the first time you use it. Videos exported earlier with drifting audio need to be processed again.


## v1.0.0 — 2026-09-12

First release: macOS bundle and installer, bilingual UI and docs (es/en), language switch with restart, new branding.
