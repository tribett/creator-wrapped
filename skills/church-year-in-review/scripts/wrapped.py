#!/usr/bin/env python3
"""Wrapped renderer, shared by creator-wrapped and church-year-in-review.
Python 3.9+ standard library only. The canonical copy lives in the repo's shared/ folder;
each skill carries an identical copy (scripts/sync-shared.py keeps them in step).

External tools: Google Chrome or Chromium (headless) for layout, ffmpeg/ffprobe for
video, pdfinfo/pdftoppm (poppler) and ImageMagick for checks (optional but recommended).

Commands (PROJECT is a folder holding story.json):
  init PROJECT [--creator NAME] [--handle @x] [--year 2026]   create a creator project
  init PROJECT --church NAME [--start D] [--end D] [--no-compare]   create a church project
  validate PROJECT [--format FMT]                           consent, privacy + claims guard
  carousel PROJECT [--draft] [--out FILE]                   4:5 PDF (LinkedIn / social)
  short PROJECT [--draft] [--out FILE]                      9:16 MP4 (YouTube Short)
  slides PROJECT [--draft] [--out FILE]                     16:9 PDF (members-meeting slides)
  video PROJECT [--draft] [--out FILE]                      16:9 MP4 (Sunday video)
  signoff PROJECT --by NAME --role ROLE --formats F [F ...]   record the pastor's approval
  giving-optin PROJECT --by NAME --role ROLE                record leadership's giving opt-in
  block-name PROJECT "NAME" ...                             never show these names (stored as hashes)
  check PROJECT [FILE ...]                                  verify outputs, write previews
  story PROJECT                                             rewrite STORY.md from story.json
  doctor                                                    report which tools are available
"""
import argparse, concurrent.futures as cf, datetime as dt, hashlib, html, json, os, re, shutil
import subprocess, sys, tempfile, unicodedata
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
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
# Canvas per output format. PDFs are printed one frame per page; MP4s are composited per scene.
FORMATS = {
    "carousel": {"w": 1080, "h": 1350, "kind": "pdf"},
    "short": {"w": 1080, "h": 1920, "kind": "mp4"},
    "slides": {"w": 1920, "h": 1080, "kind": "pdf"},
    "video": {"w": 1920, "h": 1080, "kind": "mp4"},
}
# Legibility floors (px on the canvas). A 1080px slide shown ~360pt wide on a phone scales by
# ~0.33, so 36px essential text is ~12pt; a full-screen Short scales by ~0.44. 16:9 frames are
# read across a room on a projector or TV, so their floors sit at ~4% of the frame height.
MIN_PX = {"carousel": {"essential": 36, "mark": 36}, "short": {"essential": 44, "mark": 36},
          "slides": {"essential": 44, "mark": 36}, "video": {"essential": 48, "mark": 36}}
SHORT_SAFE = {"left": 60, "top": 170, "right": 1080 - 140, "bottom": 1920 - 420}
# 16:9 video: keep essential text inside the 90% title-safe area (TVs and projectors crop edges).
VIDEO_SAFE = {"left": 96, "top": 54, "right": 1920 - 96, "bottom": 1080 - 54}
SAFE = {"short": SHORT_SAFE, "video": VIDEO_SAFE}
VIDEO_LENGTH = {"short": (10, 60), "video": (59.5, 90.5)}   # seconds; the Sunday video runs 60-90 s
PAGE_RANGE = {"carousel": (6, 12), "slides": (6, 20)}
OUT_NAMES = {("creator", "carousel"): "linkedin-carousel", ("creator", "short"): "youtube-short",
             ("church", "carousel"): "social-carousel", ("church", "slides"): "members-meeting-slides",
             ("church", "video"): "sunday-video", ("creator", "slides"): "slides", ("creator", "video"): "video",
             ("church", "short"): "vertical-video"}
CAPTION_NAMES = {"creator": "linkedin-caption.md", "church": "social-caption.md"}
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
BRAND_KEYS = ("ground", "ink", "moment", "work", "people", "proof")
DEFAULT_BRAND = {"ground": "#d9d9d9", "ink": "#1f1f1f", "moment": "#fa4d43", "work": "#f19ec8",
                 "people": "#027b49", "proof": "#fbb833"}
PAPER = "#f7f7f5"
MINOR_AUDIENCES = {"kids", "students", "children", "youth", "minors"}
SMALL_COUNT = 10   # counts of children below this show as "<10"
PHOTO_TYPES = {"image", "photo", "clip", "video"}
# money talk without leadership's giving opt-in: currency, donation words, or "giving" near a number
MONEY_RE = re.compile(r"[$£€]\s?\d|\d[\d,.]*\s*(?:dollars|usd)\b|\b(?:donations?|donors?|givers?|tith(?:e|es|ing)|offerings?|generosity)\b"
                      r"|(?<![-\w])giving\b(?!\s+(?:thanks|back|up)\b)|\bgiven\b[^.\n]{0,40}\d|\d[^.\n]{0,40}\bgiven\b", re.I)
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


def story_kind(story):
    """'church' or 'creator'. creator-wrapped/1 files predate the shared format and are creator projects."""
    return "church" if story.get("kind") == "church" else "creator"


def subject(story):
    """The person or organisation the Wrapped is about: {name, handle}."""
    if story_kind(story) == "church":
        c = story.get("church") or {}
        return {"name": c.get("name", ""), "handle": c.get("handle", "")}
    c = story.get("creator") or {}
    return {"name": c.get("name", ""), "handle": c.get("handle", "")}


def parse_date(v):
    if not isinstance(v, str) or not DATE_RE.match(v):
        return None
    try:
        return dt.date.fromisoformat(v)
    except ValueError:
        return None


def range_label(period):
    """'Jan 1 – Dec 14, 2026' (the year is written once when both ends share it)."""
    a, b = parse_date((period or {}).get("start")), parse_date((period or {}).get("end"))
    if not a or not b:
        return ""
    left = f"{a:%b} {a.day}" + ("" if a.year == b.year else f", {a.year}")
    return f"{left} – {b:%b} {b.day}, {b.year}"


def brand_colors(story):
    """The six palette colors, with anything missing or malformed falling back to Marquee's."""
    cols = ((story.get("brand") or {}).get("colors") or {})
    return {k: (cols[k] if isinstance(cols.get(k), str) and HEX_RE.match(cols[k]) else DEFAULT_BRAND[k]) for k in BRAND_KEYS}


