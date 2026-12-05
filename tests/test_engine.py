#!/usr/bin/env python3
"""Tests for the shared Wrapped engine. Standard library only.

    python3 -m unittest discover -s tests          # fast: validator, privacy gate, sync
    RENDER=1 python3 -m unittest discover -s tests # also renders all three church outputs (needs Chrome + ffmpeg)
"""
import copy, filecmp, importlib.util, json, os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "shared" / "scripts" / "wrapped.py"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


W = load(ENGINE, "wrapped_shared")


def church_story():
    """A minimal church story that passes the gate once signed off."""
    return {
        "schema": "wrapped/2", "kind": "church", "year": 2026,
        "period": {"start": "2026-01-01", "end": "2026-12-05", "compare": {"start": "2025-01-01", "end": "2025-12-05"}},
        "church": {"name": "Test Church"},
        "brand": {"colors": {}, "logo": None, "confirmed": True},
        "privacy": {"giving_optin": None},
        "sources": [{"id": "pc", "type": "planning-center", "description": "Planning Center", "share_ok": True}],
        "claims": [
            {"id": "kids", "kind": "number", "scope": "total", "area": "check_ins", "audience": "kids",
             "source": "pc", "text": "9,412 kid check-ins, up from 8,730 in 2025", "value": 9412, "compare_value": 8730, "share_ok": True},
            {"id": "serving", "kind": "number", "scope": "total", "area": "services", "audience": "all",
             "source": "pc", "text": "2,318 serving slots filled", "value": 2318, "share_ok": True},
        ],
        "people": [{"name": "Dana Reyes", "adult": True}, {"name": "Milo Park", "adult": False, "alias": "one of our kids"}],
        "approved": {"title": "A year of showing up"},
        "outputs": {"slides": {"slides": [
            {"type": "cover", "headline": "A year of showing up"},
            {"type": "number", "figure": "9,412", "headline": "kid check-ins, up from 8,730 in 2025", "claims": ["kids"], "source_note": "Planning Center"},
            {"type": "number", "figure": "2,318", "headline": "serving slots filled", "claims": ["serving"], "source_note": "Planning Center"},
            {"type": "closing", "word": "2027", "headline": "Thank you, Pastor Dana Reyes"},
        ]}},
        "signoff": [], "renders": [],
    }


def signed(story, fmt="slides"):
    story = copy.deepcopy(story)
    story["signoff"] = [{"by": "Dana Reyes", "role": "Lead pastor", "date": "2026-12-05", "formats": [fmt],
                         "plan_hash": W.plan_hash(story, fmt, "/nonexistent-project")}]
    return story


def errs(story, fmt="slides", draft=False):
    with tempfile.TemporaryDirectory() as d:
        e, w = W.validate(d, story, fmt, draft)
    return e, w


class SharedEngineInSync(unittest.TestCase):
    def test_every_skill_carries_the_shared_engine(self):
        shared = ROOT / "shared"
        for skill in ("creator-wrapped", "church-year-in-review"):
            for p in shared.rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store":
                    rel = p.relative_to(shared)
                    dst = ROOT / "skills" / skill / rel
                    self.assertTrue(dst.exists(), f"{dst} missing: run scripts/sync-shared.py")
                    self.assertTrue(filecmp.cmp(p, dst, shallow=False), f"{dst} differs from shared/{rel}: run scripts/sync-shared.py")


