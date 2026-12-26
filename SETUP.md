# Setup

About five minutes. You need two things:

- [Claude Code](https://code.claude.com)
- Python 3.10 or later. Most Macs and Linux machines already have it (check with `python3 --version`). On Windows, install it from [python.org](https://www.python.org/downloads/) and tick "Add python.exe to PATH".

That is all: the plugin's engine uses only Python's standard library, and Claude Code reads your PDFs and photos itself. [Obsidian](https://obsidian.md) is recommended but not required.

## 1. Install the plugin

Start Claude Code in the folder you want to study in (an empty folder for a new vault, or your existing notes folder):

```bash
cd ~/Study
claude
```

Then:

```
/plugin marketplace add jlu1023/socratic-tutor
/plugin install learn@socratic-tutor
```

Restart Claude Code if it asks.

**Windows: "Filename too long".** Adding the marketplace clones this repository, and Windows limits paths to 260 characters by default. From a normal user folder the longest path stays well under that, but if your Claude config folder is unusually deep, run `git config --global core.longpaths true` and add the marketplace again.

## 2. Run the set-up

```
/learn:setup
```

It checks Python, asks whether to start a new vault or use the notes already in the folder, and whether you use Obsidian, then does the rest:

- **A new vault** is copied in from the template that ships with the plugin (it never overwrites a file that is already there), with an optional example course, `COURSE101`, so you can see every piece working.
- **Your existing notes** are connected read-only: see [Using your own notes](#using-your-own-notes).

The skills are `/learn:setup`, `/learn:teach`, `/learn:quiz`, `/learn:primer`, `/learn:roadmap`, `/learn:ingest`, `/learn:connect`, `/learn:lecture`, `/learn:query`, `/learn:lint` and `/learn:app`.

## 3. If you use Obsidian

1. **Open folder as vault**, choose the folder, and allow community plugins when asked.
2. Settings, then **Community plugins**, then **Browse**, and install **Dataview** (the live tables in `Courses/_learning/Review Queue.md`). Everything else is optional:

   | Plugin | Why |
   |---|---|
   | **LaTeX Suite** | Faster LaTeX typing |
   | **Update Time on Edit** | Keeps `updated:` current when you edit by hand (set it to the `updated` key and `YYYY-MM-DD`) |
   | **Linter** | The vault ships no Linter settings. If you turn rules on, leave YAML key sorting and timestamp rules off, since they would rewrite the frontmatter the engine reads |

The Templates core plugin is already pointed at `Templates/`.

## 4. Try the example course

```
/learn:roadmap COURSE101
/learn:primer COURSE101 1
/learn:teach COURSE101
```

`/learn:roadmap` draws `Courses/COURSE101/COURSE101 Roadmap.md`. `/learn:teach` runs the probe, plan, teach and lock-in loop on its notes and records your results; a day later `/learn:quiz` has something to review. To see `/learn:ingest` at work, run it on the synthetic handout in this repository, [docs/examples/sample-lecture.pdf](docs/examples/sample-lecture.pdf) (one typed page, one handwritten page).

## 5. Add your first course

1. Fill in `Courses/_learning/Learner Profile.md`, and edit `Courses/_learning/Teaching Style.md` or keep its defaults.
2. Put the course's slides or notes in `Sources/courses/<CODE>/` (this folder is never committed).
3. Run `/learn:ingest Sources/courses/<CODE>/<file>`. It plans the notes, asks you to confirm, writes them with their `depends_on` links, creates the course page if needed, and regenerates the roadmap.
4. Optionally fill in `Courses/_learning/Timetable.md` (the weeks for the week-ahead overview, and each course's exam date: reviews that would fall in the last two days before an exam, or after it, are moved into the week before) and a `<CODE> Exam Profile` from its template.
5. A module you already know, or will only study if you need it, can be marked `on_request: true` in its module page's frontmatter: `/learn:teach` then never picks it by itself, but teaches it when you name it.
6. Earlier courses whose notes later ones build on go under `reference_courses` in `vault-learning.yaml`.

When you are ready, delete `Courses/COURSE101/` and `Courses/PRE100/`.

## 6. Optional: open Study Desk

Study Desk is a local page in your browser for the same sessions, with maths typeset, a tab per course and a progress table. In Claude Code, in your study folder:

```
/learn:app
```

or, without Claude Code, from the study folder (with the plugin's folder, shown by `/plugin`, in place of `<plugin>`):

```bash
python3 <plugin>/app/serve.py          # Windows: py -3 <plugin>\app\serve.py
```

It needs nothing beyond the Python you already have. It opens `http://127.0.0.1:8030`, which only your computer can reach; type the plugin's commands at its prompt (`/learn:teach COURSE101 next`, `/learn:quiz mixed`). Stop it with `/learn:app stop` or `serve.py --stop`.

**Read this first.** The tutor inside Study Desk is Claude Code running in your study folder in permission mode `auto`: it reads and edits files and runs commands there **without stopping to ask you**, because a web page cannot show Claude Code's permission prompts. To change it:

```bash
python3 <plugin>/app/serve.py --permission-mode acceptEdits     # or manual, dontAsk, plan
```

or put `{ "permission_mode": "acceptEdits" }` in `config.json` in the app's data folder (`%LOCALAPPDATA%\StudyDesk` on Windows, `~/Library/Application Support/StudyDesk` on macOS, `~/.local/share/study-desk` on Linux). In those stricter modes anything Claude Code would ask about is refused rather than asked, so add the engine rule under [Permission prompts](#permission-prompts) first, or the tutor cannot record your results.

Other options: `--port 8031` (or `STUDY_DESK_PORT`), `--folder <path>`, `--background`, `--window app` (its own window in Chrome, Edge or Chromium). On Windows, `/learn:app shortcut` makes a desktop shortcut that opens the app in its own window with no console; make it again after updating the plugin. Details: [plugin/app/README.md](plugin/app/README.md).

## Reading your files

Claude Code reads these itself, with nothing to install:

| File | How |
|---|---|
| Markdown, text, saved web pages | Read directly |
| PDF (typed, scanned or maths-heavy) | Read page by page, as text and as an image, so formulas and handwriting are read from the page itself |
| Photos of handwritten notes | Read as images; anything illegible is marked `[?: ...]` and you are asked |
| Web pages | Fetched |
| Word, PowerPoint, Keynote, Pages | Save as PDF from the app that made them (File, Save as or Export, PDF), then use the PDF |

## Using it without Obsidian

Everything works in a plain folder with any editor (VS Code, Typora, Zed, a text editor) or on GitHub. Choose "Another editor" in `/learn:setup`, or set `frontend: plain` in `vault-learning.yaml` and run `/learn:roadmap all`.

| | Obsidian | Plain |
|---|---|---|
| Links the skills write | `[[Note]]` | `[Note](../1%20Module/Note.md)`: ordinary relative Markdown links that any editor and GitHub follow |
| Roadmap diagrams | Drawn by Obsidian | Mermaid blocks, which GitHub, Typora and many editors draw. With mermaid-cli installed (optional, below) each is also saved as an SVG image beside its note |
| Review Queue | Live Dataview tables | Static tables (due, redos, stuck, recent errors, counts) that `/learn:roadmap all` regenerates after every session |
| Generated-block markers | `%% roadmap:start %%` | `<!-- roadmap:start -->`, hidden in any Markdown viewer |

The engine reads both link styles everywhere, so a vault can switch modes; rerun `/learn:roadmap all` after switching. The note templates in `Templates/` use Obsidian's `{{title}}` placeholders: in another editor, let `/learn:ingest` write notes, or copy a template and fill it in.

## Using your own notes

If you already keep notes in a folder, in any structure (Markdown, PDFs, photos of handwritten pages, with or without Obsidian), choose "Use the notes already in this folder" in `/learn:setup`, or run `/learn:connect` there.

- **Your files are never changed.** The plugin writes only to `_learn/` inside the folder: its settings, review cards, learner state and logs. The engine refuses to write anywhere else. Delete `_learn/` and the folder is exactly as it was.
- **Cards.** For each file you choose, `/learn:connect` writes one card per idea worth recalling (a prompt, a short answer in its own words, and a link back to the page or heading in your file). Cards follow the same 1, 3, 7, 21, 60-day ladder, so `/learn:quiz`, `/learn:teach` and `/learn:roadmap` work on them. `/learn:teach` teaches from your own file, not from the card.
- **Word and slides.** The scan lists them under "save as PDF": save a PDF beside each and run `/learn:connect` again.
- **Problem sheets and past papers.** Files that look like exercise sets, problem sheets or past papers are flagged. Their cards only cite a question ("attempt question 3 first") and never hold a solution; the scan reports any card that does.
- **Adding or changing notes.** Run `/learn:connect` again: it finds new files, files you changed since their cards were written (and updates those cards), and cards whose file was removed.

**A read-only, shared or synced folder.** Keep the state somewhere else:

```
/learn:connect --state-dir "~/Study State/My Notes"
```

Then open Claude Code in the state folder for later sessions (its `vault-learning.yaml` points back at your notes), or set the environment variable `LEARN_STATE_DIR` to it. If the notes folder may hold one small file, a `vault-learning.yaml` there with `state_dir: <path>` lets you keep opening Claude Code in the notes folder itself.

## Permission prompts

Claude Code asks before each engine command. Choose "Yes, and don't ask again" at the first prompt, or add this to the folder's `.claude/settings.json` yourself (the plugin never changes your permission settings):

```json
{ "permissions": { "allow": [
  "Bash(python3 *vl.py*)", "Bash(python *vl.py*)", "Bash(py *vl.py*)",
  "PowerShell(python3 *vl.py*)", "PowerShell(python *vl.py*)", "PowerShell(py *vl.py*)"
] } }
```

The patterns end in `*vl.py*` rather than a full path so they also match Windows paths written with backslashes; the PowerShell forms cover Windows sessions that run commands through PowerShell.

## Optional extras

None is needed; `/learn:setup` (or the engine's `doctor` command) says which of the first two you have.

| Extra | Adds | Install |
|---|---|---|
| [mermaid-cli](https://github.com/mermaid-js/mermaid-cli) | Checks every diagram renders before writing it; in plain mode also saves roadmaps as SVG images | `npm install -g @mermaid-js/mermaid-cli` (needs Node.js; uses an installed Chrome or Edge, or set `CHROME_PATH`) |
| PyYAML | Reads every kind of YAML frontmatter; without it a few rare forms (lists of mappings, anchors) are reported as unreadable | `python3 -m pip install PyYAML` |
| [Anki](https://apps.ankiweb.net) with the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on | Reviews on your phone: `anki push` puts the day's due reviews in a `Learn Recall` deck and syncs; after you answer them in AnkiMobile or AnkiDroid, `anki pull` records each first answer (Again a fail, Hard a pass that keeps its place, Good or Easy a pass) and deletes the card. The engine stays the only scheduler. Anki must be open on the computer | Install Anki, then add-on code `2055492159` |

For lecture transcripts, see [optional/granola/README.md](optional/granola/README.md), and read its PRIVACY.md first.

## Running the engine by hand

The skills call the engine for you, but it is an ordinary command-line tool. From the vault folder, with the plugin's folder (shown by `/plugin`) in place of `<plugin>`:

```bash
python3 <plugin>/engine/vl.py doctor
python3 <plugin>/engine/vl.py due mixed
python3 <plugin>/engine/vl.py due mixed --order recent --limit 6 --stale 2
python3 <plugin>/engine/vl.py --date 2026-02-01 record "Probability Measure" --result pass --cue notation
python3 <plugin>/engine/vl.py proofs mixed
python3 <plugin>/engine/vl.py record "Proof - Inclusion-Exclusion" --result pass --stage 1
python3 <plugin>/engine/vl.py relearn add "Probability Measure"
python3 <plugin>/engine/vl.py grill COURSE101
python3 <plugin>/engine/vl.py stats
```

- `record` applies a result. `--result slip` is for one small piece wrong (`--repeat` if it is the same piece again), `--piece` for the check that follows it, and `--teach-back` for an explained note, the only way to `mastered`. `--confidence 2` marks an answer you were unsure of (a pass keeps its place on the ladder); `--cue` notes how the question was dressed. Every attempt is logged in `Courses/_learning/record-log.csv`. On a proof note it needs `--stage` (the scaffold stage attempted, 1 to 4) and writes the proof's own track.
- `due` lists reviews and Error Log redos. Each review says whether it is `stale` (untouched for two weeks and at least one full interval late) and its `last_result`; `--order recent` puts the most recently studied first, and `--stale K` keeps up to K places for stale ones after `--limit` fresh ones. Upcoming exams from the Timetable are listed too.
- `relearn add|drop|list` keeps the notes you have said you need to relearn (`Courses/_learning/relearn.csv`): `due` and `grill` leave them out until a recorded pass takes them off.
- `grill` lists a course's concept notes at `learning` or above, weakest first, for the concept grill; `proofs` lists the proof track; `stats` reads the attempt log (pass rate by the days that really passed, by confidence, by cue).
- `anki push|pull` is the optional phone review above.

Every command prints JSON; `--help` lists them. The engine keeps a cache of the notes it has parsed in a per-user cache folder (`%LOCALAPPDATA%\learn-plugin\cache` on Windows, `~/Library/Caches/learn-plugin` on macOS, `~/.cache/learn-plugin` elsewhere), never in your notes; delete it any time, move it with `VAULT_LEARNING_CACHE=<folder>` or turn it off with `VAULT_LEARNING_CACHE=off`. To run the tests (the engine's and Study Desk's), from `plugin/engine/` in a clone of this repository: `python3 -m pip install -r requirements-dev.txt`, then `python3 -m pytest`.