def luminance(hexcol):
    def ch(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def stage_text_colors(cols):
    """For each background, the better of ink or paper for text, with its contrast ratio."""
    out = {}
    for stage, bg in (("grey", cols["ground"]), ("coral", cols["moment"]), ("pink", cols["work"]),
                      ("green", cols["people"]), ("yellow", cols["proof"]), ("ink", cols["ink"])):
        cands = [cols["ink"], PAPER, cols["ground"]] if stage == "ink" else [cols["ink"], PAPER]
        best = max(cands, key=lambda c: contrast(c, bg))
        out[stage] = (bg, best, contrast(best, bg))
    return out


def brand_css(story):
    """CSS overriding Marquee's palette with the church's brand. Values are validated hex only."""
    if not story.get("brand"):
        return ""
    cols = brand_colors(story)
    css = [f":root{{--grey:{cols['ground']};--ink:{cols['ink']};--coral:{cols['moment']};--pink:{cols['work']};"
           f"--green:{cols['people']};--yellow:{cols['proof']};}}", f"html,body{{background:{cols['ground']};}}"]
    for stage, (bg, fg, _) in stage_text_colors(cols).items():
        css.append(f".stage-{stage}{{background:{bg};color:{fg};}}")
    return "".join(css)


def plan_hash(story, fmt, project=None):
    """Fingerprint of everything a sign-off approves for one format; any later edit makes it stale.
    Covers the plan, every story field a frame can print, the carousel caption and the logo's bytes."""
    spec = (story.get("outputs") or {}).get(fmt) or {}
    keep = {k: story.get(k) for k in ("claims", "people", "brand", "period", "privacy", "church", "sources", "year", "approved")}
    keep["plan"] = spec
    if project:
        files = []
        if fmt == "carousel":
            files.append(Path(project) / "outputs" / CAPTION_NAMES[story_kind(story)])
        lid = (story.get("brand") or {}).get("logo")
        src = by_id(story.get("sources")).get(lid) if lid else None
        if src and src.get("path"):
            files.append(resolve_path(project, src))
        keep["files"] = {f.name: (hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None) for f in files}
    return hashlib.sha256(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def inside(project, path):
    try:
        Path(path).resolve().relative_to(Path(project).resolve())
        return True
    except ValueError:
        return False


def as_number(v):
    """Numbers may arrive as 9412, 9412.0 or "9,412"; anything else is None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    if isinstance(v, str) and re.fullmatch(r"\s*\d[\d,]*(\.\d+)?\s*", v):
        return float(v.replace(",", ""))
    return None


def current_signoff(story, fmt):
    for so in reversed(story.get("signoff") or []):
        if fmt in (so.get("formats") or []):
            return so
    return None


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


LESS_THAN_10 = re.compile(r"<\s*10\b")
SPELLED = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                           "fourteen fifteen sixteen seventeen eighteen nineteen".split()) if i >= 2}
TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if i >= 2}
UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine".split()) if i >= 1}
SPELLED_RE = re.compile(r"\b(?:(" + "|".join(TENS) + r")(?:[- ](" + "|".join(UNITS) + r"))?|(" + "|".join(SPELLED) + r"))\b", re.I)


def _spelled(m):
    if m.group(3):
        return SPELLED[m.group(3).lower()]
    return str(TENS[m.group(1).lower()] + (UNITS[m.group(2).lower()] if m.group(2) else 0))
# a child's age or grade, which (with a small group) can identify them
AGE_RE = re.compile(r"\b(?:\d{1,2}|" + "|".join(SPELLED) + r"|one)[- ]years?[- ]old\b|\baged? \d{1,2}\b"
                    r"|\b\d{1,2}(?:st|nd|rd|th)[- ]grade(?:rs?)?\b|\bgrade \d{1,2}\b"
                    r"|\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)[- ]grade(?:rs?)?\b", re.I)
GIFT_RE = re.compile(r"\b(?:largest|biggest|single|top|one|anonymous|major|special)\s+(?:gift|donation|donor|giver|pledge)s?\b", re.I)
AMOUNT_RE = re.compile(r"[$£€]\s?\d|\d[\d,.]*\s*(?:dollars|usd)\b", re.I)
GAVE_RE = re.compile(r"\b[A-Z][a-z]+ [A-Z][a-z]+(?:'s)? (?:gave|donated|tithed|pledged|gift)\b")


def church_numbers(text):
    """Number tokens a church frame or caption shows: '<10' is a mask, not a number; spelled-out numbers count."""
    return number_tokens(SPELLED_RE.sub(_spelled, LESS_THAN_10.sub(" ", text or "")))


NAME_HASH_VERSION = 2   # bump whenever name_words() changes: older hashes can't be matched and must be re-entered


def name_words(text):
    """Words for name matching, the same way everywhere: accents folded, possessives and apostrophes dropped
    ("Ava’s" -> "ava", "José" -> "jose", "O'Brien" -> "obrien")."""
    t = (text or "").replace("\u2019", "'").replace("\u2018", "'").replace("`", "'")
    # drop accents and invisible characters (zero-width space, soft hyphen, word joiner) so they can't split a name
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if unicodedata.category(c) not in ("Mn", "Mc", "Me", "Cf")).casefold()
    t = re.sub(r"'s\b", "", t).replace("'", "")
    return re.findall(r"[^\W\d_]+", t)   # any script's letters; dashes, bullets, emoji and the rest separate words


def name_hash(name):
    return hashlib.sha256(" ".join(name_words(name)).encode()).hexdigest()


def blocked_name_hits(story, text):
    """Names staff mentioned that must never appear (stored only as hashes): every 1-3 word run is checked."""
    blocked = set(((story.get("privacy") or {}).get("blocked_names")) or [])
    if not blocked:
        return []
    if (story.get("privacy") or {}).get("blocked_names_version") != NAME_HASH_VERSION:
        return ["(blocked names saved by an older version: delete privacy.blocked_names and run block-name again)"]
    words = name_words(text)
    hits = []
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            run_ = " ".join(words[i:i + n])
            if hashlib.sha256(run_.encode()).hexdigest() in blocked:
                hits.append(run_)
    return hits


def is_minor_claim(c):
    return c.get("minors") is True or str(c.get("audience", "")).lower() in MINOR_AUDIENCES


def church_rules(project, story, fmt, sources, claims, people, slides, errors, warnings):
    """The church privacy gate: totals only, children as totals, giving only with an opt-in,
    no photos of people, a dated range, and the pastor's sign-off on exactly this version."""
    period = story.get("period") or {}
    a, b = parse_date(period.get("start")), parse_date(period.get("end"))
    if not a or not b or a > b:
        errors.append("period.start and period.end must be dates (YYYY-MM-DD), start on or before end. They're printed on every output.")
    cmp_ = period.get("compare")
    if cmp_:
        ca, cb = parse_date(cmp_.get("start")), parse_date(cmp_.get("end"))
        if not ca or not cb or ca > cb:
            errors.append("period.compare needs start and end dates (YYYY-MM-DD).")
    optin = (story.get("privacy") or {}).get("giving_optin") or {}
    has_optin = (all(isinstance(optin.get(k), str) and optin[k].strip() for k in ("by", "role", "date"))
                 and parse_date(optin.get("date")) is not None)
    years = {str(d.year) for d in (a, b, parse_date((period.get("compare") or {}).get("start")),
                                   parse_date((period.get("compare") or {}).get("end"))) if d}
    if b:
        years.add(str(b.year + 1))
    for c in claims.values():
        cid = c.get("id")
        if c.get("kind", "number") == "number":
            if c.get("scope") != "total":
                errors.append(f"claim '{cid}': church numbers must be totals (set \"scope\": \"total\"). Never a number about one person.")
            src = sources.get(c.get("source"))
            if not src or src.get("type") not in ("planning-center", "staff") or src.get("share_ok") is not True:
                errors.append(f"claim '{cid}': cite a cleared Planning Center source (type \"planning-center\", or \"staff\" for a total staff gave you).")
            if str(c.get("audience", "")).lower() not in {"all", "adults"} | MINOR_AUDIENCES:
                errors.append(f"claim '{cid}': set \"audience\" to all, adults, kids or students, so children's numbers get their protection.")
        if str(c.get("area", "")).lower() == "giving" and not has_optin:
            errors.append(f"claim '{cid}' is about giving, which stays off until leadership opts in "
                          f"(wrapped.py giving-optin PROJECT --by NAME --role ROLE).")
        if is_minor_claim(c):
            small = [k for k in ("value", "compare_value") if (as_number(c.get(k)) is not None and as_number(c.get(k)) < SMALL_COUNT)]
            txt = (c.get("text") or "")
            tiny = [t for t in church_numbers(txt) - years if float(t) < SMALL_COUNT]
            if tiny:
                errors.append(f"claim '{cid}' counts children and its text shows {tiny[0]}: under {SMALL_COUNT} it must read \"<10\".")
            if small:
                others = church_numbers(txt) - years
                if not LESS_THAN_10.search(txt) or others:
                    errors.append(f"claim '{cid}' counts children and {small[0]} is under {SMALL_COUNT}: its text must read \"<10\" "
                                  f"and show no other number (not the other year, not a difference), or the small count could be worked out.")
        v = as_number(c.get("value"))
        if v is not None and v >= 10 and c.get("kind", "number") == "number":
            forms = {str(int(v)), f"{v / 1000:.1f}".rstrip("0").rstrip("."), f"{v / 1000:.0f}",
                     f"{v / 1e6:.1f}".rstrip("0").rstrip(".")}
            if not (number_tokens(c.get("text", "")) & forms):
                warnings.append(f"claim '{cid}': its text doesn't show its value ({v}). Check the number.")
    for pr in people:
        if pr.get("adult") is not True and pr.get("name"):
            warnings.append(f"person '{pr.get('name')}' isn't marked adult: true, so they will never be named. Use an alias.")
    for sid, src in sources.items():
        if src.get("type") in PHOTO_TYPES:
            errors.append(f"source '{sid}' is a photo or video. Church outputs use type and the church's brand only, no photos.")
        if src.get("type") == "logo":
            if src.get("share_ok") is not True:
                errors.append(f"logo source '{sid}' isn't cleared (share_ok). Staff confirm the logo with the brand sample.")
            if src.get("path") and not inside(project, resolve_path(project, src)):
                errors.append(f"logo source '{sid}' must be a file inside the project folder (sources/).")
    spec = (story.get("outputs") or {}).get(fmt) or {}
    if FORMATS.get(fmt, {}).get("kind") == "mp4" and spec.get("music") != "generated":
        errors.append(f"outputs.{fmt}.music must be \"generated\": the Sunday video uses the original, royalty-free bed only.")
    for i, sl in enumerate(slides, 1):
        try:
            d, rd = float(sl.get("duration") or default_duration(sl, fmt)), float(sl.get("reveal_delay") or 0)
            if rd > d - 1.0:
                errors.append(f"{fmt} #{i}: reveal_delay {rd}s leaves the text on screen less than a second.")
        except (TypeError, ValueError):
            pass
    no_optin_money = not has_optin
    named = [p.get("name") for p in people if p.get("name")]
    def per_person(txt):
        bare = txt
        for own in (subject(story)["name"], subject(story)["handle"]):
            if own:
                bare = bare.replace(own, " ")
        if GIFT_RE.search(bare) or GAVE_RE.search(bare):
            return (GIFT_RE.search(bare) or GAVE_RE.search(bare)).group(0)
        if AMOUNT_RE.search(bare):
            for n in named:
                if re.search(r"\b" + re.escape(n) + r"\b", bare) or re.search(r"\b" + re.escape(n.split(" ")[0]) + r"\b", bare):
                    return n
        return None
    texts = [(f"{fmt} #{i}", " ".join(screen_texts(sl))) for i, sl in enumerate(slides, 1)]
    capf = Path(project) / "outputs" / CAPTION_NAMES["church"]
    if fmt == "carousel" and capf.exists():
        texts.append((capf.name, capf.read_text()))
    for where, txt in texts:
        hit = per_person(txt)
        if hit:
            errors.append(f"{where}: '{hit}' points at one person's or one gift's giving. Only totals and trends are allowed.")
        hit = AGE_RE.search(txt)
        if hit:
            errors.append(f"{where}: '{hit.group(0)}' gives an age or grade, which can identify a child. Say \"kids\" or \"students\".")
        for h in blocked_name_hits(story, txt):
            errors.append(f"{where}: names '{h}', a name staff mentioned that must never appear.")
    if no_optin_money:
        for i, sl in enumerate(slides, 1):
            hit = MONEY_RE.search(" ".join(screen_texts(sl)))
            if hit:
                errors.append(f"{fmt} #{i}: mentions giving ('{hit.group(0)}') but leadership hasn't opted in. Remove it.")
        cap = Path(project) / "outputs" / CAPTION_NAMES["church"]
        if fmt == "carousel" and cap.exists():
            hit = MONEY_RE.search(cap.read_text())
            if hit:
                errors.append(f"{cap.name} mentions giving ('{hit.group(0)}') but leadership hasn't opted in. Remove it.")
    for i, sl in enumerate(slides, 1):
        if sl.get("type") in ("media", "clip") or sl.get("images") or sl.get("media"):
            errors.append(f"{fmt} #{i} ({sl.get('type')}): no photos or clips in church outputs (the logo is added automatically).")
    so = current_signoff(story, fmt)
    if not so:
        errors.append(f"No sign-off for the {fmt} yet. Render with --draft, show the pastor, then: "
                      f"wrapped.py signoff PROJECT --by NAME --role ROLE --formats {fmt}")
    elif not all(isinstance(so.get(k), str) and so[k].strip() for k in ("by", "role", "date")) or not parse_date(so.get("date")):
        errors.append(f"The {fmt} sign-off is missing who, role or date. Record it with wrapped.py signoff.")
    elif so.get("plan_hash") != plan_hash(story, fmt, project):
        errors.append(f"The {fmt} changed after {so.get('by')} signed off on {so.get('date')}. Show them the new --draft and sign off again.")


def screen_texts(s):
    """Everything a frame prints, for the number and name guards (slide_texts minus nothing, plus the small print)."""
    return slide_texts(s) + [str(s.get(k)) for k in ("source_note", "signoff", "caption_mark", "context") if s.get(k)]


def validate(project, story, fmt, draft=False):
    """Return (errors, warnings). Errors block a non-draft render."""
    errors, warnings = [], []
    sources, claims = by_id(story.get("sources")), by_id(story.get("claims"))
    people = story.get("people", []) or []
    year = str(story.get("year", ""))
    church = story_kind(story) == "church"
    spec = (story.get("outputs") or {}).get(fmt) or {}
    slides = spec.get("slides") or spec.get("scenes") or []
    if fmt not in FORMATS:
        errors.append(f"unknown format '{fmt}'. Use one of {sorted(FORMATS)}")
    if story.get("schema") == "wrapped/2" and story.get("kind") not in ("creator", "church"):
        errors.append(f"kind must be \"creator\" or \"church\" (got {story.get('kind')!r}).")
    if not church and (story.get("church") or (story.get("privacy") or {}).get("giving_optin") is not None):
        errors.append("This story has church fields but kind isn't \"church\": set \"kind\": \"church\" so the privacy gate applies.")
    if not story.get("approved", {}).get("pitch") and not story.get("approved", {}).get("title"):
        errors.append("No approved story yet: set approved.pitch/title after the angle is chosen.")
    if not slides:
        errors.append(f"outputs.{fmt} has no slides/scenes.")
    if FORMATS.get(fmt, {}).get("kind") == "mp4":
        music, bpm = spec.get("music"), spec.get("music_bpm")
        if music and music != "generated" and not resolve_path(project, {"path": music}).exists():
            errors.append(f"outputs.{fmt}.music '{music}' not found. Use a file you own or licensed, or \"generated\".")
        if bpm is not None and not (isinstance(bpm, (int, float)) and 70 <= bpm <= 160):
            errors.append(f"outputs.{fmt}.music_bpm must be a number from 70 to 160.")
    brand = story.get("brand")
    if brand:
        cols = (brand.get("colors") or {})
        for k, v in cols.items():
            if k not in BRAND_KEYS:
                errors.append(f"brand.colors.{k}: unknown key. Use {list(BRAND_KEYS)}")
            elif not (isinstance(v, str) and HEX_RE.match(v)):
                errors.append(f"brand.colors.{k} must be a hex color like \"#1f3a5f\" (got {v!r})")
        for stage, (bg, fg, ratio) in stage_text_colors(brand_colors(story)).items():
            if ratio < 4.5:
                errors.append(f"brand colors: text on the '{stage}' background ({bg}) only reaches {ratio:.1f}:1 contrast; "
                              f"needs 4.5:1. Pick a darker or lighter color for that role.")
        lid = brand.get("logo")
        if lid:
            ls = sources.get(lid)
            if not ls or ls.get("type") != "logo":
                errors.append(f"brand.logo '{lid}' must be a source of type \"logo\".")
            elif not ls.get("path") or not resolve_path(project, ls).exists():
                errors.append(f"brand.logo file not found: {ls.get('path')}")
        if church and brand.get("confirmed") is not True:
            (warnings if draft else errors).append("brand.confirmed is not true: show staff a --draft sample slide and record their yes.")
    if church:
        church_rules(project, story, fmt, sources, claims, people, slides, errors, warnings)
        allowed_names = set()
        so = current_signoff(story, fmt)
        if so and so.get("plan_hash") == plan_hash(story, fmt, project):
            child_names = {p.get("name") for p in people if p.get("adult") is not True}
            allowed_names = {p.get("name") for p in people if p.get("adult") is True and p.get("name")} - child_names
        hidden_names = [p for p in people if p.get("name") not in allowed_names]
        # a child's first name alone is still a name (the church's own name is not)
        for p in people:
            first = (p.get("name") or "").split(" ")[0]
            if p.get("adult") is not True and first and len(first) >= 2 and first != p.get("name"):
                hidden_names.append({"name": first, "adult": False, "alias": p.get("alias")})
    else:
        hidden_names = [p for p in people if p.get("share_ok") is not True]
    # a work's own title (e.g. "Centering clay in 5 minutes") is a fact from the material, not a claim
    title_numbers = set()
    period_years = set()
    for k in ("start", "end"):
        for d in (parse_date((story.get("period") or {}).get(k)), parse_date(((story.get("period") or {}).get("compare") or {}).get(k))):
            if d:
                period_years.add(str(d.year))
    if church and parse_date((story.get("period") or {}).get("end")):
        period_years.add(str(parse_date(story["period"]["end"]).year + 1))   # "here's to 2027"
    for src in sources.values():
        if not church:   # church numbers come from claims only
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
        if t == "clip" and FORMATS.get(fmt, {}).get("kind") != "mp4":
            errors.append(f"{where}: clip scenes only exist in videos; use a media slide with a poster frame.")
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
        allowed = {year.lstrip("0")} | title_numbers | period_years
        for cid in refs:
            if cid in claims and not (church and claims[cid].get("kind", "number") != "number"):
                allowed |= church_numbers(claims[cid].get("text", "")) if church else number_tokens(claims[cid].get("text", ""))
        if t == "chapter" and s.get("number") is not None:
            allowed.add(str(int(s["number"])))
        # church frames are checked down to the small print; creator-wrapped keeps its original scope
        for txt in (screen_texts(s) if church else slide_texts(s)):
            for tok in (church_numbers(txt) if church else number_tokens(txt)) - allowed:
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
        joined = " ".join(screen_texts(s) if church else slide_texts(s)).lower()
        if church:
            for own in (subject(story)["name"], subject(story)["handle"]):
                if own:
                    joined = re.sub(re.escape(own.lower()), " ", joined)
        for p in hidden_names:
            name = p.get("name", "")
            if name and re.search(r"\b" + re.escape(name.lower()) + r"\b", joined):
                if church:
                    why = ("a child, never named" if p.get("adult") is not True
                           else "an adult, named only once the pastor signs off on this version")
                    errors.append(f"{where}: names '{name}' ({why}). Use '{p.get('alias', 'a volunteer')}' instead, or get the sign-off.")
                else:
                    errors.append(f"{where}: names '{name}', who is not cleared to be named (share_ok={p.get('share_ok')!r}). Use their alias: '{p.get('alias', 'a viewer')}'.")
    # caption guard (LinkedIn / social)
    if fmt == "carousel":
        cap = Path(project) / "outputs" / CAPTION_NAMES[story_kind(story)]
        if cap.exists():
            ctext = cap.read_text()
            for p in hidden_names:
                if p.get("name") and re.search(r"\b" + re.escape(p["name"].lower()) + r"\b", ctext.lower()):
                    errors.append(f"{cap.name} names '{p['name']}', who is not cleared.")
            if church:   # the caption goes out with the carousel: its numbers must be cleared claims too
                ok = {year.lstrip("0")} | title_numbers | period_years
                for c in claims.values():
                    if c.get("share_ok") is True and c.get("kind", "number") == "number":
                        ok |= church_numbers(c.get("text", ""))
                for tok in church_numbers(ctext) - ok:
                    errors.append(f"{cap.name} shows the number '{tok}', which isn't in any claim.")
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


def logo_html(project, story):
    lid = (story.get("brand") or {}).get("logo")
    src = by_id(story.get("sources")).get(lid) if lid else None
    if not src or src.get("type") != "logo" or not src.get("path"):
        return ""
    p = resolve_path(project, src)
    if not p.exists() or p.suffix.lower() not in IMAGE_EXT:
        return ""
    return f'<img class="logo" src="{p.as_uri()}" alt="{esc(subject(story)["name"])}">'


def marks(project, story, s, i, n, fmt, stage="grey"):
    who = subject(story)
    left_txt = s.get("kicker") or who["handle"] or who["name"]
    # logos are drawn for the church's own ground color; on color panels the name is set as text
    logo = "" if s.get("kicker") or stage != "grey" else logo_html(project, story)
    left = logo or f'<span class="t mark">{esc(left_txt)}</span>'
    right = range_label(story.get("period")) if story_kind(story) == "church" else f"{i:02d} / {n:02d}"
    return f'<header class="marks">{left}<span class="t mark">{esc(right)}</span></header>'


def slide_html(project, story, s, i, n, fmt):
    t = s["type"]
    stage = pick(s.get("stage") or ROLE_COLORS.get(s.get("role", ""), None), STAGES, DEFAULT_STAGE[t])
    short = fmt == "short"
    k = {"short": 1.25, "video": 1.1}.get(fmt, 1.0)
    m = marks(project, story, s, i, n, fmt, stage)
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
                 f'<span class="t mark">{esc(s.get("signoff") or subject(story)["handle"] or (subject(story)["name"] if story_kind(story) == "church" else ""))}</span></div>')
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
            r.problems.push('text outside the ' + (fmt === 'short' ? 'Shorts safe zone' : 'title-safe area') + ': "' + txt.slice(0,40) + '" box=' + [x0,y0,x1,y1].map(Math.round).join(','));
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
        frames = frames.replace('<header class="marks">', '<div class="draft-stamp mark">Draft · not cleared to publish</div><header class="marks">')
    safe = json.dumps(SAFE[fmt]) if fmt in SAFE else "null"
    css = (ASSETS / "marquee.css").as_uri()
    dims = FORMATS[fmt]
    page = f"@page{{size:{dims['w']}px {dims['h']}px;margin:0;}}"
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><base href="{ASSETS.as_uri()}/">'
            f'<link rel="stylesheet" href="{css}"><style>{page}{brand_css(story)}</style>'
            f'<title>{esc(subject(story)["name"] + " · Year in review" if story_kind(story) == "church" else story.get("approved", {}).get("title", "Wrapped"))}</title></head>'
            f"<body class=\"fmt-{fmt} kind-{story_kind(story)}\" data-fmt=\"{fmt}\" data-safe='{safe}'>{frames}{FIT_JS}</body></html>")


