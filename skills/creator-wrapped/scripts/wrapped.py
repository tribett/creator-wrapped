#!/usr/bin/env python3
"""creator-wrapped renderer. Python 3.9+ standard library only.

External tools: Google Chrome or Chromium (headless) for layout, ffmpeg/ffprobe for
video, pdfinfo/pdftoppm (poppler) and ImageMagick for checks (optional but recommended).

Commands (PROJECT is a folder holding story.json):
  init PROJECT [--creator NAME] [--handle @x] [--year 2026]   create a project skeleton
  validate PROJECT [--format carousel|short]                consent + claims guard
  carousel PROJECT [--draft] [--out FILE]                   render the LinkedIn PDF
  short PROJECT [--draft] [--out FILE]                      render the vertical MP4
  check PROJECT [FILE ...]                                  verify outputs, phone previews
  story PROJECT                                             rewrite STORY.md from story.json
  doctor                                                    report which tools are available
"""
import argparse, concurrent.futures as cf, datetime as dt, html, json, os, re, shutil
import subprocess, sys, tempfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS = SKILL_DIR / "assets"
ROLE_COLORS = {"moment": "coral", "work": "pink", "people": "green", "proof": "yellow"}
DEFAULT_STAGE = {"cover": "grey", "statement": "grey", "chapter": "coral", "media": "grey",
                 "quote": "green", "number": "yellow", "index": "grey", "closing": "grey",
                 "clip": "coral"}
SLIDE_TYPES = set(DEFAULT_STAGE)
# story.json is written from creators' files and chats, so it's untrusted input: every value that
# reaches HTML classes, CSS or an ffmpeg filtergraph must come from one of these fixed sets.
STAGES = {"grey", "coral", "pink", "yellow", "green", "ink"}
BG_COLORS = {"coral", "pink", "green", "yellow", "ink"}
XFADES = {"fade", "fadeblack", "fadewhite", "fadegrays", "dissolve", "distance", "radial", "pixelize",
          "wipeleft", "wiperight", "wipeup", "wipedown", "wipetl", "wipetr", "wipebl", "wipebr",
          "slideleft", "slideright", "slideup", "slidedown", "smoothleft", "smoothright", "smoothup", "smoothdown",
          "circlecrop", "rectcrop", "circleopen", "circleclose", "vertopen", "vertclose", "horzopen", "horzclose",
          "diagtl", "diagtr", "diagbl", "diagbr", "hlslice", "hrslice", "vuslice", "vdslice", "hblur",
          "squeezeh", "squeezev", "zoomin"}
FOCUS_RE = re.compile(r"^\d{1,3}(\.\d+)?% \d{1,3}(\.\d+)?%$")


def safe_focus(src):
    f = str(src.get("focus") or "")
    return f if FOCUS_RE.match(f) else "50% 40%"


def pick(value, allowed, default):
    """Render-time guard: anything outside the allowlist falls back to the default."""
    return value if value in allowed else default
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
# Phone legibility floors (px on the 1080-wide canvas). A 1080px slide shown ~360pt wide
# scales by ~0.33, so 36px essential text is ~12pt; a full-screen Short scales by ~0.44.
MIN_PX = {"carousel": {"essential": 36, "mark": 36}, "short": {"essential": 44, "mark": 36}}
SHORT_SAFE = {"left": 60, "top": 170, "right": 1080 - 140, "bottom": 1920 - 420}
FPS = 30
TRANSITION = 0.45


class WrappedError(Exception):
    pass


# ----------------------------------------------------------------------------- tools
def which_chrome():
    env = os.environ.get("CHROME_PATH")
    cands = [env] if env else []
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            cands.append(p)
    for c in cands:
        if c and Path(c).exists():
            return c
    raise WrappedError("No Chrome/Chromium found. Install Google Chrome or set CHROME_PATH.")


def need(tool):
    p = shutil.which(tool)
    if not p:
        raise WrappedError(f"'{tool}' not found on PATH. Install it (macOS: brew install {'poppler' if tool.startswith('pdf') else 'ffmpeg' if tool.startswith('ff') else 'imagemagick'}).")
    return p


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise WrappedError(f"command failed: {' '.join(map(str, cmd[:6]))} ...\n{r.stderr[-2000:]}")
    return r


def chrome(args, url, timeout=90):
    base = [which_chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--force-device-scale-factor=1",
            "--virtual-time-budget=4000", "--no-pdf-header-footer", "--mute-audio",
            f"--user-data-dir={tempfile.mkdtemp(prefix='cw-chrome-')}"]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        base.append("--no-sandbox")  # Chrome refuses to start its sandbox as root (containers, CI)
    r = subprocess.run(base + args + [url], capture_output=True, text=True, timeout=timeout)
    return r


# ----------------------------------------------------------------------------- story
def load_story(project):
    p = Path(project) / "story.json"
    if not p.exists():
        raise WrappedError(f"{p} not found. Run: wrapped.py init {project}")
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise WrappedError(f"story.json is not valid JSON: {e}")


def save_story(project, story):
    (Path(project) / "story.json").write_text(json.dumps(story, indent=2, ensure_ascii=False) + "\n")


def by_id(items):
    return {i["id"]: i for i in items or [] if "id" in i}


def resolve_path(project, src):
    p = Path(os.path.expanduser(src.get("path", "")))
    return p if p.is_absolute() else (Path(project) / p).resolve()


NUM_RE = re.compile(r"(?<![\w.])[$£€]?\d[\d,]*(?:\.\d+)?(?:%|k|K|m|M|x)?")


def number_tokens(text):
    out = set()
    for m in NUM_RE.finditer(text or ""):
        tok = re.sub(r"[$£€,%kKmMx]", "", m.group(0))
        if tok:
            out.add(tok.rstrip(".").lstrip("0") or "0")
    return out


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def slide_texts(s):
    keys = ("headline", "body", "label", "caption", "kicker", "attribution", "word", "number_label", "figure")
    texts = [str(s.get(k, "")) for k in keys if s.get(k)]
    for it in s.get("items", []) or []:
        texts += [str(it.get("title", "")), str(it.get("meta", ""))]
    if s.get("quote"):
        texts.append(str(s["quote"]))
    return texts


