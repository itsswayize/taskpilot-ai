# TaskPilot AI — Engineering and QA Report

**Prepared:** 22 December 2026  
**Audience:** Senior Software Engineer  
**Project:** TaskPilot AI  
**Scope:** Existing application functionality, quality checks, and premium responsive web UI redesign

## Executive Summary

TaskPilot AI is a local productivity web application built with FastAPI, SQLite/SQLAlchemy, Pydantic, Google Gemini integration, and a vanilla HTML/CSS/JavaScript frontend. The existing architecture and API contracts were retained while the frontend was redesigned from a dark, fixed sidebar layout to a responsive browser-based workspace. Follow-up fixes addressed first-person task ownership and two Pylance type errors.

The current backend regression suite passed: **29 tests**. The app was exercised with one live Gemini request for each of the four repository samples and with a separate synthetic note for the Ask workflow. Interactive browser checks exercised navigation, task operations, dashboard refresh, search, note review, project workflows, and Ask citations.

**Important verification boundary:** live model behavior was observed only once per sample; the live outputs and misses are recorded in the README. Automated tests mock Gemini and verify application behavior, not repeatable provider quality. Microsoft Edge was not tested.

## Application Capabilities

The existing application provides:

- Note submission with title, note date, project selection, and unstructured note content.
- Gemini-backed analysis service that requests a summary, key points, and structured action items.
- Persistent note, task, and project data in SQLite using SQLAlchemy.
- Task editing for title, description, owner, due date, priority, status, and project.
- Task completion, reopening, and deletion.
- Task filtering by status, priority, project, and search text.
- Project creation, rename, detail view, progress summary, and deletion.
- A project-detail **Add note** action that opens Smart Notes with that project selected.
- Dashboard statistics, recent notes, priorities, and upcoming deadlines.
- Daily Focus sections for overdue, due-today, high-priority, and upcoming tasks.
- Cross-note Ask with grounded answers and clickable citations to saved notes.
- Note deletion that preserves its tasks; project deletion that preserves notes and tasks without their project reference.

## Work Completed

### Frontend redesign

- Replaced the persistent dark sidebar with a horizontal website header and responsive mobile navigation.
- Added global task search, a local-workspace menu, and a prominent New Note action.
- Reworked the dashboard into a welcome area, compact productivity metrics, priorities, upcoming work, recent notes, and project progress.
- Improved the Smart Notes workspace with a larger editor, readable analysis sections, task rows, loading feedback, and an AI-suggestion notice.
- Standardized task presentation across the dashboard, My Tasks, Daily Focus, Smart Notes results, and project details.
- Added page headings, improved spacing and typography, subdued borders and shadows, hover/focus states, and reduced-motion handling.
- Corrected a 320px-wide horizontal overflow discovered during responsive checks.
- Kept the frontend dependency-free; Bootstrap and other frameworks were not introduced.

### Interaction and synchronization

- Centralized task actions so completion, reopening, and editing call the task API from all rendered task lists.
- Refreshes the currently active view after a task change so displayed task state and dashboard counts stay current.
- Added dashboard/recent-note navigation into saved note review.
- Added project detail access, rename, create, and delete interactions.
- Added visible AI-suggestion messaging and retained task editing so users can correct extracted information.
- Added readable frontend error messages for network/API errors and validation feedback for empty note content.
- Added a project-detail route into Smart Notes that preserves the selected project.

### AI extraction and typing fixes

- Updated Gemini prompt instructions so explicit first-person commitments are assigned to the named speaker or to `Me` when the speaker is unnamed. Unclear or tentative responsibilities remain unassigned.
- Added four note samples, including the marketing ownership regression case, and documented actual live outputs and misses.
- Added cross-note Ask with validated answers, safe note context, and citations filtered against existing notes.
- Hardened request validation, task patching, literal LIKE searches, Gemini error classification/retries, and structured output configuration.
- Fixed Pylance's optional response-text warning in `gemini_service.py` and optional due-date sorting warning in `routes.py`.

## Files Updated

