# Formats

## Contents
1. Pacing: how a Wrapped reveals
2. Frame types (shared by carousel and Short)
3. LinkedIn carousel + caption
4. YouTube Short
5. YouTube creator-led video: script + shot list

## 1. Pacing

A Wrapped works because each frame holds **one** idea and the next frame pays it off.
Use **setup → reveal** pairs: a statement frame that raises a question ("I thought my
year was mostly cracked mugs.") followed by the frame that answers it (the photo a
viewer sent of her first bowl). Order of a typical story:

1. **Cover**: year + title in the creator's voice (+ up to 3 images of featured work)
2. **Setup**: what they thought the year was, or the awkward start
3. **The meaningful detail**: the reveal, usually media or a quote
4. **Chapters**: 2–3 pieces of featured work, one per frame, each with its moment
5. **Proof** (optional): one cleared number, only if it serves the story
6. **Index** (optional): the featured work as a list
7. **Closing**: a one-word sculpture + a line for the audience (a question or invitation)

Carousels: 7–10 frames (the checker wants 6–12). Shorts: 6–9 scenes, 20–45 seconds.
Words per frame: aim for ≤ 15 on screen; the renderer will stop you if copy can't stay legible.

## 2. Frame types

Each frame is an object in `slides` (carousel) or `scenes` (Short). Common fields:
`type`, `kicker` (replaces the handle in the top-left marking), `claims` (ids of cleared
claims whose numbers appear), `stage` (override background: grey|coral|pink|green|yellow|ink)
or `role` (moment|work|people|proof, which picks the role color). Short-only: `duration`
(seconds, default from word count), `transition` (fade|slideleft|circleopen|wipeleft|…
any ffmpeg xfade name), `reveal_delay`.

| type | fields | looks like |
|---|---|---|
| `cover` | `headline`, `body?`, `images?` (≤3 source ids), `figure?` (defaults to year) | giant year, title, strip of color-backed photos |
| `statement` | `headline`, `body?` | big sentence on grey, small aside low right (the setup frame) |
| `media` | `headline`, `media` (source id: image or video poster), `caption_mark?`, `caption?`, `card?` (color) | headline, photo on a color backing, caption under it |
| `chapter` | `number`, `headline`, `label`, `body?` | color panel, huge ordinal numeral, low ruled note |
| `quote` | `quote`, `claim` (quote claim id), `attribution`, `context?` | green panel, the quote large |
| `number` | `figure` ("480K"), `headline` (what it means), `source_note`, `claims` | yellow panel, giant figure |
| `index` | `headline`, `items: [{title, meta, role?}]` (≤5) | ruled list with role-color dots |
| `closing` | `word` (one short word), `headline` (question/invitation), `images?` (≤3), `signoff?` | huge word sculpture with photo tiles |
| `clip` (Short only) | `media` (video source id), `headline`, `caption_mark?`, `clip_start?`, `keep_audio?`, `panel?` (color) | full-bleed video, caption panel in the safe zone |

Leading with a photo: the cover's images are a strip of up to 3 tiles. When the creator
wants one photo to *be* the cover, make page 1 a `media` slide with `"kicker": "2026"` (or
the year) and the title as its `headline`.

Names with digits (a course called "101", a product "v2"): put the name in a source's
`title`; numbers in source titles are allowed on screen without a claim.

Example carousel plan (abridged):

```json
"carousel": { "slides": [
  {"type": "cover", "headline": "The year my viewers got on the wheel", "images": ["ines-bowl", "studio", "tut"]},
  {"type": "statement", "headline": "I thought my year was mostly cracked mugs.", "body": "Then a retired art teacher emailed me a photo."},
  {"type": "media", "headline": "Ines threw her first bowl on her late husband's wheel.", "media": "ines-bowl", "caption_mark": "Photo: Ines · July"},
  {"type": "quote", "quote": "I threw my first bowl at 71. It's lopsided and I eat soup from it every night.", "claim": "inesq", "attribution": "Ines, viewer"},
  {"type": "chapter", "number": 1, "headline": "The wobbly one", "label": "Centering in 5 minutes, February", "body": "Shot in one take. It became my biggest video.", "claims": ["views"]},
  {"type": "closing", "word": "Throw", "images": ["ines-bowl"], "headline": "What did you make this year that someone else made too?"}
]}
```

