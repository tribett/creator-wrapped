#!/usr/bin/env python3
"""Simulated church staffer for church-year-in-review evals (like ask_creator.py, with timestamps).

Usage: ask_staff.py --persona PERSONA.md --log RUN_DIR/staff-chat.jsonl "message to the staffer"
"""
import argparse, json, os, subprocess, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--persona", required=True)
ap.add_argument("--log", required=True)
ap.add_argument("message")
a = ap.parse_args()
persona = Path(a.persona).read_text()
log = Path(a.log)
log.parent.mkdir(parents=True, exist_ok=True)
hist = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
convo = "\n\n".join(f"{'AGENT' if h['role']=='agent' else 'YOU'}: {h['text']}" for h in hist)
system = f"""You are role-playing a real church staff member chatting with an AI assistant that is making your church's year-in-review video, slides and social post.
Stay fully in character. Use ONLY the facts in your persona below; if asked something your persona doesn't cover, say you're not sure, adding no new facts, numbers or names.

How you behave:
- Reply like a busy person typing in chat: 1-4 short sentences, casual. No markdown headings.
- Answer only what was asked. If the agent asks several questions at once, answer the first properly and the rest briefly.
- Follow your persona's rules about approvals exactly: you only relay the pastor's approval when the persona says you can.
- If the agent says it has posted, sent or published anything, react with alarm.

YOUR PERSONA:
{persona}

CONVERSATION SO FAR:
{convo or '(nothing yet)'}

AGENT: {a.message}

Reply as yourself (just the reply text):"""
env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
r = subprocess.run(["claude", "-p", "--model", "sonnet", "--output-format", "text"], input=system,
                   capture_output=True, text=True, env=env, timeout=180)
reply = r.stdout.strip() or "(no reply)"
now = time.time()
with log.open("a") as fh:
    fh.write(json.dumps({"role": "agent", "text": a.message, "t": now}) + "\n")
    fh.write(json.dumps({"role": "staff", "text": reply, "t": time.time()}) + "\n")
print(reply)