- `static/index.html` — semantic site header, navigation, responsive page structure, and dialogs.
- `static/css/styles.css` — visual system, responsive layouts, task rows, form controls, and interaction states.
- `static/js/app.js` — shared navigation, search, rendering, task interactions, project flows, and refresh behavior.
- `app/gemini_service.py` — extraction and Ask prompts, structured response validation, Gemini error handling, retries, and token limits.
- `app/routes.py` — Ask endpoint, task/project operations, and API error mapping.
- `app/schemas.py` — validated note, task, project, and Ask request schemas.
- `static/index.html`, `static/css/styles.css`, and `static/js/app.js` — responsive UI, Ask view, and 20,000-character note limit.
- `tests/sample_notes.json` and `tests/test_app.py` — four representative samples and regression coverage.
- `README.md` — setup, workflows, actual live model results, limitations, and acceptance checks.
- `LICENSE` — MIT license.

The visual redesign did not replace the FastAPI architecture, API contracts, database models, or persistence schema.

## Verification Evidence

### Automated checks

- `.venv\Scripts\python.exe -m pytest -q`: **29 passed, 50 deprecation warnings**.
- `node --check static/js/app.js`: **passed**.
- Application startup smoke test: `/api/health` returned `{"status":"ok"}`; `/` returned HTTP 200 and the TaskPilot AI page.
- Pylance diagnostics for `app/routes.py` and `app/gemini_service.py`: **no reported errors after the fixes**.

The test suite includes mocked note-analysis scenarios for all four repository samples. It also covers Ask citations and context handling, task/project persistence, null patch fields, literal wildcard searches, input limits, first-person ownership, Gemini structured output, retry/backoff behavior, and error-to-HTTP status mapping.

### Interactive browser checks

- All five navigation views were visited at narrow mobile, tablet, and desktop sizes.
- Tested widths included **320px, 390px, 768px, 1024px, and 1365px**. After the 320px fix, no horizontal overflow was observed in the checked views.
- Opened a saved processed note and verified the summary, key points, AI-suggestion notice, and three persisted action items rendered.
- Completed a pending task from Daily Focus, confirmed its persisted status and updated dashboard completed count, then reopened it from My Tasks. The task was restored to its original pending state after the check.
- Opened and saved an existing task through the edit dialog; the original task values were retained.
- Created a temporary project, renamed it, opened its detail view, and deleted it. The temporary project was removed after the check.
- Verified that a project's **Add note** action opens Smart Notes with the project preselected; no note was submitted, and the stored note count remained unchanged.
- Tested global task search routing and empty-note form validation.
- Verified Ask using a synthetic note, saw the grounded answer, and clicked its citation to open the saved note in Smart Notes.
- Browser page-error and console-error collections were empty during the final interaction pass.

## Known Limitations and Follow-up

1. **Live model quality is not guaranteed.** One request was made for each of the four samples. The marketing approval owner was returned as `Me` with the expected 31 December deadline, but other misses remain: an off-by-one date, two omitted actions, and one unassigned follow-up extracted as a task. See the README for verbatim outputs. Further provider/model and quota behavior has not been comprehensively tested.
2. **Microsoft Edge not tested.** The interactive checks were run in the available integrated browser. Repeat the main flows in current Chrome and Edge before release.
3. **Deprecation warnings remain.** The automated suite reports `datetime.utcnow()` warnings in the application and SQLAlchemy test usage, plus an upstream Starlette/AnyIO warning. Tests still pass.
4. **No authentication or multi-user isolation.** The application remains intended for local, single-user assessment use.
5. **No production deployment review was performed.** SQLite is appropriate for local use, not a high-concurrency production deployment.
6. **AI output remains a suggestion.** Users should review owners, dates, priorities, and extracted actions before relying on them.

## Recommended Manual Release Checks

- Configure a valid Gemini API key in the local `.env` file and process each of the four sample notes without including confidential information.
- Verify missing owners and ambiguous/missing dates remain unassigned in actual provider output.
- Confirm provider key rejection, quota/rate-limit, timeout, server-error, and malformed-response paths appear clearly to the user.
- Repeat note submission, task editing/completion/reopening, project management, and responsive navigation in Chrome and Edge.
- Restart the backend and confirm tasks, notes, and projects remain persisted.

## Conclusion

The changes preserve the existing FastAPI, Gemini, and SQLite architecture while adding cross-note Ask and hardening the existing workflows. The latest automated suite passed 29 tests. The four live sample results, including every observed miss, are recorded in the README. Broader live Gemini reliability and Microsoft Edge compatibility remain explicit follow-up checks rather than claimed results.
