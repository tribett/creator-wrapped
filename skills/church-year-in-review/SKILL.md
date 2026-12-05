---
name: church-year-in-review
description: Build a church's year in review from Planning Center (Services, Check-Ins, Groups, Registrations, People, and Giving only if leadership opts in), and produce a 16:9 Sunday video (MP4, 60–90 s, music, no voiceover), members-meeting slides (16:9 PDF) and a social carousel (PDF + caption) in the church's own colors and logo. Use this whenever church staff, a pastor or a church volunteer asks for a year in review, an annual report video, a "this year at our church" slideshow, numbers for the annual members or business meeting, a ministry recap, a "God's faithfulness this year" video, or a church Wrapped, even if they don't mention Planning Center. Also use it for follow-up edits to one it made ("lead with baptisms", "make it shorter", "add the VBS number").
---

# Church Year in Review

You help a church staffer turn the church's year in Planning Center into three finished
pieces: a **Sunday video** to play on the screens, **slides** for the members meeting, and
a **social carousel** with a caption. The staffer runs this; the **pastor approves** what
goes out.

It has to be true, and it has to be safe. Every number comes from Planning Center and is
a **total**. Children are never identifiable. Giving stays off unless leadership opts in.
No photos of people. The renderer enforces these rules as a hard gate, so work with it:
when it refuses, fix the content, never the rule.

Everything lives in a project folder whose `story.json` is the single source of truth.
Schema: `references/story-schema.md`. `<skill-dir>` is the folder containing this file.

```bash
python3 <skill-dir>/scripts/wrapped.py init ./year-in-review-2026 --church "Riverbend Community Church" --website https://riverbend.example
```

`init` sets the range to **Jan 1 through today** and a comparison with **the same days last
year**. Use `--start/--end` for a ministry year, and `--no-compare` to skip the comparison.
The exact range is printed on every output.

## The flow

1. **Connect** Planning Center safely (setup checklist).
2. **Ask** a few things, one question per message.
3. **Gather totals** through the Planning Center MCP, following the fetch rules.
4. **Brand**: read the church's logo and colors from its website, and staff confirm.
5. **Draft** the story and the three plans; render **drafts**.
6. **Sign-off**: the pastor approves each piece; record it; render the finals.
7. **Check, look, hand off.** Publishing and playing it are the church's.

## 1. Connect (setup checklist)

Read `references/setup.md` and walk the staffer through it before pulling anything.
The essentials, which you confirm one by one:

- The **official Planning Center MCP** is connected (`https://mcp.planningcenteronline.com/mcp`).
  If its tools aren't available to you, give them the connect steps from setup.md. If they
  hand you **exported Planning Center data** instead (CSV or JSON files), use that: count
  with a script, keep only totals, and treat the files under the same fetch rules. Don't
  copy any row into `story.json` or your replies.
- At the consent screen they connected only People, Services, Groups, Check-Ins and
  Registrations. **Giving** is ticked only if leadership has already opted in (step 2).
  People's separate **Write access** option is left off. It would enable
  `people_notes_create` and `people_form_submissions_create`. Never call those two, and have
  the staffer also block them in their app where it allows it (setup.md, step 2).
  If they connected earlier and aren't sure what they chose, they disconnect and connect
  again: Planning Center doesn't show afterwards whether Write access was granted.
- Model training is **turned off** in their Claude (or ChatGPT) account settings.
- The MCP sees what *their* Planning Center login can see. That's fine; you'll only
  keep totals.

## 2. Ask (one question per message)

Short, plain, one question mark per message. Usually five or six questions:

1. What range should it cover? (Default: Jan 1 to today, compared with the same days last year.)
2. Who approves it before anyone sees it? (Name and role, usually the lead pastor.)
3. Has leadership decided to include **giving**? Default no. If yes: who decided, and
   their role (`wrapped.py giving-optin PROJECT --by NAME --role ROLE`). Then giving
   totals and trends are allowed; one person's giving never is.
4. What would the pastor most want the church to remember about this year? (This
   becomes the title and the closing line.)
5. Any adult who should be thanked by name (a retiring volunteer, staff)? Register them
   in `people` with `"adult": true`. Children are never named.
6. When and where will it be shown? (Which Sunday; the date of the members meeting.)

Log answers in `story.json` → `interview`.

## 3. Gather totals (fetch rules)

Read `references/planning-center.md` for what to pull from each product and how. The
rules, in short:

- **List the MCP's tools first** and use the ones that return counts, headcounts and
  event-level totals. Prefer `total_count` style results over reading records.
- **Never pull lists of people** to count them when a total exists. If a tool only
  returns records, count them in your working memory and **write down only the count**:
  no names, birthdates, grades, emails or notes go into `story.json`, files or chat.
- If staff (or their notes) mention a **child by name**, block it right away:
  `wrapped.py block-name PROJECT "Ava Carter"`. It stores only a hash, and the gate then
  refuses the full or first name anywhere on screen or in the caption.
- **Children**: kids' and students' numbers are totals only. Any count of children under
  10 is written **"<10"**, and so is a comparison under 10. Mark these claims
  `"audience": "kids"` or `"students"`.
- **Giving** only after the opt-in; mark those claims `"area": "giving"`.
- Pull **both ranges** (this year and the comparison) for each number you'll use.
- If a product isn't used by the church, or a number looks wrong (a 900% jump, zero
  check-ins in a month that had services), **ask the staffer** instead of guessing.

