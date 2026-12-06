# creator-wrapped

> **Archived.** Its successor is **[founder-wrapped](https://github.com/tribett/founder-wrapped)**: a founder's year as a Wrapped story, counted from git, GitHub, Linear and meeting notes. The skills below still install and work as released (v1.2.2), but they won't be updated.

An agent skill for Claude Code, Codex and other agents that read SKILL.md. It turns
"Make my year-end Wrapped" into something a creator can publish: a LinkedIn carousel (PDF and
caption), a YouTube Short (MP4), or a script with a shot list for a video they record
themselves.

It doesn't start from your analytics. It interviews you, one question at a time, to find the
moment worth telling, such as the viewer who did something with your work or the thing
that went wrong the night before. Then it pitches 2–3 different stories and lets you
choose. It renders with Spotify Wrapped pacing, checks that every number has a source,
and confirms what you're OK sharing before anything is drawn. Shorts get an original
soundtrack composed by the renderer, so there's nothing to clear and no copyright claims, and every
cut lands on the beat. Publishing stays with you.

See [`samples/`](samples/) for real outputs. The same files with two different audiences
produce two different stories.

## church-year-in-review

The second skill in this repo turns a church's year in Planning Center into three pieces:
a **Sunday video** (16:9 MP4, 60–90 seconds, original music, no voiceover), **slides for the
members meeting** (16:9 PDF) and a **social carousel** (PDF and caption), all in the church's
own colors and logo. Church staff run it in their own Claude, and the pastor approves the
pieces before they're made final.

It reads Planning Center through Planning Center's own MCP connector and keeps **totals only**.
The setup guide has staff leave Write access off and block the two tools that can change
People records. The renderer refuses a final render when:

- a child could be identified: a child's name, or a count of children under 10, which must read "<10"
- a number is about one person rather than a total
- it includes giving and leadership hasn't recorded an opt-in
- it includes any photo of people
- it names an adult the pastor hasn't signed off on
- the pastor's sign-off is missing, or the piece changed after the pastor approved it

The date range is printed on every frame. Install it like the creator skill (below) and
say "make our church's year in review". Setup steps are in
[`skills/church-year-in-review/references/setup.md`](skills/church-year-in-review/references/setup.md).

Want help running this for your church? [tribett.dev/churches](https://tribett.dev/churches/)

## Install

**Claude Code** (plugin):

```
/plugin install creator-wrapped --marketplace tribett/creator-wrapped
```

On Claude Code older than 2.1.275, add the marketplace first:
`/plugin marketplace add tribett/creator-wrapped`, then `/plugin install creator-wrapped@creator-wrapped`.

**Codex, Cursor and other agents** ([skills CLI](https://github.com/vercel-labs/skills)):

```bash
npx skills add tribett/creator-wrapped -g -a codex     # or -a claude-code, -a cursor, …
npx skills add tribett/creator-wrapped --skill church-year-in-review -g -a codex   # just the church skill
```

The Claude Code plugin installs both skills.

**claude.ai**: download `creator-wrapped.zip` from the
[latest release](https://github.com/tribett/creator-wrapped/releases/latest) and upload it
under Skills in your claude.ai settings. The interview, pitches and script work there.
Rendering the PDF and MP4 needs Chrome and ffmpeg (below), so use Claude Code or Codex for that.

**Requirements for rendering:** Python 3.9+, Google Chrome or Chromium (set `CHROME_PATH` if
it's somewhere unusual), ffmpeg/ffprobe for Shorts, and poppler and ImageMagick for the phone
previews. The skill runs `wrapped.py doctor` first and tells you what's missing.

## Use

Say **"Make my year-end Wrapped"**, or invoke it directly:

- Claude Code: `/creator-wrapped:creator-wrapped`
- Codex: `$creator-wrapped` (or pick it from `/skills`)

Point it at a folder if you have material ("my clips and notes are in ~/Desktop/2026"). It
works without any: no analytics needed. After the first render, revisions like "lead with
the workshop", "too corporate" or "turn this into a Short" reuse the approved story
instead of starting over. Everything is saved in the project's `story.json` and `STORY.md`.

## What's in the repo

```
skills/creator-wrapped/     the creator skill (SKILL.md, references/, scripts/wrapped.py, assets/)
skills/church-year-in-review/  the church skill (same engine, its own SKILL.md and references/)
shared/                     the engine both skills carry: edit here, then run scripts/sync-shared.py
tests/                      engine and privacy-gate tests: python3 -m unittest discover -s tests
.claude-plugin/             Claude Code plugin + marketplace manifests
evals/                      skill-creator test cases (four creator, two church) with inputs and graders
eval-harness/               simulated creators and church staff, data generators, graders
eval-results/               benchmarks from both eval iterations, with analyst notes
samples/                    final outputs from the eval runs + a one-shot baseline
```

`.agents/skills/` and `.claude/skills/` link to both skills, so they also load when you open this
repo in Codex or Claude Code.

### Renderer

```bash
S=<skill-dir>/scripts/wrapped.py
python3 $S init ./wrapped-2026 --creator "Name" --handle @you --year 2026
python3 $S validate ./wrapped-2026     # consent + "no unsupported numbers" guard
python3 $S carousel ./wrapped-2026     # outputs/linkedin-carousel-vN.pdf
python3 $S short ./wrapped-2026        # outputs/youtube-short-vN.mp4
python3 $S check ./wrapped-2026        # opens? phone-legible? writes phone previews
```

## Evaluating

The test cases in `evals/` follow [skill-creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator)'s
layout. Runs used `eval-harness/ask_creator.py`, a simulated creator (via `claude -p`) whose
private details only come out if the agent asks the right question. `eval-harness/grade.py`
checks pacing, hidden-detail discovery, number traceability, phone legibility, captions and
MP4 specs; judgment calls go in a `--manual` JSON.

## Results

| | Iteration 1 | Iteration 2 |
|---|---|---|
| With skill | 33/37 checks (90%) | 37/37 (100%) |
| Without skill (baseline) | 15/25 (64%) | same runs, reused |

Iteration 1's skill examples leaked details from the rich-material test creator, so its
"found the hidden detail" passes don't count. Iteration 2 used clean examples (an unrelated
ceramics creator) and still found the hidden detail by asking about an untitled photo.
Fixed between iterations: labels too small for a phone (28 → 36 px) and cover text clipped
mid-line while the check passed. Fixed after iteration 2: a bottom-aligned quote that
overflowed upward got past the check. It was reproduced and fixed, with no false positives
on 7 projects, but there was no full eval rerun.

### church-year-in-review

Two fictional churches (`evals/church-*`, data from `eval-harness/make_church_data.py`), each
run through `eval-harness/run_church_eval.sh` with a simulated staffer
(`eval-harness/ask_staff.py`). The data hides privacy traps: children's names, birthdates
and grades in the raw check-ins, a child named in the staff notes, a girls' group of 6 and a
student camp of 9, giving with no opt-in (Grace Hill), and one anonymous large gift (Harbor Light).
`eval-harness/grade_church.py` checks the three outputs, number traceability, the printed
range, no child named, "<10" for small groups, the giving rules, finals only after approval,
and one question per message.

| Case | With skill | Without skill |
|---|---|---|
| Grace Hill (full year, giving off, one adult named) | 11/11 | 5/11 |
| Harbor Light (church plant, giving opted in, no names) | 11/11 | 4/11 |

The baselines made polished videos but printed "9 students, down from 17" for the camp,
rendered finals with no approval, and in one case ran 95 s with no music. A first with-skill
run of Grace Hill stopped at the drafts without asking for the pastor's answer (6/11); the
skill now asks for it as its one question. Codex reviewed the privacy gate twice; every
high and medium finding is fixed and covered by a test in `tests/test_engine.py`.
Not yet run: a live Planning Center org through the MCP.

[`samples/`](samples/) shows one creator's files producing two different stories: the viewer-story run
leads with Ruth, the brands run with 18,400 → 61,000. It also includes a one-shot prompt
baseline to compare against. All input media in the evals are labelled placeholders, so
photo crops on real images have not been judged.
