# Changelog

## 1.9.0

Teaching rules
- Slips are separate from fails. When the idea and the method are right and one small piece is wrong, the note keeps its level and the next day's review asks for that piece only. The same slip repeated counts as one fail in total, so slips alone never drop a level.
- Confidence ratings are gone. Put a `?` on any answer you are unsure of: right with a `?` keeps its place and comes back; everything else is an ordinary pass. A 5 no longer climbs two rungs.
- `mastered` now needs a teach-back: a short explanation in plain words, from memory. It is optional and rarely prompted, since secure is enough for most ideas. Notes that are already mastered stay so.
- New: `/learn:quiz <course> which`, a method drill (method, condition, first line, no working), and `/learn:quiz <course> slips`, a one-page sheet of the mistakes you repeat.
- The fast pass opens with a recap of every idea in the topic before its questions.
- No probe on a lecture you have not studied, reviews of 10 questions that each cover two or more notes where they meet, and only the tab's own course in a study app course tab.

Engine
- `record --result slip`, with `--repeat` and `--piece`; `record --teach-back`; `teach_back` on each `due` item.
- A late pass on an easy note (two clean passes in a row before it) earns the days really waited: remembered after 30 days, it is due in 21, not 3.
- `stats`: `retention_by_gap` groups reviews by the days that really passed. It used the ladder rung, so a 1-day review done a month late counted as a 1-day gap and made short gaps look worse than they are. The old grouping is kept as `pass_rate_by_rung`, without a verdict.

## 1.8.0

Teaching rules
- The fast pass, `/learn:teach <course> fast`, for when time is short: an overview from the unit's primer, one batch of exam-style questions, and teaching only for what you miss or are unsure of. Once the idea and the set-up are right, routine working (linear equations, long arithmetic) is left out; a calculation is still worked when the exam marks it and you have not done one like it, when its number is needed, or when you ask. Each course override can list what keeps full depth ("Fast pass keeps"). Type `fast` or `full` to switch mid-session; the session file records `mode: fast` and nodes learnt this way are marked for pass 2.

App
- A Refresh button re-reads the vault, so Home and the review counts update at once. The sidebar's buttons sit in a two-by-two grid.

## 1.7.0

