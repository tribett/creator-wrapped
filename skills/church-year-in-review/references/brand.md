# Brand: logo and colors

1. Fetch the church's website (`church.website`). Find the logo: an `<img>` or inline
   `<svg>` in the header (or `apple-touch-icon`). Never use `og:image` or any photo: those are
   often pictures of people. Prefer SVG, else the largest PNG. Look at the file before using it:
   it must be the logo itself, with no people in it. Save it to `sources/logo.svg|png` and register it:
   `{"id": "logo", "type": "logo", "path": "sources/logo.svg", "description": "Church logo", "share_ok": true}`,
   then `"brand": {"logo": "logo"}`.
   A logo made for dark backgrounds (white text) won't show on a light ground: choose
   the dark version, or ask for one.
2. Read the site's main colors (CSS custom properties, header/background, buttons).
   Map them to the six roles in `brand.colors` (hex only, `#rrggbb`):

   | key | what it is | usually |
   |---|---|---|
   | `ground` | the page background of most frames | the site's light neutral |
   | `ink` | text and rules | the site's darkest color |
   | `moment` | openings, turning points (coral in Marquee) | the strongest accent |
   | `work` | ministries, the work (pink) | a soft secondary |
   | `people` | people, volunteers, groups (green) | a deep secondary |
   | `proof` | number panels (yellow) | a bright accent |

   Missing keys fall back to Marquee's palette. Every background must reach 4.5:1
   contrast with ink or white; the validator names any that don't.
3. Fonts: the outputs always use the bundled Inter (licensed for this). Don't fetch web fonts.
4. Render the slides with `--draft`, show the cover and one number slide, and ask
   "Does this look like us?" Record `"confirmed": true` only after a yes.
   If nothing usable is on the site, ask for a logo file, or leave `logo` null and use
   the default palette: the church name is set as text.