def validate(project, story, fmt, draft=False):
    """Return (errors, warnings). Errors block a non-draft render."""
    errors, warnings = [], []
    sources, claims = by_id(story.get("sources")), by_id(story.get("claims"))
    people = story.get("people", []) or []
    year = str(story.get("year", ""))
    spec = (story.get("outputs") or {}).get(fmt) or {}
    slides = spec.get("slides") or spec.get("scenes") or []
    if not story.get("approved", {}).get("pitch") and not story.get("approved", {}).get("title"):
        errors.append("No approved story yet: set approved.pitch/title after the creator chooses an angle.")
    if not slides:
        errors.append(f"outputs.{fmt} has no slides/scenes.")
    if fmt == "short":
        music, bpm = spec.get("music"), spec.get("music_bpm")
        if music and music != "generated" and not resolve_path(project, {"path": music}).exists():
            errors.append(f"outputs.short.music '{music}' not found. Use a file the creator owns or licensed, or \"generated\".")
        if bpm is not None and not (isinstance(bpm, (int, float)) and 70 <= bpm <= 160):
            errors.append("outputs.short.music_bpm must be a number from 70 to 160.")
    hidden_names = [p for p in people if p.get("share_ok") is not True]
    # a work's own title (e.g. "Centering clay in 5 minutes") is a fact from the material, not a claim
    title_numbers = set()
    for src in sources.values():
        title_numbers |= number_tokens(src.get("title", ""))
        if src.get("focus") and not FOCUS_RE.match(str(src["focus"])):
            errors.append(f"source '{src.get('id')}': focus must look like \"50% 40%\"")
    for i, s in enumerate(slides, 1):
        where = f"{fmt} #{i} ({s.get('type')})"
        t = s.get("type")
        if t not in SLIDE_TYPES:
            errors.append(f"{where}: unknown type '{t}'. Use one of {sorted(SLIDE_TYPES)}")
        for key, allowed in (("stage", STAGES), ("card", BG_COLORS), ("panel", BG_COLORS), ("transition", XFADES)):
            if s.get(key) is not None and s.get(key) not in allowed:
                errors.append(f"{where}: {key} '{s.get(key)}' isn't one of {sorted(allowed)}")
        if s.get("role") is not None and s.get("role") not in ROLE_COLORS:
            errors.append(f"{where}: role '{s.get('role')}' isn't one of {sorted(ROLE_COLORS)}")
        for it in s.get("items") or []:
            if it.get("color") is not None and it.get("color") not in BG_COLORS:
                errors.append(f"{where}: item color '{it.get('color')}' isn't one of {sorted(BG_COLORS)}")
        for key in ("duration", "reveal_delay", "clip_start"):
            if s.get(key) is not None:
                try:
                    float(s.get(key))
                except (TypeError, ValueError):
                    errors.append(f"{where}: {key} must be a number of seconds")
            continue
        if t == "clip" and fmt != "short":
            errors.append(f"{where}: clip scenes only exist in the Short; use a media slide with a poster frame.")
        refs = list(s.get("claims", []) or [])
        if s.get("claim"):
            refs.append(s["claim"])
        for cid in refs:
            c = claims.get(cid)
            if not c:
                errors.append(f"{where}: claim '{cid}' does not exist in story.claims")
            elif c.get("share_ok") is not True:
                errors.append(f"{where}: claim '{cid}' is not cleared to share (share_ok={c.get('share_ok')!r}). Ask the creator.")
            elif c.get("source") and c["source"] not in sources:
                errors.append(f"{where}: claim '{cid}' cites unknown source '{c['source']}'")
        media_ids = [s[k] for k in ("media",) if s.get(k)] + list(s.get("images", []) or [])
        for sid in media_ids:
            src = sources.get(sid)
            if not src:
                errors.append(f"{where}: media '{sid}' is not in story.sources")
                continue
            if src.get("share_ok") is not True:
                errors.append(f"{where}: source '{sid}' ({src.get('description', '')[:40]}) is not cleared to share.")
            if src.get("path") and not resolve_path(project, src).exists():
                errors.append(f"{where}: file for source '{sid}' not found: {src.get('path')}")
            elif not src.get("path"):
                warnings.append(f"{where}: source '{sid}' has no local file; a labelled placeholder will be drawn.")
        # numbers on screen must come from a cleared claim on the same slide
        allowed = {year.lstrip("0")} | title_numbers
        for cid in refs:
            if cid in claims:
                allowed |= number_tokens(claims[cid].get("text", ""))
        if t == "chapter" and s.get("number") is not None:
            allowed.add(str(int(s["number"])))
        for txt in slide_texts(s):
            for tok in number_tokens(txt) - allowed:
                errors.append(f"{where}: shows the number '{tok}' but no cleared claim on this slide contains it. Add the claim to 'claims' or remove the number.")
        if t == "number":
            if not refs:
                errors.append(f"{where}: number slides need a cleared claim (kind=number).")
        if t == "quote":
            c = claims.get(s.get("claim", ""))
            if not c or c.get("kind") != "quote":
                errors.append(f"{where}: quote slides need 'claim' pointing at a cleared claim of kind 'quote'.")
            elif norm(c.get("text")) != norm(s.get("quote")) and norm(s.get("quote")) not in norm(c.get("text")):
                errors.append(f"{where}: quote text differs from the cleared claim '{c['id']}'. Quote it exactly (trimming is fine).")
        joined = " ".join(slide_texts(s)).lower()
        for p in hidden_names:
            name = p.get("name", "")
            if name and re.search(r"\b" + re.escape(name.lower()) + r"\b", joined):
                errors.append(f"{where}: names '{name}', who is not cleared to be named (share_ok={p.get('share_ok')!r}). Use their alias: '{p.get('alias', 'a viewer')}'.")
    # caption guard (LinkedIn)
    if fmt == "carousel":
        cap = Path(project) / "outputs" / "linkedin-caption.md"
        if cap.exists():
            ctext = cap.read_text()
            for p in hidden_names:
                if p.get("name") and re.search(r"\b" + re.escape(p["name"].lower()) + r"\b", ctext.lower()):
                    errors.append(f"linkedin-caption.md names '{p['name']}', who is not cleared.")
    if draft:
        return [], errors + warnings
    return errors, warnings


# ----------------------------------------------------------------------------- html
def esc(s):
    return html.escape(str(s or ""))


def poster_frame(project, src_path, t=1.0):
    cache = Path(project) / ".cache"
    cache.mkdir(exist_ok=True)
    out = cache / (src_path.stem + f"-poster-{t:.1f}.jpg")
    if not out.exists():
        need("ffmpeg")
        run(["ffmpeg", "-y", "-ss", str(t), "-i", str(src_path), "-frames:v", "1", "-q:v", "2", str(out)])
    return out