Teaching rules
- Confidence comes in three bands (low, mid, high), recorded as 2, 3 and 5: a low-confidence pass keeps its rung and level, a high one climbs two rungs.
- Reviews keep to the spaced plan with the most recently learnt first, about one question in four long overdue, no repeats of yesterday's passes and at most two of yesterday's misses. Saying "I need to relearn X" takes it out of reviews until it is passed in `/learn:teach <course> relearn`.
- Arcs: linked notes taught as one line of reasoning with a prediction at each joint and a combined lock-in, each note still recorded on its own (no limit on the number of notes when they are similar). Every teaching message opens with a position line; a note's lecture diagram is shown unasked when teaching, and only after the answer in a quiz.
- New quiz modes: `/learn:quiz <course> grill`, the concept grill that is now the last stage of every Roadmap, and `/learn:quiz <course> mock`, exam-style questions from a bank built only by `mock build` when you ask.
- Chat maths is LaTeX where the front end renders it and Unicode in a terminal; multiple-choice options sit on their own lines with bold letters, and confidence may follow the letter.
- Past-paper-style questions, off by default: if your institution allows it, `Past-paper-style questions: on` in your Teaching Style lets quizzes mirror a past-paper question with changed numbers (never the paper's own numbers or solutions); INTEGRITY.md updated. Full papers stay your own timed mocks. Primers may run to 500 words.

Engine
- `record --confidence 1-5` and `--cue <class>`; every attempt is logged in `Courses/_learning/record-log.csv`; new `stats` (pass rate by review gap, course, confidence and cue; proofs by stage). The cue is now tracked by the engine.
- Exam dates from an Exams table in `Timetable.md`: a review that would land after exam day minus 2 moves into the week before; `due` lists upcoming exams.
- `due --order recent`, a `stale` mark on each review and redo, `last_result` in `due` and `graph`, and `due --stale K` to keep places for long-overdue items.
- `relearn add|drop|list` (`Courses/_learning/relearn.csv`): listed notes leave `due`, their redos and `grill` until a recorded pass.
- `grill [COURSE|mixed]`, and a Concept grill section in every Roadmap.
- On-request modules (module MOC `on_request: true`): `next` never picks them; `graph` and `unit` mark them.
- Optional phone reviews through Anki (`anki push|pull`, via the AnkiConnect add-on on your own computer; the engine stays the only scheduler).
- A parse cache in the per-user cache folder (JSON, keyed by modification time and size; `VAULT_LEARNING_CACHE=off` turns it off).

Study Desk
- Attach button: a paperclip beside the prompt takes several files at once: photos, PDF, Word, PowerPoint, Excel, and text or code files, 20 MB each, kept a week. A file it cannot take (such as an iPhone `.heic`) is named in the status line instead of being ignored.
- Morning review: the first time the app is opened each day it lands on General with `/learn:quiz mixed 20` typed in and a brief of what is due (fresh reviews per course, long-overdue ones after those, exam countdown). Set or turn off in `config.json`; `windows/register_morning.ps1` adds an optional daily task (09:00 by default) that opens or brings forward the app.
- Lecture diagrams: diagram embeds in notes show centred with their caption, in notes and in chat, load once per reply (no blinking) and enlarge on click; each tab's tutor is told which diagrams it can show. `tools/diagrams/diagrams.py` cuts figures from your own PDFs by a manifest (optional pypdfium2 and Pillow).
- Optional dictation: with faster-whisper installed, a mic button (and Ctrl+M) turns speech into text on your computer; audio is kept in memory only.
- Home and Units: reviews listed most recent first, long-overdue ones counted in their own column, on-request units left out, exam dates and review stats shown when the engine has them.
- The hint line and About cover mock, grill and relearn, and the hint always fits; the input box grows to about 8 lines, then scrolls; options render one per line with bold letters.

## 1.6.2

- Study Desk: Up and Down in the prompt recall that tab's last 10 prompts, as in the terminal. They are kept in the browser (local storage), so they survive a reload and a server restart; conversations still live only while the server runs.

## 1.6.1

- Study Desk on Windows: the sharp taskbar icon now stays. Chrome and Edge put their scaled-up favicon back from time to time, so the server runs a small watcher that sets the full-size icon again whenever it has been replaced (it checks every two seconds and does nothing while the icon is right). Window messages time out, so a hung browser window cannot hold up the server.
- The app's README describes the work screen: typed commands (`/model`, `/effort`, `/usage`, `/clear`), queued messages, the thinking line, notes opening as grouped tabs, the tutor's sparse emphasis and the traffic-light mastery colours.

## 1.6.0

- Study Desk, an optional local app (`/learn:app`, or `python3 <plugin>/app/serve.py` from the study folder): a page in your browser with one tab per course plus a General tab, each with its own conversation; a home table of progress per course; maths typeset with KaTeX, Mermaid diagrams, wikilinks and Markdown links that open the note beside the chat; photos of working pasted or dropped in; a style editor; and a status line with the model, the effort and your Claude usage limits.
- It is a shell: the tutor in each tab is headless Claude Code started in the study folder, one long-lived process per tab, following the same skills and engine. The server never writes into the notes; its settings, uploads and log live in a per-user data folder.
- The tutor runs in permission mode `auto` by default, which acts without asking; `--permission-mode`, `STUDY_DESK_PERMISSION_MODE` or the app's `config.json` choose a stricter mode. `bypassPermissions` is never accepted.
- Standard library only, like the engine: the server is `http.server`, the chat is streamed as Server-Sent Events, and KaTeX (with its fonts), marked, DOMPurify and Mermaid are bundled, so the page loads nothing from the network (licences in THIRD-PARTY.md and `plugin/app/static/vendor/licenses/`).
- Local only: it listens on 127.0.0.1, checks the Host and Origin of every request and requires a custom header on every write, so another web page cannot reach the tutor.
- Works in a vault, a plain-editor vault and a connected notes folder: the folder is resolved by the engine, as for the skills. Windows extras: a desktop shortcut, a launcher with no console window, a stop script and a sharp taskbar icon.
- Engine: `where` also lists the folder's `courses` (the app's tabs come from it).
- Tests for the app run with the engine's, against a stand-in for the `claude` command.

## 1.5.0

- The probe brackets each prerequisite strand between a floor and a ceiling: it opens near the top of what the target needs, jumps up after a confident, reasoned answer, steps gently after a hesitant one and narrows in after a miss, with no filler questions. The session file gets one `Edge:` line per strand (floor, ceiling, misconception, where to build from).
- Teaching: each step is predict, teach, check (a prediction on its own turn, then the teaching resolves it, then one check on a new case); each node starts from firm ground with motivated steps; each result is said once as a chain (premises, move, conclusion); visuals are drawn into the session file only when asked for.
- Questions: every multiple-choice distractor names a specific wrong picture, and reviews vary their cue through six classes (`lecture`, `notation`, `setting`, `reverse`, `twin`, `combined`), never the same one twice running, moving along on a clean pass and back on a miss. The cue class is noted per question in the session file; the engine does not track it. Lock-ins may ask a theorem's chain instead of its proof's key idea.
- The Learner Model (`Courses/_learning/Learner Model.md`, new in the template and in connected libraries): one dated line per node per session, in the learner's own words, on how they hold it and where it was shaky. Written silently at the close of `teach` and `quiz`, read before probing, teaching or reviewing that node.
- Engine: `show` adds the note's two newest `held_as` lines and `due` adds each item's newest one, read from the Learner Model (never written by the engine).
- Textbook look-up: when a note is thin, read only the pages it cites, plus at most a page either side; never search a whole book.
- These ideas come from Eero Alvar's LearnHarness, rewritten in new words (THIRD-PARTY.md). LEARNING-METHOD.md gains the evidence for prediction, varied cues and diagnostic distractors.