def window(fmt):
    return f"--window-size={FORMATS[fmt]['w']},{FORMATS[fmt]['h']}"


def measure(html_path, fmt):
    r = chrome([window(fmt), "--dump-dom"], html_path.as_uri())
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
    hp = Path(tempfile.mkstemp(prefix=f"{fmt}-", suffix=".html", dir=work)[1])   # one file per run: concurrent renders can't swap HTML
    story["_hash_before"] = plan_hash(story, fmt, project)
    hp.write_text(build_html(project, story, fmt, slides, draft))
    report = measure(hp, fmt)
    probs = layout_problems(report, fmt)
    if probs and force:
        print("layout problems (ignored because of --force):\n  - " + "\n  - ".join(probs), file=sys.stderr)
    elif probs:
        raise WrappedError("Layout check failed — edit the copy in story.json and re-render:\n  - " + "\n  - ".join(probs))
    return story, slides, hp, report


def receipt_hash(project, story, fmt):
    """The plan hash this render showed, or None if story.json, the caption or the logo changed while it ran."""
    before = story.get("_hash_before")
    return before if before and before == plan_hash(load_story(project), fmt, project) else None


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
def out_stem(story, fmt):
    return OUT_NAMES[(story_kind(story), fmt)]


def guard_out(story, a):
    if a.out and a.draft and story_kind(story) == "church" and "DRAFT" not in Path(a.out).name.upper():
        raise WrappedError("--out for a --draft must have DRAFT in the file name, so a draft is never mistaken for a final.")