def media_html(project, story, sid, cls="", color="pink", poster_t=1.0):
    src = by_id(story.get("sources")).get(sid, {})
    label = esc(src.get("label") or src.get("description", sid))[:80]
    inner = f'<div class="ph mark">{label}</div>'
    if src.get("path"):
        p = resolve_path(project, src)
        if p.suffix.lower() in VIDEO_EXT and p.exists():
            p = poster_frame(project, p, float(src.get("poster_time", poster_t)))
        if p.exists() and p.suffix.lower() in IMAGE_EXT | {".jpg"}:
            inner = f'<img src="{p.as_uri()}" alt="{label}" style="object-position:{safe_focus(src)}">'
    return f'<div class="card bg-{color} {cls}">{inner}</div>'


def fit(tag, cls, text, mx, mn, extra=""):
    return f'<{tag} class="t fit display {cls}" data-max="{mx}" data-min="{mn}" {extra}>{esc(text)}</{tag}>'


def marks(story, s, i, n, fmt):
    left = esc(s.get("kicker") or story.get("creator", {}).get("handle") or story.get("creator", {}).get("name", ""))
    return f'<header class="marks"><span class="t mark">{left}</span><span class="t mark">{i:02d} / {n:02d}</span></header>'


def slide_html(project, story, s, i, n, fmt):
    t = s["type"]
    stage = pick(s.get("stage") or ROLE_COLORS.get(s.get("role", ""), None), STAGES, DEFAULT_STAGE[t])
    short = fmt == "short"
    k = 1.25 if short else 1.0
    m = marks(story, s, i, n, fmt)
    year = esc(story.get("year", ""))
    if t == "cover":
        imgs = s.get("images", [])[:3]
        colors = ["pink", "green", "coral"]
        cards = "".join(media_html(project, story, sid, color=colors[j % 3]) for j, sid in enumerate(imgs))
        if not cards:
            cards = "".join(f'<div class="card bg-{c}"></div>' for c in colors)
        body = f'<p class="t body lede">{esc(s["body"])}</p>' if s.get("body") else ""
        inner = (f'{m}<div class="t year fitw nowrap" data-max="{int(420*k)}" data-min="200">{esc(s.get("figure") or year)}</div>'
                 f'{fit("h1", "headline", s.get("headline", ""), int(140*k), int(72*k))}{body}<div class="strip">{cards}</div>')
    elif t == "statement":
        body = f'<p class="t body lede">{esc(s["body"])}</p>' if s.get("body") else ""
        inner = f'{m}{fit("h2", "headline", s.get("headline", ""), int(150*k), int(72*k))}{body}'
    elif t == "chapter":
        num = int(s.get("number", i))
        inner = (f'{m}{fit("h2", "headline", s.get("headline", ""), int(150*k), int(64*k))}'
                 f'<div class="chapter-row"><div class="t numeral">{num:02d}</div><div class="stack"><div class="rule"></div>'
                 f'<div class="t label">{esc(s.get("label", ""))}</div>'
                 + (f'<p class="t body">{esc(s["body"])}</p>' if s.get("body") else "") + "</div></div>")
    elif t == "media":
        color = pick(s.get("card"), BG_COLORS, "pink")
        cap = (f'<figcaption><span class="t mark">{esc(s.get("caption_mark", ""))}</span>'
               + (f'<p class="t body">{esc(s["caption"])}</p>' if s.get("caption") else "") + "</figcaption>")
        inner = (f'{m}{fit("h2", "headline", s.get("headline", ""), int(104*k), int(56*k), "style=\"flex:0 1 auto;max-height:30%\"")}'
                 f'{media_html(project, story, s.get("media"), color=color)}{cap}')
    elif t == "quote":
        inner = (f'{m}<div class="t fit display quote-text" data-max="{int(128*k)}" data-min="{int(52*k)}"><span>“{esc(s.get("quote", ""))}”</span></div>'
                 f'<div class="who"><div class="rule"></div><div class="t label">{esc(s.get("attribution", ""))}</div>'
                 + (f'<span class="t mark">{esc(s["context"])}</span>' if s.get("context") else "") + "</div>")
    elif t == "number":
        inner = (f'{m}<div class="t figure fitw nowrap" data-max="{int(600*k)}" data-min="160">{esc(s.get("figure", ""))}</div>'
                 f'{fit("div", "numlabel", s.get("headline", ""), int(120*k), int(52*k))}'
                 f'<div class="src"><div class="rule"></div><p class="t mark" style="margin-top:14px">{esc(s.get("source_note", ""))}</p></div>')
    elif t == "index":
        rows = ""
        for it in (s.get("items") or [])[:5]:
            c = pick(ROLE_COLORS.get(it.get("role", "work"), it.get("color")), BG_COLORS, "pink")
            rows += (f'<div class="row"><span class="dot bg-{c}"></span><span class="t title">{esc(it.get("title", ""))}</span>'
                     f'<span class="t mark">{esc(it.get("meta", ""))}</span></div>')
        inner = f'{m}{fit("h2", "headline", s.get("headline", ""), int(110*k), int(60*k))}<div class="rows">{rows}</div>'
    elif t == "closing":
        tiles = "".join(media_html(project, story, sid, cls=f"tile t{j+1}", color=["coral", "pink", "green"][j % 3])
                        for j, sid in enumerate((s.get("images") or [])[:3]))
        inner = (f'{m}<div class="sculpture-wrap">{tiles}<div class="t word fitw nowrap" data-max="{int(400*k)}" data-min="150">{esc(s.get("word", ""))}</div></div>'
                 f'<div class="sign"><div class="rule"></div>{fit("p", "headline", s.get("headline", ""), int(76*k), int(48*k), "style=\"max-height:260px\"")}'
                 f'<span class="t mark">{esc(s.get("signoff") or story.get("creator", {}).get("handle", ""))}</span></div>')
    elif t == "clip":
        color = pick(s.get("panel") or ROLE_COLORS.get(s.get("role", ""), "coral"), BG_COLORS, "coral")
        txt_cls = "stage-green" if color == "green" else ""
        inner = (f'{m}<div class="panel bg-{color} {txt_cls}">{fit("h2", "headline", s.get("headline", ""), 104, 56, "style=\"max-height:520px\"")}'
                 + (f'<span class="t mark">{esc(s["caption_mark"])}</span>' if s.get("caption_mark") else "") + "</div>")
        stage = "grey"
        return f'<section class="frame clip" data-i="{i}" data-type="{t}">{inner}</section>'
    return f'<section class="frame {t} stage-{stage}" data-i="{i}" data-type="{t}">{inner}</section>'


