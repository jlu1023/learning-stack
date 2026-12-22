# Study Desk

An optional local app for the learn plugin: a page in your browser with one tab per course, maths typeset with KaTeX, a progress table built from the engine, and the tutor running as headless Claude Code in your study folder. Start it with `/learn:app`, or from the study folder:

```
python3 <plugin>/app/serve.py            (Windows: py -3 <plugin>\app\serve.py)
```

## What it is (and is not)

- A shell. The teaching rules stay in the plugin's skills and the scheduling stays in the engine (`engine/vl.py`), which the app only asks for JSON. It reimplements neither.
- The server never writes into your notes. Learner state changes only when the tutor runs the engine's `record`, exactly as in the terminal.
- Conversations live in memory only. Each tab keeps its own Claude Code session while the server runs; `/clear` or a server restart starts clean.
- Standard library only (Python 3.10 or later). The page's libraries are in `static/vendor`, so nothing is fetched from the network. Two extras are optional and never needed to run it: dictation (`pip install faster-whisper`) and the diagram cutter in `tools/diagrams` (`pip install pypdfium2 pillow`).
- It uses Claude Code as you have it installed and signed in (`claude -p`); the app holds no key and makes no network connections of its own.

## Working in it

- **It looks like the terminal, typeset.** One column with a `❯` prompt, no buttons; maths renders as KaTeX in a Computer Modern face on a paper-white page. Theorem callouts read like a paper; Obsidian callouts, wikilinks, embeds, `%%` comments and `^block` ids are handled.
- **Typed commands.** The plugin's skills work as in the terminal (`/learn:teach`, `/learn:quiz`, ...). The app adds `/model` and `/effort` (or the menus in the status line), `/usage` for your 5-hour and weekly limits, and `/clear` (or `/new`) to start the tab afresh.
- **Past prompts.** Up and Down in the prompt bring back that tab's last 10 prompts, as in the terminal (in a prompt of several lines, once the cursor is on the first or last line). They are kept in the browser, so they survive a reload and a server restart; the conversation itself does not.
- **Attach photos and files.** The paperclip beside the prompt (or paste, or drop) attaches several at once: photos of handwritten working (PNG, JPEG, WebP, GIF) and PDF, Word, PowerPoint, Excel, CSV, text, Markdown, LaTeX, JSON, Python, R and notebook files, 20 MB each. The tutor is given each file's path and reads it. A file it cannot take (an iPhone `.heic` photo, say) is named in the line under the prompt rather than silently dropped. Attachments are kept in the data folder for a week.
- **Input box.** It grows with what you type up to about 8 lines (never over a quarter of the window), then scrolls inside, so the question above stays in view.
- **Queue while it answers.** Anything you send during a reply waits in the queue (shown dimmed) and goes when the reply ends; Esc stops the reply and puts queued text back in the box.
- **See what it is doing.** A status line shows thinking time and thinking tokens while it works, the engine commands and tools it runs, then the total time, reply tokens and context size. (Claude Code does not stream the thinking text itself when run headless, so only its length and duration are shown.)
- **Notes open as tabs.** A linked note opens as a tab next to the tutor, grouped under its course like browser tab groups; Shift+click opens it in the side panel instead.
- **Sparse emphasis.** The tutor is told to bold only the term being defined and a theorem's hypotheses, with no colour or highlighting, and no emphasis inside a question, where it would give the answer away.
- **Progress at a glance.** The home table and the side panel's Units view colour mastery as a traffic light: learning red, secure amber, mastered green, not yet seen grey. Reviews due are listed most recent first; long-overdue ones are counted apart (the Overdue column), since a quiz keeps about one question in four for them. Modules marked on request in the notes are left off Home and Units until you ask for them; the tutor still reaches them. An older engine without these marks shows reviews most overdue first, with no Overdue column.
- **Mock exams, the grill and relearning.** `/learn:quiz COURSE mock` sets a long exam-style question (`mock paper` a full paper, `mock build` writes questions for the bank), `/learn:quiz COURSE grill` runs the concept grill, and `/learn:teach COURSE relearn` goes back over what you missed or asked to relearn. The hint line under the prompt shows the short form.

## Morning review

