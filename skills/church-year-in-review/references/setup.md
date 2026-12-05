# Setup checklist

Walk the staffer through this once, before pulling anything. Confirm each step.

## 1. Connect the official Planning Center MCP

Planning Center runs its own MCP server: `https://mcp.planningcenteronline.com/mcp`.
Planning Center's help page: https://help.planningcenter.com/en/151880-connect-ai-tools-to-planning-center.html

- **Claude Code**: `claude mcp add --transport http --scope user planning-center https://mcp.planningcenteronline.com/mcp`,
  then `/mcp`, choose `planning-center`, and log in. Restart the session if the tools don't appear.
- **Claude (claude.ai or desktop)**: Settings → Connectors → find **Planning Center** in the
  connector directory and connect it. Rendering needs Chrome and ffmpeg, so finish the render
  in Claude Code or Codex.
- **Codex**: `codex mcp add planning-center --url https://mcp.planningcenteronline.com/mcp`,
  then `codex mcp login planning-center`, then start a new session.

An org admin may have limited who can connect (Planning Center → Account settings → Integrations →
External connections → Planning Center MCP). If the login is refused, the staffer asks their
Planning Center admin. Admins are notified the first time someone connects.

## 2. Consent: only the products needed, never write access

Planning Center's consent screen has a product picker. People also has a separate
**Write access** option, which turns on two tools that add notes to people's profiles and
submit forms for them (`people_notes_create`, `people_form_submissions_create`).
This skill never writes to Planning Center.

At the consent screen:

- Tick People, Services, Groups, Check-Ins and Registrations.
- **Leave People's Write access off.**
- Tick **Giving** only if leadership has already decided to include giving. Otherwise leave it off.
- Leave Calendar and Publishing off. They aren't used.

Already connected with more than this (Write access, Giving without leadership's decision,
or extra products), or not sure what was chosen? Disconnect it in your AI app, connect again
and choose only the above. Planning Center doesn't show afterwards whether Write access was
granted, so if nobody remembers, treat it as granted and reconnect.
If you can't, ask your Planning Center organization admin to disconnect it for you
(Account settings → Integrations → External connections).

As a second lock, block the two write tools in the app being used, where it allows it:

- **Claude Code**: in `~/.claude/settings.json`, add both to the `deny` list under
  `permissions`, keeping everything else in the file. A file with nothing else in it looks like:

  ```json
  {
    "permissions": {
      "deny": [
        "mcp__planning-center__people_notes_create",
        "mcp__planning-center__people_form_submissions_create"
      ]
    }
  }
  ```

  The middle part is the server's name from step 1. If the connector came from claude.ai
  instead, check its real tool names in `/mcp` and use those. Start a new session and check
  `/permissions`.
- **Codex**: in `~/.codex/config.toml`, under the `[mcp_servers.planning-center]` section
  that step 1 created, add the line
  `disabled_tools = ["people_notes_create", "people_form_submissions_create"]`.
  If that section already has a `disabled_tools` line, add the two names to its list
  instead of adding a second line. Start a new session.
- **Claude (claude.ai or desktop)**: on Team and Enterprise plans an owner can set both
  tools to **Blocked** (Organization settings → Connectors → Planning Center → Tools).
  On other plans there is no per-tool switch, so leaving Write access off is the lock.

If a needed product later reports "Product not authorized", it was skipped on the consent
screen: disconnect and connect again.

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
