# church-year-in-review — spec

Status: decided in a /grilling session on 2026-12-05 (24 answers from Michael; first-run decisions 25–28 at the end). Built and shipped in v1.2.0 (v1.2.1: name-matching fix; v1.2.2: setup guide corrected for Planning Center consent).
Target: built, gated and public this weekend (Dec 5–6, 2026).

## What it is

A second skill in this repo, `skills/church-year-in-review/`, published under the same MIT license.
Church staff run it in their own Claude. It reads the church's year from Planning Center and
produces three outputs:

1. **Sunday video**: 16:9 MP4, 60–90 s, with the generated royalty-free music bed and no voice.
   It reads fully with the sound off.
2. **Members-meeting slides**: 16:9 PDF.
3. **Social carousel**: PDF in the same format as creator-wrapped's carousel.

The outputs use type and the church's brand only. They contain **no photos** of people.

## Who it's for and how it pays

- **Runs it:** a church staffer (comms, admin or a tech volunteer) in their own Claude. Michael is on call.
- **Business model:** the skill is free. The paid part is consulting: setup help, a version in
  the church's branding, or a done-for-you year. The README and setup help carry one line:
  "Want help running this for your church? tribett.dev/churches". The outputs never credit Michael.
- **Later:** the numbers format stays portable, so a hosted "Year in Review" can become a
  FlockConnect feature. FlockConnect already has a Planning Center OAuth integration and
  attendance tables. Nothing is built in FlockConnect now.

## Shared data layer

- One **shared numbers format** (totals, claims and their sources). Both skills write it, and the
  renderers and validator read it. It extends today's `story.json` (`creator-wrapped/1`).
- creator-wrapped moves onto the shared format with **no new features**. YouTube and LinkedIn
  stay **export-only**, so there is no live analytics and no Google OAuth.
- The renderers in `skills/creator-wrapped/scripts/wrapped.py` (Chrome HTML→PDF, ffmpeg, music
  generation) gain 16:9 slide and video sizes. A new `--format` or skill flag chooses the
  church outputs. The exact layout of the shared code is decided at implementation.

## Planning Center access

- Through Planning Center's **official MCP server** (`https://mcp.planningcenteronline.com/mcp`).
  Staff connect it in Claude themselves. There is no PAT and no OAuth app of ours.
- **Setup checklist** (in the skill, shown before the first run):
  - Connect only People, Services, Groups, Check-Ins and Registrations.
    Tick Giving only if leadership has opted in.
  - Leave People's **Write access** option off, and also block the two write tools in the
    client where it allows it (`people_notes_create`, `people_form_submissions_create`).
    Corrected in v1.2.2: the old wording named write scopes (`mcp:people:write`,
    `mcp:services:write`) that Planning Center doesn't show (see "First real run" below).
  - Turn off model training in the church's Claude account (Planning Center recommends it).
  - Tell the staffer that the MCP sees what *their* Planning Center login can see.
- **Fetch rule:** Claude is told to use event-level totals (headcounts, plan counts, sign-up
  counts, group event attendance counts) and **not to pull lists of people**.
- Accepted limitation: the MCP returns rows to Claude, so raw records can pass through the
  model. Privacy rests on the setup checklist, the fetch rule and the output gate (below).

## Numbers in v1

| Area | Numbers |
|---|---|
| Services | services planned, songs sung, volunteer serving slots filled (counted, never named) |
| Check-Ins | headcounts and check-ins by event (adults, kids, students), busiest Sunday |
| Groups | active groups, group gatherings, group attendance |
| Registrations | event sign-ups (VBS, camps, classes) |
| People | new profiles, new members, baptisms if tracked |
| Giving (opt-in only) | totals and trends, e.g. total given, giving households, first-time and recurring givers |
| Comparison | every number compared with 2025 over the same date range |

**Date range:** Jan 1 to the run date by default, and staff can set a custom range (e.g. a
ministry year). The exact range is printed small on every output, e.g. "Jan 1 – Dec 14, 2026".
2025 is compared over the same days. If an area has no 2025 data, it is shown without a comparison.

## Privacy rules (the validator enforces them as a hard gate)

Nothing renders (except a watermarked `--draft`) if any of these fail:

1. **Children:** totals only. A child's name, face, age or grade never appears.
   Any count under 10 shows as "<10", so small groups can't identify a child.
2. **Giving:** blocked unless `story.json` records a leadership opt-in (who, role, date).
   With the opt-in, totals and trends are allowed. **Per-person amounts are never allowed.**
3. **Named adults:** allowed once the pastor signs off on the final outputs. That sign-off
   counts as consent for every adult named. The sign-off (who, date, which outputs) is
   recorded in `story.json`. Without it, no adult name renders.