The first time the page is opened or brought forward each day (from 05:00), the General tab opens with `/learn:quiz mixed 20` typed in and a short brief: fresh reviews due per course, then how many are long overdue (after those), and the exam countdown when the engine knows exam dates. Nothing is sent until you press Enter, so an unattended morning spends no usage; it never fires while a reply is running or over a half-typed message. Change it with `"morning"` in `config.json`:

```
"morning": {"command": "/learn:quiz mixed 12", "from": "06:30"}     or     "morning": false
```

On Windows, `windows\register_morning.ps1 -Folder <study folder>` registers a daily task, "Study Desk morning", at 09:00 (`-At 08:30` for another time, `-Remove` to delete it). It starts Study Desk if needed, or brings an open Study Desk window forward instead of opening a second one (Windows may flash the taskbar button instead); the page does the rest. It runs only while you are logged on, runs on your return if the computer was asleep or off at that time, and cannot wake a computer that is off. Register it again after a plugin update, since the plugin's folder can move.

## Lecture diagrams

A note can carry diagrams cut from the lecture slides, in a block the cutting tool writes:

```
%% diagram:start %%
## Diagram

![[course101-open-ball.png|520]]

*A ball around x, and a smaller ball around a point inside it (Lecture 2, slide 5)*
%% diagram:end %%
```

Study Desk shows each one at its width, with the italic line under it as a centred caption, in the note and in the tutor's replies; click one to enlarge it. Each tab's tutor is told which diagrams its course's notes hold (read from these blocks; Study Desk never writes them), so it can show one in ordinary chat as well as in a lesson, and never with a quiz question. A new diagram can take up to five minutes to appear, as the list of files is cached.

`tools/diagrams/diagrams.py` cuts them out of a course's PDFs and writes the blocks. It needs pypdfium2 and Pillow (`pip install pypdfium2 pillow`), and reads a manifest named after the course, one entry per diagram: the PNG name, the PDF under `Sources/courses/<COURSE>/`, the page, the crop as fractions of the page, the notes it goes in, the width, the caption and the source. `tools/diagrams/example/COURSE101.json` is a made-up example. From your study folder:

```
python3 <plugin>/app/tools/diagrams/diagrams.py COURSE101.json --sheet sheet.png    a contact sheet: check the crops by eye
python3 <plugin>/app/tools/diagrams/diagrams.py COURSE101.json                      a dry run: checks everything, writes nothing
python3 <plugin>/app/tools/diagrams/diagrams.py COURSE101.json --write              writes the PNGs and the note blocks
```

It only ever changes the block between the diagram markers (so edit captions in the manifest, not in the note) and puts the PNGs in `Sources/courses/<COURSE>/figures/`, which the vault template keeps out of git: slides are course material, not yours to publish. The blocks are Obsidian-style; in a plain-editor folder they show in Study Desk, while your editor shows the markers as text.

## Dictation (optional)

With faster-whisper installed in the Python that runs Study Desk (`pip install faster-whisper`), a mic button appears beside the paperclip. Click it (or press Ctrl+M), talk, and click again; the words land in the prompt for you to check before sending. Esc while recording throws the recording away. Speech is turned into text on this computer by a local Whisper model (downloaded once, on first use, then cached by faster-whisper); the browser sends the server the raw samples and the server transcribes them in memory. **No audio or transcript is saved or logged.** Without faster-whisper there is no mic button and nothing else changes.

Each tab can be nudged towards its course's terms with word lists in `vocab.json` in the data folder (read afresh each time, so no restart):

```
{"_all": ["eigenvalue", "Bayes"], "COURSE101": ["Cauchy sequence", "supremum"]}
```

`"voice_model"` in `config.json` picks another Whisper model (default `small`) and `"voice_language"` another language (default `en`).

## The permission mode

The tutor is started with `--permission-mode auto`: **Claude Code reads and edits files and runs commands in the study folder without stopping to ask you**, because a web page cannot show its permission prompts. To choose a stricter mode:

- a flag: `serve.py --permission-mode acceptEdits` (also `manual`, `dontAsk`, `plan`);
- or the environment variable `STUDY_DESK_PERMISSION_MODE`;
- or `"permission_mode"` in `config.json` in the data folder.

In the stricter modes anything Claude Code would normally ask about is refused, so allow the engine command in the folder's Claude Code settings first (SETUP.md, Permission prompts). `bypassPermissions` is never accepted. `AskUserQuestion` is switched off in the app: questions arrive as text and you type the answer.