## 3. LinkedIn carousel + caption

- Output: `outputs/linkedin-carousel-vN.pdf`, 1080×1350 (4:5) pages, fonts embedded,
  real text. LinkedIn shows the first page in the feed, so the cover must hook on its own.
- Upload as a **document post** (the creator does this). Suggest a document title that
  matches the cover headline.
- Caption → `outputs/linkedin-caption.md`:
  - Line 1: the hook in their words, ≤ 210 characters (it's all people see before "see more").
  - 3–6 short paragraphs telling the story behind the slides: the detail, the turn, the thanks.
  - Close with a question to their audience.
  - 0–3 hashtags, no emoji walls, none of the words they said they hate.
  - Name only cleared people; tag nobody without the creator's say-so.

## 4. YouTube Short

- Output: `outputs/youtube-short-vN.mp4`: 1080×1920, H.264/AAC, 30 fps, faststart, 10–60 s.
- Use their **clips** wherever you have them (`clip` scenes); stills and typography fill the rest.
- The text overlays *are* the captions; keep them inside the Shorts safe zone (the
  renderer enforces it: no essential text in the bottom ~420 px or right ~140 px).
- Audio: clip audio is muted unless `keep_audio: true`. Set `outputs.short.music`:
  - `"generated"` (default when they have no track): an original bed the renderer composes
    from scratch (beat, bass, chords; tempo and key vary by creator). It can't be
    copyright-claimed, scene lengths snap to the beat so every cut lands on it, it dips
    ~10 dB under clips with `keep_audio`, and it's normalized to Shorts loudness (−15 LUFS).
    Optional `music_bpm` (70–160) to set the tempo.
  - a path to a track the creator owns or licensed, e.g. one from the YouTube Audio Library
    (free in YouTube Studio; if the track asks for attribution, put it in the description).
  - omitted: silent apart from kept clip audio.
  At handoff, tell them they can also lower this audio and add a song in the YouTube app
  when uploading. YouTube clears those licenses, and popular sounds can help reach.
- Rhythm: 2.5–4 s per scene, a slower beat on the reveal, a 0.45 s transition. Slide
  transitions between color chapters, circle-open into media (the "aperture").

## 5. YouTube creator-led video: script + shot list

Write `outputs/youtube-script.md` when the creator wants to record themselves (a longer
video or a talking-head Short). Template:

```markdown
# <Title> — creator-led Wrapped (<target length>)

**Story in one line:** ...
**For:** ... **They should remember:** ...

## Cold open (0:00–0:10)
SAY: "<line in their voice>"
SHOW: <their clip/still, source id> · ON-SCREEN TEXT: "<≤6 words>"

## Beat 1 — <moment> (0:10–0:40)
SAY: ...
SHOW: ...
B-ROLL TO GRAB: <what to film if they don't have it>

... (3–5 beats, following the approved story)

## Close (last 10 s)
SAY: "<the line for their audience>"
SHOW: ...

## Shot list
| # | Shot | Source / to film | Framing | Length | Notes |
|---|---|---|---|---|---|
| 1 | Talking head, cold open | to film | vertical, eye level, window light | 8s | one take, keep the stumble |
| 2 | First tutorial take 2 | tut (00:02–00:06) | crop to 9:16 | 4s | the mic-off moment |

## Cleared to use
<names, quotes, numbers, clips and their share status from story.json>
```

Lines marked SAY are suggestions in their voice. Tell them to rephrase anything that
doesn't sound like them.