## 1.4.0

- Learning and recall are separate. A lock-in is now three quick recall questions: the statement with every hypothesis, plus two of what breaks without a hypothesis, when to use it (or a near-miss twin), and the proof's key idea. No proofs and no new problems in lock-ins or reviews; problems come in later passes and unit tests.
- The proof track: each proof has its own level, scaffold stage and review dates. `/learn:teach <course> proofs [unit]` (or `proofs` alone, across courses) runs it after a unit test: due proofs first, then new ones, at most three a session, through four fading stages (step by step, name the chain then write, from the key line, solo). A pass moves up a stage and returns in 3 days (21, then 60, once solo); a fail moves down and returns in 2. A new Proof Log records where each attempt broke.
- Engine: `record <proof> --result pass|fail --stage N` (required for proof notes, refused for others, both as JSON errors); a new `proofs [COURSE|mixed] [--limit N]` command; `due` and `next` never draw proofs; `show` and `graph` add `proof_state`. Human-authored proofs keep their state in `proof-progress.md`. Both Review Queues gain a Proofs due view.
- Library mode: a card named `Proof - <Card>` is on the proof track, its state in the card like any card's.
- Scaffold first, then fade: any new kind of multi-step problem starts with each step named, then the learner names the steps, then works alone.
- The method skill is consolidated (about a quarter shorter) with no other rule changes; the template's Teaching Style follows the new lock-in and proof track.

## 1.3.0

- Unit tests: once every node in a unit is learned, `/learn:teach` offers a short test (one question per node, an integrative problem, a teach-back); `test [N]` runs one on demand and `<module> final` tests a whole module.
- A teach-back question guards the step to `mastered`.
- Slips are pointed out once and never logged or re-taught; only conceptual errors get Error Log redos.
- One push-back per node on a right answer, on substance only; reasoning the learner did not give is never credited.
- Misses are sorted (slip, blank, wrong tool, misconception) after asking for the learner's thinking; only wrong tools and misconceptions are logged, and they are retested with fresh wording before the session closes.
- The probe starts from recorded state and from the top of what the target needs; a right answer at low confidence counts as edge.
- `/learn:quiz` picks the question type from the node's level and adjusts difficulty as it goes; generated problems are solved and checked for shortcuts before they are posed.
- Confidence is asked in the same question call as the answer; the push-back only applies from `secure` up.
- Probes now record: a reasoned, confident right answer is a pass (an untaught node becomes `learning`), a miss on an already-learned node is a fail; misses on untaught nodes record nothing. The expanding edge of knowledge is the record.
- Several of these ideas were adapted, in new wording, from Eero Alvar's LearnHarness prompts.
- A plain progress line per unit at the close (`5/13 learning, 2/13 secure`), and `harder` / `easier` shortcuts.

## 1.2.2

- Ready for the plugin directory: `/learn:setup` no longer offers to write Claude Code's permission settings (it explains how to allow the engine instead), and the plugin README says exactly what the plugin runs, writes, reads and sends.

## 1.2.1

- Every expected failure (an unknown course, an ambiguous note name, a bad `--date`, a broken `vault-learning.yaml`, a refused write) is a JSON error with exit code 2, never a traceback.
- A malformed redo date in the Error Log is reported instead of stopping `due`; a missing `progress.md` is created when first needed; `doctor` copes with a broken settings file.
- `/learn:setup` now carries out the connect steps itself (the `connect` skill only starts when typed), and `/learn:ingest` points library users to `/learn:connect`.
- `--version`, a plugin icon, tests on Windows, macOS and Linux with Python 3.10 and 3.13.

## 1.2

- Nothing to install but Python 3.10 or later: the engine uses the standard library only (a built-in graph module, and a built-in frontmatter reader when PyYAML is absent).
- Converters removed: Claude Code reads PDFs and images itself; Word and PowerPoint are saved as PDF.
- `/learn:setup` makes a vault from the template that now ships inside the plugin, or connects existing notes; new engine commands `init` and `doctor`.
- Plain mode keeps Mermaid blocks and exports SVG images only when mermaid-cli is installed.
- An impossible date in a note's frontmatter no longer stops the roadmap.
- Permission rules that match on Windows (backslash paths, PowerShell).

## 1.1

- Use it without Obsidian (`frontend: plain`): Markdown links, HTML-comment markers, static review tables.
- Bring your own notes: `/learn:connect` builds review cards over a read-only folder of notes, with problem sheets and past papers cited, never solved.
- Gentler demotion: one fail keeps the level; a second fail in a row drops it. Lenient marking for slips; learn first when behind.

## 1.0

- First release: the `learn` plugin for Claude Code (teach, quiz, primer, roadmap, ingest, lecture, query, lint) with an Obsidian vault template and an optional Granola lecture-transcript module.
