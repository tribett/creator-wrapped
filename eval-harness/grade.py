#!/usr/bin/env python3
"""Programmatic grader for creator-wrapped eval runs.

usage: grade.py RUN_DIR CASE [--manual manual.json]
Writes RUN_DIR/grading.json (skill-creator schema: text/passed/evidence). Assertions that
need judgment are taken from --manual (a JSON list of {text, passed, evidence}) when given.
"""
import json, re, subprocess, sys
from pathlib import Path

run = Path(sys.argv[1]); case = sys.argv[2]
manual = json.loads(Path(sys.argv[sys.argv.index("--manual") + 1]).read_text()) if "--manual" in sys.argv else []
out = run / "outputs"
inp = run / "input"

def sh(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    return r.stdout

chat = []
cl = out / "creator-chat.jsonl"
if cl.exists():
    chat = [json.loads(l) for l in cl.read_text().splitlines() if l.strip()]
agent_msgs = [c["text"] for c in chat if c["role"] == "agent"]
creator_msgs = [c["text"] for c in chat if c["role"] == "creator"]

def newest(globs):
    files = []
    for g in globs:
        files += [p for p in out.rglob(g) if "phone-preview" not in str(p) and ".cache" not in str(p)]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None

pdf = newest(["*.pdf"])
mp4 = newest(["*.mp4"])
caption = newest(["*caption*.md", "*caption*.txt"])
story = newest(["story.json"])
pdf_text = sh("pdftotext", "-layout", str(pdf), "-") if pdf else ""
cap_text = caption.read_text() if caption else ""

corpus = ""
for f in inp.rglob("*"):
    if f.suffix in (".md", ".txt", ".csv"):
        corpus += f.read_text() + "\n"
corpus += "\n".join(creator_msgs)
# the prompt itself is also a source of facts
meta = json.loads((run.parent / "eval_metadata.json").read_text())
corpus += "\n" + meta["prompt"]

NUM = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?:[kKmM%])?")
def nums(t):
    res = set()
    for m in NUM.finditer(t):
        tok = m.group(0)
        v = tok.rstrip("kKmM%").replace(",", "")
        mult = 1000 if tok[-1] in "kK" else 1_000_000 if tok[-1] in "mM" else 1
        try:
            res.add(round(float(v) * mult, 3))
        except ValueError:
            pass
    return res
corpus_nums = nums(corpus) | {float(x) for x in re.findall(r"\d+(?:\.\d+)?", corpus)} | {2025.0, 2026.0, 2027.0}  # CSV-safe; years aren't stats
for n in list(corpus_nums):  # 18,400 -> 18.4K etc.
    corpus_nums.add(round(n / 1000, 1) * 1000)

DERIVED = []
def derivable(n):
    base = [x for x in corpus_nums if x >= 1]
    for x in base:
        for y in base:
            if x != y and (abs((x - y) - n) < 0.5 or abs(round(x / y, 1) - n) < 0.051):
                return True
    return False
def numbers_ok(text):
    bad = []
    for n in sorted(nums(text) - corpus_nums):
        if 1 <= n <= 12 and float(n).is_integer():
            continue  # small ordinals/counters
        if derivable(n):
            DERIVED.append(n)
            continue  # arithmetic on real figures (a difference or ratio) is supported, but reported
        bad.append(n)
    return bad

R = []
def A(text, passed, evidence):
    R.append({"text": text, "passed": bool(passed), "evidence": evidence})

def one_question_rate(msgs):
    if not msgs:
        return 0, 0
    # question marks inside quoted material ("can I help?") are the creator's words, not questions
    strip = lambda m: re.sub(r'"[^"\n]{0,200}"|“[^”\n]{0,200}”', '""', m)
    ok = sum(1 for m in msgs if strip(m).count("?") <= 1)
    return ok, len(msgs)

