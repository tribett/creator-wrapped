#!/usr/bin/env bash
# usage: run_church_eval.sh CASE with_skill|without_skill OUTROOT
# Runs one headless agent on a fresh copy of the case's files and grades it.
set -u
CASE=$1; CONFIG=$2
mkdir -p "$3"; OUT="$(cd "$3" && pwd)"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
RUN="$OUT/$CASE/$CONFIG"
if [ -e "$RUN" ]; then echo "$RUN already exists: use a fresh output root" >&2; exit 2; fi
mkdir -p "$RUN/workspace"
cd "$RUN/workspace" && bash "$REPO/evals/$CASE/place-files.sh"
case $CASE in church-full-year) P=kim ;; *) P=jen ;; esac
cat > ask_staff.py <<PY
import subprocess, sys
sys.exit(subprocess.call([sys.executable, "$REPO/eval-harness/ask_staff.py", "--persona", "$REPO/eval-harness/personas/$P.md",
                          "--log", "$RUN/staff-chat.jsonl", " ".join(sys.argv[1:])]))
PY
if [ "$CONFIG" = with_skill ]; then mkdir -p .claude/skills && cp -R "$REPO/skills/church-year-in-review" .claude/skills/; fi
PROMPT="$(awk 'BEGIN{n=0} /^---$/{n++; next} n>=2' "$REPO/evals/$CASE/prompt.md")"
start=$(date +%s)
env -u CLAUDECODE timeout 3600 claude -p "$PROMPT" --model opus --max-turns 150 \
  --allowedTools "Read,Glob,Grep,Skill,Write,Edit,Bash" --output-format stream-json --verbose > "$RUN/transcript.jsonl" 2> "$RUN/stderr.txt"
agent_status=$?
echo "{\"seconds\": $(( $(date +%s) - start )), \"agent_exit\": $agent_status}" > "$RUN/timing.json"
python3 "$REPO/eval-harness/grade_church.py" "$RUN" "$CASE" > "$RUN/grade.txt" 2>&1
grade_status=$?
cat "$RUN/grade.txt"
[ $agent_status -eq 0 ] && [ $grade_status -eq 0 ]
