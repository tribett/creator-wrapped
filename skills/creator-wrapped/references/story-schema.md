# story.json

One file per Wrapped project. `wrapped.py init` creates it, you fill it in, and every
render reads it and appends to `renders`. Paths are relative to the project folder (or
absolute). `STORY.md` is a human-readable mirror, rewritten on each render or by
`wrapped.py story PROJECT`.

```jsonc
{
  "schema": "wrapped/2", "kind": "creator",   // the shared format; older "creator-wrapped/1" files still work
  "year": 2026,
  "creator": {
    "name": "Theo Marsh", "handle": "@theothrows",
    "voice": "dry, encouraging, short sentences, says 'look'; never 'journey', 'passionate'",
    "voice_samples": ["Look, the first hundred mugs are for the bin. Make them anyway."]
  },
  "audience": { "who": "community studios, stockists", "remember": "he gets beginners onto the wheel" },
  "interview": [ { "q": "...", "a": "...", "unlocked": "Ines's first bowl" } ],

  "sources": [                       // every file/link/message the story may use
    { "id": "tut", "type": "clip", "path": "sources/centering.mp4",
      "title": "Centering clay in 5 minutes",   // a work's own title (numbers in titles are allowed on screen)
      "description": "February tutorial, one take", "label": "Tutorial · February",
      "clip_start": 2.0, "poster_time": 1.5, "focus": "50% 40%",   // optional: Short in-point, poster frame, crop focus
      "share_ok": true, "share_note": "" },
    { "id": "ines-email", "type": "quote", "description": "Ines's email, July", "share_ok": true }
  ],
  "claims": [                        // anything factual that appears on screen
    { "id": "views", "kind": "number", "text": "Centering clay in 5 minutes: 480K views", "source": "tut", "share_ok": true },
    { "id": "inesq", "kind": "quote", "text": "I threw my first bowl at 71. It's lopsided and I eat soup from it every night.", "source": "ines-email", "share_ok": true }
  ],
  "people": [                        // anyone named or shown
    { "name": "Ines", "share_ok": true },
    { "name": "Dana Pike", "share_ok": false, "alias": "my studio-mate" },
    { "name": "", "share_ok": false, "alias": "a viewer" }   // name never given: leave it empty
  ],

  "pitches": [ { "id": "A", "title": "...", "opening": "...", "featured": ["tut", "ines-bowl"], "for": "..." } ],
  "approved": { "pitch": "A", "title": "...", "opening": "...", "featured": ["..."], "ending": "...", "notes": "", "format": "carousel" },

  "outputs": {
    "carousel": { "slides": [ /* see formats.md */ ] },
    "short":    { "scenes": [ /* see formats.md */ ], "music": "generated", "music_bpm": 112 }  // or a licensed file path
  },
  "revisions": [ { "at": "2026-12-05", "request": "less corporate", "change": "rewrote slides 2,5 + caption in his phrasing" } ],
  "renders": [ /* appended by wrapped.py */ ]
}
```

## Rules the renderer enforces

- `share_ok` must be literally `true` for every source shown and every claim used. `false`,
  missing or `"pending"` blocks the render (use `--draft` for a watermarked preview).
- Any number on a slide (digits, `480K`, `40%`) must appear in a cleared claim listed on
  that slide (`claims: [...]`, or `claim` on quote slides), a source `title`, or the year.
  A chapter slide's own `number` is exempt.
- Quote slides must quote a cleared `kind: "quote"` claim word for word (trimming is fine).
- People with `share_ok` not `true` must not be named anywhere on screen or in `outputs/linkedin-caption.md`.
  The check matches the `name` field as a word, so put their real name there, never a role
  ("neighbor"); if you don't know it, leave `name` empty and the alias does the work.
- Copy that can't fit at phone-legible size fails the layout check with the slide number.