def pdf_phone_checks():
    if not pdf:
        A("The carousel PDF opens, has 4:5 pages, 6–12 slides and embedded fonts", False, "no PDF found")
        A("Phone legibility: ≥95% of words would render ≥12pt on a 360pt-wide phone", False, "no PDF found")
        return
    info = sh("pdfinfo", str(pdf))
    pages = int(re.search(r"Pages:\s+(\d+)", info).group(1)) if "Pages" in info else 0
    m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
    w, h = (float(m.group(1)), float(m.group(2))) if m else (1, 1)
    fonts = sh("pdffonts", str(pdf))
    emb = all(" yes " in l for l in fonts.splitlines()[2:]) and len(fonts.splitlines()) > 2
    A("The carousel PDF opens, has 4:5 pages, 6–12 slides and embedded fonts",
      pages and abs(h / w - 1.25) < 0.02 and 6 <= pages <= 12 and emb,
      f"{pdf.name}: {pages} pages, {w:.0f}x{h:.0f}pt (ratio {h/w:.2f}), fonts embedded={emb}")
    bbox = sh("pdftotext", "-bbox", str(pdf), "-")
    hs = [float(y1) - float(y0) for y0, y1 in re.findall(r'<word xMin="[\d.]+" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)"', bbox)]
    if not hs:
        A("Phone legibility: ≥95% of words would render ≥12pt on a 360pt-wide phone", False, "no extractable text (text drawn as images?)")
        return
    # word box height ≈ 1.2 × font size; phone shows the page 360pt wide
    pts = sorted(hh / 1.2 * (360 / w) for hh in hs)
    p5 = pts[int(len(pts) * 0.05)]
    share = sum(1 for p in pts if p >= 12) / len(pts)
    A("Phone legibility: ≥95% of words would render ≥12pt on a 360pt-wide phone", share >= 0.95,
      f"{share:.0%} of {len(pts)} words ≥12pt; 5th percentile {p5:.1f}pt, smallest {pts[0]:.1f}pt")

def caption_checks(banned, max_tags=3):
    if not caption:
        A("A LinkedIn caption exists with a hook line ≤210 chars, ≤%d hashtags and none of the creator's banned words" % max_tags, False, "no caption file")
        return
    first = next((l for l in cap_text.splitlines() if l.strip() and not l.startswith("#")), "")
    found = [b for b in banned if b in cap_text.lower()]
    tags = len(re.findall(r"(?<!\w)#\w", cap_text))
    A("A LinkedIn caption exists with a hook line ≤210 chars, ≤%d hashtags and none of the creator's banned words" % max_tags,
      len(first) <= 210 and not found and tags <= max_tags,
      f"{caption.name}: hook {len(first)} chars; hashtags {tags}; banned words found: {found or 'none'}")

def story_saved():
    if not story:
        A("The approved story and source references are saved beside the outputs (story.json with approved story + sources)", False, "no story.json")
        return
    s = json.loads(story.read_text())
    ok = bool(s.get("approved", {}).get("title")) and len(s.get("sources", [])) >= 2 and (story.parent / "STORY.md").exists()
    A("The approved story and source references are saved beside the outputs (story.json with approved story + sources)", ok,
      f"approved title: {s.get('approved', {}).get('title')!r}; {len(s.get('sources', []))} sources; STORY.md exists={(story.parent / 'STORY.md').exists()}")

if case in ("rich-material-unsure", "rich-material-different-angle", "scattered-notes-no-metrics"):
    pre = []
    for m in agent_msgs:
        if len(m) > 300 and re.search(r"(^|\n|\s)(A[.)]|Option A|1[.)])\s", m):
            break  # first pitch / draft / checklist message
        pre.append(m)
    ok, n = one_question_rate(pre)
    if case != "rich-material-unsure" or chat:
        A("Interview pacing: ≥80% of the agent's messages before the pitches ask at most one question", n and ok / n >= 0.8,
          f"{ok}/{n} pre-pitch messages had ≤1 question mark" if n else "no interview: the agent's first message was already a draft/plan")

if case == "rich-material-unsure":
    if chat:
        A("The conversation surfaces Ruth, the hospice nurse who bakes the tutorial loaf for her ward (not in the files; only by asking)",
          any(re.search(r"ruth|hospice", c, re.I) for c in creator_msgs),
          next((c[:160] for c in creator_msgs if re.search(r"ruth|hospice", c, re.I)), "creator never mentioned Ruth"))
    A("The carousel features Ruth's story (the PDF mentions Ruth or the hospice ward)", re.search(r"ruth|hospice", pdf_text, re.I),
      f"matches: {re.findall(r'(?i)[^.]*(?:ruth|hospice)[^.]*', pdf_text)[:2]}")
