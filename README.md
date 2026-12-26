# SENTINEL

**Event-Driven Security Incident Triage & Response System**

A local design-patterns example in Python, Flask and SQLite. An analyst records a fictional incident, checks its priority and documents the response. The example uses four incident categories, four workflow states and two synchronous event listeners.

## Final Exam Video

[Watch the project defense on YouTube](https://youtu.be/f5TcvPT6UCw) — Timur Kim, SIS-2413CS.

![Security overview with sample data](docs/dashboard.png)

## Run locally

Use Python 3.10 or newer. With a virtual environment active, run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -v
python app.py
```

Open [127.0.0.1:5050](http://127.0.0.1:5050). Stop the server with Ctrl+C. The first launch prepares two isolated workspaces. Use the selector at the top right to switch.

| Workspace | SQLite file | Initial state |
| --- | --- | --- |
| Demo workspace | `instance/sentinel-demo.sqlite` | 30 days of fictional incidents generated once by [sample.py](sample.py) |
| My incidents | `instance/sentinel.sqlite` | Your existing starter records or an empty queue on a clean installation |

The web server starts in Demo workspace. Changes persist in the selected database. Restarting the server resets the workspace selection. To regenerate only the demo, stop the server and move the demo database to a backup location.

## Read the dashboard

The date selector includes today and the preceding 6, 13 or 29 local calendar days. [overview.py](overview.py) groups by the original New event. Moving an incident to another state does not change its reporting day.

- Each severity card shows the number reported in the range and how many of those remain unresolved. The daily bars use a separate scale on each card.
- The line chart compares all reports with the High and Critical subset. Click the legend to toggle a series.
- Select a severity card or a sector of the type chart to open matching incidents. The queue supports combined type, severity, date, status and text filters.
- Dashboard data reflects stored events when the page loads. Reload after changes made in another tab.

## Try it

1. Open **New incident**, choose **Phishing**, select **Credentials submitted** and create a case with a synthetic title. The base and final priorities are High.
2. Repeat with **Privileged account** selected. Base remains High, final priority becomes Critical. Compare this with **Message received**, where both policies keep Low.
3. Start the investigation. Enter a containment note, then a verification note. Open the resolved case to review the event log.
4. Open **Notifications**. The demo includes a simulated delivery failure at the top of the outbox. Click **Retry** once. The row changes to Sent with two attempts. No messages leave the machine.

![Case workflow and policy explanation](docs/queue.png)

| Type | Low base risk | Medium base risk | High base risk |
| --- | --- | --- | --- |
| Phishing | Message received | Link opened | Credentials submitted |
| Brute force | 1–9 attempts | 10–49 attempts | 50–100,000 attempts |
| Malware | Blocked | Detected | Executed |
| Unauthorized access | Denied | Unrecognized | Confirmed |

The brute force example uses a fictional ten-minute interval. Counts 1–9 map to Low, 10–49 to Medium and 50–100,000 to High. The privileged policy promotes Medium and High by one level. These boundaries are illustrative classroom assumptions.

## Design and trade-offs

| Pattern | Where to look | Decision |
| --- | --- | --- |
| Factory Method | [Intake.create_incident](triage.py) | Each intake subclass creates its own product. The inherited evaluation workflow stays the same. The registry only selects a creator. |
| Strategy | [Standard and Privileged](triage.py) | Select account impact independently of evidence parsing. Extra classes buy independent tests at the cost of more navigation. |
| State | [STATES](workflow.py) | The current stage sets the action, required evidence and next stage. The linear path deliberately omits reopening and false positives. |
| Observer | [EventBus.publish](service.py) | Timeline handles all events. DemoMail records only urgent new cases. Both run inside one local transaction. |
| Facade | [Desk](service.py) | Routes issue report, advance and retry commands. This centralizes write rules, while reads still use direct SQL. |

```mermaid
sequenceDiagram
    actor Analyst
    participant Web as Flask
    participant Desk
    participant Intake
    participant Policy as RiskPolicy
    participant DB as SQLite
    participant Bus as EventBus
    Analyst->>Web: Report phishing
    Web->>Desk: report(title, kind, value, privileged)
    Desk->>Intake: evaluate(value, policy)
    Intake->>Intake: create_incident(value) and analyze()
    Intake->>Policy: priority(base)
    Policy-->>Intake: Final priority
    Intake-->>Desk: Finding and priority
    Desk->>DB: Insert case
    Desk->>Bus: Publish New
    Bus->>DB: Timeline writes event
    opt High or Critical
        Bus->>DB: DemoMail inserts simulated message
    end
    Desk->>DB: Commit
    Desk-->>Web: Case ID
    Web-->>Analyst: Case detail
```

## Inspect the refactor

With the Git history available, run `git diff baseline policies -- triage.py` and `git log --oneline --reverse`. The original nested rules and the refactored module share four regression tests in [test_triage.py](tests/test_triage.py). The state and observer tests exercise stale updates, recovery notes, rollback and retry. HTTP tests cover form handling and persistence. Inspect the dashboard changes with `git diff starter-v1 HEAD -- app.py overview.py triage.py`. Additional tests check workspace isolation, filtering, date windows and the new evidence types.

## Scope

Use only fictional information. The application has no user accounts, external integrations, live detection or automated remediation. Events are synchronous. The local mail table simulates delivery and manual retry. A real deployment would need access control, data protection, resilient background delivery and validated risk policies. The development server is bound to loopback.

## Offline front end

The browser loads Chart.js (including @kurkle/color), a Tabler Icons font subset, Inter and IBM Plex Mono from [static/vendor](static/vendor/). License files are included alongside these assets. Node.js and a CDN are unnecessary at runtime.