4. **Numbers trace to claims:** the existing creator-wrapped rule. Every number on screen
   must match a claim with a Planning Center source.
5. **No photos of people:** photo slots are not offered in church outputs.

## Words

- Claude **drafts all text** (captions, headings, transitions, thanks and vision lines).
- The pastor approves the final outputs before anything renders without `--draft`.
- Accepted inconsistency: tribett.dev publicly says "AI never writes a pastor's content".
  Michael chose to leave that rule unchanged (Q12).

## Branding

Claude reads the logo and colors from the church's website and renders a sample slide, and
staff confirm it or swap in their own files. If neither works, a clean neutral theme with the
church name set as text is used.

## Testing and release

- **Test data:** FlockConnect's existing dev Planning Center org only. No real church data in
  v1. The first real church run comes after release.
- **Check first, once connected:** (a) whether the MCP can return counts without listing every
  person, which decides how much of the fetch rule is enforced by the tool and how much rests
  on instructions; (b) whether the dev org has enough 2025–2026 history.
- **Gate before going public:**
  - evals with church fixtures (with skill vs baseline), including privacy traps: a child's
    name, a group under 10, giving without opt-in, a named adult without pastor sign-off,
    an unsourced number
  - `claude plugin validate .`, gitleaks and a Codex review
  - Michael watches the 16:9 video on a big screen and the carousel on his phone
  - push and release only after his OK
- **Release:** bump `.claude-plugin/plugin.json`, attach the skill zip, and install with
  `npx skills add tribett/creator-wrapped --skill church-year-in-review`.

## Out of scope for v1

Live YouTube or LinkedIn analytics, PATs or an OAuth app of our own, photos, voiceover,
FlockConnect integration, and real church data.

## Decision log (2026-12-05)

| # | Decision | Michael's answer |
|---|---|---|
| 1 | Who runs it | Church staff, Michael on call |
| 2 | Business model | Free skill + paid consulting now; FlockConnect later |
| 3 | Packaging | One repo, two skills |
| 4 | YouTube login | Stay export-only (live analytics dropped) |
| 5 | Planning Center access | Official MCP |
| 6 | Creator side | Shared numbers format only |
| 7 | Deadline | This weekend |
| 8 | v1 outputs | All three |
| 9 | Guardrails | Setup checklist + fetch rules + output gate |
| 10 | Minors | Totals only, never individuals, "<10" threshold |
| 11 | Words | Claude drafts, pastor approves |
| 12 | Published rule | Claude drafts everything, tribett.dev rule unchanged |
| 13 | Test data | Test org only |
| 14 | Test org | FlockConnect's existing dev org |
| 15 | Giving | With opt-in: totals and broader trends |
| 16 | Consent for named adults | Pastor's approval covers it |
| 17 | Visuals | Type + church brand, no photos |
| 18 | Name | church-year-in-review |
| 19 | Release gate | Full gate + Michael's screen check |
| 20 | Numbers | Services, Check-Ins, Groups & Registrations, People growth + 2025 comparison |
| 21 | Consulting link | README only |
| 22 | Branding | Read from the church's site, staff confirm |
| 23 | Video | 60–90 s, music, no voice |
| 24 | Date range | Jan 1 to the run date, custom range allowed |

Answers 4, 5, 11, 12, 15 and 16 went against the recommendation offered. They are recorded
as Michael's decisions and are not to be reopened without him.

## First real run (decided 2026-12-05, second /grilling session)

| # | Decision | Michael's answer |
|---|---|---|
| 25 | Which church gets the first real run | **None this season.** It's a free tool that churches run themselves; not a paid engagement. Connection, consent and sign-off questions fall away with it. |
| 26 | Confirm read-only access | Claude checked the dev org (changed nothing) |
| 27 | Lock the connection down | Block the two write tools in Claude Code (done). Michael chose NOT to reconnect or change his dev-org Planning Center connection; it keeps all 8 products. |
| 28 | Fix the setup guide | v1.2.2 patch |

**What the check found (2026-12-05):** the dev-org "Planning Center MCP" connection (made Oct 30,
2026) had 8 products: People, Services, Check-Ins, Giving, Groups, Calendar, Registrations,
Publishing. Neither the Integrations page nor Planning Center's connection email shows whether
People's Write access was granted. Planning Center's changelog (June 23, 2026) says the consent
screen is a product picker plus a separate "Write access" option for People that enables the
two write tools; the default is not stated. So the lock is two-part: leave Write access off at
consent, and block the two tools in the client (Claude Code `permissions.deny`, Codex
`disabled_tools`, claude.ai Team/Enterprise owners set them to Blocked). Claude Code's deny rule
is in place on Michael's Mac; his dev-org connection is left as it is, by his choice.
