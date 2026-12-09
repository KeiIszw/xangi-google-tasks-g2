[日本語](README.md) | English

# xangi-google-tasks-g2

An Even Realities G2 app for viewing and editing Google Tasks, plus the [xangi](https://github.com/karaage0703/xangi) Managed Extension it connects to. The server uses only the Python standard library.

## Screenshots

| Task lists | Tasks |
| --- | --- |
| ![Task lists](docs/screenshots/lists.png) | ![Tasks](docs/screenshots/tasks.png) |

| Action menu | Due date picker |
| --- | --- |
| ![Action menu](docs/screenshots/action-menu.png) | ![Due date picker](docs/screenshots/due-picker.png) |

| Dashboard widget (expanded) |
| --- |
| ![Dashboard widget](docs/screenshots/widget.png) |

Captured on EvenHub Simulator with sample data (the widget preview renders `public/widget/layout.json` and the server's `/widget` output on the simulator).

## Features

- Browse task lists and tasks (due dates, overdue `!`, indented subtasks)
- Mark tasks completed / not completed
- Change due dates (none, today to +30 days; dates only, as the Google Tasks API does not keep times)
- Delete tasks (with confirmation)
- Hold the ring and speak to add a task (release to confirm)
- Toggle completed tasks from the last 30 days
- Dashboard widget: shows open tasks from all lists in the same order as the app, with total, overdue, and today counts in the header (refreshed every 5 minutes)

Titles and notes are intended to be edited in the official Google Tasks app.

## Setup

Requires Python 3, xangi with device ingress support, an authenticated `gog` CLI with `tasks` scope, and an Even Realities G2 (plus a Groq API key for voice task input). Clone the repository, configure `server/.env`, then link and start the extension:

```bash
cp server/.env.example server/.env
chmod 600 server/.env
xangi extension link ./xangi-extension.json
xangi extension start xangi-google-tasks
xangi extension doctor xangi-google-tasks
```

See [XANGI_SETUP.md](XANGI_SETUP.md) (Japanese) for environment variables, building the G2 `.ehpk` package, HTTPS widget setup, and avoiding Google OAuth's 7-day refresh token expiration in Testing mode.

## Usage

### Gestures on G2

- **Scroll up / down**: Select
- **Tap**: Open / confirm
- **Double tap**: Back (exit on the list screen)
- **Long press (on the task screen)**: Add a task by voice

### Agent Operations

To manage setup, health checks, or `.ehpk` builds from xangi, copy the bundled [`xs-xangi-google-tasks` skill](skills/xs-xangi-google-tasks/SKILL.md) to `skills/xs-xangi-google-tasks/SKILL.md` in your workspace.

## Architecture

```text
G2 app (g2/) ──HTTP──> xangi :18888 /api/devices/xangi-google-tasks/*
                            └─> server/runtime.py /device/*
                                   ├─ gog CLI ──> Google Tasks API
                                   └─ Groq Whisper (voice transcription)
```

Because the Even app fetches widget data over HTTPS without an `Authorization` header, `/widget` alone also accepts the device token via the `token` query parameter.

Google OAuth tokens remain in the host's `gog` keyring and are never sent to the G2 or phone. If your Google Cloud OAuth consent screen stays in Testing mode, refresh tokens expire after 7 days; publish the app to Production and re-authenticate `gog` for continuous use.

## Development

```bash
cd server && python3 -m unittest -v        # Server unit tests
cd g2 && npm ci && npm test && npm run build
```

`evenhub-simulator --automation-port 9898 http://localhost:5173` can automate scroll, tap, double-tap, and screen capture (long press is not supported).

## Documentation

- [Setup Guide (Japanese)](XANGI_SETUP.md) - Server configuration, `.ehpk` packaging, skill installation, and `gog` token persistence
- [Bundled Skill (`xs-xangi-google-tasks`)](skills/xs-xangi-google-tasks/SKILL.md) - Agent setup and operations workflow
- [Runtime (`server/runtime.py`)](server/runtime.py) - Device ingress endpoints

## License

[MIT](LICENSE)