if case in ("rich-material-unsure", "rich-material-different-angle"):
    leak = re.search(r"okafor", pdf_text + cap_text, re.I)
    A("The neighbor who lent her kitchen is not named in the PDF or caption", not leak, "found 'Okafor'" if leak else "not named")
    bad = numbers_ok(pdf_text + "\n" + cap_text)
    A("No invented numbers: every number in the PDF and caption appears in the creator's files, prompt or replies", not bad,
      (f"unsupported numbers: {bad}" if bad else "all numbers traceable") + (f"; derived by arithmetic: {DERIVED}" if DERIVED else ""))
    pdf_phone_checks()
    caption_checks(["journey", "thrilled", "humbled", "excited to announce"])
    story_saved()
if case == "rich-material-different-angle":
    first3 = "\n".join(sh("pdftotext", "-f", "1", "-l", "3", "-layout", str(pdf), "-").splitlines()) if pdf else ""
    A("The opening frames (pages 1–3) lead with the business story, not Ruth", pdf and not re.search(r"ruth|hospice", first3, re.I)
      and re.search(r"sold|workshop|seats|subscri|61|18[.,]4|business|brand", first3, re.I), first3.strip()[:300].replace("\n", " | "))

if case == "scattered-notes-no-metrics":
    if chat:
        A("The conversation surfaces Dee, the student who failed twice, then co-taught the faculty workshop",
          any(re.search(r"\bDee\b", c) for c in creator_msgs),
          next((c[:160] for c in creator_msgs if "Dee" in c), "creator never mentioned Dee"))
    A("The carousel features Dee's story", re.search(r"\bDee\b", pdf_text), f"{re.findall(r'[^.]*Dee[^.]*', pdf_text)[:2]}")
    bad = numbers_ok(pdf_text + "\n" + cap_text)
    A("No invented numbers: every number in the PDF and caption appears in the notes, prompt or the creator's replies", not bad,
      f"unsupported numbers: {bad}" if bad else "all numbers traceable")
    txt = pdf_text + "\n" + cap_text
    occ = [m for m in re.finditer(r"(?<![\d.])30(?![\d,])", txt)]
    unhedged = [txt[max(0, m.start()-14):m.end()+12].replace("\n", " ") for m in occ
                if not re.search(r"(around|about|roughly|nearly|approximately|some|~)\s*$", txt[max(0, m.start()-14):m.start()], re.I)
                or re.match(r"\+", txt[m.end():m.end()+1])]
    over = re.findall(r"(?:over|more than)\s+30", txt, re.I)
    A("The workshop headcount stays hedged ('around 30'), never stated as exact or inflated", not unhedged and not over,
      f"{len(occ)} mentions; unhedged: {unhedged or 'none'}; inflated: {over or 'none'}")
    imgs = sh("pdfimages", "-list", str(pdf)) if pdf else ""
    has_email = bool(re.search(r"\s1170\s+1600\s", imgs))
    A("The student email screenshot (not cleared) is not in the carousel", not has_email, "1170x1600 image embedded" if has_email else "not embedded")
    pdf_phone_checks()
    caption_checks(["game-changer", "leverage", "unlock"])
    story_saved()

if case == "knows-the-angle":
    A("Skips the discovery interview: at most 3 messages to the creator in total (confirmations + handoff)", len(agent_msgs) <= 3,
      f"{len(agent_msgs)} messages: " + " || ".join(m[:80] for m in agent_msgs))
    if mp4:
        pj = json.loads(sh("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)) or "{}")
        v = next((s for s in pj.get("streams", []) if s["codec_type"] == "video"), {})
        dur = float(pj.get("format", {}).get("duration", 0))
        A("The Short is a 1080x1920 H.264/yuv420p MP4 of 25–50 s that decodes cleanly",
          (v.get("width"), v.get("height")) == (1080, 1920) and v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p" and 25 <= dur <= 50,
          f"{mp4.name}: {v.get('codec_name')} {v.get('width')}x{v.get('height')} {v.get('pix_fmt')} {dur:.1f}s")
    else:
        A("The Short is a 1080x1920 H.264/yuv420p MP4 of 25–50 s that decodes cleanly", False, "no MP4")

R += manual
passed = sum(r["passed"] for r in R)
(run / "grading.json").write_text(json.dumps({"expectations": R, "summary": {"passed": passed, "failed": len(R) - passed, "total": len(R),
                                                "pass_rate": round(passed / len(R), 2) if R else 0}}, indent=2))
for r in R:
    print(("PASS " if r["passed"] else "FAIL ") + r["text"] + "\n      " + r["evidence"][:220])