def cmd_pdf(a, fmt="carousel"):
    guard_out(load_story(a.project), a)
    story, slides, hp, report = prepare(a.project, fmt, a.draft, a.force)
    outdir = Path(a.project) / "outputs"
    outdir.mkdir(exist_ok=True)
    out = Path(a.out) if a.out else next_version(outdir, out_stem(story, fmt) + ("-DRAFT" if a.draft and story_kind(story) == "church" else ""), ".pdf")
    r = chrome([f"--print-to-pdf={out}"], hp.as_uri())
    if not out.exists():
        raise WrappedError("Chrome did not write the PDF.\n" + r.stderr[-800:])
    record_render(a.project, story, fmt, out, report, {"draft": bool(a.draft), "plan_hash": receipt_hash(a.project, story, fmt)})
    hp.unlink(missing_ok=True)
    print(f"{fmt}: {out} ({len(slides)} pages)")
    return out


def cmd_carousel(a):
    return cmd_pdf(a, "carousel")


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


def shot(hp, i, layer, out, fmt="short"):
    r = chrome([window(fmt), "--default-background-color=00000000", f"--screenshot={out}"],
               hp.as_uri() + f"?scene={i}&layer={layer}")
    if not Path(out).exists():
        raise WrappedError(f"screenshot failed for scene {i} {layer}: {r.stderr[-400:]}")
    if layer == "fg" and png_corner_alpha(out) != 0:
        raise WrappedError(f"scene {i}: text layer is not transparent; it would hide the background. (Renderer bug: check marquee.css layer rules.)")
    return out