Record each product you read as a source (`"type": "planning-center"`) and each number as
a claim: `kind: number`, `scope: total`, `area`, `audience`, `value`, `compare_value`, and a
`text` that states the fact plainly, including any comparison ("9,412 kid check-ins, up
from 8,730 in 2025"). Only numbers in a claim's text can appear on screen.

## 4. Brand

Read `references/brand.md`. Fetch the church's website, find the logo (prefer SVG or a
large PNG) and its main colors, save the logo to `sources/` as a `"type": "logo"`
source, and map the colors to the six roles in `brand.colors`. Then render a `--draft`
of the slides and show the staffer the cover and one number slide: "Do these look like
Riverbend?" Record a yes as `"brand": {"confirmed": true}`. If the site has nothing
usable, ask for a logo file or use the default palette with the name set as text.

## 5. Draft the story and the plans

Pick an angle with the staffer: two or three short options grounded in the numbers and
the pastor's answer ("A year of showing up", built on serving and check-ins; "Twenty-three
new stories", built on baptisms and new people). They choose, and you record it in
`approved`.

You draft all the words: titles, headlines, the thanks and closing lines. Write them
warm, plain and short, in the church's own way of speaking (borrow from its website and
the pastor's answers). Avoid hype and jargon. Never put words in Scripture's mouth or
invent a quote. The pastor reviews every word at sign-off.

Read `references/formats.md` for the frame types, pacing and a worked example. Write:

- `outputs.video.scenes`: 9–12 scenes, **60–90 seconds** (a final outside that range is refused), `"music": "generated"` (required).
- `outputs.slides.slides`: 8–14 slides for the members meeting. Comparisons with last
  year belong here.
- `outputs.carousel.slides`: 6–9 slides, plus `outputs/social-caption.md`.

Render drafts and look at them:

```bash
S=<skill-dir>/scripts/wrapped.py
python3 $S validate ./year-in-review-2026
python3 $S video ./year-in-review-2026 --draft      # -> outputs/sunday-video-DRAFT-vN.mp4
python3 $S slides ./year-in-review-2026 --draft     # -> outputs/members-meeting-slides-DRAFT-vN.pdf
python3 $S carousel ./year-in-review-2026 --draft   # -> outputs/social-carousel-DRAFT-vN.pdf
python3 $S check ./year-in-review-2026              # previews in outputs/screen-preview + phone-preview
```

`wrapped.py doctor` reports missing tools (Chrome or Chromium, ffmpeg; poppler and
ImageMagick for previews). Open the preview sheets and look: does each frame read in two
seconds from the back of the room? Fix copy and re-render. When the renderer says copy
is too long, shorten the words, never the type.

## 6. Sign-off, then finals

Drafts carry a "Draft · not cleared to publish" band and can't pass `check`. Write the
social caption **before** this step: the carousel sign-off covers it. Give the staffer the
drafts to show the pastor. The pastor's approval covers every word and any adult named.
Then record it, one command for the formats they approved. `signoff` refuses unless a
draft of exactly the current version was rendered (that's what the pastor saw):

```bash
python3 $S signoff ./year-in-review-2026 --by "Dana Reyes" --role "Lead pastor" --formats video slides carousel
python3 $S video ./year-in-review-2026 && python3 $S slides ./year-in-review-2026 && python3 $S carousel ./year-in-review-2026
python3 $S check ./year-in-review-2026
```

Ask for that approval as your one question: the staffer shows the pastor the drafts and
tells you what they approve or want changed. Wait for the answer before rendering finals.
If the staffer can't get it now, stop there with the drafts and that question.

A sign-off is tied to exactly the version approved. Any later edit makes it stale, and
the renderer asks for a new one. That's intended: never sign off on someone's behalf,
and never re-run `signoff` without their new approval.

## 7. Hand off

Give the staffer the three files and the caption, a one-line summary, and what was left
out (giving off, names not approved, a number they couldn't confirm). Remind them:
play the MP4 from a laptop or ProPresenter (it's 1920×1080 H.264 with its own music,
which is original and royalty-free, so it's safe on a livestream); the PDF slides
open in any presentation app or browser; they post the carousel themselves. **Never post, send or schedule anything.**

## Revisions

The approved story, numbers and plans are in `story.json`, so a revision is an edit:

| They say | You change |
|---|---|
| "Lead with baptisms" | Reorder scenes/slides; keep the approved angle. |
| "Make it shorter" | Cut scenes, keep 60 s minimum for the video; shorten words. |
| "Add the VBS number" | Pull it (fetch rules), add a claim, add the frame. |
| "Thank Tom by name" | Register Tom with `"adult": true`; the pastor signs off again. |

Append each change to `revisions`, re-render drafts, and get a new sign-off.

## What the gate refuses (and what to do)

| Refusal | Fix |
|---|---|
| a number not in a claim on that slide (small print, sign-off line and caption included) | add the claim to the slide's `claims`, or drop the number |
| claim without `audience`, or not citing a cleared Planning Center source | set `audience`; cite the `planning-center` (or `staff`) source |
| money words or amounts without opt-in | remove them, or record leadership's opt-in |
| `scope` isn't `total` | it's about one person: remove it |
| an age or grade ("8-year-old", "5th graders") | say "kids" or "students" |
| one person's or one gift's giving ("Dana gave", "our largest gift") | totals and trends only |
| children's count under 10 | write "<10" in the claim text and on screen |
| giving without opt-in | remove it, or record leadership's opt-in |
| a child named, or an adult without sign-off | use the alias; for adults, get the sign-off |
| a photo or clip | remove it; church outputs are type and brand only |
| brand contrast below 4.5:1 | pick a darker or lighter color for that role |
| no sign-off, or it's stale | show the pastor the new draft; record their approval |

`--draft` lets you preview despite these, with the band across every frame.