## Layout

```
serve.py                 the launcher: start, find a running server, open the browser, --stop
studydesk/server.py      the server: overview (engine JSON, cached), notes, chat stream, settings, uploads
studydesk/voice.py       optional dictation: local Whisper (faster-whisper), in memory only
studydesk/winicon.py     Windows only: a sharp taskbar icon for the app window, and bringing it forward
static/                  index.html, app.js, md.js (Markdown, KaTeX, wikilinks, callouts), app.css, icons
static/vendor/           KaTeX with its fonts, marked, DOMPurify, Mermaid, and their licences
windows/                 launch.vbs (no console window), make_shortcut.ps1, stop.ps1, register_morning.ps1
tools/diagrams/          diagrams.py: cuts lecture diagrams out of PDFs into the notes (optional libraries)
tests/                   run with the engine's tests (from engine/: python -m pytest)
```

## Options

| Flag | Environment | `config.json` | Default |
|---|---|---|---|
| `--folder PATH` | `STUDY_DESK_FOLDER` | | the current folder |
| `--port N` | `STUDY_DESK_PORT` | `"port"` | 8030 |
| `--permission-mode MODE` | `STUDY_DESK_PERMISSION_MODE` | `"permission_mode"` | `auto` |
| `--model NAME` | | `"model"` | Claude Code's own default |
| | | `"morning"` | `{"command": "/learn:quiz mixed 20", "from": "05:00"}`; `false` turns it off |
| | | `"voice_model"`, `"voice_language"` | `small`, `en` (dictation only) |
| `--data PATH` | `STUDY_DESK_DATA` | | the per-user data folder |
| | `STUDY_DESK_CLAUDE` | | `claude` on PATH |

Also `--background` (start detached and return), `--window browser|app|none` (`app` opens Chrome, Edge or Chromium as its own window, with a browser profile of its own in the data folder), `--no-browser`, `--stop` and `--morning` (as the morning task: bring an open app window forward instead of opening another). A second launch on the same port only opens the browser.

The folder is found exactly as the skills find it: the engine runs from it, so a vault, a plain-editor vault and a connected notes folder (`_learn/`, `state_dir:`, `LEARN_STATE_DIR`) all work. Tabs are the engine's courses plus General; tab colours come from a built-in palette and can be changed under Style.

## Your data

Style settings (`settings.json`), attachments (`uploads/`, kept a week), the last known usage limits (`usage.json`), the optional `config.json` and dictation word lists (`vocab.json`), and the server log are kept in:

- Windows: `%LOCALAPPDATA%\StudyDesk`
- macOS: `~/Library/Application Support/StudyDesk`
- Linux: `$XDG_DATA_HOME/study-desk`, or `~/.local/share/study-desk`

Nothing is written into the plugin or the notes folder.

## Only this computer

The server listens on 127.0.0.1 only. Every request must name it as the Host (which blocks DNS rebinding), a present Origin must be its own, and every write needs the `X-Study-Desk` header, so no other web page can drive the tutor. Static files are served only from `static/`.

## Windows extras

- `windows\make_shortcut.ps1 -Folder <study folder>` makes a "Study Desk" desktop shortcut. It runs `windows\launch.vbs`, which starts the server with no console window and opens the app in its own maximised window. Make the shortcut again after a plugin update, since the plugin's folder can move.
- `windows\stop.ps1` stops the server (the same as `serve.py --stop`).
- `windows\register_morning.ps1` sets up the daily morning review task (see Morning review).
- The app window gets a sharp taskbar icon (`studydesk/winicon.py`). Chrome and Edge scale a 16-pixel favicon up and put that back from time to time, so the server sets the full-size icon and a small watcher sets it again whenever the browser replaces it. If a pinned taskbar icon still looks old after an update, unpin it and pin it again: Windows caches pinned icons.

## Keys

Enter sends, Shift+Enter new line, Up and Down past prompts, Ctrl+0 Home, Ctrl+1 to 9 tabs, Alt+Left and Alt+Right note tabs, Alt+W close a note tab, Ctrl+B sidebar, Ctrl+. side panel, Ctrl+M dictate (if installed; again to stop), F11 fullscreen, Esc stops a reply, throws away a recording, or closes a panel or an enlarged diagram.

Study Desk is an independent, open-source project. It is not made, endorsed or supported by Anthropic.
