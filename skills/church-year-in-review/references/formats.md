# Formats

Three outputs from one approved story. Each frame holds **one** idea; the next frame pays
it off. Numbers sit on yellow (`proof`) or a role color; the words around them are short.

| Output | Command | File | Size | Length |
|---|---|---|---|---|
| Sunday video | `video` | `outputs/sunday-video-vN.mp4` | 1920×1080, H.264/AAC, music | 9–12 scenes, **60–90 s** |
| Members-meeting slides | `slides` | `outputs/members-meeting-slides-vN.pdf` | 16:9 pages | 8–14 slides |
| Social carousel | `carousel` | `outputs/social-carousel-vN.pdf` + `outputs/social-caption.md` | 1080×1350 (4:5) | 6–9 slides |

Drafts are named `…-DRAFT-vN` and carry a band across every frame.

## Pacing

1. **Cover**: the year and the title ("A year of showing up"), optional short line.
2. **Setup**: a statement that frames the year ("Every Sunday, someone got here first.").
3. **The numbers**: one per frame, most meaningful first (serving, kids, groups, baptisms).
4. **A moment**: the busiest Sunday, VBS week, a new campus (a `chapter` or `statement`).
5. **Closing**: one word (the next year, "Thanks", "Onward") and a line of thanks or invitation.

Video: let numbers breathe. Default scene lengths are 6.5–11 s and snap to the music's beat;
set `duration` (seconds) on a scene to hold it longer. Fewer than 9 scenes usually comes in
under 60 s, and `check` fails a video outside 57–93 s.

Slides: the meeting version can carry comparisons ("up from 8,730 in 2025") and an
`index` slide with the year at a glance. Speakers talk over slides, so keep them sparse.

Carousel: the cover must hook on its own in a feed. Shorter labels than the slides.

## Frame types

Common fields: `type`, `claims` (ids whose numbers appear on this frame), `kicker`
(replaces the logo/name in the top-left), `role` (moment | work | people | proof) or
`stage` (grey | coral | pink | green | yellow | ink) to pick the background. In church
projects those colors are the church's brand colors for each role. Video only: `duration`,
`transition` (fade, slideleft, circleopen, wipeleft, …), `reveal_delay`.

| type | fields | use for |
|---|---|---|
| `cover` | `headline`, `body?`, `figure?` (defaults to the year) | the opening frame |
| `statement` | `headline`, `body?` | a sentence that sets up or lands a moment |
| `number` | `figure` ("9,412"), `headline` (what it means), `source_note` ("Planning Center Check-Ins"), `claims` | one total, big |
| `chapter` | `number`, `headline`, `label`, `body?` | a named moment; the numeral is an ordinal, so use it for a short series (1, 2, 3) |
| `index` | `headline`, `items: [{title, meta, role?}]` (≤5), `claims` | the year at a glance (slides) |
| `quote` | `quote`, `claim` (a `kind: "quote"` claim), `attribution` | only words someone actually said or wrote, with the pastor's sign-off |
| `closing` | `word`, `headline`, `signoff?` | the last frame |

No `media` or `clip` frames, and no `images`: church outputs are type and brand only. The
logo is placed automatically on frames with the ground color.

## Worked example (video, abridged)

```json
"video": {"music": "generated", "scenes": [
  {"type": "cover", "headline": "A year of showing up", "body": "Thank you, Riverbend."},
  {"type": "statement", "headline": "Every Sunday, someone got here first.", "body": "Coffee on. Chairs out. Doors open."},
  {"type": "number", "figure": "2,318", "headline": "serving slots filled, up from 2,041 in 2025",
   "source_note": "Planning Center Services", "claims": ["serving"], "role": "proof"},
  {"type": "number", "figure": "9,412", "headline": "kid check-ins", "source_note": "Planning Center Check-Ins",
   "claims": ["kids"], "role": "work"},
  {"type": "statement", "headline": "Easter filled every seat: 1,206 people.", "claims": ["easter"], "role": "moment"},
  {"type": "number", "figure": "23", "headline": "baptisms. Twenty-three new stories.", "source_note": "Planning Center People",
   "claims": ["baptisms"], "role": "moment"},
  {"type": "closing", "word": "2027", "headline": "Thank you for showing up. Let's keep going.", "signoff": "Riverbend Community Church"}
]}
```

## Social caption (`outputs/social-caption.md`)

- Line 1: the hook, ≤ 210 characters.
- 2–4 short paragraphs: thanks first, then two or three numbers in words, then an invitation
  (a service time, the members meeting, "come see what 2027 holds").
- 0–3 hashtags. Name only adults the pastor approved. No children, no giving unless opted in.
