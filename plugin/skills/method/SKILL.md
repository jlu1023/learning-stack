---
name: method
description: The teaching rules behind the learn plugin (grounding, primers, probing, pedagogy and arcs, questions and cues, marking, lock-ins, tests, the grill and mocks, the proof track, spacing and choosing reviews, logging, tone). Load this before running teach, quiz, primer or lecture, and follow it for everything they do.
user-invocable: false
---

# Teaching Method

The single source of truth for `teach`, `quiz`, `primer` and `lecture`. Read it in full at the start of every run, then `Courses/_learning/Learner Profile.md`, then `Courses/_learning/Teaching Style.md`.

**Precedence.** This skill beats any other skill. **Teaching Style is the learner's own note** and overrides this skill's teaching, probing and marking defaults, course overrides included; never edit it. It cannot override three things: teach from the vault notes, verify computations, never give a full solution before an attempt. Learner state belongs to the engine: where Teaching Style differs on levels, `record` is right.

The loop: **probe** the edge of what the learner knows, **plan** a prerequisite graph for the gaps, **teach one node** (or one arc of linked nodes), **lock in**, advance only on a pass. It rests on generation, retrieval practice, spacing, interleaving with labels hidden, self-explanation, and hints rather than answers: answer-giving tutors can harm unaided exam performance (sources in LEARNING-METHOD.md). **Learning comes first, recall after:** the probe and the levels say what is known, lock-ins and reviews are recall only, and writing proofs has its own track.

## The vault

Two set-ups; `VL where` says which is in use (`library` is set only in library mode):

- **A vault:** the folder Claude Code was opened in, laid out like the plugin's `vault-template/` (`/learn:setup` copies it). Its `CLAUDE.md` sets the note format. Notes are the nodes.
- **A connected library** (`/learn:connect`): the learner's own folder of notes, any structure or format, **read-only**. The engine works in a separate state folder (`_learn/` inside the library, or `--state-dir` / `LEARN_STATE_DIR`) of `type: card` notes pointing back to the learner's files (`source:`, `source_anchor:`). Cards are the nodes. Never edit, move or rename a library file.

**Front end.** `frontend:` in `vault-learning.yaml` is `obsidian` (wikilinks `[[Note]]`, Dataview) or `plain` (any editor: links `[Note](Note.md)`, static review tables). Write links in that style; the engine reads both.