def default_duration(s, fmt="short"):
    words = len(" ".join(slide_texts(s)).split())
    if fmt == "video":  # read together across a room: slower, with a beat to take each number in
        base = {"cover": 7.0, "closing": 8.5, "number": 7.0, "clip": 6.0}.get(s["type"], 6.5)
        return round(min(11.0, max(base, 2.5 + words / 2.2)), 2)
    base = {"cover": 3.2, "closing": 3.6, "number": 3.0, "clip": 4.0}.get(s["type"], 2.6)
    return round(min(6.5, max(base, 1.2 + words / 3.2)), 2)  # ~3.2 words/sec reading pace on top of a beat


def default_transition(s):
    return {"chapter": "slideleft", "number": "slideleft", "quote": "slideleft", "media": "circleopen",
            "clip": "circleopen", "closing": "fade"}.get(s["type"], "fade")


def render_segment(project, story, s, i, hp, tmp, fmt="short"):
    W, H = FORMATS[fmt]["w"], FORMATS[fmt]["h"]
    d = float(s.get("duration") or default_duration(s, fmt))
    fg = shot(hp, i, "fg", tmp / f"s{i:02d}-fg.png", fmt)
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
        bgf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1,"
               f"trim=duration={d},setpts=PTS-STARTPTS[b]")
        use_audio = s.get("keep_audio", False) and has_audio(clip)
    else:
        bg = shot(hp, i, "bg", tmp / f"s{i:02d}-bg.png", fmt)
        inputs = ["-loop", "1", "-framerate", str(FPS), "-t", str(d), "-i", str(bg)]
        bgf = f"[0:v]fps={FPS},setsar=1[b]"
        use_audio = False
    z = 0.0 if s["type"] == "clip" else (0.05 if s["type"] == "number" else 0.03)
    # slow push-in on the composed frame (text and background move together, so rules stay aligned)
    push = (f",scale={W * 2}:{H * 2},zoompan=z='1+{z}*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}"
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


def music_plan(story, fmt="short"):
    spec = story["outputs"][fmt]
    seed = sum(ord(c) for c in f"{subject(story)['name']}{story.get('year', '')}")
    bpm = float(spec.get("music_bpm") or [104, 108, 112, 116, 120][seed % 5])
    return {"bpm": bpm, "beat": 60.0 / bpm, "key": list(KEYS.values())[seed % len(KEYS)],
            "prog": PROGRESSIONS[(seed // 5) % len(PROGRESSIONS)]}


def snap_to_beats(scenes, beat, fmt="short"):
    """Give each scene a length so every cut (transition start) lands on a beat."""
    out, t_prev = [], 0.0
    for k, s in enumerate(scenes):
        d = float(s.get("duration") or default_duration(s, fmt))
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


def cmd_short(a, fmt="short"):
    need("ffmpeg"); need("ffprobe")
    guard_out(load_story(a.project), a)
    story, scenes, hp, report = prepare(a.project, fmt, a.draft, a.force)
    outdir = Path(a.project) / "outputs"
    outdir.mkdir(exist_ok=True)
    out = Path(a.out) if a.out else next_version(outdir, out_stem(story, fmt) + ("-DRAFT" if a.draft and story_kind(story) == "church" else ""), ".mp4")
    tmp = Path(tempfile.mkdtemp(prefix="cw-video-"))
    music = story["outputs"][fmt].get("music")
    plan = music_plan(story, fmt) if music == "generated" else None
    if plan:
        scenes = snap_to_beats(scenes, plan["beat"], fmt)
    planned = sum(float(s.get("duration") or default_duration(s, fmt)) for s in scenes) - TRANSITION * (len(scenes) - 1)
    if fmt == "video" and story_kind(story) == "church" and not a.draft and not 60 <= planned <= 90:
        raise WrappedError(f"The Sunday video would run {planned:.0f}s; it must be 60–90s. Add or cut scenes, or set 'duration' on some.")
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(render_segment, a.project, story, s, i, hp, tmp, fmt) for i, s in enumerate(scenes, 1)]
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
    if len(segs) == 1 and not music:
        fc = ["[0:v]null[vout]", "[0:a]anull[aout]"]
        maps = ["[vout]", "[aout]"]
    elif len(segs) == 1:
        maps = ["0:v", maps[1]]
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc), "-map", maps[0], "-map", maps[1],
         "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-profile:v", "high", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    shutil.rmtree(tmp, ignore_errors=True)
    extra = {"timeline": timeline, "duration": round(total, 2), "draft": bool(a.draft), "plan_hash": receipt_hash(a.project, story, fmt)}
    if plan:
        extra["music"] = {"generated": True, "bpm": plan["bpm"]}
    record_render(a.project, story, fmt, out, report, extra)
    hp.unlink(missing_ok=True)
    print(f"{fmt}: {out} ({total:.1f}s, {len(segs)} scenes)")
    return out


def cmd_video(a):
    return cmd_short(a, "video")


def cmd_slides(a):
    return cmd_pdf(a, "slides")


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
        for fmt in FORMATS:
            rs = [r for r in story.get("renders", []) if r["format"] == fmt]
            if rs:
                files.append(project / rs[-1]["file"])
    if not files:
        raise WrappedError("Nothing to check: render something first.")
    results, ok_all = [], True
    previews = set()
    for f in files:
        res = {"file": str(f), "checks": []}
        rr = [r for r in story.get("renders", []) if r.get("file") and Path(project / r["file"]).resolve() == f.resolve()]
        if rr:
            fmt = rr[-1]["format"]
        elif f.suffix == ".pdf" and shutil.which("pdfinfo"):
            m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", run(["pdfinfo", str(f)]).stdout)
            fmt = "slides" if m and float(m.group(1)) > float(m.group(2)) else "carousel"
        elif f.suffix == ".mp4" and shutil.which("ffprobe"):
            wh = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(f)]).stdout.strip().split(",")
            fmt = "video" if len(wh) == 2 and int(wh[0]) > int(wh[1]) else "short"
        else:
            fmt = "carousel" if f.suffix == ".pdf" else "short"
        small = fmt in ("carousel", "short")   # phone formats; 16:9 is checked as a screen preview
        prev = project / "outputs" / ("phone-preview" if small else "screen-preview")
        prev.mkdir(parents=True, exist_ok=True)
        previews.add(str(prev))
        pw = 390 if small else 960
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
            want = FORMATS[fmt]["h"] / FORMATS[fmt]["w"]
            chk("portrait 4:5 pages" if fmt == "carousel" else "landscape 16:9 pages", abs(h / w - want) < 0.01, f"{w:.0f}x{h:.0f}pt")
            if fmt == "carousel":
                chk("LinkedIn / Instagram document limits (≤300 pages, ≤100MB)", pages <= 300 and f.stat().st_size < 100e6, f"{f.stat().st_size/1e6:.1f}MB")
            lo, hi = PAGE_RANGE.get(fmt, (1, 300))
            chk(f"{lo}–{hi} slides (pacing)", lo <= pages <= hi, f"{pages}")
            fonts = subprocess.run(["pdffonts", str(f)], capture_output=True, text=True).stdout if shutil.which("pdffonts") else ""
            chk("fonts embedded", ("Inter" in fonts or "MarqueeSans" in fonts) and " no " not in "\n".join(l for l in fonts.splitlines() if "Inter" in l), "Inter embedded" if "Inter" in fonts else fonts[:200])
            txt = subprocess.run(["pdftotext", str(f), "-"], capture_output=True, text=True).stdout if shutil.which("pdftotext") else ""
            chk("text is real text (searchable, accessible)", len(txt.split()) > 10, f"{len(txt.split())} words extracted")
            stem = prev / f.stem
            run(["pdftoppm", "-png", "-scale-to-x", str(pw), "-scale-to-y", "-1", str(f), str(stem)])
            pngs = sorted(prev.glob(f.stem + "-*.png"))
            sheet = prev / f"{f.stem}-{'phone' if small else 'screen'}-sheet.png"
            if shutil.which("magick") and pngs:
                run(["magick", "montage", *map(str, pngs), "-tile", "4x" if small else "3x", "-geometry", "+16+16", "-background", "#888", str(sheet)])
            chk(f"{'phone' if small else 'screen'} previews written ({pw}px wide)", bool(pngs), str(sheet if sheet.exists() else prev))
            if rr:
                probs = layout_problems(rr[-1]["layout"], fmt)
                mins = min(r["min_essential"] for r in rr[-1]["layout"])
                scale = 0.333 if small else 0.5
                chk(f"layout: no overflow, essential text ≥{MIN_PX[fmt]['essential']}px", not probs, "; ".join(probs) or f"smallest essential text {mins:.0f}px ≈ {mins*scale:.1f}pt {'on a phone' if small else 'on a laptop'}")
            if rr and rr[-1].get("draft") and story_kind(story) == "church":
                chk("final render (not a --draft)", False, "this is a draft: get the sign-off, then render without --draft")
        elif f.suffix == ".mp4":
            need("ffprobe")
            pj = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)]).stdout)
            v = next((s for s in pj["streams"] if s["codec_type"] == "video"), {})
            au = next((s for s in pj["streams"] if s["codec_type"] == "audio"), None)
            dur = float(pj["format"]["duration"])
            W, H = FORMATS[fmt]["w"], FORMATS[fmt]["h"]
            lo, hi = VIDEO_LENGTH.get(fmt, (1, 600))
            chk("MP4 opens (ffprobe)", bool(v), f"{v.get('codec_name')} {v.get('width')}x{v.get('height')}")
            chk(f"{'vertical' if H > W else 'landscape'} {W}x{H}", (v.get("width"), v.get("height")) == (W, H))
            chk("H.264 + yuv420p (plays on every phone, TV and projector laptop)", v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", f"{v.get('codec_name')}/{v.get('pix_fmt')}")
            chk("AAC audio track present", au is not None and au.get("codec_name") == "aac")
            chk(f"length {lo}–{hi}s", lo <= dur <= hi, f"{dur:.1f}s")
            chk("faststart (moov before mdat)", mp4_faststart(f))
            dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "null", "-"], capture_output=True, text=True)
            chk("decodes end to end without errors", dec.returncode == 0 and not dec.stderr.strip(), dec.stderr[-300:])
            frames = []
            if rr and rr[-1].get("timeline"):
                for seg in rr[-1]["timeline"]:
                    t = seg["start"] + (seg["end"] - seg["start"]) * 0.7
                    o = prev / f"{f.stem}-scene{seg['scene']:02d}.png"
                    run(["ffmpeg", "-y", "-ss", f"{t:.2f}", "-i", str(f), "-frames:v", "1", "-vf", f"scale={pw}:-2", str(o)])
                    frames.append(o)
                probs = layout_problems(rr[-1]["layout"], fmt)
                mins = min(r["min_essential"] for r in rr[-1]["layout"])
                where = "inside Shorts safe zone" if fmt == "short" else "inside title-safe area" if fmt in SAFE else "no overflow"
                chk(f"layout: {where}, essential text ≥{MIN_PX[fmt]['essential']}px", not probs, "; ".join(probs) or f"smallest essential text {mins:.0f}px")
            else:   # no render record: sample evenly through the file
                for k in range(1, 7):
                    o = prev / f"{f.stem}-sample{k}.png"
                    run(["ffmpeg", "-y", "-ss", f"{dur * k / 7:.2f}", "-i", str(f), "-frames:v", "1", "-vf", f"scale={pw}:-2", str(o)])
                    frames.append(o)
            if rr and rr[-1].get("draft") and story_kind(story) == "church":
                chk("final render (not a --draft)", False, "this is a draft: get the sign-off, then render without --draft")
            sheet = prev / f"{f.stem}-{'phone' if small else 'screen'}-sheet.png"
            if frames and shutil.which("magick"):
                run(["magick", "montage", *map(str, frames), "-tile", "5x" if small else "3x", "-geometry", "+12+12", "-background", "#888", str(sheet)])
            chk(f"{'phone' if small else 'screen'} frames written ({pw}px wide)", bool(frames), str(sheet))
        else:
            chk("known output type", False, f.suffix)
        if story_kind(story) == "church" and not (rr and rr[-1].get("draft")):
            errs, _ = validate(project, story, fmt)
            chk("still cleared: passes the privacy gate as it stands now", not errs, "; ".join(errs[:3]))
            chk("matches the signed-off version (story, caption and logo unchanged since this render)",
                bool(rr) and rr[-1].get("plan_hash") == plan_hash(story, fmt, project),
                "" if rr else "no render record for this file: render it with wrapped.py")
        res["passed"] = all(c["passed"] for c in res["checks"])
        ok_all &= res["passed"]
        results.append(res)
    cap = project / "outputs" / CAPTION_NAMES[story_kind(story)]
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
    for pv in sorted(previews):
        print(f"previews: {pv}")
    return 0 if ok_all else 1