FIT_JS = r"""
<script>
(function(){
  const q = new URLSearchParams(location.search);
  const layer = q.get('layer') || 'full', only = q.get('scene');
  document.body.classList.add('layer-' + layer);
  if (layer === 'fg') document.documentElement.style.background = 'transparent';
  if (only) document.querySelectorAll('.frame').forEach(f => { if (f.dataset.i !== only) f.style.display = 'none'; });
  function fitBox(el){ const mx=+el.dataset.max, mn=+el.dataset.min; let s=mx; el.style.fontSize=s+'px';
    while (s>mn && over(el)) { s-=2; el.style.fontSize=s+'px'; } }
  // .fit has 0.14em bottom padding for descenders; allow a little more glyph overhang, never a partial line
  function over(el){ const fs=parseFloat(getComputedStyle(el).fontSize);
    if (el.scrollHeight > el.clientHeight + 0.12*fs || el.scrollWidth > el.clientWidth + 2) return true;
    // bottom- or center-aligned text overflows upward, where scrollHeight can't see it: compare the text's own box
    const b = el.getBoundingClientRect(), rg = document.createRange(); rg.selectNodeContents(el);
    const t = rg.getBoundingClientRect(); if (!t.height) return false;
    return t.top < b.top - 0.2*fs || t.bottom > b.bottom + 0.2*fs; }
  function fitW(el){ const mx=+el.dataset.max, mn=+el.dataset.min; let s=mx; el.style.fontSize=s+'px';
    const w = el.parentElement.clientWidth - (parseFloat(getComputedStyle(el.parentElement).paddingLeft)||0) - (parseFloat(getComputedStyle(el.parentElement).paddingRight)||0);
    while (s>mn && el.scrollWidth > Math.min(el.clientWidth, w)+1) { s-=4; el.style.fontSize=s+'px'; } }
  function go(){
    document.querySelectorAll('.fitw').forEach(fitW);  // width-fitted giants first: they set the room left for the rest
    document.querySelectorAll('.fit').forEach(fitBox);
    const fmt = document.body.dataset.fmt, safe = JSON.parse(document.body.dataset.safe || 'null');
    const rep = [];
    document.querySelectorAll('.frame').forEach(f => {
      if (f.style.display === 'none') return;
      const fr = f.getBoundingClientRect(); const r = {i:+f.dataset.i, type:f.dataset.type, min_essential:999, min_mark:999, problems:[]};
      f.querySelectorAll('.t').forEach(el => {
        const txt = (el.innerText||'').trim(); if (!txt) return;
        const fs = parseFloat(getComputedStyle(el).fontSize);
        if (el.classList.contains('mark')) r.min_mark = Math.min(r.min_mark, fs); else r.min_essential = Math.min(r.min_essential, fs);
        const b = el.getBoundingClientRect();
        if (el.classList.contains('fit') && over(el))
          r.problems.push('text overflows its box even at minimum size: "' + txt.slice(0,50) + '"');
        if ((el.classList.contains('fitw')) && el.scrollWidth > el.clientWidth + 2)
          r.problems.push('text too wide even at minimum size: "' + txt.slice(0,30) + '"');
        const x0=b.left-fr.left, y0=b.top-fr.top, x1=b.right-fr.left, y1=b.bottom-fr.top;
        if (x0 < -1 || y0 < -1 || x1 > fr.width+1 || y1 > fr.height+1) r.problems.push('text leaves the frame: "' + txt.slice(0,40) + '"');
        if (safe && !el.classList.contains('mark')) {
          if (x0 < safe.left-1 || y0 < safe.top-1 || x1 > safe.right+1 || y1 > safe.bottom+1)
            r.problems.push('text outside the Shorts safe zone: "' + txt.slice(0,40) + '" box=' + [x0,y0,x1,y1].map(Math.round).join(','));
        }
      });
      rep.push(r);
    });
    document.body.setAttribute('data-report', JSON.stringify(rep));
  }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(go); else go();
})();
</script>"""


def build_html(project, story, fmt, slides, draft):
    n = len(slides)
    frames = "".join(slide_html(project, story, s, i, n, fmt) for i, s in enumerate(slides, 1))
    if draft:
        frames = frames.replace('<header class="marks">', '<div class="draft-stamp mark t">Draft · not cleared to publish</div><header class="marks">')
    safe = json.dumps(SHORT_SAFE) if fmt == "short" else "null"
    css = (ASSETS / "marquee.css").as_uri()
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><base href="{ASSETS.as_uri()}/">'
            f'<link rel="stylesheet" href="{css}"><title>{esc(story.get("approved", {}).get("title", "Wrapped"))}</title></head>'
            f"<body class=\"fmt-{fmt}\" data-fmt=\"{fmt}\" data-safe='{safe}'>{frames}{FIT_JS}</body></html>")


def measure(html_path):
    r = chrome(["--window-size=1080,1920", "--dump-dom"], html_path.as_uri())
    m = re.search(r'data-report="([^"]*)"', r.stdout)
    if not m:
        raise WrappedError("Layout measurement failed (Chrome returned no report).\n" + r.stderr[-800:])
    return json.loads(html.unescape(m.group(1)))


def layout_problems(report, fmt):
    floors = MIN_PX[fmt]
    probs = []
    for r in report:
        for p in r["problems"]:
            probs.append(f"#{r['i']} ({r['type']}): {p}")
        if r["min_essential"] < floors["essential"]:
            probs.append(f"#{r['i']} ({r['type']}): smallest text is {r['min_essential']:.0f}px; phone floor is {floors['essential']}px. Shorten the copy.")
        if r["min_mark"] < floors["mark"] and r["min_mark"] != 999:
            probs.append(f"#{r['i']} ({r['type']}): label text {r['min_mark']:.0f}px is below {floors['mark']}px.")
    return probs


def next_version(outdir, stem, ext):
    v = 1
    while (outdir / f"{stem}-v{v}{ext}").exists():
        v += 1
    return outdir / f"{stem}-v{v}{ext}"


def prepare(project, fmt, draft, force=False):
    story = load_story(project)
    errors, warnings = validate(project, story, fmt, draft)
    for w in warnings:
        print("warning:", w, file=sys.stderr)
    if errors:
        raise WrappedError("Not rendered — fix these first (or pass --draft for a private preview):\n  - " + "\n  - ".join(errors))
    spec = story["outputs"][fmt]
    slides = spec.get("slides") or spec.get("scenes")
    work = Path(project) / ".cache"
    work.mkdir(exist_ok=True)
    hp = work / f"{fmt}.html"
    hp.write_text(build_html(project, story, fmt, slides, draft))
    report = measure(hp)
    probs = layout_problems(report, fmt)
    if probs and force:
        print("layout problems (ignored because of --force):\n  - " + "\n  - ".join(probs), file=sys.stderr)
    elif probs:
        raise WrappedError("Layout check failed — edit the copy in story.json and re-render:\n  - " + "\n  - ".join(probs))
    return story, slides, hp, report


