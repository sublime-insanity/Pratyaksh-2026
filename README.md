# Pratyaksh (प्रत्यक्ष)

*Sanskrit for "before the eyes".*

Pratyaksh makes every open road work prove, every night, that riders and pedestrians can see it.
If no proof arrives, the site is treated as dangerous.

Built for the Road Safety Hackathon 2027, theme 2: Protecting Two-Wheeler Riders and Pedestrians.

**Status: in progress.** These work: practice night checks from the web page, and hazard reports with a photo
and location. These are not built yet: naming hazards with a model, site records, alerts, the control room and the map.

## Run it

You need Python 3.12 or newer, Node.js 22.22 or newer, and an internet connection for the first run.

```bash
./run.sh
```

Then open http://localhost:8000.

| Command | What it does |
|---|---|
| `./run.sh` | Builds and opens to this computer only |
| `./run.sh phone` | Opens to phones on the same Wi-Fi, and prints the address |
| `./run.sh dev` | Reloads as you edit |
| `./run.sh test` | Runs every check (needs Google Chrome) |
| `./run.sh examples` | Checks four simulated night videos and explains each answer |
| `./run.sh results` | Measures the night checker again (takes several minutes) |

### On a phone

Phones only allow the camera and location on `https`, so `./run.sh phone` makes its own certificate. The phone
warns about it once: choose Advanced, then continue. The night check needs a browser that can switch the torch
on, such as Chrome on most Android phones. The page says so if yours can't. Hazard reports don't need a torch.

Videos, photos and the database stay in `data/local/` on the computer running the server, and are never committed.

## The night checker

The phone's torch blinks for about six seconds in a new random pattern. The checker then answers
**pass**, **fail** or **unknown**. Unknown is never treated as a pass, and a pass never means the site
is safe: an engineer decides that.

![Torch off, torch on, and what shone back](docs/night-checker-examples.png)

*Simulated videos. Left: torch off. Middle: torch on. Right: what shone back, with problems in red.
Top: a full row of reflectors. Middle: a lamp standing where a barrier is missing. Bottom: painted
barriers with no reflectors.*

It asks these questions in order:

1. **Is it a readable video, recorded in the dark?**
2. **Does the light follow tonight's pattern?** An old video follows a different one.
3. **How did the phone move?** Frames are lined up to cancel out a shaking hand.
4. **What shines back like a reflector?** It must follow the torch and be at least ten times brighter
   than the road near the phone. White paint, lamps and headlights don't qualify.
5. **Is any gap wider than the engineer allows?** This is plain arithmetic, so every answer can be explained.

If something stands in the gap but doesn't shine back, the answer is still a fail, with its own advice: add reflective tape.

If a site passes only when faint reflections are counted, the answer is unknown.

### Results on simulated videos

None of the 220 bad or unusable videos passed. 53 of 60 good ones did, and the other 7 got
"unknown", mostly because of passing headlights. None of these videos were used while building the checker.

| Videos that passed | The night checker | One torch photo | Torch-on minus torch-off photo |
|---|---|---|---|
| Good sites (should pass) | 53 of 60 | 56 of 60 | 57 of 60 |
| **Bad or unusable videos (should not pass)** | **0 of 220** | 51 of 220 | 60 of 220 |
| - a lamp standing in the gap | 0 of 40 | 32 of 40 | 30 of 40 |
| - an old video sent again | 0 of 20 | 19 of 20 | 19 of 20 |

The full results are in [eval/results/night_checker.json](eval/results/night_checker.json), written by `./run.sh results`.

**What these numbers don't show.** The videos are simulated, so this only shows that the method works as
designed. It has not been tested with a real phone at a real road work. The brightness limits
may need to change once it has.

**What still fools it**
- **Any reflector in the gap counts**, including a parked vehicle's number plate.
- **Zooming in on one good barrier** looks like a full site. The checker trusts the person to fit the
  whole site between the guides on the screen.

There are 432 torch patterns, so an old video has about a 1 in 432 chance of matching by luck. A test checks that
none of the other 431 is mistaken for the pattern it uses.

Looking for reflectors by comparing torch-on and torch-off pictures is an established method, not our invention.

## What is in here

| Folder | Contents |
|---|---|
| `server/` | The API, which also serves the web app |
| `server/nightcheck/` | The night checker, one file per question |
| `eval/` | The video simulator, examples and measurements |
| `web/` | The web app, one set of pages for phone and desktop |
| `web/layout-tests/` | Browser checks: every page on eleven screen sizes, and recording and reporting with a simulated camera |
| `tests/` | Server and night checker checks |