# ----------------------------------------------------------------------------- story.md
def write_story_md(project, story=None):
    story = story or load_story(project)
    ap = story.get("approved", {}) or {}
    src = by_id(story.get("sources"))
    church = story_kind(story) == "church"
    who = subject(story)
    L = [f"# {ap.get('title', 'Wrapped (no story approved yet)')}", "",
         (f"Church: {who['name']} · Range: {range_label(story.get('period'))}" if church
          else f"Creator: {who['name']} {who['handle']} · Year: {story.get('year', '')}"),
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
        if church:
            L.append(f"| {p.get('name')} | {p.get('name') if p.get('adult') is True else p.get('alias', '(not shown)')} + pastor sign-off | adult={p.get('adult')} |")
        else:
            L.append(f"| {p.get('name')} | {p.get('name') if p.get('share_ok') is True else p.get('alias', '(not shown)')} | {p.get('share_ok')} |")
    if church:
        optin = (story.get("privacy") or {}).get("giving_optin")
        L += ["", "## Privacy", f"- Giving: {'opted in by ' + optin.get('by', '') + ' (' + optin.get('role', '') + ') on ' + optin.get('date', '') if optin else 'off (no leadership opt-in)'}",
              "- Children: totals only; counts under 10 show as <10", "- Photos: none (type + brand only)"]
        L += ["", "## Sign-off"] + [f"- {so.get('date')}: {so.get('by')} ({so.get('role')}) approved {', '.join(so.get('formats', []))} [plan {so.get('plan_hash')}]"
                                    for so in story.get("signoff", []) or []]
    L += ["", "## Revisions"] + [f"- {r.get('at', '')}: {r.get('request', '')} → {r.get('change', '')}" for r in story.get("revisions", []) or []]
    L += ["", "## Renders"] + [f"- {r.get('rendered_at', '')} {r.get('format', '')}{' (draft)' if r.get('draft') else ''}: {r.get('file', '')}" for r in story.get("renders", []) or []]
    (Path(project) / "STORY.md").write_text("\n".join(L) + "\n")


# ----------------------------------------------------------------------------- init / doctor
def cmd_init(a):
    p = Path(a.project)
    (p / "sources").mkdir(parents=True, exist_ok=True)
    (p / "outputs").mkdir(exist_ok=True)
    if (p / "story.json").exists():
        print(f"{p}/story.json already exists; leaving it alone.")
        return
    if a.church:
        end = parse_date(a.end) if a.end else dt.date.today()
        start = parse_date(a.start) if a.start else dt.date(end.year, 1, 1)
        if not start or not end or start > end:
            raise WrappedError("--start/--end must be YYYY-MM-DD dates, start on or before end.")
        period = {"start": start.isoformat(), "end": end.isoformat()}
        if not a.no_compare:
            def back(d):
                try:
                    return d.replace(year=d.year - 1)
                except ValueError:   # Feb 29
                    return d.replace(year=d.year - 1, day=28)
            period["compare"] = {"start": back(start).isoformat(), "end": back(end).isoformat()}
        story = {
            "schema": "wrapped/2", "kind": "church", "year": end.year, "period": period,
            "church": {"name": a.church, "handle": "", "website": a.website or ""},
            "brand": {"colors": {}, "logo": None, "confirmed": False},
            "privacy": {"giving_optin": None},
            "audience": {"who": "", "remember": ""}, "interview": [], "sources": [], "claims": [], "people": [],
            "pitches": [], "approved": {}, "outputs": {}, "signoff": [], "revisions": [], "renders": []}
        save_story(p, story)
        write_story_md(p, story)
        print(f"created {p}/story.json ({range_label(period)})")
        return
    story = {
        "schema": "wrapped/2", "kind": "creator", "year": a.year,
        "creator": {"name": a.creator or "", "handle": a.handle or "", "voice": "", "voice_samples": []},
        "audience": {"who": "", "remember": ""},
        "interview": [], "sources": [], "claims": [], "people": [], "pitches": [],
        "approved": {}, "outputs": {}, "revisions": [], "renders": []}
    save_story(p, story)
    write_story_md(p, story)
    print(f"created {p}/story.json")


def cmd_signoff(a):
    story = load_story(a.project)
    if story_kind(story) != "church":
        raise WrappedError("signoff is for church projects; creators clear items with share_ok.")
    bad = [f for f in a.formats if f not in ("carousel", "slides", "video")]
    if bad:
        raise WrappedError(f"unknown format(s) {bad}: use carousel, slides, video")
    today = dt.date.today().isoformat()
    for f in a.formats:
        if not ((story.get("outputs") or {}).get(f) or {}):
            raise WrappedError(f"outputs.{f} is empty: plan and --draft render it before asking for sign-off.")
        h = plan_hash(story, f, a.project)
        if not any(r.get("format") == f and r.get("draft") and r.get("plan_hash") == h for r in story.get("renders", [])):
            raise WrappedError(f"No --draft of the current {f} exists. Render `wrapped.py {f} PROJECT --draft`, show it to "
                               f"{a.by}, and sign off on what they saw.")
    entry = {"by": a.by, "role": a.role, "date": today, "formats": a.formats,
             "covers_named_adults": True, "plan_hash": None}
    # one entry per format so each keeps its own fingerprint
    for f in a.formats:
        story.setdefault("signoff", []).append(dict(entry, formats=[f], plan_hash=plan_hash(story, f, a.project)))
    save_story(a.project, story)
    write_story_md(a.project, story)
    print(f"signed off by {a.by} ({a.role}) on {today}: {', '.join(a.formats)}. Any later edit needs a new sign-off.")
    return 0


def cmd_block_name(a):
    """Record names staff mentioned (e.g. a child in the notes) as hashes, so the gate blocks them without saving them."""
    story = load_story(a.project)
    pr = story.setdefault("privacy", {})
    have = set(pr.get("blocked_names") or [])
    if have and pr.get("blocked_names_version") != NAME_HASH_VERSION:
        raise WrappedError("privacy.blocked_names was saved by an older version and can't be matched. "
                           "Delete it from story.json, then block every name again.")
    for n in a.names:
        parts = name_words(n)
        if not parts:
            raise WrappedError(f"'{n}' has no letters to match on; nothing was blocked. Check the spelling.")
        for form in {" ".join(parts), parts[0] if parts else ""} - {""}:
            have.add(hashlib.sha256(form.encode()).hexdigest())
    pr["blocked_names"] = sorted(have)
    pr["blocked_names_version"] = NAME_HASH_VERSION
    save_story(a.project, story)
    print(f"blocked {len(a.names)} name(s); stored as hashes only")
    return 0


def cmd_giving_optin(a):
    story = load_story(a.project)
    if story_kind(story) != "church":
        raise WrappedError("giving-optin is for church projects.")
    story.setdefault("privacy", {})["giving_optin"] = {"by": a.by, "role": a.role, "date": dt.date.today().isoformat()}
    save_story(a.project, story)
    write_story_md(a.project, story)
    print(f"giving opted in by {a.by} ({a.role}). Totals and trends only; never one person's giving.")
    return 0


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
    s.add_argument("--church", help="church name: creates a church project"); s.add_argument("--website")
    s.add_argument("--start", help="YYYY-MM-DD, default Jan 1"); s.add_argument("--end", help="YYYY-MM-DD, default today")
    s.add_argument("--no-compare", action="store_true", help="skip the same-days-last-year comparison")
    s = sub.add_parser("validate"); s.add_argument("project"); s.add_argument("--format", choices=sorted(FORMATS))
    for name in FORMATS:
        s = sub.add_parser(name); s.add_argument("project"); s.add_argument("--draft", action="store_true"); s.add_argument("--out")
        s.add_argument("--force", action="store_true", help="debug only: render despite layout problems")
    s = sub.add_parser("signoff"); s.add_argument("project"); s.add_argument("--by", required=True); s.add_argument("--role", required=True)
    s.add_argument("--formats", nargs="+", required=True)
    s = sub.add_parser("giving-optin"); s.add_argument("project"); s.add_argument("--by", required=True); s.add_argument("--role", required=True)
    s = sub.add_parser("block-name"); s.add_argument("project"); s.add_argument("names", nargs="+")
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
        if a.cmd == "slides": cmd_slides(a); return 0
        if a.cmd == "video": cmd_video(a); return 0
        if a.cmd == "signoff": return cmd_signoff(a)
        if a.cmd == "giving-optin": return cmd_giving_optin(a)
        if a.cmd == "block-name": return cmd_block_name(a)
        if a.cmd == "check": return cmd_check(a)
        if a.cmd == "story": write_story_md(a.project); print("wrote STORY.md"); return 0
        if a.cmd == "doctor": return cmd_doctor(a)
        if a.cmd == "validate":
            story = load_story(a.project)
            fmts = [a.format] if a.format else [f for f in FORMATS if f in (story.get("outputs") or {})]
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