def record_render(project, story, fmt, out, report, extra=None):
    story = load_story(project)  # reload: never clobber edits made meanwhile
    entry = {"format": fmt, "file": os.path.relpath(out, project), "rendered_at": dt.datetime.now().isoformat(timespec="seconds"),
             "approved_title": story.get("approved", {}).get("title"), "layout": report}
    if extra:
        entry.update(extra)
    story.setdefault("renders", []).append(entry)
    save_story(project, story)
    write_story_md(project, story)


# ----------------------------------------------------------------------------- carousel
def cmd_carousel(a):
    story, slides, hp, report = prepare(a.project, "carousel", a.draft, a.force)
    outdir = Path(a.project) / "outputs"
    outdir.mkdir(exist_ok=True)
    out = Path(a.out) if a.out else next_version(outdir, "linkedin-carousel", ".pdf")
    r = chrome([f"--print-to-pdf={out}"], hp.as_uri())
    if not out.exists():
        raise WrappedError("Chrome did not write the PDF.\n" + r.stderr[-800:])
    record_render(a.project, story, "carousel", out, report)
    print(f"carousel: {out} ({len(slides)} pages)")
    return out


# ----------------------------------------------------------------------------- short
def has_audio(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


def png_corner_alpha(path):
    """Alpha of the top-left pixel of an RGBA PNG (stdlib only). First-row filters leave pixel 0 raw."""
    import struct, zlib
    data = Path(path).read_bytes()
    pos, idat, ctype = 8, b"", None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + ln]
        if typ == b"IHDR":
            ctype = chunk[9]
        elif typ == b"IDAT":
            idat += chunk
        pos += 12 + ln
    if ctype != 6:
        return 255
    raw = zlib.decompressobj().decompress(idat, 64)
    return raw[4]


def shot(hp, i, layer, out):
    r = chrome(["--window-size=1080,1920", "--default-background-color=00000000", f"--screenshot={out}"],
               hp.as_uri() + f"?scene={i}&layer={layer}")
    if not Path(out).exists():
        raise WrappedError(f"screenshot failed for scene {i} {layer}: {r.stderr[-400:]}")
    if layer == "fg" and png_corner_alpha(out) != 0:
        raise WrappedError(f"scene {i}: text layer is not transparent; it would hide the background. (Renderer bug: check marquee.css layer rules.)")
    return out


def default_duration(s):
    words = len(" ".join(slide_texts(s)).split())
    base = {"cover": 3.2, "closing": 3.6, "number": 3.0, "clip": 4.0}.get(s["type"], 2.6)
    return round(min(6.5, max(base, 1.2 + words / 3.2)), 2)  # ~3.2 words/sec reading pace on top of a beat


def default_transition(s):
    return {"chapter": "slideleft", "number": "slideleft", "quote": "slideleft", "media": "circleopen",
            "clip": "circleopen", "closing": "fade"}.get(s["type"], "fade")


def render_segment(project, story, s, i, hp, tmp):
    d = float(s.get("duration") or default_duration(s))
    fg = shot(hp, i, "fg", tmp / f"s{i:02d}-fg.png")
    seg = tmp / f"s{i:02d}.mp4"
    n = int(d * FPS)
    # text layer eases up 48px and fades in, starting slightly after the cut (the reveal beat)
    delay = float(s.get("reveal_delay", 0.25 if s["type"] != "number" else 0.6))
    slide_y = f"if(lt(t,{delay}),48,if(lt(t,{delay}+0.5),48*pow(1-(t-{delay})/0.5,3),0))"
    fgf = f"[1:v]format=rgba,fade=t=in:st={delay}:d=0.45:alpha=1[f]"
    if s["type"] == "clip":
        src = by_id(story["sources"])[s["media"]]
        clip = resolve_path(project, src)
        start = float(s.get("clip_start", src.get("clip_start", 0)))
        inputs = ["-ss", str(start), "-t", str(d), "-i", str(clip)]
        bgf = (f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps={FPS},setsar=1,"
               f"trim=duration={d},setpts=PTS-STARTPTS[b]")
        use_audio = s.get("keep_audio", False) and has_audio(clip)
    else:
        bg = shot(hp, i, "bg", tmp / f"s{i:02d}-bg.png")
        inputs = ["-loop", "1", "-framerate", str(FPS), "-t", str(d), "-i", str(bg)]
        bgf = f"[0:v]fps={FPS},setsar=1[b]"
        use_audio = False
    z = 0.0 if s["type"] == "clip" else (0.05 if s["type"] == "number" else 0.03)
    # slow push-in on the composed frame (text and background move together, so rules stay aligned)
    push = (f",scale=2160:3840,zoompan=z='1+{z}*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps={FPS}"
            if z else "")
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(d), "-i", str(fg)]
    inputs += ["-f", "lavfi", "-t", str(d), "-i", "anullsrc=r=48000:cl=stereo"]
    afilter = (f"[0:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={d},afade=t=in:d=0.2,afade=t=out:st={max(0, d-0.3)}:d=0.3[a]"
               if use_audio else "[2:a]anull[a]")
    fc = f"{bgf};{fgf};[b][f]overlay=x=0:y='{slide_y}':format=auto{push},format=yuv420p[v];{afilter}"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", str(d),
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-ar", "48000", str(seg)])
    return seg, d


# ----------------------------------------------------------------------------- generated music
# An original, royalty-free bed composed here from sine/noise voices, so it can't be
# copyright-claimed. Seeded by the creator, so different creators get different beds.
KEYS = {"A": 220.0, "C": 261.63, "D": 293.66, "E": 164.81, "F": 174.61, "G": 196.0}
PROGRESSIONS = [  # semitone offsets of each bar's chord root, with major(0)/minor(1) quality
    [(9, 1), (5, 0), (0, 0), (7, 0)],   # vi IV I V
    [(0, 0), (7, 0), (9, 1), (5, 0)],   # I V vi IV
    [(0, 0), (5, 0), (9, 1), (7, 0)],   # I IV vi V
    [(2, 1), (7, 0), (0, 0), (0, 0)],   # ii V I I
]


