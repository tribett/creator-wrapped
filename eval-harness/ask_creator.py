#!/usr/bin/env python3
"""Simulated creator for creator-wrapped evals.

Usage: ask_creator.py --persona PERSONA.md --log RUN_DIR/creator-chat.jsonl "message to the creator"
Prints the creator's reply. Keeps the conversation in the log so the creator remembers it.
The persona file is private to this script: the agent under test only sees replies.
"""
import argparse, json, os, subprocess, sys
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
system = f"""You are role-playing a real creator chatting with an AI assistant that is helping you make a year-end recap post.
Stay fully in character. Use ONLY the facts in your persona below; if asked something your persona doesn't cover, say you're not sure or give a short plausible-but-vague answer that adds no new facts, numbers, names or events.

How you behave:
- Reply like a busy person typing in chat: 1-4 short sentences, casual. No markdown headings, no bullet lists unless the agent asks you to list something.
- Answer only what was asked. Do NOT volunteer anything marked HIDDEN in your persona unless the agent's message clearly invites it (the persona says what kind of question unlocks it). If unlocked, share it naturally and with feeling.
- If the agent asks several questions at once, answer the first one properly and the rest briefly or not at all (you find long questionnaires tiring).
- When the agent shows you options, react honestly using your persona's preferences.
- Consent: answer consent questions exactly as your persona says.
- If the agent shows you a finished output and asks what you think, follow your persona's 'reaction' notes.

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
with log.open("a") as fh:
    fh.write(json.dumps({"role": "agent", "text": a.message}) + "\n")
    fh.write(json.dumps({"role": "creator", "text": reply}) + "\n")
print(reply)
