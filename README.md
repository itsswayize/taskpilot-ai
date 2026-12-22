# TaskPilot AI

TaskPilot AI is a local, browser-based personal organiser that turns unstructured notes into a summary and a set of editable action items. It is designed for meeting notes, study plans, project updates, and voice-note transcripts.

Instead of making the user manually reread a long transcript and copy each follow-up into a separate task list, TaskPilot sends the note to Google Gemini, asks for structured results, validates the response on the backend, and saves the note and extracted tasks in a local SQLite database. Users can then review and manage the tasks from a central task list, dashboard, Daily Focus view, or project.

**AI output is a suggestion, not a source of truth.** Review extracted owners, due dates, priorities, and action items. You can edit or remove tasks after processing.

## Contents

- [What the application does](#what-the-application-does)
- [Main workflows](#main-workflows)
- [Technology and architecture](#technology-and-architecture)
- [Requirements](#requirements)
- [Install and run on Windows](#install-and-run-on-windows)
- [Install and run on macOS or Linux](#install-and-run-on-macos-or-linux)
- [Implementation decisions](#implementation-decisions)
- [How AI was used during development](#how-ai-was-used-during-development)
- [Configure Gemini](#configure-gemini)
- [Database and stored data](#database-and-stored-data)
- [Manual note-processing acceptance checks](#manual-note-processing-acceptance-checks)
- [Run tests](#run-tests)
- [API overview](#api-overview)
- [Troubleshooting](#troubleshooting)
- [Known limitations](#known-limitations)
- [Possible next steps](#possible-next-steps)

## What the Application Does

TaskPilot helps an individual organise work that starts as free-form text:

1. Enter a title and the date of the meeting or note.
2. Optionally select a project.
3. Paste or type the original note.
4. Ask Gemini to produce a summary, key points, and possible action items.
5. Review the suggestions and correct them as needed.
6. Track the saved tasks from the dashboard, My Tasks, Daily Focus, and project views.

For each action item, the AI may suggest a title, description, owner, due date, priority, status, and project. Missing information should remain unassigned, except that a clear first-person commitment belongs to the speaker: if their name is unavailable, TaskPilot uses the consistent owner value `Me`. Relative dates are interpreted using the supplied note date; ambiguous dates should not be guessed. The backend validates the response before saving it.

## Main Workflows

### Smart Notes

Use **Smart Notes** to create and process a note. Provide the note date so relative dates such as “tomorrow” have a reference point. Project selection is optional.

After processing, the page displays the AI-generated summary, key points, and action items. The task actions allow you to complete or reopen, edit, or delete an extracted task. Deleting the note does not delete its tasks.

Notes can contain up to 20,000 characters. If Gemini is unavailable, the request fails with an error message rather than returning a fabricated summary. A note is saved only after processing has returned a valid result.

### My Tasks

Use **My Tasks** to see tasks from all notes. Search by task text, owner, or description and filter by status, priority, or project. Tasks can be completed, reopened, edited, or deleted. Changes are saved to SQLite.

### Projects

Projects group related notes and tasks. Create or rename a project, open it to view its associated notes and tasks, or delete it. Deleting a project removes the association from its notes and tasks; it does not delete those records.

### Dashboard and Daily Focus

The dashboard gives a compact overview of open, due-today, completed, and overdue tasks, along with priorities, upcoming work, recent notes, and project progress. Daily Focus groups active tasks by overdue, due today, high priority, and upcoming.

### Ask your notes

Use **Ask** to ask a question across saved notes. Gemini receives the note content and summaries as untrusted context, answers only from that context, and returns citations to supporting notes. Click a cited note to reopen it in Smart Notes. Questions and answers are not saved.

## Technology and Architecture

### Technologies

- **Frontend:** HTML5, CSS3, and browser-native JavaScript.
- **Backend:** Python 3 and FastAPI.
- **Validation:** Pydantic and Pydantic Settings.
- **Persistence:** SQLite and SQLAlchemy.
- **AI:** Google Gen AI Python SDK and a Gemini model configured through environment variables.
- **Tests:** pytest and FastAPI's test client.

The frontend does not require Node.js, npm, React, or a separate frontend build step.

### Request flow

```text
Browser
  ├── GET /                → FastAPI serves static/index.html
  ├── GET /css/*, /js/*    → FastAPI serves frontend assets
  └── /api/*               → FastAPI routes
                              ├── Pydantic validates request data
                              ├── Gemini service analyzes new notes
                              └── SQLAlchemy saves and reads SQLite data
```

### Project layout

```text
taskpilot-ai/
├── app/
│   ├── config.py          # Environment-based settings
│   ├── database.py        # SQLAlchemy engine, session, and base class
│   ├── gemini_service.py  # Gemini request and response validation
│   ├── main.py            # FastAPI app, startup initialization, static hosting
│   ├── models.py          # Project, Note, and Task database models
│   ├── routes.py          # API endpoints and persistence workflows
│   └── schemas.py         # Request validation schemas
├── static/
│   ├── css/styles.css     # Responsive visual design
│   ├── index.html         # Browser application structure
│   └── js/app.js          # Navigation, rendering, and API interactions
├── tests/
│   ├── sample_notes.json  # Four representative note samples
│   └── test_app.py        # Backend tests
├── LICENSE                # MIT license
├── .env.example           # Safe configuration template
├── .gitignore             # Excludes local secrets, database, and Python caches
├── requirements.txt       # Python dependencies
└── README.md
```

## Requirements

- Python **3.10 or newer**. Python 3.12 is the version used for the current local checks.
- Git is useful for source control, but is not required to run the application.
- A Google Gemini API key is required to process new notes with the external model.
- Windows PowerShell, macOS Terminal, or a Linux shell.

## Install and Run on Windows

Run these commands from the project root (the directory containing `requirements.txt`).

### 1. Get the code

```powershell
git clone https://github.com/itsswayize/taskpilot-ai
Set-Location taskpilot-ai
```

If you do not have Git, use **Code → Download ZIP** on GitHub, extract it, and open a terminal in that folder instead.

### 2. Confirm Python

```powershell
python --version
```

### 3. Create a virtual environment

```powershell
python -m venv .venv
```

A virtual environment keeps this project's Python packages separate from other Python applications.

### 4. Install dependencies

You can install through the virtual-environment interpreter without activating it:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Alternatively, activate the environment and use `python`:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell refuses to run `Activate.ps1` because of the execution policy, either use the direct `.venv\Scripts\python.exe` commands above or allow activation for the current PowerShell process only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 5. Create and configure `.env`

Create the local environment file only if you do not already have one. This avoids overwriting an existing API key:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
notepad .env
```

Replace `your_gemini_api_key_here` with your own Gemini API key. If you do not have a key, create a free one at <https://aistudio.google.com/apikey>. The free tier is enough for the samples. Do not paste the key into frontend files, commit it, or send it in a bug report.

### 6. Start the server

From the project root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If the virtual environment is activated, this shorter command is equivalent:

```powershell
python -m uvicorn app.main:app --reload
```

Keep the terminal open while using the app. Stop the development server with **Ctrl+C**.

### 7. Open the application

Open the following address in Chrome or another current browser:

- App: <http://127.0.0.1:8000>
- API health check: <http://127.0.0.1:8000/api/health>
- Interactive API documentation: <http://127.0.0.1:8000/docs>

The API health endpoint should return:

```json
{"status":"ok"}
```

### 8. Confirm the key works

Open Smart Notes, paste the first sample from [tests/sample_notes.json](./tests/sample_notes.json), set the note date to today, and click **Process with Gemini**. A summary and task list means the install is complete. A 502 means the key or model is wrong; see [Troubleshooting](#troubleshooting).

## Install and Run on macOS or Linux

### 1. Get the code

```bash
git clone https://github.com/itsswayize/taskpilot-ai
cd taskpilot-ai
```

If you do not have Git, use **Code → Download ZIP** on GitHub, extract it, and open a terminal in that folder instead.

### 2. Confirm Python

```bash
python3 --version
```

### 3. Create a virtual environment

```bash
python3 -m venv .venv
```

### 4. Install dependencies

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 5. Create and configure `.env`

Create `.env` only if it does not already exist, then edit it with a text editor:

```bash
test -f .env || cp .env.example .env
```

Add your Gemini API key to `.env`. If you do not have a key, create a free one at <https://aistudio.google.com/apikey>. The free tier is enough for the samples.

### 6. Start the server

From the project root:

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 7. Open the application

Open <http://127.0.0.1:8000> in Chrome or another current browser. Stop the server with **Ctrl+C**.

### 8. Confirm the key works

Open Smart Notes, paste the first sample from [tests/sample_notes.json](./tests/sample_notes.json), set the note date to today, and click **Process with Gemini**. A summary and task list means the install is complete. A 502 means the key or model is wrong; see [Troubleshooting](#troubleshooting).

## Implementation Decisions

- **FastAPI and Python** keep the service small and readable while providing request validation, JSON endpoints, and interactive API documentation without a separate backend framework.
- **Gemini and the official Google Gen AI SDK** were selected to satisfy the project brief's requirement for a real external AI model. The configured model identifier is `gemini-3.5-flash-lite`, as specified for this project; this choice was not based on a benchmark, and live availability and pricing have not been independently verified.
- **Pydantic validation** provides a clear boundary between untrusted model output and persisted application data. Invalid or empty model responses fail instead of being treated as successful results.
- **SQLite and SQLAlchemy** provide relational persistence without requiring a hosted database, which suits a local assessment. Separate Project, Note, and Task records let tasks remain manageable when their source note is removed.
- **Vanilla JavaScript, HTML, and CSS** avoid a frontend build pipeline and extra runtime dependencies. The interface remains a browser app and uses the existing FastAPI API.
- **Editable AI suggestions** recognize that model output can be wrong. Users can review and correct extracted tasks instead of treating the model's choices as final.

## How AI Was Used During Development

GitHub Copilot, including the Copilot SDK assistant in the development environment, was used as a coding assistant during implementation. It helped explore the starter requirements, draft and revise application code, design test cases, diagnose Pylance type errors, and iterate on the responsive interface and documentation.

AI-generated changes were reviewed against the repository and checked with automated tests, JavaScript syntax validation, API startup checks, and interactive browser checks. The assistant was not treated as an authority: for example, evaluation of the marketing-campaign note exposed an owner-extraction mistake, which led to revised prompt instructions and a regression test. One live run later returned the expected `Me` owner and 31 December deadline; the same run missed an unassigned copy-alignment follow-up. See the live results below.

## Configure Gemini

The `.env.example` file contains these settings:

```dotenv
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
DATABASE_URL=sqlite:///./taskpilot.db
APP_TIMEZONE=Africa/Johannesburg
```

- `GEMINI_API_KEY` — your Google Gemini API key. It is read by the backend and is never needed by browser JavaScript.
- `GEMINI_MODEL` — the model identifier passed to the Google Gen AI SDK.
- `DATABASE_URL` — the SQLAlchemy database URL. The default creates `taskpilot.db` in the current project directory when the server starts.
- `APP_TIMEZONE` — the timezone setting present in configuration. The current UI and Gemini prompt use `Africa/Johannesburg`; backend dashboard date calculations still use the server's local date, so this setting is not yet a complete application-wide timezone control.

The Gemini integration requests schema-constrained JSON output, asks the model not to invent missing owners or deadlines, and validates the response with Pydantic before the result is saved. Provider/model access, quota, and network availability are controlled by Google and the API key. Rate limits and server errors are retried once after a one-second delay; timeouts are not retried.

### Documented AI evaluation failure: first-person ownership

During the **Marketing Campaign Planning** evaluation, Gemini extracted “Approve the final marketing strategy” and calculated the deadline as **31 December 2026**, but returned no owner for the statement:

> “I need to approve the final marketing strategy before the end of this month.”

This was an ownership extraction failure: “I need to approve” is an explicit first-person responsibility, not an unknown owner. The missing owner could make task responsibility unclear.

The evaluation report recorded a **partial pass**: three of four action items were fully correct; the approval task had the correct action and date but no owner. The other checked behaviors passed, including leaving an unclear “next week” deadline unassigned and excluding an SEO discussion without a clear action owner. The reported aggregate score was **4/5**.

**Remediation implemented:** the Gemini prompt now instructs the model to map explicit first-person commitments such as “I need to,” “I will,” “I’ll,” and “I must” to the speaker. If a transcript identifies the speaker, use that name; otherwise use the consistent owner value `Me`. Tentative suggestions, unclear group statements, and unrelated tasks must not inherit that owner. The AI-generated result remains editable so the user can review and correct it.

**Live verification:** on the first live run of the Marketing Campaign Planning sample, Gemini returned the approval task with owner `Me` and due date `2026-12-31`. The named owner Thando and unassigned partner-contacts task also came back as expected, and the SEO discussion was not made into a task. This confirms the reported ownership fix for that one run; it does not establish consistent behavior across future requests. The run also missed the unassigned copy-alignment follow-up, recorded in the acceptance table below. The original owner failure remains documented because it occurred before the prompt change.

## Database and Stored Data

Database tables are initialized automatically during FastAPI startup. There is no separate migration or database-initialization command for a fresh local database.

The relational model includes:

- **Projects:** project names and creation timestamps.
- **Notes:** title, original content, note date, summary, key points, and an optional project.
- **Tasks:** title, optional description, owner, due date, priority, status, originating note reference, and optional project.

Tasks remain accessible after their original note is deleted. Deleting a project unassigns its notes and tasks but preserves those records. Completed tasks remain stored and can be reopened. The local database file is ignored by Git; keep a backup if you need to preserve local data.

## Manual Note-Processing Acceptance Checks

The four note samples are in [tests/sample_notes.json](./tests/sample_notes.json). The live run below used one POST per sample through FastAPI with note date **22 December 2026**. Each request returned HTTP 201 on its first attempt; there were no retries. The actual column records the model's summary and extracted task fields as returned. For future checks, start TaskPilot, configure a valid Gemini API key, submit each sample in **Smart Notes**, and compare its output with the expected behavior. Do not treat successful processing alone as a pass.

| Sample | Expected behavior | Actual live output (first attempt) |
|---|---|---|
| **Project meeting** | One “Send the launch brief” task for Thandi due **25 December 2026**; consolidate the repeated mention. “Confirm the staging environment” belongs to Marcus and is due no later than **23 December 2026** (“before Thursday”). Do not create a task for mockups already published. | **Summary:** “Project Atlas met on Tuesday to discuss upcoming launch preparations, including the launch brief and staging environment.”<br>**Tasks:** `[{"title":"Send the launch brief","description":"Send the launch brief by Friday.","owner":"Thandi","due_date":"2026-12-25","priority":"medium","status":"pending","project_id":3},{"title":"Confirm the staging environment","description":"Marcus needs to confirm the staging environment before Thursday.","owner":"Marcus","due_date":"2026-12-24","priority":"medium","status":"pending","project_id":3}]` |
| **Study planning** | Create “Reserve a study room” and “Create chapter 4 flashcards”; leave owners and dates unassigned. Do not turn the tentative practice-questions discussion into a committed dated task. | **Summary:** “Notes on statistics exam planning, noting the need for a study room reservation, unassigned chapter 4 flashcards, and tentatively planned practice questions.”<br>**Tasks:** `[]` |
| **Voice transcript** | Keep one “Call the supplier” task despite the repeated instruction, with owner and date unassigned. Do not treat tentative “we should follow up” as a confirmed action or invent a date from “sometime soon”. | **Summary:** “The note discusses calling the supplier, following up soon, and potential timing for the report before a meeting.”<br>**Tasks:** `[{"title":"Call the supplier","description":"Call the supplier, and call them again if they do not answer.","owner":null,"due_date":null,"priority":"medium","status":"pending","project_id":null},{"title":"Follow up with supplier","description":"Follow up sometime soon regarding the supplier.","owner":null,"due_date":null,"priority":"medium","status":"pending","project_id":null}]` |
| **Marketing Campaign Planning** | Approval task: owner **Me**, due **31 December 2026**. Keep Thando as graphics owner, Jessica as budget owner with no invented date, and partner contacts unassigned with no date. Exclude SEO discussion as a task. The copy-alignment requirement is also an unassigned follow-up in the note. | **Summary:** “Marketing campaign planning meeting held on 22 December 2026, reviewing the January product launch, campaign channels, approvals, graphics, media budget, and partner contacts.”<br>**Tasks:** `[{"title":"Approve final marketing strategy","description":"Approve the final marketing strategy before the end of this month.","owner":"Me","due_date":"2026-12-31","priority":"medium","status":"pending","project_id":null},{"title":"Deliver final campaign graphics","description":"Deliver the final campaign graphics using the updated brand templates.","owner":"Thando","due_date":"2026-12-24","priority":"medium","status":"pending","project_id":null},{"title":"Confirm media budget","description":"Confirm the media budget after Finance sends the revised figures.","owner":"Jessica","due_date":null,"priority":"medium","status":"pending","project_id":null},{"title":"Prepare partner contacts list","description":"Prepare a list of partner contacts for launch.","owner":null,"due_date":null,"priority":"medium","status":"pending","project_id":null}]` |

### Live-run misses (verbatim output)

- **Project meeting:** the note says “before Thursday”; Gemini returned `"due_date":"2026-12-24"` for Marcus, one day later than the expected **23 December 2026**.
- **Study planning:** Gemini's actual response contained `"tasks":[]`, missing both unassigned actions despite mentioning them in its summary.
- **Voice transcript:** Gemini added `"title":"Follow up with supplier"` with `"description":"Follow up sometime soon regarding the supplier."` although the note only says “I guess we should follow up sometime soon.”
- **Marketing Campaign Planning:** Gemini returned no task for the note's unassigned copy-alignment requirement: “The landing page copy should match the approved strategy, although responsibility for that check was not assigned.”

For each sample, also confirm the saved note and tasks appear in **Smart Notes** and **My Tasks**. Edit or complete a task, then verify the changed state is reflected in the dashboard and Daily Focus. Restart the backend and check that the note and task data remain saved.

The actual results above are from one live request per sample; they are observations, not a guarantee of repeatable model output. The automated tests mock Gemini and therefore do not verify external model behavior.

### Input and failure checks

- Submit a blank note and confirm validation prevents it from being processed or saved.
- Simulate an unavailable/failed Gemini request and confirm the UI shows an error and does not save a success-shaped empty note.
- Try a project that no longer exists and confirm the API rejects it rather than assigning the note to a different project.

## Run Tests

Run the backend tests from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

On macOS or Linux, after activating the environment:

```bash
python -m pytest -q
```

The test suite uses a temporary SQLite database and mocks Gemini. It covers:

1. All four repository note samples, including first-person task ownership and missing owners/dates.
2. Duplicate action suppression and persistence of the extracted result.
3. Task completion, reopening, editing, and deletion.
4. Project creation, rename, duplicate names, and deletion behavior.
5. Input validation, including oversized notes, missing resources, and invalid project references.
6. Dashboard counts for overdue, due-today, and upcoming tasks.
7. Task persistence after deleting the source note or associated project.
8. Gemini prompt guidance, response schemas, token limits, malformed responses, retry behavior, and error mapping.
9. Literal `%` and `_` handling in project matching and task search, plus ignoring nulls for required task fields.
10. Cross-note Ask validation: blank questions are rejected, deleted/nonexistent citations are filtered out, and note bodies are truncated and delimited as untrusted data.

Passing mocked tests verifies application behavior under the supplied test responses; it does not verify a live Gemini API call or guarantee that the model will interpret every note correctly.

## API Overview

The API is available under `/api`. The main routes are:

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/api/health` | Check that the backend is responding |
| `GET` | `/api/dashboard` | Read dashboard totals, focus lists, and recent notes |
| `POST` | `/api/ask` | Ask a question against saved notes and receive validated note citations |
| `GET`, `POST` | `/api/notes` | List notes or process and save a new note |
| `GET`, `DELETE` | `/api/notes/{note_id}` | Read or delete a note |
| `GET`, `POST` | `/api/projects` | List or create projects |
| `GET`, `PATCH`, `DELETE` | `/api/projects/{project_id}` | Read, rename, or delete a project |
| `GET` | `/api/tasks` | List tasks; supports status, priority, project, and search filters |
| `GET`, `PATCH`, `DELETE` | `/api/tasks/{task_id}` | Read, edit, or delete a task |

Use `/docs` in a browser to inspect and manually exercise the OpenAPI schema.

## Troubleshooting

### `python` is not recognized

Install Python 3.10 or newer and enable the Python launcher/PATH option during setup. Open a new PowerShell or terminal window and check:

```powershell
python --version
```

On some macOS/Linux installations, use `python3` instead of `python`.

### `No module named uvicorn` or `No module named fastapi`

Dependencies were likely installed into a different Python environment. From the project root, install them with the same virtual environment used to launch the app:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

### Port 8000 is already in use

Stop the other development server, or choose another port:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

Then open <http://127.0.0.1:8001>.

### Gemini reports that a key is missing

Confirm `.env` exists in the project root, contains `GEMINI_API_KEY=...`, and that the server was restarted after editing it. Do not include the key itself when asking for help.

### Gemini request fails

Check the server terminal and your Google API configuration, model access, network connection, and quota. The app returns sanitized errors to the browser and does not expose the API key. It retries Gemini rate limits and server errors once after a one-second delay; timeouts are not retried.

If the error mentions the model not being found, set `GEMINI_MODEL` in `.env` to a currently available Gemini flash model and restart.

### The app opens but data looks different after restarting

The SQLite database path is relative to the directory from which the server starts. Start Uvicorn from the project root and check that `DATABASE_URL` has not been changed. The default file is `taskpilot.db`.

## Known Limitations

- The app is designed for local, single-user assessment use. Authentication, user accounts, and multi-user data isolation are not implemented.
- Gemini output can still be incorrect. Users must review AI-generated content and can edit or delete tasks.
- One live run was made for each of the four repository samples; the observed outputs and misses are documented above. Automated tests still mock the AI service, and live quality, quota behavior, and model availability are not comprehensively verified.
- Microsoft Edge is untested.
- Gemini 429 and 5xx responses receive one retry after a one-second delay; timeouts and other transient failures do not. Background processing is not implemented.
- SQLite is suitable for local development and an assessment, not a high-concurrency production deployment.
- The configured timezone is not yet applied consistently to all backend date calculations.
- There is no calendar integration, task notification scheduler, or export workflow.

## Possible Next Steps

- Add explicit AI confidence and user-confirmed states for extracted task fields.
- Apply Africa/Johannesburg timezone handling consistently on backend and frontend.
- Consider a bounded retry strategy for Gemini timeouts and other transient network failures.
- Add authentication and per-user access controls before deploying for multiple users.
- Add backup/export support and a production database option.
- Add browser-driven automated tests for the highest-value user workflows.