def music_plan(story):
    spec = story["outputs"]["short"]
    seed = sum(ord(c) for c in f"{story.get('creator', {}).get('name', '')}{story.get('year', '')}")
    bpm = float(spec.get("music_bpm") or [104, 108, 112, 116, 120][seed % 5])
    return {"bpm": bpm, "beat": 60.0 / bpm, "key": list(KEYS.values())[seed % len(KEYS)],
            "prog": PROGRESSIONS[(seed // 5) % len(PROGRESSIONS)]}


def snap_to_beats(scenes, beat):
    """Give each scene a length so every cut (transition start) lands on a beat."""
    out, t_prev = [], 0.0
    for k, s in enumerate(scenes):
        d = float(s.get("duration") or default_duration(s))
        beats = max(4, round((d - (TRANSITION if k < len(scenes) - 1 else 0)) / beat))
        s = dict(s, duration=round(beats * beat + (TRANSITION if k < len(scenes) - 1 else 0.6), 4))
        out.append(s)
    return out


def generate_bed(path, total, plan, duck=()):
    """Write a mono 32 kHz WAV: kick, offbeat hats, backbeat clap, plucked bass, soft chord pad."""
    import math, random, struct, wave
    sr, beat = 32000, plan["beat"]
    n = int((total + 0.5) * sr)
    rnd = random.Random(int(plan["bpm"] * 1000 + plan["key"]))
    noise = [rnd.uniform(-1, 1) for _ in range(sr // 2)]
    buf = [0.0] * n
    def add(start, dur, fn):
        a = int(start * sr)
        for i in range(max(0, a), min(n, a + int(dur * sr))):
            buf[i] += fn((i - a) / sr, i - a)
    nbeats = int(total / beat) + 2
    for b in range(nbeats):
        t = b * beat
        bar = (b // 4) % len(plan["prog"])
        root_semi, minor = plan["prog"][bar]
        root = plan["key"] * 2 ** (root_semi / 12)
        add(t, 0.35, lambda x, j: 0.34 * math.sin(2 * math.pi * (48 + 72 * math.exp(-x * 30)) * x) * math.exp(-x * 16))
        add(t + beat / 2, 0.06, lambda x, j: 0.06 * (noise[j % len(noise)] - noise[(j - 1) % len(noise)]) * math.exp(-x * 70))
        if b % 2 == 1:
            add(t, 0.18, lambda x, j: 0.09 * noise[(j * 7) % len(noise)] * math.exp(-x * 22))
        if b % 4 in (0, 2) or b % 4 == 3:
            off = 0 if b % 4 != 3 else beat / 2
            f = root / 2
            add(t + off, beat * 0.9, lambda x, j, f=f: 0.28 * math.tanh(1.6 * math.sin(2 * math.pi * f * x)) * math.exp(-x * 5))
        if b % 4 == 0:
            third = 3 if minor else 4
            tones = [root, root * 2 ** (third / 12), root * 2 ** (7 / 12)]
            dur = 4 * beat
            add(t, dur, lambda x, j, tones=tones, dur=dur: 0.075 * min(1, x / 0.25) * min(1, (dur - x) / 0.2)
                * sum(math.sin(2 * math.pi * f * x) + 0.25 * math.sin(4 * math.pi * f * x) for f in tones))
    for (a, b) in duck:  # dip under clips that keep their own sound
        for i in range(max(0, int((a - 0.2) * sr)), min(n, int((b + 0.2) * sr))):
            x = i / sr
            g = 0.3 if a <= x <= b else 0.3 + 0.7 * (min(abs(x - a), abs(x - b)) / 0.2)
            buf[i] *= g
    peak = max(1e-6, max(abs(v) for v in buf))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(32767 * 0.7 * v / peak)) for v in buf))
    return path


def cmd_short(a):
    need("ffmpeg"); need("ffprobe")
    story, scenes, hp, report = prepare(a.project, "short", a.draft, a.force)
    outdir = Path(a.project) / "outputs"
    outdir.mkdir(exist_ok=True)
    out = Path(a.out) if a.out else next_version(outdir, "youtube-short", ".mp4")
    tmp = Path(tempfile.mkdtemp(prefix="cw-short-"))
    music = story["outputs"]["short"].get("music")
    plan = music_plan(story) if music == "generated" else None
    if plan:
        scenes = snap_to_beats(scenes, plan["beat"])
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(render_segment, a.project, story, s, i, hp, tmp) for i, s in enumerate(scenes, 1)]
        segs = [f.result() for f in futs]
    # chain segments with xfade (video) and acrossfade (audio)
    inputs, fc, offset, timeline = [], [], 0.0, []
    for p, _ in segs:
        inputs += ["-i", str(p)]
    vlast, alast = "[0:v]", "[0:a]"
    t0 = 0.0
    for k in range(1, len(segs)):
        dprev = segs[k - 1][1]
        offset += dprev - TRANSITION
        timeline.append({"scene": k, "start": round(t0, 2), "end": round(offset + TRANSITION, 2)})
        t0 = offset
        tr = pick(scenes[k].get("transition"), XFADES, default_transition(scenes[k]))
        fc.append(f"{vlast}[{k}:v]xfade=transition={tr}:duration={TRANSITION}:offset={offset:.3f}[v{k}]")
        fc.append(f"{alast}[{k}:a]acrossfade=d={TRANSITION}[a{k}]")
        vlast, alast = f"[v{k}]", f"[a{k}]"
    total = offset + segs[-1][1]
    timeline.append({"scene": len(segs), "start": round(t0, 2), "end": round(total, 2)})
    maps = [vlast, alast]
    if music:
        clip_audio = any(s.get("keep_audio") for s in scenes)
        if plan:
            duck = [(tl["start"], tl["end"]) for tl, s in zip(timeline, scenes) if s.get("keep_audio")]
            mp = generate_bed(tmp / "generated-music.wav", total, plan, duck)
            vol = "1,loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000"  # Shorts play back near -14 LUFS
        else:
            mp = resolve_path(a.project, {"path": music})
            vol = 0.22 if clip_audio else 0.8
        inputs += ["-stream_loop", "-1", "-i", str(mp)]
        mi = len(segs)
        fc.append(f"[{mi}:a]volume={vol},atrim=duration={total:.3f},afade=t=out:st={max(0,total-1.5):.3f}:d=1.5[m]")
        fc.append(f"{alast}[m]amix=inputs=2:duration=first:normalize=0[amix]")
        maps[1] = "[amix]"
    if len(segs) == 1:
        fc = ["[0:v]null[vout]", "[0:a]anull[aout]"]
        maps = ["[vout]", "[aout]"]
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", maps[0], "-map", maps[1],
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-profile:v", "high", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    shutil.rmtree(tmp, ignore_errors=True)
    extra = {"timeline": timeline, "duration": round(total, 2)}
    if plan:
        extra["music"] = {"generated": True, "bpm": plan["bpm"]}
    record_render(a.project, story, "short", out, report, extra)
    print(f"short: {out} ({total:.1f}s, {len(segs)} scenes)")
    return out


# ----------------------------------------------------------------------------- check
def mp4_faststart(path):
    with open(path, "rb") as fh:
        data = fh.read(1 << 20)
    i_moov, i_mdat = data.find(b"moov"), data.find(b"mdat")
    return i_moov != -1 and (i_mdat == -1 or i_moov < i_mdat)


def cmd_check(a):
    project = Path(a.project)
    story = load_story(project)
    files = [Path(f) for f in a.files] if a.files else []
    if not files:
        for fmt in ("carousel", "short"):
            rs = [r for r in story.get("renders", []) if r["format"] == fmt]
            if rs:
                files.append(project / rs[-1]["file"])
    if not files:
        raise WrappedError("Nothing to check: render something first.")
    prev = project / "outputs" / "phone-preview"
    prev.mkdir(parents=True, exist_ok=True)
    results, ok_all = [], True
    for f in files:
        res = {"file": str(f), "checks": []}
        def chk(name, ok, detail=""):
            res["checks"].append({"check": name, "passed": bool(ok), "detail": detail})
        if not f.exists():
            chk("file exists", False, str(f)); results.append(res); ok_all = False; continue
        if f.suffix == ".pdf":
            need("pdfinfo")
            info = run(["pdfinfo", str(f)]).stdout
            pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
            w, h = map(float, re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info).groups())
            chk("PDF opens (pdfinfo)", True, f"{pages} pages")
            chk("portrait 4:5 pages", abs(h / w - 1.25) < 0.01, f"{w:.0f}x{h:.0f}pt")
            chk("LinkedIn document limits (≤300 pages, ≤100MB)", pages <= 300 and f.stat().st_size < 100e6, f"{f.stat().st_size/1e6:.1f}MB")
            chk("6–12 slides (swipe pacing)", 6 <= pages <= 12, f"{pages}")
            fonts = subprocess.run(["pdffonts", str(f)], capture_output=True, text=True).stdout if shutil.which("pdffonts") else ""
            chk("fonts embedded", ("Inter" in fonts or "MarqueeSans" in fonts) and " no " not in "\n".join(l for l in fonts.splitlines() if "Inter" in l), "Inter embedded" if "Inter" in fonts else fonts[:200])
            txt = subprocess.run(["pdftotext", str(f), "-"], capture_output=True, text=True).stdout if shutil.which("pdftotext") else ""
            chk("text is real text (searchable, accessible)", len(txt.split()) > 10, f"{len(txt.split())} words extracted")
            stem = prev / f.stem
            run(["pdftoppm", "-png", "-scale-to-x", "390", "-scale-to-y", "-1", str(f), str(stem)])
            pngs = sorted(prev.glob(f.stem + "-*.png"))
            sheet = prev / f"{f.stem}-phone-sheet.png"
            if shutil.which("magick") and pngs:
                run(["magick", "montage", *map(str, pngs), "-tile", "4x", "-geometry", "+16+16", "-background", "#888", str(sheet)])
            chk("phone previews written (390px wide = iPhone width)", bool(pngs), str(sheet if sheet.exists() else prev))
            rr = [r for r in story.get("renders", []) if r.get("file") and Path(project / r["file"]).resolve() == f.resolve()]
            if rr:
                probs = layout_problems(rr[-1]["layout"], "carousel")
                mins = min(r["min_essential"] for r in rr[-1]["layout"])
                chk(f"layout: no overflow, essential text ≥{MIN_PX['carousel']['essential']}px", not probs, "; ".join(probs) or f"smallest essential text {mins:.0f}px ≈ {mins*0.333:.1f}pt on a phone")
        elif f.suffix == ".mp4":
            need("ffprobe")
            pj = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)]).stdout)
            v = next((s for s in pj["streams"] if s["codec_type"] == "video"), {})
            au = next((s for s in pj["streams"] if s["codec_type"] == "audio"), None)
            dur = float(pj["format"]["duration"])
            chk("MP4 opens (ffprobe)", bool(v), f"{v.get('codec_name')} {v.get('width')}x{v.get('height')}")
            chk("vertical 1080x1920", (v.get("width"), v.get("height")) == (1080, 1920))
            chk("H.264 + yuv420p (plays on every phone)", v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", f"{v.get('codec_name')}/{v.get('pix_fmt')}")
            chk("AAC audio track present", au is not None and au.get("codec_name") == "aac")
            chk("Shorts length 10–60s", 10 <= dur <= 60, f"{dur:.1f}s")
            chk("faststart (moov before mdat)", mp4_faststart(f))
            dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "null", "-"], capture_output=True, text=True)
            chk("decodes end to end without errors", dec.returncode == 0 and not dec.stderr.strip(), dec.stderr[-300:])
            rr = [r for r in story.get("renders", []) if r.get("file") and Path(project / r["file"]).resolve() == f.resolve()]
            frames = []
            if rr and rr[-1].get("timeline"):
                for seg in rr[-1]["timeline"]:
                    t = seg["start"] + (seg["end"] - seg["start"]) * 0.7
                    o = prev / f"{f.stem}-scene{seg['scene']:02d}.png"
                    run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(f), "-frames:v", "1", "-vf", "scale=390:-2", str(o)])
                    frames.append(o)
                probs = layout_problems(rr[-1]["layout"], "short")
                mins = min(r["min_essential"] for r in rr[-1]["layout"])
                chk(f"layout: inside Shorts safe zone, essential text ≥{MIN_PX['short']['essential']}px", not probs, "; ".join(probs) or f"smallest essential text {mins:.0f}px ≈ {mins*0.44:.0f}pt full-screen")
            sheet = prev / f"{f.stem}-phone-sheet.png"
            if frames and shutil.which("magick"):
                run(["magick", "montage", *map(str, frames), "-tile", "5x", "-geometry", "+12+12", "-background", "#888", str(sheet)])
            chk("phone frames written (390px wide)", bool(frames), str(sheet))
        else:
            chk("known output type", False, f.suffix)
        res["passed"] = all(c["passed"] for c in res["checks"])
        ok_all &= res["passed"]
        results.append(res)
    cap = project / "outputs" / "linkedin-caption.md"
    if cap.exists():
        text = cap.read_text().strip()
        first = text.split("\n")[0]
        results.append({"file": str(cap), "checks": [
            {"check": "caption ≤ 3000 chars (LinkedIn limit)", "passed": len(text) <= 3000, "detail": f"{len(text)} chars"},
            {"check": "hook fits before 'see more' (~210 chars)", "passed": len(first) <= 210, "detail": f"first line {len(first)} chars"},
            {"check": "≤ 3 hashtags", "passed": text.count("#") <= 3, "detail": f"{text.count('#')}"}]})
        results[-1]["passed"] = all(c["passed"] for c in results[-1]["checks"])
        ok_all &= results[-1]["passed"]
    (project / "outputs" / "check-report.json").write_text(json.dumps(results, indent=2))
    for r in results:
        print(("PASS " if r.get("passed") else "FAIL ") + r["file"])
        for c in r["checks"]:
            print(f"   [{'x' if c['passed'] else ' '}] {c['check']}" + (f" — {c['detail']}" if c["detail"] else ""))
    print(f"phone previews: {prev}")
    return 0 if ok_all else 1


