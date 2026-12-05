# story.json (church projects)

Shared format `wrapped/2`, the same file creator-wrapped uses, with `"kind": "church"`.
`wrapped.py init --church` creates it. Paths are relative to the project folder.

```jsonc
{
  "schema": "wrapped/2", "kind": "church", "year": 2026,
  "period": {"start": "2026-01-01", "end": "2026-12-05",
             "compare": {"start": "2025-01-01", "end": "2025-12-05"}},   // printed on every output
  "church": {"name": "Riverbend Community Church", "website": "https://…", "handle": ""},
  "brand": {"colors": {"ground": "#f3efe7", "ink": "#1d2a3a", "moment": "#b5452f",
                       "work": "#e8b4a0", "people": "#2f5d50", "proof": "#e9b949"},
            "logo": "logo", "confirmed": true},
  "privacy": {"giving_optin": null},          // or {"by": "…", "role": "…", "date": "YYYY-MM-DD"} via giving-optin
  "audience": {"who": "the congregation", "remember": "…"},
  "interview": [ {"q": "…", "a": "…"} ],
  "sources": [
    {"id": "logo", "type": "logo", "path": "sources/logo.svg", "description": "Church logo", "share_ok": true},
    {"id": "pc-checkins", "type": "planning-center", "description": "Check-Ins headcounts, both ranges", "share_ok": true}
  ],
  "claims": [
    {"id": "kids", "kind": "number", "scope": "total", "area": "check_ins", "audience": "kids",
     "source": "pc-checkins", "value": 9412, "compare_value": 8730,
     "text": "9,412 kid check-ins, up from 8,730 in 2025", "share_ok": true}
  ],
  "people": [ {"name": "Dana Reyes", "adult": true, "role": "lead pastor"} ],   // anyone named; children: never named
  "pitches": [ … ], "approved": {"title": "A year of showing up", "pitch": "A"},
  "outputs": {"video": {"music": "generated", "scenes": [ … ]}, "slides": {"slides": [ … ]}, "carousel": {"slides": [ … ]}},
  "signoff": [ {"by": "Dana Reyes", "role": "Lead pastor", "date": "2026-12-06", "formats": ["video"], "plan_hash": "…"} ],
  "revisions": [ … ], "renders": [ … ]            // renders are appended by wrapped.py
}
```

## Rules the renderer enforces (church)

- `period` start/end are real dates; the range is printed on every frame.
- Number claims have `scope: "total"` and cite a source. Only numbers in a claim listed on a
  frame (plus the years in the range, and next year) may appear on it.
- Claims about kids or students (`audience` kids/students or `minors: true`): any `value`
  or `compare_value` under 10 must read "<10" in the text and never show the exact number.
- `area: "giving"` needs `privacy.giving_optin` with by, role and date.
- Photos and clips are refused (`type` image/photo/clip/video, `media`, `images`). The logo
  (`type: "logo"`) is the only image.
- People are named only if `"adult": true` **and** the format has a current sign-off.
  Children (anyone not marked adult) are never named.
- Brand colors are hex; each background reaches 4.5:1 contrast with its text;
  `brand.confirmed` is true.
- Number claims set `audience` and cite a cleared source of type `planning-center` (or `staff`).
  A children's claim with a value under 10 may show no other number at all, so the small count
  can't be worked out from a comparison.
- Without a giving opt-in, no frame or caption may talk money (amounts, donations, tithes,
  "giving" next to a number).
- The video's music is `"generated"`, and a final runs 60–90 s.
- A final render needs a sign-off for that format whose `plan_hash` matches the current
  claims, people, brand, period, privacy, sources, year, approved story, that format's plan,
  the carousel caption and the logo file. `wrapped.py signoff` only records one for a version
  that was rendered as a `--draft`; never edit `signoff` by hand.