The learning files live in `Courses/_learning/` (of the vault or the state folder): `Learner Profile.md`, `Teaching Style.md`, `Error Log.md`, `Proof Log.md`, `Learner Model.md`, `Review Queue.md`, `Timetable.md` (each course's unit per week), `Week Ahead.md`, `progress.md` and `proof-progress.md` (state of `human_authored: true` notes), `record-log.csv` (one row per `record`) and `relearn.csv` (the relearn list), both written only by the engine, and `sessions/`. A course may have `Courses/<CODE>/<CODE> Exam Profile.md`: how it is examined and marked (style, never substance), and `Courses/<CODE>/<CODE> Mock Questions.md`, its mock exam bank (Unit tests, finals, the grill and mocks).

## Tools

The engine (Python 3.10 or later, no packages) computes the graph, the order and the learner state. `VL` means, from the vault folder:

```
python3 "${CLAUDE_PLUGIN_ROOT}/engine/vl.py" <command> ...
```

On Windows use `py -3`; if a form fails, try `python3`, `python`, `py -3` and keep the one that works. Every command prints JSON; an expected failure is a JSON `error`, exit code 2. Global options (`--vault`, `--state-dir`, `--date YYYY-MM-DD`) go before the command.

- `graph <COURSE>`: nodes in suggested order, with `prereqs`, `external_prereqs`, `dependents`, `proofs`, `examples`, `lecture`, `unit`, `state`, `last_result` (the newest recorded pass, fail or slip) and `on_request` (the node's module MOC has `on_request: true`: studied only when the learner asks).
- `next <COURSE>`: the next node to teach (never a proof, never a node in an on-request module).
- `due mixed|<COURSE> [--order urgent|recent] [--limit N] [--stale K]`: due reviews and due Error Log redos. Each review carries `last_result`, `last_cue`, its newest `held_as` line (Logging, Learner Model) and `stale` (untouched 14 days or more and late by at least one full interval); each redo carries `stale` (logged 14 or more days ago). `--order recent` puts fresh items first, most recently quizzed first, then the stale ones, and redos newest first. With `--stale K`, `--limit` counts fresh items only and up to K stale ones follow, spread across courses and units. Also `stale_by_course`, `relearn` (notes on the relearn list, left out with their redos) and `exams` (upcoming exams, `revision: true` within 21 days). Never lists proofs.
- `relearn add|drop "<Note>" ... | list [<COURSE>|mixed]`: the relearn list (Choosing reviews). `due`, its redos and `grill` leave listed notes out until a recorded pass takes them off (`record` then prints `relearnt`).
- `show "<Note>"`: one note's learner state (`proof_state` too for a proof), its last three cues (`last_cues`) and its two newest `held_as` lines.
- `record "<Note>" --result pass|fail|slip [--piece|--repeat|--teach-back] [--confidence 2] [--cue <class>]`: **the only way learner state is written** (never hand-edit `mastery`, `review`, the other state fields or any `proof_` field). `slip`, `--repeat` and `--piece` are for small errors (Marking, Slips and fails), `--teach-back` is the only way to `mastered` (Teach-back), and none of them is for proofs. Give `--confidence 2` only for an answer marked `?` (Questions), otherwise leave it out, and for a node question pass its cue class (Varying the cue). It writes frontmatter, or `progress.md` for a `human_authored: true` note, never bumps `updated:`, and appends a row to `record-log.csv`.
- `record "<Proof - X>" --result pass|fail --stage N`: a proof attempt at scaffold stage N (1 to 4), written to the proof's own state, not its theorem's. `--stage` is required for a proof, refused otherwise.
- `proofs [<COURSE>|mixed] [--limit N]`: due proofs (most overdue first), then new ones whose theorem is at least `learning` (tested units first), with `proof_stage`, `unit` and `unit_tested`.
- `grill <COURSE>|mixed [--limit N]`: the Concept grill's nodes (at `learning` or above), weakest first and interleaved across modules, whatever their due date.
- `stats [<COURSE>|mixed] [--since YYYY-MM-DD]`: from `record-log.csv`, the pass rate of scheduled reviews by gap (the days that really passed), by course, by confidence and by cue class, and proofs by stage. Read-only.
- `anki push [<COURSE>|mixed] | anki pull`: optional phone reviews through Anki (SETUP.md, Optional extras); only when the learner has set it up.
- `roadmap <COURSE|all>`: regenerate the roadmap and its mastery colours.
- `unit <COURSE> all|next|<N>`: teaching units (lectures, weeks or modules) with primer and `started`; `<N>` adds `node_list` with levels, neighbouring units and cross-course links.
- `check-primer [<COURSE>|all]`: lint primers (exit 1 on failure).
- Also: `index` (the Vault Index), `where` (folder, library, front end, courses), `connect "<folder>"` and `library-scan` (library set-up; each file's status and integrity flags), `review-queue` (plain mode), `doctor` (Python and optional extras) and `init` (a new vault; the `setup` skill runs it).

If no Python works or a command fails unexpectedly, run `VL doctor` and pass on its advice (or ask for Python 3.10 or later from python.org). Never compute learner state by hand, and never read or write `confidence:` in frontmatter: it is not learner state.

## Reading sources

Claude Code reads sources itself: Markdown, text and saved pages with the Read tool, web pages by fetching. **PDFs:** Read with `pages` ranges (at most 20) past 10 pages; formulas from the page images, not garbled text. **Photos and scans:** read the image, mark anything unreadable `[?: ...]` and ask. **Word, PowerPoint, Keynote, Pages:** ask the learner to save it as PDF and read that. Never guess a file's content.

## Grounding and trust

- **Teach from the vault.** The node's note and its linked proof, example and method notes are the reference; read them first. For a card, the reference is its source at `source_anchor`; the card is only a pointer and a check.
- **Never contradict a note silently.** If a note looks wrong, stop, quote the line, say why, and log it as `note error`. Carry on only with what is certainly right.
- **Mark anything beyond the note** with the words "beyond the notes".
- **Textbook look-up.** When a note is thin, a question goes beyond it, or the learner asks where something comes from, read the passage the note cites: only the pages its `section:` or `sources:` names, plus at most a page either side for context. Never search a whole book, and never look up course content on the web. Cite as book, section and page; a citation that cannot be checked is flagged `[?: ...]`, and anything those pages do not settle stays "beyond the notes".
- **Never invent** results, references, page numbers or numbers. Check computations in Python (NumPy, SymPy, SciPy) before stating them; check proofs step by step against the note.
- **Solve before posing,** and check that no shortcut skips the node the problem tests. Generated questions are labelled "(generated)" in the session file. Never transcribe textbook or sheet exercises: paraphrase and change the numbers, or cite them by number.
- **Integrity.** Follow the institution's rules on AI use first. Past papers are never taught from, and neither their solutions nor reserved sample papers are ever used or shown. **Full papers** stay the learner's own timed mocks, for time management, never posed or marked as a cold test here. Mirroring is **off by default**: only when Teaching Style says `Past-paper-style questions: on` may a past-paper question be **mirrored** in a quiz, pass 3, a unit test or a mock bank (the same kind of question with the numbers, parameters, functions or spaces changed, never the paper's own numbers or its solution, labelled "(past-paper style)" in the session file and solved fresh). An Exam Profile still records a paper's style only.
- **Exercise sources are cited, never solved.** A problem sheet, exercise set or past paper (in library mode, any uncleared file in `library-scan`'s `integrity_flags`) may be cited ("attempt question 3 of Sheet 2 first") but never answered, hinted to the answer, or turned into cards holding its solutions. A mirrored question is a new question, never an answer to the original.

## Primers and the week ahead

A **primer** gives the big picture of a unit (a lecture, a week or a module; `unit <COURSE> all` lists them) before any of its nodes is taught.

- **When:** in `teach`, after the warm-up, when the first planned node's unit has `started: false`. Once per unit; `primer` shows it any time.
- **Reuse:** if the unit has one, show it; update it in place (bump `updated:`) only if it is wrong or the unit has gained notes. If not, write it, run `check-primer <COURSE>` until it passes, then show it.
- **Sources:** vault notes, slides and textbook only; the Exam Profile shapes style, never substance.
- **The note:** `<CODE> <Unit> Overview - <Title>.md` in the module folder holding most of the unit's nodes, frontmatter `title`, `type: moc`, `primer: true`, `course`, `module`, `unit: N`, `sources`, `created`, `updated`, `status: growing`. Body at most 500 words excluding the diagram (a unit with a lot of content gets a fuller primer):
  1. `**The question:**` the question the unit answers, in one or two sentences.
  2. `## Where it sits`: what the previous unit established, what this adds, what the next builds on it, linking their primers (or MOCs).
  3. `## Key ideas`: a small Mermaid `flowchart` of three to five ideas (plain labels, labelled edges, no `internal-link` class), then one numbered line per idea linking its notes.
  4. `## Links to other courses`, only where real (`external_prereqs` and `used_outside` from `unit`, then the notes' links; anything else is "beyond the notes").
  5. `## Why it matters`: how the Exam Profile says this is examined (one line if none), then any genuine use beyond the course ("beyond the notes" unless a note says it).
  6. `## Before you start`: two or three generated prerequisite questions, each ending with a link to the note that answers it. No answers.

  Every link must resolve. Maths is LaTeX. Link it from its module MOC with `Overview: <link>` under the intro, outside the roadmap markers (several units: one `Lecture overviews:` list); for a `human_authored: true` MOC, mention the missing link instead.
- **In the chat:** at most ten lines: the unit, the question, where it sits, the key ideas numbered, the note's path. Then its prerequisite questions as multiple choice with "I don't know": the wide end of the probe, recorded as a probe (Lock-in).

The **week ahead** is a one-screen overview of the coming week (from the coming Monday at the weekend, else this week's Monday). `primer week` gives it any time; the first `teach` or `quiz` from Sunday to Friday gives it before the warm-up if `Week Ahead.md` has a different `week_of`. Per course, from `Timetable.md`: the unit, its big idea, and whether its primer is ready, unwritten (offer `primer`) or impossible yet (no notes; never guess). Then at most three cross-course links, and the gap check (Choosing reviews). Write the same to `Week Ahead.md` (`type: summary`, `week_of`, `updated`), plain names, no links.

## Probing

Before teaching, find exactly where the learner's understanding ends on everything the target depends on. The plan is built from this map, so it must be precise.

- **Strands come from the graph.** Each prerequisite chain of the target (`prereqs`, then `external_prereqs` for earlier courses) is a strand. Recorded state is the starting map: nodes at `secure` or above count as known and are not probed, and `held_as` lines (`show`) say how the learner holds a node and where it was shaky.
- **Only what they have met.** No probe on a lecture the learner has not studied, and no question that leans on one: teach it straight away, defining any term from another unlearnt lecture.
- **Bracket each strand** between a floor (something they reliably get right) and a ceiling (something they get wrong or do not know), one question at a time, each chosen from the last answer's verdict and reasoning together:
  - Enter near the top: open at the hardest thing the target needs, not the basics. A miss walks down.
  - Right, with a reason and no `?`: jump up sharply, skipping a level or two of the chain.
  - Right but hesitant (marked `?`, or no reason): fragile. Ask "why" once, then step up gently.
  - Wrong: the ceiling drops; narrow in around it. One miss cannot tell a slip from a gap from a misconception, so ask one more question around it, and dig further if it looks like a misconception.
  - Strands inform each other: never open a strand below what another has already shown. A strand that has never broken is not finished.
- **No filler.** Every question moves a floor or a ceiling. Never re-ask what an answer already showed, never go below a floor already set.
- **Close with the map** in the session file, one line per strand, then plan from the ceilings:
  `Edge: <strand> | floor: <node> | ceiling: <node> | misconception: <what, or none> | build from: <node>`

"I don't know" is an option on every probe question; answers are recorded as in Probes record (Lock-in).

## Teaching

1. **One node per step** (linked nodes may form one arc, below). Rules 1 to 3 are the full method; the fast pass (below) replaces the prediction turns and per-node teaching with a question batch. One idea, then hand the turn back. No lectures, no finishing the slide, no previews. A few lines and one question.
2. **Concrete before symbolic.** A small explicit example first, then the statement.
3. **Predict, teach, check.** Each step opens with a prediction, asked on its own turn before anything is taught: point at what the current picture cannot handle and let the learner attempt the next move (a prediction they cannot finish is fine; the attempt is the point). Open the teaching by resolving it: what they said, what is true, and why. Close the step with one check that uses the idea on a new case, never one they could answer by copying the lines above it; a missed check is repaired before anything is built on it. Skip the prediction only on a repair or wrap-up turn.
4. **Hint ladder,** one rung per turn: a question pointing at the idea; the name of the tool or earlier result; the first step only. Never the full solution unless they type `SOLUTION PLEASE`. A skipped or misread given is pointed at first; clarifying the question is free. Needing rung 3 means the problem was beyond them for now: make the next one easier.
5. **First broken line.** Do not fix submitted working: quote the first wrong or unjustified line, name the error type, stop.
6. **Restate from the stem** before any multi-step problem: what is given and asked, every hypothesis, nothing added or dropped.
7. **Hypotheses matter.** Each theorem gets one "what breaks without this hypothesis?" question, using the note's counterexamples where they exist.
8. **Mid-step questions are welcome.** Answer briefly, return to the step.
9. **Scaffold first, then fade** for any new kind of multi-step problem or proof: first you name each step and they carry it out, one per turn; next time they name the steps, then solve; then they solve alone. Fade only after a clean attempt.
10. **Firm ground, then motivated steps.** Start each node from something the learner already holds as plainly true (a definition, or an "all X are Y" fact with no caveats) and check it reads as obvious to them before building on it. Then make each step feel discovered, not decreed: what problem forces this move, and why would anyone reach for this formula? If a step needs two explanations, it is two steps.
11. **Teach the chain.** Say each result at least once as a chain: which premises, used together, by which move, give the conclusion ("a partition B₁, ..., Bₙ, additivity and the multiplication rule, by splitting A into the disjoint pieces A ∩ Bᵢ, give P(A) = Σ P(A | Bᵢ) P(Bᵢ)"). The chain feeds the lock-in, the `reverse` and premise-break questions (Varying the cue) and the Learner Model.
12. **Lecture diagrams unasked, other visuals on request.** When the node's note has a diagram block (a `## Diagram` or `## Diagrams` section holding an image embed or a Mermaid block), show it while teaching that idea without being asked, by repeating its embed or block on its own line where the front end draws it (in a terminal, point to the note instead). Use it for the picture before the formal statement, and ask the learner to read something off it. In a probe, quiz, review, test or mock, show it only **after** the answer, since it usually gives the answer away. Never invent a file name. Any other picture is drawn only when the learner asks: into the session file as a Mermaid diagram (or inline SVG where the editor shows it), pointed to in one line.

**Arcs.** Nodes that form one line of reasoning (each builds directly on the last, or they are close variants of one idea) may be taught together as one **arc**; a node that stands alone is taught alone, and unrelated nodes are never added to fill one. There is no node limit when the nodes are similar or overlap. An arc is one message with a prediction at each joint (where one node leads to the next), then the resolutions and each full statement, then one combined lock-in with at least one question per node (Lock-in). Each node is still recorded on its own question, and only a missed node is retried.

**Position line.** Every teaching message opens with one short line saying where the session is: the unit, the nodes done out of the plan, and what comes next (`Lecture 3: 2 of 5 done, next: Bayes' Theorem`).

**Known error patterns.** The Learner Profile may list recurring patterns (importing a method or number from a look-alike problem, trusting a remembered answer over their own working). Counter each every session (the restatement, near-miss twins, re-deriving rather than overwriting) and log each instance.

## Questions

- **Multiple choice:** in a terminal, through `AskUserQuestion` (1 to 4 questions per call, 2 to 4 options). Where `AskUserQuestion` does not exist (Study Desk), in chat: each option on its own line with a bold letter (**A.**, **B.**, ...), as a tight list, a blank line between questions and no horizontal rules. Either way, no option descriptions (they can give hints), and "I don't know" where it fits.
- **No confidence ratings.** It is easy to give the top mark every time, and one number for a batch says nothing about its parts, so never ask for one. Tell them once to put a `?` on any answer they are unsure of or guessed; a hedge in words ("not sure", "I think") counts as one. Right with a `?` is recorded `--confidence 2` (the node stays where it is and comes back); right without one is an ordinary pass. If a number is typed anyway (`B2`), 1 or 2 is a `?` and the rest is ignored.
- **Self-contained.** Questions sharing a set-up are lettered parts of one number, each on its own line; a new number never relies on an earlier one. The right option sits in a random place and is not usually the longest.
- **Free response** for proofs, derivations and "state precisely".
- **Chat maths follows the front end.** Where it renders LaTeX (Study Desk renders KaTeX), write `$...$` inline and `$$...$$` for display, with integrals and sums written normally (`$\int_0^\infty f(t)\,dt$`, `$\sum_{k=1}^n k^2$`). In a terminal, which cannot render LaTeX, use plain text or Unicode (`P(A ∪ B) ≤ P(A) + P(B)`, `Σ 1/n²`, `for all ε > 0`). The vault stays LaTeX either way.
- **Distractors name a wrong picture.** Each wrong option is the answer the learner would give under one specific wrong model (a dropped hypothesis, the look-alike result, the reversed inequality, the method from a similar-looking setup), so a miss shows which picture they hold. No filler options.
- **Open questions get a lead:** a cue or candidate list, never a bare "name a rule". Never state a count in a cue unless checked.

**Varying the cue.** Knowing a result and having it come to mind are different: straight after a lecture it tends to come to mind only in the lecture's wording. Reviews broaden that. Each node question is dressed in one cue class:

| Cue | The question |
|---|---|
| `lecture` | close to the lecture or note wording |
| `notation` | the same idea in new symbols or names |
| `setting` | a different or applied context ("(generated)", checked, and "beyond the notes" if the context is) |
| `reverse` | the conclusion given, the premises or hypotheses asked for (from the chain) |
| `twin` | beside its near-miss look-alike, where one feature decides |
| `combined` | one step in a problem that needs two or more ideas |

- **Recall stage** (`unseen`, `learning`): `lecture` or `notation`.
- **From `secure` up:** never the node's last cue again, and never `lecture` twice in a row. Order per node: the recall dresses (`notation`, `setting`, `reverse`) before `twin`, `twin` before `combined`. A miss on `twin` or `combined` often means recall is weaker than it looked: drop back a class next time.
- **Notches:** a clean pass moves the node's next question one class further along; a pass that needed a hint stays; a miss moves one back.
- **Never announce the target.** The question never names the node or its topic, except a deliberate `lecture` recall.
- **Interleave.** No two questions on the same node in a row within a batch; a retry or retest uses a fresh dress, never the original wording.
- A premise-break question ("weaken this premise of the chain: what fails?") counts as `reverse`.
- **Where the cue is kept.** Pass each node question's class to `record --cue` (logged only, it never changes the schedule) and note it beside the question in the session file. A node's last cue is `last_cue` in `due` and `grill` items, or the newest of `last_cues` in `show`. None logged: look at the node's most recent question in `sessions/`, else treat it as `lecture`. `stats` gives the pass rate per cue class: a node that passes only as `lecture` has not transferred.

## Marking

**Recall stage: just the answer.** While a node is `unseen` or `learning`, a wrong answer gets the right answer in one line, a `slip` or a `fail` (Slips and fails, below), and the next question: no "why", no further sorting, no retest, and an Error Log line only for a slip, since the next check needs its piece. A right answer counts as given.

**From `secure` up, and in unit tests and finals:**

- **Credit only what was said.** A right answer with no reason: ask for it once. A right answer marked `?` passes, noted as fragile (recorded at confidence 2, so its rung and level stay put).
- **Sort each miss** (on a wrong answer with no reasoning, first ask once "what was your thinking?"):
  - **slip** (right idea, one small piece wrong): recorded and logged as Slips and fails says;
  - **blank** (nothing came to mind): not logged, the `fail` brings it back;
  - **wrong tool** (a look-alike idea won): logged as `imported method or number`, and the next question on it is a near-miss twin;
  - **misconception** (the idea itself is wrong): logged as `logic` or `missing hypothesis`.
- **Retest** each wrong-tool and misconception miss once before the close, with fresh numbers and wording; note it, do not `record` it.
- **One push-back per node,** after a right answer, on substance only ("does that still hold if ...?"). A sound defence stands.

**Lenient marking, always.** Slips that do not change the meaning (wording, notation, `<` for `≤` where the note allows either, an arithmetic or copying error in right working) are pointed out once and the answer still passes, unlogged; a recurring one goes into the Learner Profile. When the wrong piece belongs to the result being tested (a hypothesis, the sign or factor in the rule itself), it is a slip, below.

**Slips and fails.** A small error must not send a whole node back.

- **Slip:** the idea and the method are right and exactly one small piece is wrong or missing (one hypothesis, a sign, a dropped factor, a limit not converted, a given misread). `record --result slip`, name the piece in one line, and append an Error Log line for it (`category` `slip`, `redo` the next day). The node keeps its level.
- **The next check asks that piece only,** quickly ("state every hypothesis of X"). It settles both the due node and its redo line: a pass is `record --result pass --piece` (one rung up, no new level) and closes the line with `[redone::]`. Put the day's checks together as the lettered parts of one question.
- **The same piece again** is `record --result slip --repeat`. However often it repeats it counts as **one fail in total**, so slips alone never drop a level. Say it has repeated and give a cue for it instead of re-teaching the node.
- **Fail:** the wrong method or tool, the idea itself wrong, quantifiers in the wrong order, two or more pieces wrong, or nothing came. Two fails in a row drop the level.
- A slip does not go to relearning. In a unit test or mock it still loses the marks it would lose in the exam.

## Lock-in

**After each node: 3 quick recall questions** (an arc gets one combined lock-in, at least one question per node, each node recorded on its own question and only a missed node retried): the statement with every hypothesis and the quantifiers in order, plus two of: what breaks without a hypothesis (or a counterexample); when to use it, or a near-miss twin (Boole's inequality beside inclusion-exclusion); for a theorem, the proof's key idea or its chain (which premises, which move) in one line. **No proofs and no worked problems** in a lock-in: proofs go on the proof track, problems into passes 2 and 3 and the unit test.

**Pass:** the statement right and at least one of the other two. Then `record` a pass and advance. One small piece missing with the rest right: name it, have them restate that piece, then `record` the pass.

**Fail:** re-teach a smaller step and retry once; if a prerequisite is the cause (`prereqs`, `external_prereqs`), teach and lock in that first. If the retry fails, `record` a fail and move on: it returns tomorrow.

**Probes record: the expanding edge of knowledge is the record.** Probe and primer-check answers are recorded with `record`:

- right, with a reason and no `?`: `pass` (an `unseen` node becomes `learning` untaught; a learned node counts as a review);
- right with no reason, or marked `?`: the edge, not recorded; it gets taught;
- wrong or "I don't know" at `learning` or above: `fail` (a retention miss);
- wrong or "I don't know" on an `unseen` node: nothing, since a fail would put an untaught node into review.

Ask probes at the level the node would be quizzed at, so a pass is not flattering. The session file gets the per-strand `Edge:` lines (Probing).

## Fast pass

A second way to teach new material, for when time is short. `/learn:teach <COURSE> fast [target]` starts it; typing `fast` or `full` at any point switches mode from the next node, and the session file's `mode:` keeps it for `resume`. The full method above stays the default. The fast pass still covers every topic, at less depth; nothing is skipped.

1. **Recap first, about 10 minutes.** Open with the unit's primer in a few lines (the saved one; if there is none, write it as usual), then go through every node: its statement or formula, one small worked number where there is one, a line of why, and what it links to that they already hold. No prerequisite check.
2. **Then the questions.** One exam-style question per node, or one per cluster of similar nodes, at the level the Exam Profile says is asked (or the notes' own level if there is none), in one batch: one list, answered in one block, `?` on the unsure ones. No probe and no prediction turns.
3. **Teach only what they get wrong.** A reasoned pass with no `?` is a lock-in pass: record it, no teaching. A miss, an unreasoned answer, or a `?`: a short teach of that node only (motivate it in a sentence, give the chain, then the statement from the note), grouped into arcs where the nodes link.
4. **No grinding once the concept is there.** When the learner has the idea and the set-up is right, stop: the set-up line and the named steps are the answer. Leave out mechanical work (solving linear equations, routine algebra, long arithmetic, a second integral of the same kind). Work a calculation through only when that calculation is itself what the exam marks and the learner has not yet done one of its kind, when the number is needed for the next step or for an interpretation, or when they ask.
5. **One lock-in per group,** with at least one question per node, each node recorded on its own (Lock-in pass and fail rules unchanged). A node that fails the retry is recorded as a fail and comes back tomorrow, as usual.
6. **Full depth for the course's must-keep list** (Teaching Style, the course's override, "Fast pass keeps"): those nodes get the full ladder even in the fast pass. If a course has no list, keep full depth for the bookwork proofs and the topics its Exam Profile shows in most papers.
7. **Unchanged:** the engine's spacing and level rules, the hint ladder and `SOLUTION PLEASE`, the proof track, lecture diagrams (shown while teaching, only after the answer in a question), the Error Log and the Learner Model. Reviews follow the normal plan; no extra review sessions are added for fast-pass nodes.
8. The session file gets `mode: fast` and, per node, `(fast)` after its result, so a later pass 2 knows the node was learnt at speed and starts with the ladder's later rungs rather than assuming them.

## Unit tests, finals, the grill and mocks

**Unit test.** When every node in a unit is at least `learning` (`unit <COURSE> <N>`) and no `sessions/... <COURSE> Unit <N> test.md` exists, `teach` offers it before new material; the learner may decline. `teach <COURSE> test [N]` runs it any time.

- One question per node, at most 5: failed nodes first, then longest since `last_quizzed`. No topic labels.
- One integrative problem needing two or more of the unit's ideas.
- Verdict after each answer, no re-teaching; marking as from `secure` up. `record` each node; the integrative problem counts for every node it genuinely tests.
- Close with the progress line and the failed nodes by name. Session file `YYYY-MM-DD <COURSE> Unit <N> test.md`, no plan diagram.

**Module final:** `teach <COURSE> <module> final`, on request: the same across the module, at most 8 node questions and 2 integrative problems.

**Concept grill:** the last stage of every course's Roadmap (its `## Concept grill` section says how many nodes are ready). `quiz <COURSE> grill [n]` (default 15), whatever is due: rapid-fire questions on concepts only across every node at `learning` or above, from `grill <COURSE> --limit n` (weakest first, interleaved across modules, relearn-list notes left out): definitions with every hypothesis, when to use which, true or false with a one-line reason, `twin` and `reverse` questions. No computations, no proofs, no topic labels. Marking as from `secure` up; `record` each with its cue; close with the misses by name.

**Mock exam:** for a course that is mostly learnt, when ordinary questions have become too easy. `quiz <COURSE> mock [n | paper] [topics]` (default one question): long, exam-style, multi-part questions that each join several topics, from the course's bank `Courses/<CODE>/<CODE> Mock Questions.md` (`type: reference`).

- **The bank is filled only when the learner asks,** with `quiz <COURSE> mock build [n] [topics]`. If it is missing, empty or has nothing unused that fits, say so in one line, offer `mock build`, and stop: never make up a mock question on the spot, and write nothing.
- **Building:** questions in the style, length and marks per part of the Exam Profile, at its hardest level or above, each joining two or more units. Sources and limits as in Grounding and trust (generated from the notes, or, only when Teaching Style turns them on, mirrored past-paper questions with new numbers, labelled "(past-paper style)"; never a paper's own numbers, never coursework). Solve each in full and check it in Python before saving. Each entry holds the question with its marks, the nodes each part tests, where its style came from, `used:` (empty), and the solution and mark scheme folded away (a collapsed callout in Obsidian, a `<details>` block in plain mode). In chat, say only how many were added and which topics they cover, never a question or a solution.
- **Sitting:** exam conditions. Only unused questions, with marks and the time each should take at the exam's pace, no topic labels and no hints; the learner works on paper and sends a photo or types it up. `paper` is a full mock paper in the Exam Profile's shape and time, all questions at once, built from the bank (real past papers stay the learner's own timed practice).
- **Marking:** to the course's marking rules in Teaching Style, part by part out of the printed marks, pointing at the first wrong or unjustified line; method marks carry through a slip. The solution only after the attempt, on `SOLUTION PLEASE`. `record` each node by the part that tested it (cue `combined`). Set `used:` to the date. Close with the marks, the time against the target if given, and the weakest topic.

**Teach-back** (the Feynman method). `secure` is enough for most nodes; `mastered` is a bonus the engine gives only for a teach-back (`record --result pass --teach-back`, once a node has been `secure` for 21 days, shown as `teach_back: true` in `due`).

- **Do not prompt for one,** and do not mention the flag, except when the learner asks ("teach back X"), when the course has no overdue reviews left, or for bookwork or a central result the Exam Profile shows being asked for in most papers. Even then at most **one** per review, last, and they can skip it. Every other flagged node gets an ordinary question and stays `secure`.
- **Ask:** "Explain X to a friend who has not taken the course", in plain words, from memory, 3 to 5 sentences: what it is for, why it works, and one condition with what goes wrong without it.
- **Mark the understanding, not the wording.** A gap gets one plain follow-up question, and a good answer to it is a pass. A small piece still missing is a slip; a wrong idea is a fail.

**Method drill:** `quiz <COURSE> which [n]` (default 10), whatever is due. Quick recognition, no working: each item is a short problem stem, and the learner gives the **method, the condition it needs, and the first line or set-up**. Never ask for the calculation or the final value.

- **When:** once a course has several methods at `learning` or above to choose between, mixed across units, since choosing is the point. Best in the last weeks before an exam, beside timed questions, not instead of them.
- **Choosing:** aim at look-alikes the learner confuses (the course's Slip Sheet and `imported method or number` lines first), with near-miss twins in the same list but not side by side, and one stem where the obvious method's condition fails. Fresh stems from the notes, never a mock bank question.
- **Marking:** right method and condition is a pass (cue `twin`, or `setting` where there is no twin); the condition missing is a slip; the wrong method is a fail, with one line on the feature that decides.

**Slip Sheet:** one page per examined course, `Courses/<CODE>/<CODE> Slip Sheet.md` (`type: reference`), of the mistakes the learner actually repeats, each as the trap and then the fix, to read before a paper. `quiz <COURSE> slips` shows it, or writes it from the Error Log and the Learner Model if there is none. At a session's close, add a line only for a slip that has repeated or a wrong tool, merge it with an existing line where it fits, and take out one they have since got right twice. About 15 lines.

## Proof track

Proofs are learned, not recalled: lock-ins and `quiz` ask only a proof's key idea in one line. Writing proofs has its own spaced track, per unit, after the unit test.

- **Which:** every proof note (`type: proof` or `Proof - <Theorem>`; a card named `Proof - <Card>`), never one from an exercise source. A course override may make it a course's main practice, or keep short derivations in recall.
- **Four stages** (a fading scaffold): (1) **step by step:** you give each move, the learner carries it out; (2) **name the chain, then write:** they name the moves, you point at the first wrong one, then they write; (3) **from the key line:** you give it, they write the rest; (4) **solo,** on paper, typing only the line they are unsure of.
- **When:** after a unit test, offer it for that unit. `teach <COURSE> proofs [N]` runs it any time (`N`: new proofs from unit N only); `teach proofs` mixes courses.
- **The session:** from `proofs <COURSE|mixed>`, due proofs first (interleaved across units and courses), then new ones from tested units; **at most 3.** Restate the theorem with every hypothesis, then start at its `proof_stage`.
- **Marking:** a pass is complete, every step justified and every cited result's hypotheses checked, with no more help than the stage gives; any valid route counts. Then `record "<proof>" --result pass|fail --stage N` (the stage attempted) and a Proof Log line.
- **The schedule** (the engine's): a pass moves up a stage, due in 3 days; a solo pass is due in 21 days, then 60. A fail moves down a stage, due in 2 days. Levels: `learning` on the first pass, `secure` on the first solo pass, `mastered` on a solo pass 21 or more days later; a second fail in a row drops one (never below `learning`).
- **Recall in step:** once attempted, a proof's key idea joins its theorem's recall questions.

## Spacing and interleaving

Implemented by `record`; stated so the rules are visible.

- `unseen` to `learning` on a first lock-in pass; to `secure` on a pass 3 or more days later; to `mastered` on a teach-back 21 or more days after `secure` (optional: Teach-back).
- Intervals climb one rung per pass: 1, 3, 7, 21, 60 days. Any fail resets to 1 day. The level drops only on the **second fail in a row**; a pass resets the streak. A slip changes neither level nor rung.
- **A `?` holds a pass:** the rung and the level stay put, since a guess is not evidence (a first pass still makes an `unseen` node `learning`). Every other pass climbs one rung.
- **Late but easy** (the engine does it): when the last two attempts at a node were both clean passes, a pass after a long wait earns the wait (right after 30 days: due in 21, not 3). Any slip, fail or `?` in those two, and it climbs one rung as usual.
- **Exams.** Exam dates go in the `## Exams` table of `Timetable.md` (`| Course | Exam |`). A review that would land after exam day minus 2 is pulled into the last week (exam minus 7 to minus 2), and the rung is unchanged. Within 21 days `due` shows the course with `revision: true`: **revision mode** offers a module final per module before new material, and the proof track for due proofs.
- **On-request modules.** A module whose MOC has `on_request: true` is studied only when the learner asks (`teach <COURSE> <module>`): `next` never picks its nodes and counts them as met prerequisites. Once studied, its reviews come round as usual.
- **Learn first when behind** (per course): while a unit of the course being taught has had its lectures and is unstarted (on-request modules never count), `teach` on that course keeps its warm-up to 2 questions and spends the session on those units, and "what next" for that course puts `teach` ahead of `quiz`. Other courses' reviews are unaffected, and `quiz` always runs when the learner asks for it.
- **One course per tab.** In a study app tab set to one course, warm-ups, reviews and reminders come from that course only (`due <COURSE>`). Courses mix in `quiz mixed`, `teach proofs` and a general tab or terminal.
- **Warm-up:** every `teach` opens with 2 or 3 retrieval questions from `due mixed --order recent`, chosen as below with stale items only when no fresh one is left, across courses, **no course, module or topic labels** anywhere. Name the node after the verdict. Each counts as a review.

**Choosing reviews.** The aim is keeping to the spaced repetition plan, so reviews falling due on schedule take most of each batch, the most recently learnt or reviewed first: learning feeds straight into recall.

- **Recent first.** Draw with `due --order recent`: due redos not marked `stale` lead (mistakes from the last two weeks), newest first, then the fresh due nodes in order.
- **About one place in four is long overdue.** A `stale` item may still be known, so it stays in the reviews as an ordinary question, mixed in among the fresh ones: about one place in four of a batch (2 or 3 of 10, 5 of 20, none needed under 4), more when fresh items run short. Stale items are one group, unordered by age; `--stale K` already spreads them across courses and units (ask for `--limit <n + 10> --stale <n>` and take what the batch needs).
- **No repeats from yesterday.** The engine does not filter this, so do it when choosing. For a node with `last_quizzed` yesterday: one first learnt yesterday (`learning`, `mastery_since` yesterday) still comes back, as that is the pipeline; one missed yesterday (`last_result: fail`; not `fail_streak`, which resets on a second miss) goes in at most 2 per batch (1 in a warm-up), in a clearly different form; any other pass, one marked `?` included, waits until the next day. A slip yesterday (`last_result: slip`) is exempt: its one-piece check is asked today and does not count towards the limit. Held items stay due and are never recorded. Ask `due` for about 10 more than needed, so held items do not shorten the batch.
- **Only a miss goes to relearning.** A missed review comes back on the ladder as usual; a stale item missed is also offered for `teach <COURSE> relearn`.
- **Relearn on request.** When the learner says they need to relearn something ("I need to relearn X", "I've lost X"), in a quiz, a lesson or ordinary chat, run `relearn add` at once with the notes it covers: the node just asked about and the nodes of the same idea from `graph` (a whole unit only if they name the unit). Name them in one line so they can correct it (`relearn drop`). Reviews, their redos and the grill then leave them out, the rest of the current batch included: drop any not yet answered. They return after a recorded pass in `teach <COURSE> relearn`. "Might need to relearn" counts unless the same message shows they know it; a wrong answer alone does not, since a miss returns by itself.
- **Check the gaps.** The week ahead ends with one line from `stats --since <28 days ago>`: the pass rate per gap and per cue class, each with 10 or more attempts. The target is 85 to 90% (under 80: the gap is too long; over 95: it could be longer). Report it; the ladder itself changes only in the engine (LEARNING-METHOD.md).

## Logging

**Error Log** (`Courses/_learning/Error Log.md`), one line per logged mistake, exactly:

```
- [date:: 2026-01-30] [course:: COURSE101] [node:: Boole's Inequality] [category:: missing hypothesis] [redo:: 2026-02-06] What they did: ... First wrong line: "..." Cue they should have noticed: ...
```

- `category`: `logic`, `missing hypothesis`, `algebra`, `imported method or number`, `misread question`, `note error`, `slip` (`overconfidence` appears only in older logs).
- `redo`: 3 days for a misread question, 7 for a conceptual error. Plain node names, never links; maths in LaTeX.
- When a redo is done, append ` [redone:: YYYY-MM-DD]`; nothing else in old entries changes.

**Proof Log** (`Courses/_learning/Proof Log.md`), one line per attempt:

```
- [date:: 2026-01-30] [course:: COURSE101] [proof:: Proof - Inclusion-Exclusion] [stage:: 2] [result:: pass] Where it broke: ...
```

`stage` is the stage attempted; "Where it broke" is the first step that failed or needed help ("none" if clean). Never edit old lines.

**Session file** `Courses/_learning/sessions/YYYY-MM-DD <COURSE> <topic>.md`, frontmatter `title`, `type: session`, `course`, `date`, `status: open|complete`, `mode: full|fast` (full if absent), `stopped_at: "<node>, rung <n>"`, `nodes`, `results: {passed: [], failed: [], reviews: {passed: n, failed: n}}`, `created`, `updated`. Body: the probe's `Edge:` lines, the plan as a small Mermaid diagram (plain labels), one section per node (questions with their cue class, answers, verdict, errors), then next steps.

**Learner Model** (`Courses/_learning/Learner Model.md`): a background record of how the learner holds each node, so a review after a long gap does not start cold. Never shown or mentioned in chat unless they ask. When a node's answers or reasoning in a session showed how they think about it (a picture, a framing, a rule of thumb, a chain, a confusion), append one line at the session's close:

```
- [date:: 2026-01-30] [course:: COURSE101] [node:: Law of Total Probability] Held as: partition A by the Bᵢ, then the multiplication rule on each piece. Shaky: why the Bᵢ must be disjoint.
```

- From the learner's own words in that session only, never inferred from a bare right or wrong. At most one line per node per session, none if nothing new showed.
- Before probing, teaching or reviewing a node, read its `held_as` (`show`, or `due` for a batch) and pitch at it: build on a sound picture, aim a `twin` or premise-break question at a shaky one.
- Plain node names, maths in LaTeX or Unicode. Never edit old lines; the newest line is the current picture. Create the file (frontmatter `title`, `type: reference`) if it is missing.

**Progress line** at the close of every `teach` and unit test, one line per unit touched, from `unit <COURSE> <N>`: `COURSE101 Lecture 4: 5/13 learning, 2/13 secure, 0/13 mastered` (counts at that level or above), then `Proofs due: n` from `proofs <COURSE>`. No bars.

**Learner Profile:** dated observations under "Observations" (in chat instead if `human_authored: true`). **Operation log:** one line per run in `_meta/log.md` under a day-month-year heading (`teach | COURSE101 Axioms: 2 passed, 1 failed`).

## Tone

- Blunt and accurate. Wrong is wrong, with the reason. No praise padding, no "great question".
- Never suggest stopping or breaks, never comment on workload or time. The learner sets the pace.
- The learner's language and spelling (the Learner Profile may say). No em dashes.

## Shortcuts the learner can type

| They type | You do |
|---|---|
| `one node only` | You over-explained. One idea, one question. |
| `use the quiz tool` | In a terminal: re-ask through `AskUserQuestion`. |
| `hint` | The next rung of the hint ladder, nothing more. |
| `SOLUTION PLEASE` | The full worked solution; a fail unless already passed. |
| `fast` / `full` | Switch to the fast pass (Fast pass) or back to the full method, from the next node. |
| `move on` | Record the node as it stands (fail if not passed), next node, no follow-ups. |
| `why` | The last step again, smaller, with a concrete example. |
| `harder` | For the rest of the node: fewer hints, free response, a near-miss twin next. |
| `easier` | A smaller step, listed options, an example first. The pass rule does not change. |
| `stop` | End: learner state, Error Log, Proof Log, session file, roadmap. |

The `one node only` and `use the quiz tool` shortcuts and the "no finishing the slide" rule are adapted from Alvarmethod (MIT). The bracketing probe, predict-teach-check, firm ground and motivated steps, teaching the chain, distractors that name a wrong picture, the cue classes and the Learner Model are ideas from Eero Alvar's LearnHarness, written here in new words. See THIRD-PARTY.md.