# ----------------------------------------------------------------------------- story.md
def write_story_md(project, story=None):
    story = story or load_story(project)
    ap = story.get("approved", {}) or {}
    src = by_id(story.get("sources"))
    L = [f"# {ap.get('title', 'Wrapped (no story approved yet)')}", "",
         f"Creator: {story.get('creator', {}).get('name', '')} {story.get('creator', {}).get('handle', '')} · Year: {story.get('year', '')}",
         f"Audience: {story.get('audience', {}).get('who', '')} — should remember: {story.get('audience', {}).get('remember', '')}", "",
         "## Approved story", f"- Pitch: {ap.get('pitch', '')}  ", f"- Opening moment: {ap.get('opening', '')}  ",
         f"- Featured work: {', '.join(ap.get('featured', []) or [])}  ", f"- Notes: {ap.get('notes', '')}", "",
         "## Voice", story.get("creator", {}).get("voice", "") or "", "", "## Pitches offered"]
    for p in story.get("pitches", []) or []:
        L.append(f"- **{p.get('id')}: {p.get('title')}** — opens on {p.get('opening')}; features {', '.join(p.get('featured', []))}")
    L += ["", "## Sources (share status)", "| id | what | file/link | share |", "|---|---|---|---|"]
    for s in story.get("sources", []) or []:
        L.append(f"| {s.get('id')} | {s.get('description', '')} | {s.get('path') or s.get('url', '')} | {s.get('share_ok')} {s.get('share_note', '')} |")
    L += ["", "## Claims (only these may appear on screen)", "| id | claim | source | share |", "|---|---|---|---|"]
    for c in story.get("claims", []) or []:
        L.append(f"| {c.get('id')} | {c.get('text')} | {c.get('source')} | {c.get('share_ok')} |")
    L += ["", "## People", "| name | on screen as | share |", "|---|---|---|"]
    for p in story.get("people", []) or []:
        L.append(f"| {p.get('name')} | {p.get('name') if p.get('share_ok') is True else p.get('alias', '(not shown)')} | {p.get('share_ok')} |")
    L += ["", "## Revisions"] + [f"- {r.get('at', '')}: {r.get('request', '')} → {r.get('change', '')}" for r in story.get("revisions", []) or []]
    L += ["", "## Renders"] + [f"- {r['rendered_at']} {r['format']}: {r['file']}" for r in story.get("renders", []) or []]
    (Path(project) / "STORY.md").write_text("\n".join(L) + "\n")


