# Gathering totals from Planning Center

The official MCP exposes curated tools per product, named `<product>_<resource>`
(`services_plans`, `check_ins_event_times`, `people_search`, ...). Load the ones you need
with ToolSearch and read their schemas. Pull every number for **both ranges**: the
project's `period` and `period.compare`.

**How to count without fetching people:** pass `per_page: 1` and read `total_count`
(present on every list response), with `output_fields` limited to `id`. Page with
`page_after` / `next_page_token` only when no count exists. Tool names were checked against
a live org on 2026-12-05; if one has changed, find its replacement in the tool list.

## Fetch rules (non-negotiable)

1. **Totals, not people.** Use tools and filters that return counts, headcounts or
   event-level totals. When a response includes a total count (`total_count` in JSON:API
   `meta`), use it instead of paging through records.
2. **If you must page through records to count them**, keep only the running count. Never
   write names, emails, birthdates, grades, addresses, notes or per-person rows into
   `story.json`, a file, or your reply. Don't repeat them in chat either.
3. **Children**: anything from kids' or students' check-ins, groups or registrations is a
   total with `"audience": "kids"` or `"students"`. Under 10 reads "<10", including a
   comparison under 10.
4. **Giving**: only after `privacy.giving_optin` is recorded. Totals and trends only
   (total given, giving households, first-time givers, recurring givers). Never one
   person's or one household's giving. Amounts in the API are in cents.
5. **Ask, don't guess**: a product the church doesn't use, a number that looks wrong, or a
   permission error. Tell the staffer what you saw and ask.
6. **Write nothing** to Planning Center. If a tool offers to, decline.

## What to pull, by product

Pick what serves the story; you don't need all of it.

| Product | Number | Tool and how |
|---|---|---|
| Services | services planned | `services_service_types`, then `services_plans` per type. There's no service-date filter: list plans with `output_fields: [id, sort_date]` and count those whose `sort_date` is in range (plans carry no people). |
| Services | songs sung | `services_song_schedules` or `services_plan_items` (item type song) on those plans |
| Services | serving slots filled | `services_plan_people` per plan with `per_page: 1`, status confirmed: `total_count` only |
| Check-Ins | total attendance | `check_ins_headcounts` (already totals; filter on `created_at`), and `check_ins_event_times`, whose per-time counts (regular, guest, volunteer, total) need no person data |
| Check-Ins | kid / student check-ins | `check_ins_event_times` counts for the kids' / students' events. **Don't use `check_ins_check_ins` to count**: it returns people's names in `included` even with `output_fields: [id]` |
| Check-Ins | busiest Sunday | the event time (or day) with the highest total in `check_ins_event_times` / headcounts |
| Groups | active groups | `groups_search` with `archive_status: not_archived`, `per_page: 1` |
| Groups | gatherings / attendance | `groups_events` filtered on `starts_at`; attendance via `groups_event_attendances` per event with `filter: attended`, `per_page: 1` (`total_count` only) |
| Registrations | sign-ups | `registrations_signups` (no date filter: count those created in range), then registrations per signup. **`registrations_attendees` returns a name in `included`**: read `total_count` only, with `per_page: 1`, and never repeat what's in `included` |
| People | new people | `people_search` filtered on `created_at` in range, `output_fields: [id]`, `per_page: 1` |
| People | baptisms | `people_field_definitions` for a field like "Baptism date", then `people_field_data` in range, if tracked |
| Giving (opt-in) | total given, giving households, first-time givers | `giving_funds`, `giving_donations` in range (amounts in cents). Needs the Giving scope **and** a Giving permission on the staffer's login; "Not authorized" means one is missing: say so, don't work around it |

Some responses carry person IDs or names you didn't ask for. Treat them like any other
record: count, never copy. Never call a tool ending in `_create` (`people_notes_create`,
`people_form_submissions_create`).

Not every church tracks membership or baptisms in Planning Center. If you can't find a
clear source, ask the staffer for the total and register it as a source of `"type":
"staff"` with who gave it.

## Writing the claims

```json
{"id": "kids", "kind": "number", "scope": "total", "area": "check_ins", "audience": "kids",
 "source": "pc-checkins", "value": 9412, "compare_value": 8730,
 "text": "9,412 kid check-ins, up from 8,730 in 2025", "share_ok": true}
```

- `area`: services | check_ins | groups | registrations | people | giving
- `audience`: all | adults | kids | students
- `text`: the plain fact, with the comparison if you'll show it. Only numbers in `text`
  can appear on screen. Percent changes ("up 8%") must be in `text` too, and correct.
- Round only when the text says so ("about 1,200" for 1,206 is fine; "1.2K" is fine).
