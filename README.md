# Pratyaksh (प्रत्यक्ष)

**Nightly, verifiable proof that riders and pedestrians can see an open road work.**

*Pratyaksh* is Sanskrit for "before the eyes". In Indian philosophy, *pratyaksha* is knowledge gained by direct
perception. The system works the same way: a site counts as proven only when a camera has seen it, tonight.

By **Trishanu Mazumdar**, International Institute of Information Technology, Bangalore. An entry for the Road Safety Hackathon 2027,
theme 2: Protecting Two-Wheeler Riders and Pedestrians.

**[Watch the demo video](https://drive.google.com/file/d/12m0ahn4i-78sPjz4zRc51CdPZCE7nbQe/view)** (1 min 50 s) · **[Read the pitch deck](https://drive.google.com/file/d/11nMmN7TjJAM9y57f6LDezBd_ijWM6skA/view)** (10 slides) · [Download the code as a ZIP](https://drive.google.com/file/d/1gr8d1FROLjKSiVQGrgRTVOmps1LE1E__/view)

[**Usage Guide**](#usage-walkthrough) · [Method](#the-night-checker) · [Results](#results) · [Limits](#limits) · [Field trial](#proposed-field-trial) · [Run it](#run-it) · [References](#references)

![The control room, a failed night check and the rider map](docs/screens.jpg)

*The working prototype with example sites and a simulated camera. Left: the engineer's control room. Middle: a failed check, with
the gap in red. Right: the rider map giving a warning. Map © OpenStreetMap contributors.*

**Status: working prototype.** The full path runs: an engineer registers a road work, its crew records a night check, a missed or
failed check raises an alert, and the rider map warns people. It has been tested on simulated videos and with a simulated camera.

## Summary

A daytime inspection can't show what a rider sees at 10 pm. Pratyaksh asks each open road work for an eight-second phone video every
night. The phone's torch blinks in a pattern the server has just chosen at random. Reflectors send that light straight back, so
they brighten in the same pattern. Lamps, headlights and plain paint don't pass the same test. The checker measures the widest
stretch with no reflector and compares it with the limit an engineer set.

| Question | Measured answer |
|---|---|
| Do bad or unusable videos get through? | **0 of 220** simulated videos (a single torch photo let 51 through) |
| Do good sites pass? | 53 of 60. The other 7 got "unknown", none got a wrong "fail" |
| Is an old video accepted? | 0 of 20. With a fixed pattern, 19 of 20 were |
| How long does a check take? | 0.83 s for a 720p video, on one core of an Apple M2 laptop |
| Is the pothole model right when it says "pothole"? | 108 of 113 times, on Indian road photos it had never seen |

Every number in this table comes from a script in this repository. All the videos are simulated: see [limits](#limits).

## Usage Walkthrough

You need a Mac or Linux computer with Python 3.12 or newer, Node.js 22.22 or newer, and internet for the first run. On Windows, use WSL (not tested yet).

```bash
git clone https://github.com/sublime-insanity/Pratyaksh-2026.git
cd Pratyaksh-2026
./run.sh demo
```

Open http://localhost:8000. The demo has made-up example sites, and its clock starts at 9:30 pm. No password is needed: choose **Sign in**, pick a party, then
**Open the example account**. Sign out to switch.

| Step | Do this | What you should see |
|---|---|---|
| **1. Engineer** | Look at "Water pipe trench by the bus stop", then open **Details and actions** | No video came by 8 pm, so the site is **Critical**. Each point is listed with its reason |
| **2. Engineer** | Do the same for "Drain repair at the market crossing" | Tonight's video **failed**. The picture marks the gap in red |
| **3. Contractor** | Sign in as the contractor, then try to open `/control` | Only the contractor's own sites. The control room sends you back |
| **4. Rider** | Choose **Report**, add any photo, pick a hazard, press **Use my location** and send it | The report is saved as "not confirmed" |
| **5. Rider** | Open **Rider map** and press **Warn me as I ride**, with the sound on | A voice warns you about the hazard you just reported, wherever you are. The example sites are in Bhubaneswar, so you won't see them from farther than about 10 km |
| **6. Engineer** | Sign in as the engineer again | Your report is waiting to be confirmed or dismissed |

**See the night checker work without a phone.** This checks four simulated videos: a good site, a lamp hiding a gap, painted barriers with no reflectors,
and an old video sent again. The answers should be pass, fail, fail and unknown.

```bash
./run.sh examples
```

**Try the torch on a real phone.** Run `./run.sh phone demo`, then open the address it prints on a phone on the same Wi-Fi. The browser warns about the
certificate once: choose Advanced, then continue. Sign in as the contractor, open **Practice**, and film reflective tape or a reflective jacket in a dark place. Now
make a gap wider than the limit and record again. This needs a browser that can switch the torch on, such as Chrome on most Android phones.

**Check the claims.** `./run.sh test` runs every test, and `./run.sh results` measures the published numbers for the night checker again.

## The problem

**3,995 people were killed at ongoing road works in India in 2025**, about 11 a day and about twice as many as at potholes
[[1]](#references). On one highway, NH-8, 77% of those killed in work zones were pedestrians, cyclists or two-wheeler riders
[[2]](#references).

**The rule already exists. The proof doesn't.** India's work-zone guideline says the contractor must have the work zone checked every day
(IRC:SP:55-2014, 8.2.6). For major projects it asks for regular inspection by day and by night (3.6)
[[3]](#references). The urban guideline says barricades should always be retroreflective (IRC:SP:43-2022, 5.4)
[[4]](#references). Yet when a motorcyclist died in a pit dug for sewer work in Delhi in February 2026, the water board's inquiry
found inadequate barricading and [recommended mandatory daily reports](https://dailypioneer.com/delhi/biker-death-djb-inquiry-finds-safety-lapses).

I looked at four systems that already track road works. **None that I found asks for proof, every night, that riders can see the site.**

| System | What it does | How often it looks at an open site |
|---|---|---|
| [GBA Naksha](https://www.thehindu.com/news/cities/bangalore/gba-naksha-citizens-can-now-track-road-works-public-spending-in-bengaluru/article71818936.ece), Bengaluru | Public map of road works, costs and contractors | Photos and videos every week or every 15 days |
| [Bhubaneswar Municipal Corporation's portal](https://cms.bhubaneswarone.in/uploadDocuments/Notice/Notice20260311_153847.pdf) | Permission to cut a road | The order gives no schedule |
| [Call Before u Dig](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2238236), national | Helps diggers avoid buried cables and pipes | Used before digging |
| [NHAI DataLake 3.0](https://play.google.com/store/apps/details?id=com.digitalindiacorporation.datalake), highways | Inspections, defects and progress | Its app listing mentions no night visibility check |
| **Pratyaksh** | Checks that reflectors shine back across the site | **Every night, by a deadline** |

This comes from news reports, official notices and an app listing read in December 2026, not from using these systems.
Departments may have internal tools I couldn't see. Pratyaksh is meant to sit beside these systems, not replace them.

## Design principles

1. **Silence means danger.** No proof by the deadline has the same effect as a failed check.
2. **Software can fail a site. It can never declare one safe.** A pass means only that tonight's proof was accepted.
3. **Doubt is an answer.** Anything unclear is "unknown", and unknown is never counted as a pass.
4. **Written rules rank the danger, not a model.** Every point is shown with its reason.
5. **A warning ends only with proof.** Closing a site needs a photo of the finished road and an engineer's name.

## System architecture

```mermaid
flowchart TB
    PH[Crew's phone<br/>camera + torch] -->|1. asks to start| CH[Challenge<br/>random torch pattern]
    CH -->|2. pattern, valid 3 min| PH
    PH -->|3. video| NC[Night checker<br/>OpenCV + NumPy]
    REP[Rider's hazard report<br/>photo + place] --> HM[Pothole model<br/>MobileNetV3, ONNX]
    NC -->|pass, fail, unknown| DB[(SQLite<br/>append-only action log)]
    HM -->|pothole, not sure| DB
    DB --> JN[Night status<br/>worked out on every read]
    JN --> MAP[Rider map<br/>recorded voice warnings]
    JN --> DR[Danger rules<br/>points with reasons]
    DR --> CR[Engineer's control room]
    CR -->|register, excuse, close with a photo| DB
    classDef people fill:#fbe0db,stroke:#c92f18,color:#111
    classDef code fill:#eeedf0,stroke:#55525a,color:#111
    class PH,REP,MAP,CR people
    class CH,NC,HM,DB,JN,DR code
```

*Red: what people see. Grey: the server, built with FastAPI.*

The phone app is a web page, so a crew has nothing to install. The rider's location stays on the phone: distances to hazards are worked
out there and never sent to the server.

## The night checker

### 1. A challenge that an old video can't answer

```mermaid
sequenceDiagram
    participant P as Crew's phone
    participant S as Server
    P->>S: Start tonight's check for this site
    S->>S: Pick 1 of 432 patterns with a secure random source
    S-->>P: Pattern, valid for 3 minutes, one video only
    P->>P: Blink the torch in 14 slots of 0.4 s while recording
    P->>S: Video
    S->>S: Does the light follow this pattern?
    S-->>P: Pass, fail or unknown, with the reason
```

A pattern is $`p \in \{0,1\}^{14}`$. Half its slots are on, it starts and ends on, and it never stays the same for more than three slots:

```math
\mathcal{P} = \left\lbrace p : \sum_k p_k = 7,\; p_1 = p_{14} = 1,\; \text{longest run} \le 3 \right\rbrace, \qquad |\mathcal{P}| = 432
```

For two such patterns that differ in $`d`$ slots, the correlation is $`r(p,q) = 1 - d/7`$. Two different balanced patterns differ in at least
two slots, so $`r \le 5/7 \approx 0.71`$. The checker asks for more than $`0.85`$, so even the two most alike patterns stay apart. An old
video has about a 1 in 432 chance of matching by luck.

### 2. From video to answer

```mermaid
flowchart TD
    V[Video] --> Q1{Readable, long enough<br/>and dark?}
    Q1 -->|no| U[UNKNOWN<br/>with the reason]
    Q1 -->|yes| Q2{Does the light follow<br/>tonight's pattern?}
    Q2 -->|no| U
    Q2 -->|yes| Q3[Line up the frames<br/>to cancel hand shake]
    Q3 --> Q4{Phone held<br/>still enough?}
    Q4 -->|no| U
    Q4 -->|yes| Q5[Find what shines back<br/>strict test and lenient test]
    Q5 --> G1{Strict: widest gap<br/>within the limit?}
    G1 -->|yes| P[PASS<br/>proof accepted]
    G1 -->|no| G2{Lenient: widest gap<br/>within the limit?}
    G2 -->|yes, only faintly| U
    G2 -->|no| F[FAIL<br/>gap marked in red]
    classDef pass fill:#dff0e4,stroke:#1f7a45,color:#111
    classDef fail fill:#fbe0db,stroke:#c92f18,color:#111
    classDef unknown fill:#fdf0d0,stroke:#a86a00,color:#111
    class P pass
    class F fail
    class U unknown
```

**What counts as a reflector.** Camera values $`g`$ are turned back into light, $`\ell = (g/255)^{2.2}`$. For each pixel, let $`\mu_k`$ be its mean light in slot $`k`$,
$`\hat\sigma`$ its flicker inside slots, and $`n_1, n_0`$ the number of frames with the torch on and off. Three numbers describe it:

```math
\Delta = \bar\mu_{\text{on}} - \bar\mu_{\text{off}}, \qquad z = \frac{\Delta}{\hat\sigma\sqrt{1/n_1 + 1/n_0}}, \qquad r = \text{corr}(\mu, p)
```

The rise $`\Delta`$ says how much brighter it gets, $`z`$ how clear that is against the noise, and $`r`$ how well it follows tonight's pattern. A retroreflector must
also be far brighter than the road beside the phone, whose rise is $`\Delta_{\text{road}}`$:

```math
\text{reflector} \iff \Delta \ge \max(\Delta_{\min},\; c\,\Delta_{\text{road}}) \;\text{ and }\; z \ge z_{\min} \;\text{ and }\; r \ge r_{\min}
```

| Test | $`\Delta_{\min}`$ | $`c`$ | $`z_{\min}`$ | $`r_{\min}`$ | Used for |
|---|---|---|---|---|---|
| Strict | 0.06 | 10 | 8 | 0.90 | A site can pass only on this one |
| Lenient | 0.03 | 5 | 5 | 0.75 | A site can fail only if it misses this one too |

![Light measured at a reflector, white paint and a lamp while the torch blinks](docs/torch-signal.svg)

*Measured from one simulated video. White paint follows the torch perfectly, but far too weakly. The lamp is bright, but doesn't follow
the torch (it dims because the phone turns its exposure down). Only the reflector passes both tests. Drawn by `eval/signal_figure.py`.*

**The gap.** The reflectors found inside the guide box cover stretches $`[a_i, b_i]`$, sorted by $`a_i`$. The box runs from $`x_L`$ to $`x_R`$ and is $`W`$ metres wide.
With $`b_0 = x_L`$ and $`a_{n+1} = x_R`$, the widest stretch with no reflector is

```math
G = \frac{W}{x_R - x_L}\,\max_{0 \le i \le n}\left(a_{i+1} - \max_{j \le i} b_j\right)
```

**The answer**, for the engineer's limit $`g`$:

```math
\text{answer} = \begin{cases} \text{pass} & G_{\text{strict}} \le g \\ \text{fail} & G_{\text{lenient}} > g \\ \text{unknown} & \text{otherwise} \end{cases}
```

The last step is plain arithmetic, so every answer can be explained. The engineer sets $`W`$ and $`g`$, never the contractor.

![Torch off, torch on, and what shone back](docs/night-checker-examples.png)

*Simulated videos. Left: torch off. Middle: torch on. Right: what shone back, with problems in red. Top: a full row of reflectors.
Middle: a lamp standing where a barrier is missing. Bottom: painted barriers with no reflectors.*

Finding reflectors by comparing torch-on and torch-off pictures is an established method, not my invention. Using it as nightly proof at road works is the new idea here.

## From proof to warning

### Tonight's status

The status is never stored. It is worked out afresh each time someone looks, so a missed night can't go unnoticed. Let $`F`$ be the time of the last failed
video, $`P`$ the first pass after it, $`D`$ the deadline and $`t`$ the time now:

```math
\text{status}(t) = \begin{cases} \text{failed} & \text{a fail exists and no pass follows it} \\ \text{excused} & \text{an officer excused tonight} \\ \text{proven} & P \le D \\ \text{late} & P > D \\ \text{no proof} & \text{no clear video and } t > D \\ \text{waiting} & \text{no clear video and } t \le D \end{cases}
```

The first line that applies wins, so an excuse can't hide a danger someone has filmed.

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Waiting: night begins
    Waiting --> Proven: clear pass in time
    Waiting --> Failed: gap found
    Waiting --> NoProof: deadline passes
    Proven --> Failed: a later video fails
    Failed --> Proven: new pass, in time
    Failed --> Late: new pass, too late
    NoProof --> Late: pass arrives
    NoProof --> Failed: gap found
    Late --> Failed: a later video fails
    NoProof: No proof
```

| Status | Rider map | Control room |
|---|---|---|
| Proven tonight | Road work, take care | No alert |
| Not proven yet | Warning | No alert yet |
| Excused, with an officer's name and reason | Warning | Still "not proven" |
| No proof, failed or late | Warning | **Alert** |

**Several engineers can share the control room.** It refreshes every 2 seconds. The first engineer to press "I'm handling this" takes the site for the night, and the others
see that name. If two press at once, the second is told who has it.

### Which site first

```math
\text{urgency} = s_{\text{status}} + 20\,[\text{in the path}] + s_{\text{depth}} + 20\,[\text{no location}] + 10\,[\text{unlit}] + \min(15,\; 5m)
```

Here $`s_{\text{status}}`$ is 50 for failed or no proof, 35 for late, 30 for excused and 15 for waiting. $`s_{\text{depth}}`$ is 15 from 1 m deep and 10 from 30 cm. $`m`$ is the number of
missed nights before tonight. From 70 a site is critical, from 45 high, and below that "watch". There is no "safe" level. These points
are my own starting values, not from a road standard. A department should set its own.

### Warning the rider in time

The rider sees only hazards within about 10 km, on the map and in the list. The voice still checks every hazard, so the display limit can't silence a warning.
It speaks when a hazard is within 300 m. The Indian Roads Congress gives the distance needed to stop as [[5]](#references)

```math
d = 0.278\,V t + \frac{V^2}{254 f}, \qquad t = 2.5 \text{ s}
```

| Speed | Distance to stop (IRC design value) | 300 m is |
|---|---|---|
| 40 km/h | 45 m | 6.7 times that, 27 s away |
| 60 km/h | 80 m | 3.8 times that, 18 s away |
| 80 km/h | 120 m | 2.5 times that, 13.5 s away |

The spare distance allows for a spoken warning of a few seconds and for errors in the phone's location. The distance is measured in a straight line.

The voice is a recording made with ElevenLabs: 23 short lines in [web/src/voice](web/src/voice), kept on the phone so warnings still speak without
a signal. If a clip can't play, the phone's own voice says the same words.

## The pothole model

Anyone can report a hazard with a photo. A small model looks at it and has two answers, **pothole** or **not sure**. It never says a road is fine, and it
never replaces what the person reported.

```mermaid
flowchart LR
    I[Photo<br/>512 x 512] --> A[MobileNetV3-Large<br/>features at 1/16 size]
    A --> B[Deeper features<br/>at 1/32 size]
    B -->|enlarge 2x| ADD((+))
    A --> ADD
    ADD --> H[Small head<br/>32 x 32 cells]
    H --> M{Strongest cell<br/>at least 0.69?}
    M -->|yes| Y[Pothole<br/>with its area]
    M -->|no| N[Not sure]
```

It starts from ImageNet weights [[6]](#references) and is trained further on 5,394 Indian [[7]](#references) and 1,334 Italian road photos. Potholes fill few of a photo's cells, so training uses the focal loss
[[8]](#references), which gives easy cells less weight:

```math
\text{FL}(p_t) = -\alpha_t\,(1 - p_t)^{\gamma}\,\log p_t, \qquad \alpha = 0.5,\; \gamma = 2
```

The 0.69 limit was chosen on separate tuning photos, so that "pothole" would be right about 90% of the time. The model is an 11 MB file and takes about a tenth
of a second per photo on a laptop, with no graphics card or outside service.

## Data

| Data | Used for | Where it comes from |
|---|---|---|
| 280 simulated night videos of 14 kinds, plus 40 made to fool it | Testing the night checker | Made by `eval/simulate.py`. No real site was filmed |
| 5,394 Indian road photos for training, 1,156 for testing | The pothole model | [RDD2022](https://figshare.com/articles/dataset/21431547) |
| 1,334 Italian road photos for training, 286 for testing, and 102 phone photos for testing only | The pothole model | [Road Damage Dataset](https://zenodo.org/records/18528034) |
| Example sites, nights and reports | The demo | Made by `eval/demo.py`, and labelled as examples in the app |

The trained model is in the repository. The photos are not, because they are large. The [repository section](#repository) says how to download them. Licences are under [Credit](#credit).

## Results

### Night checker, against two simpler methods

The test uses 280 simulated videos of 14 kinds, 20 of each. None was used while building the checker.

| Videos that passed | The night checker | One torch photo | Torch-on minus torch-off photo |
|---|---|---|---|
| Good sites (should pass) | 53 of 60 | 56 of 60 | 57 of 60 |
| **Bad or unusable videos (should not pass)** | **0 of 220** | 51 of 220 | 60 of 220 |
| - a lamp standing in the gap | 0 of 40 | 32 of 40 | 30 of 40 |
| - an old video sent again | 0 of 20 | 19 of 20 | 19 of 20 |

With 0 of 220, the exact (Clopper-Pearson) 95% range for the wrong-pass rate is 0% to 1.7%. For good sites passing, it is 77% to 95%. **These ranges cover chance
within this simulator only.** They say nothing about how a real road differs from it.

### A slow torch

In the one real-phone clip where it could be measured, the torch came on about 1.1 seconds into the video. The checker then only accepted a start within 0.9 seconds, so even
a good site filmed with that delay was refused. It now accepts up to 1.6 seconds, and the phone records for 2 seconds after the pattern. The same 280 simulated scenes, with the torch starting 0.35 to 1.6 seconds late:

| Latest start accepted | Good sites passed (of 60) | Good sites wrongly failed | Bad videos wrongly passed (of 220) |
|---|---|---|---|
| 0.9 s, before | 32 | 2 | 0 |
| **1.6 s, now** | **52** | **1** | **0** |

The one wrongly failed site has a headlight passing. Its torch started within the old limit, so the change didn't cause it. A separate test tries all 431 other patterns at five start
times, and none is mistaken for tonight's.

### What each part adds

I switched off one part at a time and ran the same 280 videos.

| Part switched off | Good sites passed (of 60) | Good sites wrongly failed | Bad videos wrongly passed (of 220) |
|---|---|---|---|
| **Nothing** | **53** | **0** | **0** |
| A new pattern each time | 53 | 0 | **19** (all of them old videos) |
| Lining up shaky frames | **37** | 2 | 0 |
| The "unknown" answer for faint reflections | 53 | **4** | 0 |
| Comparison with the road | 56 | 0 | **1** |
| Guard against steady lamps | 53 | 0 | 0 |

Two results go against the design. The comparison with the road costs three good sites to stop one bad one. I kept it because a wrong pass is the
dangerous mistake. **The lamp guard made no difference on these videos.** The pattern test already rejects lamps, so the guard is only a second line of defence, not a proven gain.

### Pothole model, on photos it never saw

| Test photos | When it said pothole, it was right | Potholes it found (the rest were "not sure") | Average precision |
|---|---|---|---|
| **Indian roads, from a car** (1,156) | **108 of 113** (95% range 90% to 99%) | 108 of 230 (40% to 54%) | 0.82 |
| The same, cut down to simulated close-ups | 152 of 170 | 152 of 230 | 0.88 |
| Italian roads, from a car (286) | 3 of 3 | 3 of 106 | 0.58 |
| Italian roads, real phone photos (102) | 14 of 15 | 14 of 87 | 0.91 |

For average precision, 1.0 is perfect. Guessing would score about 0.20, 0.20, 0.37 and 0.85, so the last row says little: nearly all of those photos have
a pothole. Photos that look alike were kept in the same part, so near-copies of training photos aren't in the test.

![Six test photos with the model's answers](docs/hazard-examples.jpg)

*Phone photos from the test, picked at random within each group: three it got right, two it missed and one without a pothole.*

<details>
<summary>What adding the Italian photos changed</summary>

The first version learned from Indian photos only. Adding Italian ones helped in some places and hurt in one.

| Potholes found (and wrong answers) | First version | This version |
|---|---|---|
| Indian roads, from a car | 93 of 230 (1 wrong) | 108 of 230 (5 wrong) |
| Indian roads, simulated close-ups | 147 of 230 (17 wrong) | 152 of 230 (18 wrong) |
| Italian roads, from a car | 5 of 106 (4 wrong) | 3 of 106 (0 wrong) |
| Italian roads, real phone photos | 21 of 87 (3 wrong) | 14 of 87 (1 wrong) |

This version was chosen on separate tuning photos, before the test. The Indian test photos had been used once before, to measure the first version.

</details>

### Properties checked on random inputs

These rules are tested with [Hypothesis](https://hypothesis.readthedocs.io), which searches for inputs that break them:

- A night is proven only by a clear pass in time, with no later fail.
- Silence and unclear videos are never proof.
- An excuse never makes a night proven, and never hides a failed video.
- Taking a reflector away never turns a problem into a pass.
- Faint reflections alone never pass.
- A site without proof always ranks above the same site with proof.

### Cost at scale

One laptop core does about 4,300 checks an hour, not counting upload time (3,600 s ÷ 0.83 s). At the recorder's target of 5 Mbit/s, a video is about 5 MB. The phones
are the ones crews already carry, and everything is built on open-source software.

## Limits

**What the results don't show**
- **The videos are simulated.** They show that the method works as designed. The [field trial](#proposed-field-trial) is planned to test it on real roads.
- **There is no evidence yet that Pratyaksh prevents crashes.** Visibility is one cause among several. On NH-8, nearly 95% of fatal work-zone crashes involved another vehicle [[2]](#references).
- **The pothole model hasn't been tested on Indian phone photos, or at night.** It can't recognise open manholes or judge depth.

**What still fools the checker**
- **Any reflector in the gap counts**, including a parked vehicle's number plate (19 of 20 passed).
- **Zooming in on one good barrier** looks like a full site (19 of 20 passed). The checker trusts the person to fit the whole site between the guides.
- **The video doesn't prove where it was filmed.** Anyone with a crew link can record for that site.

**What isn't built yet**
- **Alerts only show in the control room.** It sends no SMS, WhatsApp message or email.
- **Voice warnings don't know which way you're going.** They can speak about a hazard behind you or on another road, and only while the page stays open.
- **No link to permit portals.** An engineer adds each site by hand.
- **Accounts aren't checked against anything official.** Anyone with the engineer code can become an engineer. A real rollout should use the department's staff login.
- **Riders and engineers can't reset a lost password.** An engineer can send a contractor a new joining link.
- **Some Google Maps short links carry no coordinates.** Those are refused, with advice on what to share instead.
- **The map pictures come from OpenStreetMap,** so they need internet. The list beside the map doesn't.

## Why nightly proof might work, and how it could be cheated

Evidence from other fields shaped the design. **None of these studies tested Pratyaksh.**

| Way to get around it | What research found | Pratyaksh's answer | Status |
|---|---|---|---|
| Send an old video | India's rural jobs scheme found [unrelated photos](https://www.thehindu.com/news/national/government-finds-mnrega-digital-attendance-system-is-riddled-with-holes/article69812135.ece) uploaded as proof | A new torch pattern each time | Built |
| Get excused every night | Nurse monitoring in India lost its effect after 18 months, as officials excused more absences [[9]](#references) | An excused night still counts as not proven, with the officer's name | Built |
| Ignore it, as nothing happens | Daily camera proof tied to pay cut teacher absence by 21 percentage points [[10]](#references) | Tie proof to the permit or the bill | Proposed |
| Choose a friendly checker | Independent audits in Gujarat made false reports 80% less likely [[11]](#references) | Surprise visits by someone the contractor doesn't choose or pay | Proposed |

## Proposed field trial

```mermaid
flowchart LR
    A[Phase 0<br/>Bench test<br/>real phones and barricades,<br/>known gaps] --> B[Phase 1<br/>Pilot<br/>20 sites, 30 nights]
    B --> C{Any wrong pass?<br/>Do crews keep using it?}
    C -->|fix and repeat| A
    C -->|go| D[Phase 2<br/>Randomised trial<br/>at least 36 sites]
    D --> E[Publish the results,<br/>including every miss]
```

**Main measure:** the share of surprise night visits that find a gap wider than the limit. An independent team makes the visits.

**Phase 1 tests the checker, not the effect.** If the team finds 60 truly unsafe sites and the checker wrongly passes none, the true rate is below 5% with 95%
confidence, if the visits are independent.

**Phase 2 tests the effect.** To tell a fall from 50% unsafe to 25%, with 80% power at the 5% level, each group needs $`n`$ independent visits:

```math
n = \frac{\left(z_{0.975}\sqrt{2\bar p(1-\bar p)} + z_{0.8}\sqrt{p_0(1-p_0) + p_1(1-p_1)}\right)^2}{(p_0 - p_1)^2} \approx 58
```

Visits to one site resemble each other. With $`m = 8`$ visits per site and a likeness of $`\rho = 0.2`$, the number grows by $`1 + (m-1)\rho = 2.4`$, which gives **18 sites
in each group**. The 50%, 25% and 0.2 are assumptions, and Phase 1 exists to replace them. `python -m eval.trial_size` shows other cases.

## Run it

New here? Start with [the five-minute tour](#usage-walkthrough). To use another port, put it first: `PORT=8010 ./run.sh demo`.

| Command | What it does |
|---|---|
| `./run.sh` | Starts the real version, with no example data, on this computer only |
| `./run.sh demo` | Opens with example sites and the clock at 9:30 pm |
| `./run.sh phone demo` | The demo, open to phones on the same Wi-Fi |
| `./run.sh phone` | The real version, open to phones on the same Wi-Fi |
| `./run.sh dev` | Reloads as you edit |
| `./run.sh test` | Runs every check (needs Google Chrome) |
| `./run.sh examples` | Checks four simulated night videos and explains each answer |
| `./run.sh results` | Measures the night checker again, then with each part switched off (takes several minutes) |

Phones only allow the camera and location on `https`, so `./run.sh phone` makes its own certificate. The phone warns about it once: choose Advanced, then
continue. The night check needs a browser that can switch the torch on, such as Chrome on most Android phones. The page says so if yours can't.

Demo data goes to a temporary folder and never mixes with real records. Real videos, photos and the database stay in `data/local/` on the computer running the
server, and are never committed.

## Who sees what

Three kinds of account share one app, and each opens only its own pages. The server checks this again for every private request.

| Account | Sees | How to get one |
|---|---|---|
| **Rider or pedestrian** | The rider map and warnings, reporting a hazard, what became of their own reports | Create one, or continue without an account |
| **Contractor** | Only their own road works, recording tonight's proof, practice, reporting a hazard | A joining link from an engineer, which works once |
| **Engineer** | The control room, adding road works, inviting contractors | Create one with the engineer code, which the server prints when it starts |

Two things stay open on purpose. **Warnings and hazard reports need no account,** because a rider near an open pit shouldn't have to remember a password. **A
guard can record from a site's own link,** which opens that one site and nothing else.

Passwords are stored only as salted scrypt hashes. A sign-in lasts seven days, and eight wrong tries mean a 15-minute wait.

An engineer can place a site from a WhatsApp location, a Google Maps link, a [DIGIPIN](https://github.com/INDIAPOST-gov/digipin) or coordinates, or leave it to the crew's
phone. A location from the crew must be accurate to within 50 m. Riders are warned there at once, but the site can't show as proven until an engineer confirms the pin.

## Repository

| Folder | Contents |
|---|---|
| `server/` | The API, which also serves the web app |
| `server/nightcheck/` | The night checker, one file per question |
| `server/nights.py` | Decides whether a night is proven |
| `server/danger.py` | The written rules that rank sites |
| `server/places.py` | Reads a pasted map link, DIGIPIN or coordinates |
| `server/people.py` | Accounts, sessions and roles |
| `server/hazards/` | The pothole model and the code that runs it |
| `model/` | Training for the pothole model |
| `eval/` | The video simulator, measurements, ablation, trial size, figures and demo data |
| `eval/results/` | Every measured number, as JSON |
| `web/` | The web app, one set of pages for phone and desktop |
| `web/layout-tests/` | Browser checks: every page on eleven screen sizes, plus recording, voice and reporting with a simulated camera |
| `tests/` | Server and night checker checks |

**Built with** Python, FastAPI, SQLite, OpenCV and NumPy on the server; React, TypeScript, Vite and Leaflet in the browser; PyTorch for training only.

<details>
<summary>Train the pothole model again</summary>

1. Download the India part of [RDD2022](https://figshare.com/articles/dataset/21431547) and unpack it so that `data/local/rdd2022-india/photos/India/train` exists.
2. Download [Road Damage Dataset](https://zenodo.org/records/18528034) and unpack it so that `data/local/rome/photos/data/images` exists.
3. Run these. Training takes one to two hours on an Apple M2.

```bash
python3 -m venv data/local/train-venv
data/local/train-venv/bin/pip install -r requirements-train.txt
data/local/train-venv/bin/python -m model.train pothole --only india --epochs 9
data/local/train-venv/bin/python -m model.train wider --start pothole --epochs 8
data/local/train-venv/bin/python -m model.export wider
.venv/bin/python -m eval.hazard_model
```

The published model's first stage was interrupted when the disk filled up, then carried on. A new run will give slightly different numbers.

</details>

## Team

| Who | Responsible for | Skills |
|---|---|---|
| **Trishanu Mazumdar**, second-year B.Tech CSE, International Institute of Information Technology, Bangalore | The idea, the safety rules, the prototype, testing, and the demo video and its narration | Python, React and computer vision |

## References

1. Ministry of Road Transport and Highways. [*Road Accidents in India 2025*](https://morth.gov.in/backend/documents/uploaded/Road%20Accidents%20in%20India%202025.pdf), Table 3.5. All road users, all causes.
2. Gupta, Jha and Tiwari. [Work-zone crashes on NH-8](https://injuryprevention.bmj.com/content/injuryprev/22/Suppl_2/A53.1.full.pdf). *Injury Prevention*, 2016 (conference abstract, data from 2009 to 2013).
3. Indian Roads Congress. [*IRC:SP:55-2014, Guidelines on Traffic Management in Work Zones*](https://law.resource.org/pub/in/bis/irc/irc.gov.in.sp.055.2014.pdf).
4. Indian Roads Congress. [*IRC:SP:43-2022, Guidelines on Traffic Management Techniques for Urban Areas*](https://law.resource.org/pub/in/bis/irc/irc.gov.in.sp.135.2022.pdf).
5. Indian Roads Congress. [*IRC:66-1976, Recommended Practice for Sight Distance on Rural Highways*](https://law.resource.org/pub/in/bis/irc/irc.gov.in.066.1976.pdf), Table 1.
6. Howard et al. [Searching for MobileNetV3](https://arxiv.org/abs/1905.02244). *ICCV*, 2019.
7. Arya et al. [RDD2022: road damage dataset](https://figshare.com/articles/dataset/21431547). 2022.
8. Lin et al. [Focal Loss for Dense Object Detection](https://arxiv.org/abs/1708.02002). *ICCV*, 2017.
9. Banerjee, Duflo and Glennerster. [Putting a Band-Aid on a Corpse: Incentives for Nurses in the Indian Public Health Care System](https://scispace.com/papers/putting-a-band-aid-on-a-corpse-incentives-for-nurses-in-the-2yqwwo13x1). *Journal of the European Economic Association*, 2008.
10. Duflo, Hanna and Ryan. [Incentives Work: Getting Teachers to Come to School](https://scispace.com/papers/incentives-work-getting-teachers-to-come-to-school-51oi2h2j75). *American Economic Review*, 2012.
11. Duflo, Greenstone, Pande and Ryan. [Truth-telling by Third-party Auditors](https://www.hks.harvard.edu/sites/default/files/centers/cid/files/publications/faculty-working-papers/262_Rohini_truth_telling.pdf). *Quarterly Journal of Economics*, 2013.

## Credit

- **Indian photos:** [RDD2022](https://figshare.com/articles/dataset/21431547) by Deeksha Arya, Hiroya Maeda, Yoshihide Sekimoto and others, shared under
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- **Italian photos:** [Road Damage Dataset: Potholes, Cracks and Manholes](https://doi.org/10.5281/zenodo.18528034) by Enrico Giordani, Lorenzo Arcioni, Manuel
  Gil-Martín and Marco Raoul Marini, shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The example picture above is adapted from them (reshaped, with boxes
  and words added). Its page says the phone photos were taken standing still; its notes say the cameras were on vehicles.
- **Voice:** made with [ElevenLabs](https://elevenlabs.io). **Map:** © OpenStreetMap contributors.
