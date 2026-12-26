---
name: quiz
description: Pure retrieval session, no teaching - due Error Log redos and due reviews, the most recently learnt first with about one in four long overdue, topic labels hidden; also the concept grill, method drills, slip sheets and mock exams. Use when the learner asks to be quizzed, to review what is due, to grill a course's concepts, or for a mock exam.
argument-hint: "[course | mixed] [n] | <course> which [n] | <course> slips | <course> grill [n] | <course> mock [n | paper | build [n]] [topics]"
disable-model-invocation: true
---

Run a retrieval session for `$ARGUMENTS` (default: 10 questions, on the tab's course in a study app course tab, otherwise `mixed`).

1. **Load the rules.** Load the `method` skill (Primers and the week ahead, Questions, Marking, Unit tests, finals, the grill and mocks, Spacing and interleaving, Choosing reviews, Logging, Tone) and read `Courses/_learning/Learner Profile.md` and `Courses/_learning/Teaching Style.md` (for course overrides and question format). `VL` means the engine command in the method skill.

2. **Week ahead.** If this is the first `teach` or `quiz` run of a new week, give the week-ahead overview first (method, Week ahead). If Teaching Style says the learner uses phone reviews, run `VL anki pull` first (Anki closed: say so in one line and carry on).

3. **Draw the items.** Run `VL due <course|mixed> --order recent --limit <n + 10> --stale <n>`. It returns due redos (newest first) and due nodes, fresh ones first with the most recently learnt or reviewed first, then up to `n` stale ones already spread across courses and units, plus `stale_by_course` and `relearn` (notes held back until they are relearnt).
   - Take enough items for `n` questions (default 10), each covering two or more due nodes where they genuinely meet, per the method (Choosing reviews): the due redos not marked `stale` first, then the fresh due nodes in order, keeping **about one place in four for stale items** (2 or 3 of 10, 5 of 20, none needed under 4), more when fresh items run short. Take the stale nodes in the order given, let a stale redo use one of those places now and then, and ask them as ordinary reviews mixed in among the fresh ones.
   - Hold back yesterday's repeats (method, Choosing reviews, No repeats from yesterday). Yesterday's slips are exempt: ask them all as the lettered parts of one quick question (method, Slips and fails).
   - If the learner says they need to relearn something, take it out of reviews at once (method, Relearn on request).
   - For `mixed`, interleave courses: never two items from the same module in a row when avoidable.
   - If fewer than `n` items are due, stale ones included, say how many (and how many are held from yesterday) and run only those. Do not pad with unseen material; that is what `teach` is for.
   - `due` never lists proofs: they are practised on the proof track (`teach <course> proofs`). If `VL proofs mixed` shows proofs due, say how many at the close.
   - **`grill`** (method, Concept grill): ignore due dates and the batch rules above. Run `VL grill <COURSE> --limit <n>` (default 15): nodes at `learning` or above, already weakest first and interleaved, each with `last_cue` and `held_as`. Concept questions only: no computations, no proofs.
   - **`which`** (method, Method drill): ignore due dates. Short stems; the learner names the method, its condition and the first line, no working. Then record and close as below.
   - **`slips`** (method, Slip Sheet): show the course's Slip Sheet and stop. No questions, no log line.
   - **`mock`** (method, Mock exam): ignore due dates and the batch rules above. Pose long exam-style questions from `Courses/<CODE>/<CODE> Mock Questions.md`, sat and marked as the method says instead of step 4, then record and close as below. No bank, or nothing unused that fits: say so in one line, offer `quiz <COURSE> mock build`, and stop, writing nothing. Only `mock build` writes questions, and it skips steps 4 to 6 except the log line.

4. **Ask** with **no course, module or topic labels**: not in the question, options or preamble. One item at a time, or, for a longer review the learner wants in one go, a numbered list of up to 10 answered in one block with a `?` on the unsure ones (method, Questions), marked together before the next.
   - Build each question from the node's note (for a card, its prompt and answer, checked against its source), dressed in a cue class per the method (Varying the cue): `learning` gets `lecture` or `notation`; from `secure` up, a class other than the item's `last_cue`, the recall dresses before `twin` before `combined`, with `reverse` and premise-break questions from the node's chain; a node with `teach_back: true` gets an ordinary question like any other, unless the method (Teach-back) allows one. Pitch it at the item's `held_as` line when there is one. Never ask for a proof to be written: for a theorem, at most its proof's key idea or chain in one line.
   - Adjust as you go: a clean pass moves that node one class further along next time, a pass that needed a hint holds, a miss moves it back. Multiple-choice distractors each name a wrong picture (method, Questions).
   - Mark per the method (Marking): the recall stage for `unseen` and `learning` nodes; from `secure` up, sort each miss and retest wrong-tool and misconception misses at the end.
   - A redo reworks the logged mistake with fresh numbers, and it is labelled "(generated)" in the log. A mirrored past-paper question is labelled "(past-paper style)" (method, Integrity).
   - Multiple choice as the method says (Questions): `AskUserQuestion` in a terminal, otherwise one option per line with bold letters. Precise statements are free response. Apply any course override in Teaching Style (for example, statements and methods only for a methods course).
   - A note's lecture diagram is shown only after the answer (method, Teaching rule 12).
   - For multi-step problems, the learner restates the problem from the stem first.
   - Never ask for confidence (method, Questions). Give the verdict, then name the node.
   - No teaching: on a wrong answer, point at the first broken line, give the correct statement in one or two lines, and move on. Offer `teach` for that node at the end, and name its unit's primer if it has one (`VL graph <COURSE>` gives the node's `unit`, `VL unit <COURSE> <unit>` its `primer`), rather than re-explaining.

5. **Record.**
   - Run `VL record "<node>" --result pass|fail|slip --cue <class>` after each item (`--confidence 2` only when it was marked `?`; `--repeat` or `--piece` as the method says, Slips and fails), and note its cue class beside the question in the session file.
   - At the close, append a Learner Model line for each node whose answers showed how the learner holds it (method, Logging). Silent: do not mention it in chat.
   - Append each mistake to `Courses/_learning/Error Log.md` in the method's format.
   - When a redo is answered correctly, append ` [redone:: YYYY-MM-DD]` to its Error Log line.

6. **Close.**
   - Write `Courses/_learning/sessions/YYYY-MM-DD <course|mixed> quiz.md` (`type: session`, the method's format, no plan diagram).
   - Update the course's Slip Sheet if a slip repeated or a wrong tool was used (method, Slip Sheet).
   - Run `VL roadmap all` (or the one course) to refresh the colours.
   - If Teaching Style says the learner uses phone reviews, run `VL anki push`.
   - Append a `quiz | <course|mixed>` entry to `_meta/log.md`.
   - Report in chat: the score, slips and fails named apart, notes that dropped a level, the fresh reviews still due, the stale count per course (`stale_by_course`) with any stale nodes missed today, everything on the relearn list (named for `teach <COURSE> relearn`), and the number of proofs due (`VL proofs mixed`).
