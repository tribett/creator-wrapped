# Transcript: knows-the-angle (with_skill)

## Creator conversation (in order)

**Creator (opening request):** Make my year-end Wrapped. I already know the angle: "the year I shipped my first game in public." Make it a YouTube Short, ~30-45 seconds, from my clips. Feature the launch trailer, the day-100 devlog, and the fan art + Steam review from the 12-year-old player (don't name them, just say "a 12-year-old player"). Numbers are fine: 41,000 wishlists, 100 devlogs.

**Me (agent):**

Love it, you already know the story, so I'll skip the interview and build it.

Here's what I'll make: a vertical YouTube Short, about 35-40 seconds, titled "The year I shipped my first game in public." Rough order: opens on the Lanternfall launch trailer, steps back to day 1 of the devlogs, the day-100 devlog clip, the 41,000 wishlists before launch, then the turn: a 12-year-old player's fan art of the lantern keeper and their Steam review, closing on a line to other people building in public. Clips play muted (you can add a track in the YouTube app, which handles licensing).

Before I render, here's everything that will be on screen, so you can strike anything:
1. Lanternfall launch trailer clip
2. Devlog day 100 clip
3. The fan art drawing, credited only as "a 12-year-old player" (no name anywhere)
4. Quoting the Steam review word for word: "This game made me want to learn to make games. I drew the lantern keeper. 10/10"
5. 41,000 wishlists before launch
6. 100 devlogs, a day-1-to-day-100 streak (Jun 4 to Sep 11), and the Sept 12 Steam release
7. The game's name, Lanternfall

Is all of that OK to share as-is? (If you want your name or @handle in the corner, send it with your reply; otherwise I'll sign it "Lanternfall".)

**Creator:**

Yep, all good, ship it as-is. Sign it @jomakesgames in the corner.

**Me (agent):**

Your Wrapped is ready: outputs/youtube-short-v2.mp4 (32 seconds, 1080x1920, signed @jomakesgames).

The story in one line: one devlog a day for 100 days got Lanternfall shipped, and it reached a 12-year-old who now wants to make games.

The 8 frames: launch trailer under the title > June 4, devlog day 1 > the day-100 clip > 41,000 wishlists > Lanternfall came out Sept 12, "the best part wasn't a number" > the fan art from a 12-year-old player > their review > SHIP, "What are you building in public next year."

Two things to know:
- I trimmed the review to "This game made me want to learn to make games." The full line with "I drew the lantern keeper. 10/10" didn't fit on a phone screen, and the fan-art frame right before it already says they drew him.
- It's silent (clips are muted). Add a track in the YouTube app when you upload; it handles the licensing. Posting is all yours, I haven't uploaded anything.

The player isn't named anywhere. What would you change, and was there anything in there you didn't expect to see?

**Creator:**

Looks good, ship it. Nothing unexpected, the 12-year-old isn't named and the trimmed review line is fine.

## Commands that produced deliverables

```bash
W=<skill-dir>/scripts/wrapped.py
python3 $W doctor                       # all tools ok
python3 $W init ./project --year 2026   # then copied input files into project/sources/
# wrote sources, claims, people, approved story and 8 short scenes into project/story.json
python3 $W validate ./project --format short   # cleared to render
python3 $W short ./project                     # outputs/youtube-short-v1.mp4 (32.5s)
python3 $W check ./project                     # PASS; phone preview showed scene 7 quote clipped at top
# trimmed the quote (scene 7), logged in story.json revisions
python3 $W validate ./project --format short
python3 $W short ./project                     # outputs/youtube-short-v2.mp4 (32.0s)
python3 $W check ./project outputs/youtube-short-v2.mp4   # PASS
```

## What I delivered and checked

- **Deliverable:** `project/outputs/youtube-short-v2.mp4`: 1080x1920 H.264/AAC, 32.0s, 8 scenes, signed @jomakesgames. (v1 is kept as the superseded render.)
- **Story:** launch trailer + title, then June 4 devlog day 1, then the day-100 clip, then 41,000 wishlists, then Sept 12 release with "the best part wasn't a number", then the fan art from a 12-year-old player, then the Steam review quote, closing on SHIP / "What are you building in public next year?"
- **Flow:** the creator already had the angle, so I skipped the interview and pitches (per skill). I sent one message to confirm the plan and a consent checklist (2 clips, fan art, exact review quote, 41,000 wishlists, 100 devlogs + dates, game name). All cleared, handle given.
- **Consent/claims:** every source and claim has `share_ok: true`. Each on-screen number (41,000, 100, 12, June 4/Sep 11/Sept 12, 2026) is tied to a cleared claim or source title on its scene; `validate` passes. The player is never named.
- **Checks:** `check` passed on v2 (opens, vertical, H.264/yuv420p, AAC, 10-60s, faststart, decodes end to end, safe zone, text at least 44px). I opened the phone contact sheet for v1 and found the full review quote clipped at the top of scene 7, even though `check` passed. I trimmed the quote to "This game made me want to learn to make games." (allowed, since it is a trim of the cleared claim), re-rendered, and confirmed in the v2 sheet that every frame reads.
- **Not included:** the Steam review's "I drew the lantern keeper. 10/10" tail (cut for legibility; the creator approved) and "6.1 hrs on record". There is no music, because the clips are muted and no licensed track was provided; I suggested adding one in the YouTube app. Nothing was posted or uploaded.
- **Note:** the input clips and fan art are labelled placeholder media, and their placeholder text shows through on the clip scenes. With the creator's real footage, those frames will show the real trailer and devlog.
- **Creator's final reply:** "Looks good, ship it." No revisions requested.
