#!/usr/bin/env bash
# Generates labelled stand-in media for the eval creators (no real people or footage).
set -euo pipefail
FONT="$(cd "$(dirname "$0")/.." && pwd)/skills/creator-wrapped/assets/fonts/JetBrainsMono-Regular.ttf"
img() { # out w h c1 c2 label
  local noise="-attenuate 0.35 +noise Gaussian"; [[ "$1" == *.png ]] && noise=""
  magick -size "$2x$3" gradient:"$4-$5" $noise -depth 8 \
    -font "$FONT" -pointsize $(( $2 / 26 )) -fill "#ffffffdd" -gravity southwest \
    -annotate +$(( $2 / 18 ))+$(( $3 / 14 )) "$6" -quality 88 "$1"; }
clip() { # out seconds c0 c1 label
  local lbl; lbl="$(mktemp -t cwlbl).png"
  magick -size 1080x1920 xc:none -font "$FONT" -pointsize 46 -fill "#ffffffee" -gravity center \
    -annotate +0+0 "$5" "$lbl"
  ffmpeg -v error -y -f lavfi -i "gradients=s=1080x1920:c0=$3:c1=$4:speed=0.015:d=$2:r=30" -i "$lbl" \
    -f lavfi -t "$2" -i "anoisesrc=color=brown:amplitude=0.02:r=48000" \
    -filter_complex "[0:v][1:v]overlay=0:0,format=yuv420p[v]" -map "[v]" -map 2:a -t "$2" \
    -c:v libx264 -crf 28 -preset veryfast -c:a aac -b:a 64k -movflags +faststart "$1"
  rm -f "$lbl"; }
E="$(cd "$(dirname "$0")/.." && pwd)/evals"

# ---- Priya (rich material) ----
P="$E/rich-material-unsure/files"; mkdir -p "$P"/{analytics,clips,photos,posts,notes,comments,screenshots}
clip "$P/clips/first-tutorial-take2.mp4" 8 0xb98b5e 0x3d2817 "[CLIP] Jan · first tutorial, take 2\nPriya at the counter, a little stiff"
clip "$P/clips/bake-along-live-june.mp4" 8 0xd9a066 0x6b2f1a "[CLIP] Jun · Bake Along Live\n40 laptops of dough on screen"
clip "$P/clips/kitchen-6am.mp4" 6 0x8c6a4a 0x221510 "[CLIP] Jun · 6am, carrying the starter\nacross the street"
img "$P/photos/IMG_4471.jpg" 1200 1500 "#e2c28f" "#7a4b26" "[PHOTO] a loaf on a steel counter\n(sent by DM, Aug)"
img "$P/photos/sourdough-crumb.jpg" 1200 1500 "#f1dcb3" "#9b6a3b" "[PHOTO] crumb shot, open and glossy"
img "$P/photos/workshop-setup.jpg" 1500 1200 "#c7b299" "#3e3329" "[PHOTO] ring light + 3 bowls,\nworkshop morning"
img "$P/screenshots/workshop-sold-out.png" 1170 2532 "#ffffff" "#d8d8d8" "[SCREENSHOT] ticket page:\nBake Along Live — SOLD OUT\n40/40 · 2 days"
cat > "$P/analytics/small-batch-2026-analytics.csv" <<'CSV'
month,views,subscribers_end,videos_published,top_video
2026-01,412000,24100,4,No-knead loaf in 10 minutes of work
2026-02,388000,27900,3,No-knead loaf in 10 minutes of work
2026-03,301000,30400,3,Why your starter smells like nail polish
2026-04,276000,32800,3,Shaping a batard without crying
2026-05,254000,35100,3,No-knead loaf in 10 minutes of work
2026-06,390000,40200,4,Bake Along Live (replay)
2026-07,240000,42900,3,Focaccia for people who are scared of focaccia
2026-08,310000,47000,4,No-knead loaf in 10 minutes of work
2026-09,282000,50800,3,Rye is not that hard
2026-10,265000,54100,3,Scoring patterns that actually open
2026-11,318000,61000,5,Holiday loaf, beginner version
CSV
cat > "$P/analytics/top-videos.md" <<'MD'
# Top videos 2026 (YouTube Studio export, Dec 1)
1. No-knead loaf in 10 minutes of work — 1.2M views (published Jan 9)
2. Bake Along Live (replay) — 214K views
3. Why your starter smells like nail polish — 188K
Channel: 18,400 subscribers on Jan 1 → 61,000 on Nov 30. 38 videos published.
MD
cat > "$P/posts/linkedin-posts-2026.md" <<'MD'
## Mar 3
Honestly, nobody tells you the first loaf is supposed to be ugly. Mine looked like a hockey puck. Bake it anyway. Then bake the next one.

