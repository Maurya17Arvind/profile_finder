# Task 14 — Discovery UI

- **Branch:** `feature/discovery-ui`
- **Phase:** 2 — AI engine (completes the phase)

## Scope
This task adds the screens for the discovery engine from Tasks 12–13. The **Discovery** sidebar entry is now live.

## Screens (`frontend/src/app/features/discovery/`)
| Route | Screen |
|---|---|
| `/app/discovery` | Job list: subject, website host, platform badges, profile count and status. It polls every 3 s while any job is active. Empty state explains how to start. |
| `/app/discovery/new` | Three-step form. See below. |
| `/app/discovery/:id` | Live job page. See below. |

**New discovery form**
1. **Consent.** Only active consents can be chosen. With no consent, the page sends the user to grant one first.
2. **Platforms.** Limited to the chosen consent's scope and to the plan's platforms-per-job limit. Each platform shows what it can really do ("Official API lookup" or "Links on your website only"), with each platform's reason from `GET /integrations`.
3. **Identifiers.** The user's website and up to 10 usernames.

Other behaviour:
- If none of the selected platforms offers lookup access and no website was given, the form warns that the discovery cannot find anything.
- A used-up monthly allowance disables submit and shows the reset date.
- Server field errors appear on the matching field, for example an unsafe website or an invalid username.
- Each form instance sends one idempotency key, so a double submit returns the same job.

**Live job page**
- Status pill. **Stop** asks for confirmation and keeps results so far; **Delete** asks for confirmation and removes everything.
- Results are sorted by ownership category. Each one shows:
  - the profile link (new tab, `rel="noopener noreferrer nofollow"`) and its canonical URL;
  - the category with a plain-language explanation;
  - each piece of evidence, with a link to its source.
- A **Sources** panel lists one row per adapter: checked (with count), not available, failed or retrying, plus notes. A "Why not available?" section lists each platform's real requirement.
- The **Activity** timeline is built from `job_events`.
- The page polls every 2 s while the job is active. Results reload when new profiles appear and once more when the job ends. Polling continues through brief network errors and stops on leave.

## Shared
- `DiscoveryService` covers list, get, create, cancel, delete, profiles and integrations.
- `shared/utils/jobs.ts` holds the job, step and ownership metadata, plus `isActive`, `parseUsernames` (de-duplicates like the API) and `displayHost`, with specs. `JOB_STATUS` moved here from the dashboard.
- Dashboard changes:
  - Recent discoveries link to their pages, and there is a "View all" link.
  - The empty state has a "Start a discovery" button.
  - The "Run your first discovery" checklist step is now live.
  - The activity feed shows discovery started, stopped and deleted.

## Tests
- 23 frontend unit tests pass.
- Browser end-to-end run with a throw-away user, a real Celery worker and a real public website. It passed against the dev servers at 1280 px and 390 px, and against the Docker stack on :8080 with the production CSP and zero violations. It covers:
  - empty states, including the consent-first gate;
  - consent pre-selection and scope-limited platforms;
  - the no-website warning;
  - an unsafe URL and an invalid username rejected on their fields;
  - submit, then live progress to Completed;
  - the `STRONG_CROSS_LINK` result with website and username evidence, and the reasons a platform is not available;
  - the dashboard entry, link and activity item;
  - delete with confirmation.