# ----------------------------------------------------------------------------- init / doctor
def cmd_init(a):
    p = Path(a.project)
    (p / "sources").mkdir(parents=True, exist_ok=True)
    (p / "outputs").mkdir(exist_ok=True)
    if (p / "story.json").exists():
        print(f"{p}/story.json already exists; leaving it alone.")
        return
    story = {
        "schema": "creator-wrapped/1", "year": a.year,
        "creator": {"name": a.creator or "", "handle": a.handle or "", "voice": "", "voice_samples": []},
        "audience": {"who": "", "remember": ""},
        "interview": [], "sources": [], "claims": [], "people": [], "pitches": [],
        "approved": {}, "outputs": {}, "revisions": [], "renders": []}
    save_story(p, story)
    write_story_md(p, story)
    print(f"created {p}/story.json")


def cmd_doctor(_a):
    ok = True
    for label, fn in (("chrome", which_chrome), ("ffmpeg", lambda: need("ffmpeg")), ("ffprobe", lambda: need("ffprobe")),
                      ("pdfinfo", lambda: need("pdfinfo")), ("pdftoppm", lambda: need("pdftoppm")), ("magick", lambda: need("magick"))):
        try:
            print(f"ok   {label}: {fn()}")
        except WrappedError as e:
            ok = False if label in ("chrome", "ffmpeg", "ffprobe") else ok
            print(f"MISS {label}: {e}")
    print("ready" if ok else "missing required tools (chrome + ffmpeg)")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init"); s.add_argument("project"); s.add_argument("--creator"); s.add_argument("--handle")
    s.add_argument("--year", type=int, default=dt.date.today().year)
    s = sub.add_parser("validate"); s.add_argument("project"); s.add_argument("--format", choices=["carousel", "short"])
    for name in ("carousel", "short"):
        s = sub.add_parser(name); s.add_argument("project"); s.add_argument("--draft", action="store_true"); s.add_argument("--out")
        s.add_argument("--force", action="store_true", help="debug only: render despite layout problems")
    s = sub.add_parser("check"); s.add_argument("project"); s.add_argument("files", nargs="*")
    s = sub.add_parser("story"); s.add_argument("project")
    sub.add_parser("doctor")
    a = ap.parse_args()
    if getattr(a, "project", None):
        a.project = str(Path(a.project).expanduser().resolve())
    try:
        if a.cmd == "init": return cmd_init(a)
        if a.cmd == "carousel": cmd_carousel(a); return 0
        if a.cmd == "short": cmd_short(a); return 0
        if a.cmd == "check": return cmd_check(a)
        if a.cmd == "story": write_story_md(a.project); print("wrote STORY.md"); return 0
        if a.cmd == "doctor": return cmd_doctor(a)
        if a.cmd == "validate":
            story = load_story(a.project)
            fmts = [a.format] if a.format else [f for f in ("carousel", "short") if f in (story.get("outputs") or {})]
            bad = False
            for f in fmts:
                e, w = validate(a.project, story, f)
                for x in w: print(f"warning [{f}]: {x}")
                for x in e: print(f"ERROR [{f}]: {x}")
                bad |= bool(e)
                if not e: print(f"{f}: cleared to render")
            return 1 if bad else 0
    except WrappedError as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main() or 0)