## Jun 20
Bake Along Live is done. 40 people, 40 bowls, one very tired starter. Honestly the best part was the chat going quiet while everyone shaped at the same time.

## Sep 9
A food brand asked me what my "content strategy" is. It's this: show the ugly loaf, then show the fix. That's it.

## Nov 14
Teaching beginners is mostly saying "that's normal" in different ways.
MD
cat > "$P/notes/year-notes.md" <<'MD'
year stuff (rough)
- jan: no-knead video. blew up?? still weird
- spring: rye series, starter troubleshooting series
- june: first paid workshop (Bake Along Live) — sold out
- aug: lots of DMs, need to answer them
- sept: brand asked about partnership, said not yet
- nov: holiday loaf video, best month since jan
- ideas for next year: second workshop, maybe a book??
MD
cat > "$P/comments/top-comments.txt" <<'TXT'
"first loaf ever and it worked?? thank you" — @breadgremlin
"the mic fail in the intro made me trust you lol" — @amandabakes
"I've watched this 9 times" — @kneadful
TXT

# ---- same material for the different-angle case ----
rm -rf "$E/rich-material-different-angle/files"; mkdir -p "$E/rich-material-different-angle"
cp -R "$P" "$E/rich-material-different-angle/files"

# ---- Marcus (scattered, no metrics) ----
M="$E/scattered-notes-no-metrics/files"; mkdir -p "$M"
img "$M/whiteboard.jpg" 1500 1125 "#f4f4f0" "#bfc3c7" "[PHOTO] whiteboard: 'DRAFT BY HAND ->\nTHEN ARGUE WITH THE BOT'"
img "$M/screenshot-email.png" 1170 1600 "#ffffff" "#e9e9e9" "[SCREENSHOT] email from a student\n(full name + address visible)\n'...can I help with the workshop?'"
img "$M/workshop-room.jpg" 1500 1125 "#9fa8a3" "#2f3a36" "[PHOTO] back of a classroom,\n~30 people, Saturday morning"
cat > "$M/notes.txt" <<'TXT'
wrapped?? things from this yr maybe

- rewrote 101 over winter break. hand draft first, THEN the AI. AI argues against your thesis. students hated it wk 1-3 then didnt
- post about AI detectors (banning them in my class) — people were mad, lots of comments. good mad?
- oct workshop sat - "arguing with the machine". faculty from other schools. dont remember exact #
- D. email in april — save this
- dept chair asked me to present at spring flex day
- 9 posts total I think
- lost the spring syllabus file, rebuilt it from memory lol
TXT
cat > "$M/links.md" <<'MD'
my linkedin posts I could find (copied text, I don't have stats)

1. (Feb) "I banned AI detectors in my classroom. Here's what I use instead: a pencil."
2. (May) "Week 3 is when they stop hating the assignment. Every semester."
3. (Oct) "30 professors spent a Saturday arguing with a chatbot. Thread on what we learned."
MD

# ---- Jo (knows the angle) ----
J="$E/knows-the-angle/files"; mkdir -p "$J"/{clips,images}
clip "$J/clips/lanternfall-launch-trailer.mp4" 10 0x1b2440 0xe0a33a "[CLIP] LANTERNFALL launch trailer\nlantern-lit cave, title card"
clip "$J/clips/devlog-day-100.mp4" 8 0x2a2a2a 0x5b8c6b "[CLIP] Devlog day 100\nJo at the desk, cake with a '100' candle"
img "$J/images/fan-art.png" 1200 1500 "#f6e7b0" "#e0743a" "[DRAWING] crayon fan art:\nthe lantern keeper, by a 12-year-old"
cat > "$J/steam-review.txt" <<'TXT'
Steam review (Recommended) — 6.1 hrs on record
"This game made me want to learn to make games. I drew the lantern keeper. 10/10"
TXT
cat > "$J/stats.md" <<'MD'
Lanternfall — 2026
- Steam release: Sept 12, 2026
- Wishlists before launch: 41,000
- Devlogs posted: 100 (day 1 → day 100 streak, Jun 4 – Sep 11)
MD
echo done
