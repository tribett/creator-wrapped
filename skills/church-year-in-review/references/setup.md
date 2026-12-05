# Setup checklist

Walk the staffer through this once, before pulling anything. Confirm each step.

## 1. Connect the official Planning Center MCP

Planning Center runs its own MCP server: `https://mcp.planningcenteronline.com/mcp`.
Planning Center's help page: https://help.planningcenter.com/en/151880-connect-ai-tools-to-planning-center.html

- **Claude Code**: `claude mcp add --transport http --scope user planning-center https://mcp.planningcenteronline.com/mcp`,
  then `/mcp`, choose `planning-center`, and log in. Restart the session if the tools don't appear.
- **Claude (claude.ai or desktop)**: Settings → Connectors → add a custom connector with the URL above.
  Rendering needs Chrome and ffmpeg, so finish the render in Claude Code or Codex.
- **Codex / other MCP clients**: add it as a remote (streamable HTTP) MCP server with the same URL.

An org admin may have limited who can connect (Planning Center → Account → Integrations →
External connections → Planning Center MCP). If the login is refused, the staffer asks their
Planning Center admin. Admins are notified the first time someone connects.

## 2. Consent: read only, and only what's needed

At Planning Center's consent screen:

- Tick **read** for People, Services, Groups, Check-Ins and Registrations.
- **Untick every write scope** (`people:write`, `services:write`, any other write). This skill never writes to
  Planning Center.
- Tick **Giving (read)** only if leadership has already decided to include giving. Otherwise leave it off.
- Leave Calendar and Publishing off unless the staffer wants them; they aren't used.

## 3. Turn off model training

In the AI account being used (Claude: Settings → Privacy; ChatGPT: Data controls), turn off
"help improve the model" / model training. Planning Center recommends this for church data.

## 4. Whose permissions

The MCP sees exactly what the staffer's own Planning Center login can see. A login that can't
see Giving or Check-Ins will get permission errors there: skip that area or ask someone with
access to run it. This skill keeps only totals either way.

## 5. Tools on this machine (for rendering)

`python3 <skill-dir>/scripts/wrapped.py doctor`: needs Chrome or Chromium and ffmpeg/ffprobe;
poppler (`pdfinfo`, `pdftoppm`) and ImageMagick for previews. On a Mac: `brew install ffmpeg poppler imagemagick`.
