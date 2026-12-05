# Marquee — visual identity

A creator's year as civic poster theatre: a flat concrete-grey ground, oversized
regular-weight type set tight like signage, and opaque color chapters that interrupt the
grey when something important happens. It's deliberately not Spotify's look (no duotone
gradients, no blobs) and not the generic "calm editorial" AI style (no cream paper, no
serif-italic word swaps).

## Reference lock

Researched with Refero styles (Dec 2026). Primary direction: **THE1 Amsterdam, "civic
poster theatre"**. Secondary detail: **small monospaced markings** (Dylan Brouwer, Flying
Papers) used as frame counters and source captions.

- **Preserve:** concrete grey continuous ground (#d9d9d9) with poster-black type (#1f1f1f);
  four opaque accent stages used as full chapters and media backings; display type at
  weight 400 with −0.06em tracking and ~0.8–0.92 leading; huge ordinal numerals beside a
  narrow ruled note; color-backed media cards with captions *under* the image; a closing
  word sculpture with overlapping photo tiles; sharp rectangles, no shadows.
- **Borrowed:** monospaced uppercase markings (handle, `03 / 09` counter, source notes).
- **Role rules:** each accent means one thing everywhere: coral = the moment, pink = the
  work, green = the people, yellow = the proof (only cleared numbers). Ink/grey are the
  only neutrals; text on green is #f2f2f2 for contrast.
- **Motion (Short):** composition changes, not ornament. Text rises 48 px and fades in just
  after each cut (the reveal beat), a slow 3–5% push-in, panels slide left between color
  chapters, and media opens through a circular aperture (`circleopen`).
- **Reject:** cream/ivory paper, gradients between accents, rounded cards, drop shadows,
  bold display headlines (weight comes from size, not weight), centered manifesto layouts,
  emoji, stock icons.

## Tokens

| Token | Value | Role |
|---|---|---|
| grey | #d9d9d9 | ground |
| ink | #1f1f1f | text, rules |
| coral | #fa4d43 | the moment |
| pink | #f19ec8 | the work |
| green | #027b49 | the people (text #f2f2f2) |
| yellow | #fbb833 | the proof |
| Sans | Inter 400/500/800 (OFL), static TTFs | everything; 800 only for the closing sculpture |
| Mono | JetBrains Mono 400 (OFL) | markings only |

## Phone legibility

Carousel pages are 1080 px wide and show about 360 pt wide on a phone (×0.33):
essential text ≥ 36 px (~12 pt), body 40 px, markings ≥ 36 px too (people read the counter and source notes). Shorts fill the screen
(×0.44): essential text ≥ 44 px, body 50 px. Shorts keep text out of the bottom 420 px
and right 140 px (YouTube's own UI). `wrapped.py` measures all of this on every render.

## Decision ledger

| Decision | Source | Why |
|---|---|---|
| Grey ground, never white/cream | THE1 (don't: "turn grey into cream") | recognizable, avoids AI-editorial default |
| One color = one story role | THE1 "stable color per category" | viewers learn the code by frame 3; colors carry meaning |
| Regular-weight giant type | THE1 display recipe | scale is the emphasis; reads at thumbnail size |
| Numerals for chapters, not invented stats | THE1 "ordinal numerals, not invented statistics" | Wrapped pacing without fake data |
| Captions under media, on color backing | THE1 color-backed card | the work stays the hero |
| Mono markings | Dylan Brouwer / Flying Papers | adds a "reel" feel without decoration |
| Static fonts | PDF rendering test (variable fonts become Type 3) | crisp, searchable PDFs |