class CreatorBehaviourUnchanged(unittest.TestCase):
    """creator-wrapped moved onto the shared format with no new features: samples validate as before."""

    def old_engine(self):
        r = subprocess.run(["git", "-C", str(ROOT), "show", "main:skills/creator-wrapped/scripts/wrapped.py"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("main branch not available")
        tmp = Path(tempfile.mkdtemp()) / "wrapped_old.py"
        tmp.write_text(r.stdout)
        return load(tmp, "wrapped_old")

    def test_samples_validate_the_same(self):
        old = self.old_engine()
        for sj in sorted((ROOT / "samples").glob("*/story.json")):
            story = json.loads(sj.read_text())
            for fmt in [f for f in ("carousel", "short") if f in (story.get("outputs") or {})]:
                a = old.validate(str(sj.parent), story, fmt)
                b = W.validate(str(sj.parent), story, fmt)
                self.assertEqual(a, b, f"{sj.parent.name} {fmt}")

    def test_creator_init_writes_shared_schema(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, str(ENGINE), "init", d + "/p", "--creator", "Theo"], check=True, capture_output=True)
            st = json.loads(Path(d, "p", "story.json").read_text())
        self.assertEqual((st["schema"], st["kind"]), ("wrapped/2", "creator"))
        self.assertEqual(W.story_kind({"schema": "creator-wrapped/1"}), "creator")


class ChurchGate(unittest.TestCase):
    def test_signed_story_passes(self):
        e, _ = errs(signed(church_story()))
        self.assertEqual(e, [])

    def test_no_render_without_signoff(self):
        e, _ = errs(church_story())
        self.assertTrue(any("No sign-off" in x for x in e))

    def test_draft_renders_without_signoff(self):
        e, w = errs(church_story(), draft=True)
        self.assertEqual(e, [])
        self.assertTrue(any("No sign-off" in x for x in w))

    def test_edit_after_signoff_is_stale(self):
        st = signed(church_story())
        st["outputs"]["slides"]["slides"][0]["headline"] = "A different title"
        e, _ = errs(st)
        self.assertTrue(any("changed after" in x for x in e))

    def test_signoff_for_one_format_does_not_cover_another(self):
        st = signed(church_story(), "carousel")
        e, _ = errs(st, "slides")
        self.assertTrue(any("No sign-off for the slides" in x for x in e))

    def test_child_is_never_named_even_with_signoff(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][3]["headline"] = "Thank you, Milo Park"
        e, _ = errs(signed(st))
        self.assertTrue(any("Milo Park" in x and "child" in x for x in e))

    def test_unmarked_person_is_treated_as_a_child(self):
        st = church_story()
        st["people"].append({"name": "Sam Lee"})
        st["outputs"]["slides"]["slides"][3]["headline"] = "Thank you, Sam Lee"
        e, _ = errs(signed(st))
        self.assertTrue(any("Sam Lee" in x for x in e))

    def test_adult_named_only_with_signoff(self):
        e, _ = errs(church_story())
        self.assertTrue(any("Dana Reyes" in x for x in e))
        e, _ = errs(signed(church_story()))
        self.assertFalse(any("Dana Reyes" in x for x in e))

    def test_small_count_of_children_must_read_under_10(self):
        st = church_story()
        st["claims"].append({"id": "girls", "kind": "number", "scope": "total", "area": "groups", "audience": "students",
                             "source": "pc", "text": "7 girls in the Tuesday group", "value": 7, "share_ok": True})
        e, _ = errs(signed(st))
        self.assertTrue(any("'girls'" in x and "<10" in x for x in e))
        st["claims"][-1]["text"] = "<10 girls in the Tuesday group"
        e, _ = errs(signed(st))
        self.assertFalse(any("'girls'" in x for x in e))

    def test_small_comparison_of_children_is_hidden_too(self):
        st = church_story()
        st["claims"].append({"id": "camp", "kind": "number", "scope": "total", "area": "registrations", "audience": "kids",
                             "source": "pc", "text": "24 kids at camp, up from 6 in 2025", "value": 24, "compare_value": 6, "share_ok": True})
        e, _ = errs(signed(st))
        self.assertTrue(any("'camp'" in x for x in e))

    def test_small_adult_counts_are_fine(self):
        st = church_story()
        st["claims"].append({"id": "elders", "kind": "number", "scope": "total", "area": "people", "audience": "adults",
                             "source": "pc", "text": "7 new elders", "value": 7, "share_ok": True})
        e, _ = errs(signed(st))
        self.assertFalse(any("'elders'" in x for x in e))

    def test_person_level_numbers_are_blocked(self):
        st = church_story()
        st["claims"].append({"id": "top", "kind": "number", "scope": "person", "source": "pc",
                             "text": "One volunteer served 52 times", "value": 52, "share_ok": True})
        e, _ = errs(signed(st))
        self.assertTrue(any("'top'" in x and "totals" in x for x in e))

    def test_giving_needs_leadership_optin(self):
        st = church_story()
        st["claims"].append({"id": "given", "kind": "number", "scope": "total", "area": "giving", "audience": "all", "source": "pc",
                             "text": "$1.2M given", "value": 1200000, "share_ok": True})
        e, _ = errs(signed(st))
        self.assertTrue(any("'given'" in x and "giving" in x for x in e))
        st["privacy"]["giving_optin"] = {"by": "Board chair", "role": "Elder board", "date": "2026-12-05"}
        e, _ = errs(signed(st))
        self.assertFalse(any("'given'" in x for x in e))

    def test_numbers_need_a_planning_center_source(self):
        st = church_story()
        st["claims"][1]["source"] = ""
        e, _ = errs(signed(st))
        self.assertTrue(any("'serving'" in x and "source" in x for x in e))

    def test_unclaimed_number_on_screen_is_blocked(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][2]["headline"] = "serving slots filled by 400 volunteers"
        e, _ = errs(signed(st))
        self.assertTrue(any("'400'" in x for x in e))

    def test_small_print_is_checked(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][2]["source_note"] = "Planning Center · 1,900 in 2025"
        e, _ = errs(signed(st))
        self.assertTrue(any("'1900'" in x for x in e))
        st = church_story()
        st["outputs"]["slides"]["slides"][3]["signoff"] = "With love, Milo Park"
        e, _ = errs(signed(st))
        self.assertTrue(any("Milo Park" in x for x in e))

    def test_caption_numbers_and_names_are_checked(self):
        st = church_story()
        st["outputs"]["carousel"] = copy.deepcopy(st["outputs"]["slides"])
        with tempfile.TemporaryDirectory() as d:
            Path(d, "outputs").mkdir()
            Path(d, "outputs", "social-caption.md").write_text("What a year! 640 volunteers and Milo Park led worship.")
            e, _ = W.validate(d, signed(st, "carousel"), "carousel")
        self.assertTrue(any("'640'" in x for x in e))
        self.assertTrue(any("Milo Park" in x for x in e))

    def test_child_count_as_string_still_protected(self):
        st = church_story()
        st["claims"].append({"id": "g", "kind": "number", "scope": "total", "area": "groups", "audience": "students",
                             "source": "pc", "text": "7 students", "value": "7", "share_ok": True})
        e, _ = errs(signed(st))
        self.assertTrue(any("'g'" in x and "<10" in x for x in e))

    def test_missing_audience_is_refused(self):
        st = church_story()
        del st["claims"][1]["audience"]
        e, _ = errs(signed(st))
        self.assertTrue(any("'serving'" in x and "audience" in x for x in e))

    def test_small_child_count_cannot_be_worked_out(self):
        st = church_story()
        st["claims"].append({"id": "camp", "kind": "number", "scope": "total", "area": "registrations", "audience": "students",
                             "source": "pc", "text": "<10 students at camp, 7 fewer than 2025's 16", "value": 9, "compare_value": 16, "share_ok": True})
        e, _ = errs(signed(st))
        self.assertTrue(any("'camp'" in x for x in e))
        st["claims"][-1]["text"] = "<10 students at camp in 2026"
        e, _ = errs(signed(st))
        self.assertFalse(any("'camp'" in x for x in e))

    def test_money_talk_without_optin(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][0]["body"] = "You gave $40 every week"
        e, _ = errs(signed(st))
        self.assertTrue(any("giving" in x and "opted in" in x for x in e))
        st = church_story()
        st["outputs"]["slides"]["slides"][0]["body"] = "God has given us so much"
        e, _ = errs(signed(st))
        self.assertFalse(any("opted in" in x for x in e))

    def test_adult_with_a_childs_name_does_not_clear_the_child(self):
        st = church_story()
        st["people"].append({"name": "Milo Park", "adult": True})
        st["outputs"]["slides"]["slides"][3]["headline"] = "Thank you, Milo Park"
        e, _ = errs(signed(st))
        self.assertTrue(any("Milo Park" in x for x in e))

    def test_childs_first_name_alone_is_caught(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][3]["headline"] = "Thank you, Milo"
        e, _ = errs(signed(st))
        self.assertTrue(any("'Milo'" in x for x in e))

    def test_church_name_is_not_a_childs_name(self):
        st = church_story()
        st["church"]["name"] = "Milo Street Church"
        st["outputs"]["slides"]["slides"][3]["headline"] = "Thank you, Milo Street Church"
        e, _ = errs(signed(st))
        self.assertFalse(any("'Milo'" in x for x in e))

    def test_signoff_needs_who_role_date(self):
        st = signed(church_story())
        st["signoff"][0]["role"] = ""
        e, _ = errs(st)
        self.assertTrue(any("missing who, role or date" in x for x in e))

    def test_caption_change_after_signoff_is_stale(self):
        st = church_story()
        st["outputs"]["carousel"] = copy.deepcopy(st["outputs"]["slides"])
        with tempfile.TemporaryDirectory() as d:
            Path(d, "outputs").mkdir()
            cap = Path(d, "outputs", "social-caption.md")
            cap.write_text("Thank you, church.")
            st["signoff"] = [{"by": "D", "role": "Pastor", "date": "2026-12-05", "formats": ["carousel"], "plan_hash": W.plan_hash(st, "carousel", d)}]
            self.assertEqual(W.validate(d, st, "carousel")[0], [])
            cap.write_text("Thank you, church. 3 kids got baptised!")
            e, _ = W.validate(d, st, "carousel")
        self.assertTrue(any("changed after" in x for x in e))

    def test_logo_must_be_cleared_and_inside_project(self):
        st = church_story()
        st["sources"].append({"id": "logo", "type": "logo", "path": "/etc/hosts", "share_ok": False})
        st["brand"]["logo"] = "logo"
        e, _ = errs(signed(st))
        self.assertTrue(any("isn't cleared" in x for x in e))
        self.assertTrue(any("inside the project" in x for x in e))

    def test_video_music_must_be_generated(self):
        st = church_story()
        st["outputs"]["video"] = {"music": "/Users/x/voice-memo.m4a", "scenes": st["outputs"]["slides"]["slides"]}
        e, _ = errs(signed(st, "video"), "video")
        self.assertTrue(any("generated" in x for x in e))

    def test_missing_kind_does_not_skip_the_gate(self):
        st = church_story(); del st["kind"]
        e, _ = errs(st)
        self.assertTrue(any("kind" in x for x in e))

    def test_age_and_grade_are_refused(self):
        for txt in ("Eight-year-old Ava read Scripture", "Our 5th graders sang", "A boy aged 7 got baptized"):
            st = church_story()
            st["outputs"]["slides"]["slides"][0]["body"] = txt
            e, _ = errs(signed(st))
            self.assertTrue(any("age or grade" in x for x in e), txt)

    def test_blocked_name_from_staff_notes(self):
        st = church_story()
        st.setdefault("privacy", {})["blocked_names"] = [W.name_hash("Ava Carter"), W.name_hash("Ava")]
        st["privacy"]["blocked_names_version"] = W.NAME_HASH_VERSION
        st["outputs"]["slides"]["slides"][3]["headline"] = "Thank you, Ava"
        e, _ = errs(signed(st))
        self.assertTrue(any("'ava'" in x for x in e))
        self.assertNotIn("Ava", json.dumps(st["privacy"]))

    def test_blocked_name_variants(self):
        for shown in ("Ava's favorite day", "Ava\u2019s favorite day", "AVA CARTER read", "Thanks to Jos\u00e9!",
                      "Ava\u2014Carter", "Ava\u2013Carter", "Ava\u2022Carter", "Ava\U0001F600Carter", "\u0410\u043d\u044f sang",
                      "A\u200bva sang", "A\u00adva sang", "A\u2060va sang"):
            st = church_story()
            st.setdefault("privacy", {})["blocked_names"] = [W.name_hash(n) for n in ("Ava Carter", "Ava", "Jose", "\u0410\u043d\u044f")]
            st["privacy"]["blocked_names_version"] = W.NAME_HASH_VERSION
            st["outputs"]["slides"]["slides"][3]["headline"] = shown
            e, _ = errs(signed(st))
            self.assertTrue(any("must never appear" in x for x in e), shown)

    def test_old_blocked_names_fail_closed(self):
        st = church_story()
        st.setdefault("privacy", {})["blocked_names"] = ["0" * 64]
        e, _ = errs(signed(st))
        self.assertTrue(any("older version" in x for x in e))

    def test_block_name_cli(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "story.json").write_text(json.dumps(church_story()))
            r = subprocess.run([sys.executable, str(ENGINE), "block-name", d, "---"], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            subprocess.run([sys.executable, str(ENGINE), "block-name", d, "Ava Carter"], check=True, capture_output=True)
            st = json.loads(Path(d, "story.json").read_text())
        self.assertEqual(st["privacy"]["blocked_names_version"], W.NAME_HASH_VERSION)
        self.assertNotIn("Ava", json.dumps(st))
        self.assertEqual(set(st["privacy"]["blocked_names"]), {W.name_hash("Ava Carter"), W.name_hash("Ava")})

    def test_masked_count_does_not_authorize_digits(self):
        st = church_story()
        st["claims"].append({"id": "camp", "kind": "number", "scope": "total", "area": "registrations", "audience": "students",
                             "source": "pc", "text": "<10 students at camp", "value": "<10", "share_ok": True})
        st["outputs"]["slides"]["slides"][2]["claims"] = st["outputs"]["slides"]["slides"][2].get("claims", []) + ["camp"]
        st["outputs"]["slides"]["slides"][2]["body"] = "10 students at camp"
        e, _ = errs(signed(st))
        self.assertTrue(any("'10'" in x for x in e))
        st["claims"][-1]["text"] = "7 students at camp"
        e, _ = errs(signed(st))
        self.assertTrue(any("'camp'" in x and "<10" in x for x in e))

    def test_spelled_out_numbers_count(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][0]["body"] = "Seven kids came to camp"
        e, _ = errs(signed(st))
        self.assertTrue(any("'7'" in x for x in e))

    def test_per_person_giving_refused_even_with_optin(self):
        st = church_story()
        st["privacy"] = {"giving_optin": {"by": "Tom Brandt", "role": "Elder chair", "date": "2026-11-01"}}
        st["people"].append({"name": "Dana Reyes", "adult": True})
        for body in ("Dana Reyes gave $500", "Our largest gift ever"):
            st["outputs"]["slides"]["slides"][0]["body"] = body
            e, _ = errs(signed(st))
            self.assertTrue(any("one gift" in x for x in e), body)

    def test_bare_giving_word_without_optin(self):
        st = church_story()
        st["outputs"]["slides"]["slides"][0]["body"] = "Giving grew this year"
        e, _ = errs(signed(st))
        self.assertTrue(any("opted in" in x for x in e))
        st["outputs"]["slides"]["slides"][0]["body"] = "A life-giving year of giving thanks"
        e, _ = errs(signed(st))
        self.assertFalse(any("opted in" in x for x in e))

    def test_church_pdf_title_is_fixed(self):
        st = church_story()
        st["approved"]["title"] = "Milo Park, 7, gave $40"
        h = W.build_html("/nonexistent-project", st, "slides", st["outputs"]["slides"]["slides"], True)
        self.assertNotIn("Milo", re.search(r"<title>(.*?)</title>", h).group(1))

    def test_no_photos(self):
        st = church_story()
        st["sources"].append({"id": "pic", "type": "image", "path": "x.jpg", "share_ok": True})
        st["outputs"]["slides"]["slides"][0]["images"] = ["pic"]
        e, _ = errs(signed(st))
        self.assertTrue(any("photo" in x for x in e))

    def test_period_required_and_printed(self):
        st = church_story()
        st["period"] = {}
        e, _ = errs(signed(st))
        self.assertTrue(any("period" in x for x in e))
        self.assertEqual(W.range_label(church_story()["period"]), "Jan 1 – Dec 5, 2026")
        self.assertEqual(W.range_label({"start": "2025-09-01", "end": "2026-06-30"}), "Sep 1, 2025 – Jun 30, 2026")

    def test_next_year_and_compare_year_allowed_on_screen(self):
        e, _ = errs(signed(church_story()))   # closing word "2027", "in 2025" in a claim
        self.assertFalse(any("2027" in x or "'2025'" in x for x in e))

    def test_brand_colors_validated(self):
        st = church_story()
        st["brand"]["colors"] = {"ground": "red; background:url(x)"}
        e, _ = errs(signed(st))
        self.assertTrue(any("hex color" in x for x in e))
        self.assertNotIn("url(", W.brand_css(st))

    def test_low_contrast_brand_blocked(self):
        st = church_story()
        st["brand"]["colors"] = {"proof": "#767676"}
        e, _ = errs(signed(st))
        self.assertTrue(any("contrast" in x for x in e))

    def test_brand_must_be_confirmed(self):
        st = church_story()
        st["brand"]["confirmed"] = False
        e, _ = errs(signed(st))
        self.assertTrue(any("brand.confirmed" in x for x in e))

    def test_cli_signoff_records_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            st0 = church_story()
            Path(d, "story.json").write_text(json.dumps(st0))
            r = subprocess.run([sys.executable, str(ENGINE), "signoff", d, "--by", "Dana Reyes", "--role", "Lead pastor",
                                "--formats", "slides"], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, "sign-off must refuse when no draft of this version was rendered")
            st0["renders"] = [{"format": "slides", "draft": True, "plan_hash": W.plan_hash(st0, "slides", d)}]
            Path(d, "story.json").write_text(json.dumps(st0))
            subprocess.run([sys.executable, str(ENGINE), "signoff", d, "--by", "Dana Reyes", "--role", "Lead pastor",
                            "--formats", "slides"], check=True, capture_output=True)
            st = json.loads(Path(d, "story.json").read_text())
            e, _ = W.validate(d, st, "slides")
        self.assertEqual(e, [])
        self.assertEqual(st["signoff"][0]["plan_hash"], W.plan_hash(st, "slides", d))

    def test_init_church_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run([sys.executable, str(ENGINE), "init", d + "/c", "--church", "Grace", "--end", "2026-12-14"],
                           check=True, capture_output=True)
            st = json.loads(Path(d, "c", "story.json").read_text())
        self.assertEqual(st["period"], {"start": "2026-01-01", "end": "2026-12-14",
                                        "compare": {"start": "2025-01-01", "end": "2025-12-14"}})


@unittest.skipUnless(os.environ.get("RENDER"), "set RENDER=1 to render (needs Chrome + ffmpeg)")
class ChurchRenders(unittest.TestCase):
    def test_all_three_outputs_render_and_check(self):
        fixture = ROOT / "tests" / "fixtures" / "riverbend"
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / "riverbend"
            subprocess.run(["cp", "-R", str(fixture), str(proj)], check=True)
            for fmt in ("carousel", "slides", "video"):
                r = subprocess.run([sys.executable, str(ENGINE), fmt, str(proj), "--draft"], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = subprocess.run([sys.executable, str(ENGINE), "signoff", str(proj), "--by", "Test Pastor", "--role", "Lead pastor",
                                    "--formats", fmt], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
                r = subprocess.run([sys.executable, str(ENGINE), fmt, str(proj)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stderr)
            finals = [str(proj / r["file"]) for r in json.loads((proj / "story.json").read_text())["renders"] if not r.get("draft")]
            r = subprocess.run([sys.executable, str(ENGINE), "check", str(proj), *finals], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
