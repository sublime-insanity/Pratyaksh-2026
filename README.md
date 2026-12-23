# Pratyaksh (प्रत्यक्ष)

*Sanskrit for "before the eyes".*

Pratyaksh makes every open road work prove, every night, that riders and pedestrians can see it.
If no proof arrives, the site is treated as dangerous.

Built for the Road Safety Hackathon 2027, theme 2: Protecting Two-Wheeler Riders and Pedestrians.

**Status: in progress.** The server, the page layouts and the navigation work.
Video checking, sites, alerts and the map are not built yet.

## Run it

You need Python 3.11 or newer, Node.js 22.22 or newer, and an internet connection for the first run.

```bash
./run.sh
```

Then open http://localhost:8000.

| Command | What it does |
|---|---|
| `./run.sh` | Builds and opens to this computer only |
| `./run.sh phone` | Also opens to phones on the same Wi-Fi, and prints the address |
| `./run.sh dev` | Reloads as you edit |
| `./run.sh test` | Runs every check (needs Google Chrome) |

## What is in here

| Folder | Contents |
|---|---|
| `server/` | The API, which also serves the web app |
| `web/` | The web app, one set of pages for phone and desktop |
| `web/layout-tests/` | Checks that nothing is cut off, hidden or too small to tap on eleven screen sizes |
| `tests/` | Server checks |
