# Pratyaksh (प्रत्यक्ष)

*Sanskrit for "before the eyes".*

Pratyaksh makes every open road work prove, every night, that riders and pedestrians can see it.
If no proof arrives, the site is treated as dangerous.

Built for the Road Safety Hackathon 2027, theme 2: Protecting Two-Wheeler Riders and Pedestrians.

**Status: working prototype.** One full path runs: an engineer registers a road work, its crew records a night check, a
missed or failed check raises an alert, and the rider map warns people. It has been tested with simulated videos and a
simulated camera, not yet at a real road work.

## What already exists, and what this adds

Governments already track road works. The systems we looked at record permission, progress or spending.
**We found none that asks for proof, every night, that riders can see the site.**

| System | What it does | How often it looks at an open site |
|---|---|---|
| [GBA Naksha](https://www.thehindu.com/news/cities/bangalore/gba-naksha-citizens-can-now-track-road-works-public-spending-in-bengaluru/article71818936.ece), Bengaluru (December 2026) | Public map of road works, costs and contractors. Each excavation stays marked until the road is restored | Photos and videos every week or every 15 days |
| [Bhubaneswar Municipal Corporation's portal](https://cms.bhubaneswarone.in/uploadDocuments/Notice/Notice20260311_153847.pdf) (order of March 2026) | The only way to apply to cut a road. Asks for the location, purpose, duration and restoration plan | The order gives no schedule, and doesn't mention barriers or night checks |
| [Call Before u Dig](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2238236), national | Helps diggers avoid buried cables and pipes | Used before digging |
| [NHAI DataLake 3.0](https://play.google.com/store/apps/details?id=com.digitalindiacorporation.datalake), national highways | Inspections, defects and construction progress, with location tracking | Its app listing doesn't mention a night visibility check |
| **Pratyaksh** | Checks that reflectors shine back across the site | **Every night, by a deadline. No proof raises an alert** |

This comes from news reports, official notices and an app listing read in December 2026, not from using these systems.
Departments may also have internal tools we couldn't see.

**The need has been named officially.** After a motorcyclist died in a pit dug for sewer work in Delhi in February 2026,
the water board's inquiry [recommended mandatory daily reports](https://dailypioneer.com/delhi/biker-death-djb-inquiry-finds-safety-lapses)
from site engineers on safety arrangements. We don't know how far that has been put into practice.

**Pratyaksh is meant to sit beside these systems, not replace them.** A permit portal already knows where the digging is and
how long it will last, so approved permits could become Pratyaksh sites. That link isn't built yet: today an engineer adds
each site by hand.

## Run it

You need Python 3.12 or newer, Node.js 22.22 or newer, and an internet connection for the first run.

```bash
./run.sh
```

Then open http://localhost:8000.

| Command | What it does |
|---|---|
| `./run.sh` | Builds and opens to this computer only |
| `./run.sh demo` | Opens with example sites and the clock at 9:30 pm. The engineer code is `example` |
| `./run.sh phone` | Opens to phones on the same Wi-Fi, and prints the address |
| `./run.sh dev` | Reloads as you edit |
| `./run.sh test` | Runs every check (needs Google Chrome) |
| `./run.sh examples` | Checks four simulated night videos and explains each answer |
| `./run.sh results` | Measures the night checker again (takes several minutes) |

To show the demo on a phone, use `./run.sh phone demo`. Demo data goes to a temporary folder and never mixes with real records.

### On a phone

Phones only allow the camera and location on `https`, so `./run.sh phone` makes its own certificate. The phone
warns about it once: choose Advanced, then continue. The night check needs a browser that can switch the torch
on, such as Chrome on most Android phones. The page says so if yours can't. Hazard reports don't need a torch.

Videos, photos and the database stay in `data/local/` on the computer running the server, and are never committed.

## How it works

1. **An engineer registers the road work** in the control room: where it is, how wide, how deep, the widest gap allowed
   between reflectors, and tonight's deadline. Pasting a WhatsApp location, a Google Maps link, a
   [DIGIPIN](https://github.com/INDIAPOST-gov/digipin) or coordinates finds the exact spot, and a map shows the pin to check.
   A rough location can't be saved until someone taps the exact spot.
   The engineer can also leave the location to the crew. Until it arrives, the control room says that riders aren't warned there.
2. **The crew gets a link** for that site. It opens the night check with the engineer's numbers already set. If the site has no
   location, the guard's phone sends it first, and only if it is accurate to within 50 m. Riders are warned there at once, but
   the site can't show as proven on the rider map until an engineer confirms the pin.
3. **Each night the site must prove itself.** The status is worked out afresh every time someone looks:

   | Status | When | Rider map |
   |---|---|---|
   | Proven tonight | A clear pass before the deadline, and no fail after it | Road work, take care |
   | Not proven yet | The deadline hasn't passed | Warning |
   | No proof | Nothing clear arrived in time | Warning, and an alert |
   | Failed | The video shows a stretch riders can't see | Warning, and an alert |
   | Late | A good video came after the deadline | Warning, and an alert |
   | Excused | An officer let the night go, with a name and reason | Warning |

4. **Written rules rank the sites.** Points come from tonight's status, depth, position, lighting and missed nights, and each
   point is shown with its reason. The photo model has no say. The points are our own starting values, not from a road standard.
5. **A warning ends only with proof.** Closing a site, or marking a confirmed hazard as fixed, needs a photo of the
   finished road and an engineer's name.

The rider map can also speak a warning when a hazard is within 300 m, while the page stays open.

**What it doesn't do yet**
- **Alerts only show in the control room.** It sends no SMS, WhatsApp message or email.
- **Engineers share one code and type their own name.** A real rollout needs a login for each person. The server prints the
  code when it starts.
- **Anyone with a crew link can record for that site,** and the video doesn't prove where it was filmed. They can also send its
  location until an engineer confirms one.
- **Some Google Maps short links carry no coordinates,** only the name of a place. Those are refused, with advice on what to
  share instead. Opening a short link needs internet: the server asks Google where it leads.
- **The map pictures come from OpenStreetMap,** so they need internet. The list beside the map doesn't.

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

## The pothole model

When someone reports a hazard, a small model looks at the photo. It has two answers: **pothole**, or **not sure**.
It never says a road is fine, and it never replaces what the person reported. If it breaks, the report is still saved.

![Six test photos with the model's answers](docs/hazard-examples.jpg)

*Phone photos from the test, picked at random within each group: three it got right, two it missed and one without a
pothole.*

It starts from MobileNetV3, a small ready-made vision model, and is trained further on 5,394 Indian and 1,334 Italian road
photos. It is an 11 MB file that takes about a tenth of a second per photo on a laptop, with no graphics card or outside service.

### Results on photos it never saw

| Test photos | When it said pothole, it was right | Potholes it found (the rest were "not sure") | Average precision |
|---|---|---|---|
| **Indian roads, from a car** (1,156) | **108 of 113** | 108 of 230 | 0.82 |
| The same, cut down to simulated close-ups | 152 of 170 | 152 of 230 | 0.88 |
| Italian roads, from a car (286) | 3 of 3 | 3 of 106 | 0.58 |
| Italian roads, real phone photos (102) | 14 of 15 | 14 of 87 | 0.91 |

For average precision, 1.0 is perfect. Guessing would score about 0.20, 0.20, 0.37 and 0.85, so the last row says little:
nearly all of those photos have a pothole. Photos that look alike were kept in the same part, so near-copies of training
photos aren't in the test.

**Adding the Italian photos helped in some places and hurt in one.** The first version learned from Indian photos only.

| Potholes found (and wrong answers) | First version | This version |
|---|---|---|
| Indian roads, from a car | 93 of 230 (1 wrong) | 108 of 230 (5 wrong) |
| Indian roads, simulated close-ups | 147 of 230 (17 wrong) | 152 of 230 (18 wrong) |
| Italian roads, from a car | 5 of 106 (4 wrong) | 3 of 106 (0 wrong) |
| Italian roads, real phone photos | 21 of 87 (3 wrong) | 14 of 87 (1 wrong) |

This version was chosen on separate tuning photos, before the test. The Indian test photos had been used once before, to
measure the first version. The full results are in [eval/results/hazard_model.json](eval/results/hazard_model.json).

**What these numbers don't show**
- **How it does on phone photos of Indian roads.** We have none yet. On the Italian phone photos it missed most potholes.
- **Night and rain.** Nearly every photo was taken in daylight.
- **Other hazards.** It only knows potholes. It can't recognise open manholes or unsafe road works.
- **How deep a hole is.** Many labels are rough, broken patches, and some are faint enough for a person to miss.
- **New roads.** The test roads may be the same roads as in training, seen from a different spot.

### Train it again

1. Download the India part of [RDD2022](https://figshare.com/articles/dataset/21431547) and unpack it so that
   `data/local/rdd2022-india/photos/India/train` exists.
2. Download [Road Damage Dataset](https://zenodo.org/records/18528034) and unpack it so that
   `data/local/rome/photos/data/images` exists.
3. Run these. Training takes one to two hours on an Apple M2.

```bash
python3 -m venv data/local/train-venv
data/local/train-venv/bin/pip install -r requirements-train.txt
data/local/train-venv/bin/python -m model.train pothole --only india --epochs 9
data/local/train-venv/bin/python -m model.train wider --start pothole --epochs 8
data/local/train-venv/bin/python -m model.export wider
.venv/bin/python -m eval.hazard_model
```

The published model's first stage was interrupted when the disk filled up, then carried on. A new run will give slightly
different numbers.

### Credit

- **Indian photos:** [RDD2022](https://figshare.com/articles/dataset/21431547) by Deeksha Arya, Hiroya Maeda, Yoshihide
  Sekimoto and others, shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Italian photos:** [Road Damage Dataset: Potholes, Cracks and Manholes](https://doi.org/10.5281/zenodo.18528034) by
  Enrico Giordani, Lorenzo Arcioni, Manuel Gil-Martín and Marco Raoul Marini, shared under
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The example picture above is adapted from them (reshaped, with
  boxes and words added). Its page says the phone photos were taken standing still; its notes say the cameras were on vehicles.

## What is in here

| Folder | Contents |
|---|---|
| `server/` | The API, which also serves the web app |
| `server/nights.py` | Decides whether a night is proven |
| `server/places.py` | Reads a pasted map link, DIGIPIN or coordinates |
| `server/danger.py` | The written rules that rank sites |
| `server/nightcheck/` | The night checker, one file per question |
| `server/hazards/` | The pothole model and the code that runs it |
| `model/` | Training for the pothole model |
| `eval/` | The video simulator, demo data, examples and measurements |
| `web/` | The web app, one set of pages for phone and desktop |
| `web/layout-tests/` | Browser checks: every page on eleven screen sizes, and recording and reporting with a simulated camera |
| `tests/` | Server and night checker checks |
