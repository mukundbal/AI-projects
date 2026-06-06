# Kid Safety Screen Guardian

This workspace contains a hackathon MVP for Kid Safety Screen Guardian: a Python
safety gateway, Nemotron content-safety integration, policy engine, Chrome
extension starter, and lightweight parent timeline dashboard.

## Solution Design

The Kid Safety Screen Guardian solution design is available in:

- `docs/solution_design.md`
- `docs/Kid_Safety_Screen_Guardian_Solution_Design.docx`

The MVP task backlog derived from the design is available in:

- `docs/mvp_tasks.md`

## Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Edit `.env` and set `OPENAI_API_KEY`.

For the safety gateway, also set `NVIDIA_API_KEY`. The backend keeps this key
server-side only.

## Run

Verify the environment without making an API call:

```powershell
python app/main.py --healthcheck
```

Run the starter agent:

```powershell
python app/main.py "Summarize this workspace and suggest the next build step."
```

The starter agent includes one local tool, `workspace_snapshot`, so it can inspect the project file list without needing shell access.

## Safety Gateway

Start the local gateway:

```powershell
python app/main.py --serve
```

Then open:

- API health: `http://127.0.0.1:8000/health`
- API docs: `http://127.0.0.1:8000/docs`
- Parent dashboard: `dashboard/index.html`

Submit demo evidence without calling NVIDIA:

```powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/demo-classify `
  -ContentType "application/json" `
  -Body '{"session_id":"s1","child_profile_id":"c1","age_band":"8_12","url":"https://example.com","title":"Demo","visible_text":"content with violence"}'
```

Submit real evidence through `/screen-evidence`. That endpoint calls NVIDIA
Nemotron when `NVIDIA_API_KEY` is configured.

## Chrome Extension

1. Start the safety gateway.
2. Open Chrome extension management.
3. Enable developer mode.
4. Load the unpacked extension from `extension/`.

The extension captures URL, page title, and visible text, then asks the local
gateway for an enforcement decision. The NVIDIA key is never sent to the
extension.

## Tests

Run local regression tests:

```powershell
python -m unittest discover -s tests
```
