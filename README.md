# Coffee Roasting with Hottop KN-8828B-2K+

Roast analysis and profile design for a Hottop KN-8828B-2K+ run under Artisan.

After a roast:

```bash
run_roast-analyzer analyze.py full
```

You get a report in the terminal: the roast's temperatures, phases and rate
of rise, where first crack landed, how the machine followed the designed
schedule, and two to four concrete changes for next time.

After tasting it:

```bash
run_roast-analyzer analyze.py cupping 34 --intake
```

A few plain questions (sour or roasty, sweetness, body, better or worse than
the last batch), and the recommendations are rewritten from how the coffee
actually tasted.

## The Loop

1. **Research the bean** (`dossier`): the find-coffee record and the
   supplier's specs; the target roast level is the lower-middle of the
   supplier's range, never darker than Full City.
2. **Design the profile** (`profile --design`): the model writes a heater and
   fan schedule for this Hottop, bounded by what the machine has measurably
   done.
3. **Export it** (`export-alarms`, `deploy.sh push-alarms`): the schedule
   becomes an Artisan alarm set plus a printable session sheet.
4. **Roast**: you load the alarm set, charge, mark first crack and drop; the
   alarms make every heater and fan move.
5. **Check and taste** (`full`, `cupping --intake`): the report shows the
   designed schedule against what the machine did; the intake records the
   verdict on that profile version.
6. **Revise** (`profile --revise`, back to step 3): the next version changes
   at most three things, so the next cup can be attributed to them.

The loop only gets as good as the cupping you feed it: beyond your standing
preferences (see [Setup](#setup)), everything it knows about what you like
comes from the intake verdicts of earlier roasts.

**Where this stands (2026-12-29).** Two beans have been through the loop:
Rwanda Rusizi Gaseke (finished) and Burundi Monge Murambi Hill (current).
Every roast since #27 on 3 November has run on an exported alarm set. The
drop is now on bean temperature, not a timer from first crack: the cups you
preferred on both beans all dropped at 374-376F. Burundi v3 is the heat
schedule of #28, the best cup so far, with the drop at 375F, exported for a
manual drop. Three batches roasted on 19 December (#34-36) are not yet
scanned or cupped. The automatic DROP row has never fired on the roaster.
Roasts run without the ear for now: in the garage a shop vac exhausts the
smoke and drowns out first crack. Sweetness, the thing being chased, has not
been rated above "a hint" in any recorded cup.

## After a Roast

Logs sync from the roaster on their own. Run:

```bash
run_roast-analyzer analyze.py full
```

You get, in the terminal: a summary of the latest roast (temps, phases, rate of
rise, where first crack landed by curve and by microphone), the bean's intended
flavor profile, prioritized recommendations, a **Next Roast** box with two to
four concrete changes, and a trend table across all roasts. Everything is saved
to `roast_history.json`, so later commands are instant.

> Before saving in Artisan, enter the post-roast weight and the ambient
> temperature (Roast Properties). The report then shows roast loss and an
> `Ambient:` line, and the advice can tell weather from technique when first
> crack drifts across sessions. A warm-up recorded as its own log goes in
> `roast-logs/not-roasts/` so it stays out of the history.

## After Tasting

This is the step that makes the advice good. Taste the roast, then answer a few
questions that need no flavor vocabulary:

```bash
run_roast-analyzer analyze.py cupping 34 --intake
```

It asks how you brewed it, sour-or-roasty, astringency, sweetness, body, and
whether it was better or worse than the last batch. Days since roast is
worked out from the roast date and shown in brackets: press Enter to accept
it, or type the real number if you tasted the cup on an earlier day. The
brew method defaults to the Hario Switch the same way. The recommendations are
regenerated on the spot from how the coffee tasted, and the verdict is
recorded on the profile version the roast ran on. Free text works too with
`--notes "..."`; use it to say what kind of sweetness you tasted (malty,
sugary, fruity), since the sweetness question only asks how much.

Cup every batch of the session before revising: the designer sees the
verdicts as a set (a contrast bracket only means something with all of them
answered), and a version revised from one cup drifts on noise. When the
session's batches are cupped:

```bash
run_roast-analyzer analyze.py profile "Burundi Monge Murambi Hill" --revise
run_roast-analyzer analyze.py export-alarms "Burundi Monge Murambi Hill"
```

`--revise` has the model write the next version from the verdicts, changing
at most three things within small bounds so the next cup can be attributed
to them; "roast it again" is a valid answer. When a batch tastes the way the
bean is meant to, mark it: `profile <bean> --set-reference N --roast <id>`.
Later revisions delta against the reference.

Brew every batch you are comparing the same way. The Hario Switch recipe on
the session sheet: 15 g medium grind, 250 g water at 94°C, switch closed, pour
50 g and swirl at 0:00, fill to 250 g at 0:45, open at 2:00. Taste hot at about
four minutes and again ten minutes later; sourness, astringency, and whether
sweetness holds all show in the cooler cup. Rest three to five days first.

## On Roast Day

**Print the sheet.** `beans/<slug>/sheet-vN.html` is the day's page: what to
load, the warm-up, the schedule with expected times and temperatures, the
alarm table row by row, the batches, first crack and the drop, the tasting
recipe, and the intake. The sheet still prints steps for starting the ear;
skip them when you roast without it. `plan --profile` prints the same
bracket in the terminal.

**Before Artisan opens.** The roaster's settings must match the repo copy:
`DEPLOY_SSH_HOST=roaster artisan/deploy.sh diff` prints nothing. If it
prints a difference, `push` with Artisan closed.

**Load the alarm set and press ON.** In Artisan: name the roast, Config ->
Alarms -> Load the bean's `.alrm` from `~/coffee-roasts/alarms/<slug>/`, ON.
The first alarm row takes control of the Hottop and starts the drum, so
never press CONTROL yourself: releasing control turns the Hottop off. The
alarms then run the warm-up (door closed, stirrer off, heater 100% to 370F,
heater off and fan up to 300F, heater back on; the temperature falls
further, and you charge as it climbs back through 300F). No alarm opens a
pop-up, so nothing needs clicking away. You press START and CHARGE; the
alarms make every heater and fan move from there.

**First crack and the drop.** With a profile that drops on bean temperature
(the current one):

- Mark FCs at the first distinct crack, or at 363F, whichever comes first.
  The mark is for the record; nothing is timed from it.
- Press DROP when BT reads the sheet's number (375F for Burundi v3), or at
  the sheet's clock time (15:30) if that comes first. A roast that reaches
  the clock time first has stalled; waiting longer bakes it.
- Exported without `--manual-drop`, one alarm row does the drop for you.
  That row has not yet run on the roaster, so watch it the first time.
- Weigh the batch out and enter the weight in Artisan: weight loss is the
  second check on where the roast ended.

A profile without a drop temperature times the drop from your FCs mark
instead: press DROP at the sheet's stopwatch time, and if BT passes 370F
with no FCs mark, mark it at once, because an unmarked roast has no timed
drop.

Whatever the profile, a 398F row drops the beans if anything goes wrong.
DROP is the panic button, never OFF: with recording off no alarm evaluates
and the heater stays where it was.

**Between batches**, in order: DROP, COOL END (always: it closes the door
and stops the drum, and after OFF nothing will), OFF, save, ON. The warm-up
repeats on its own.

**Choosing the drop.** `profile <bean> --drop-bt 375 --drop-backstop 15:30`
writes the next version as the latest schedule with only the drop changed.
Leave `--drop-backstop` off and a clock time is worked out from the bean's
history. Export with `--manual-drop` to press DROP yourself.

**Contrast sessions.** A contrast session exports temperature-triggered rows
on its own (`--mode bt`), so all three batches get the same cuts at the same
bean temperature whatever the drum's stored heat does to the clock; the
paired rows with clock fallbacks are for single-batch days. A contrast set
can also vary the heater moves themselves (a cut at another temperature, an
extra cut). Then each batch has its own alarm set,
`profile-vN-bt-batch1.alrm`, `-batch2`, and so on, named on its card on the
sheet: load batch 1's before the first ON, and the next batch's after each
save, before ON. The scan works out which batch a roast ran from its logged
moves.

## A New Bean

Pick it with find-coffee, which holds Sweet Maria's catalog and what you have
bought. Its website has a Purchases page with a "Find in-stock matches"
button per bean; from a terminal, in `~/CodeProjects/find-coffee`:

```bash
run_find-coffee -m find_coffee.cli similar "Burundi Monge Murambi Hill" --refresh
```

Then, here:

```bash
run_roast-analyzer analyze.py dossier "Guatemala Antigua Finca Cabrejo"
run_roast-analyzer analyze.py profile "Guatemala Antigua Finca Cabrejo" --design
run_roast-analyzer analyze.py export-alarms "Guatemala Antigua Finca Cabrejo" --manual-drop
DEPLOY_SSH_HOST=roaster artisan/deploy.sh push-alarms guatemala-antigua-finca-cabrejo
```

- `dossier` writes `beans/<slug>/dossier.json` from the find-coffee record
  (roast range, process, variety, altitude); `--research` has the model
  search the web as well.
- `profile --design` writes version 1 of the bean's schedule inside what
  this Hottop has measurably done. A bean with no roasts here borrows the
  measurements of the most recent one. Every design is checked against safe
  limits (development 60-180 s, projected drop under 398F), and a schedule
  built from the machine's own history is the fallback if the model is
  unavailable. Add `--drop-bt 375` to drop on bean temperature from the
  start.
- `export-alarms` writes the alarm set (`beans/<slug>/alarms/`) and the
  session sheet (`beans/<slug>/sheet-vN.html`); `--manual-drop` leaves the
  DROP row out so you drop by hand, which is how a bean's first session
  should run. For a bean on borrowed measurements the cuts are
  temperature-triggered only, since clock fallbacks would be another bean's
  timing.
- `push-alarms` copies the alarm sets and sheets to the roaster laptop.

`profile <bean> --from-roast 28` is the no-model path: that roast's moves
become the plan.

## Commands

All analyzer commands run as `run_roast-analyzer analyze.py <command>`. Most
take an optional roast ID (batch number, partial bean name, or full ID); without
one they use the latest roast. `--debug` before the command prints a full
traceback on an error.

| Command | What it does |
|---------|-------------|
| `full [id]` | Scan new logs, then the full report for one roast |
| `scan` | Analyze new logs only; `scan --force` re-analyzes all of them (keeps your cupping notes) |
| `show [id]` | Summary only: temps, phases, RoR, first crack by curve and audio |
| `cupping <id> -i` | Guided tasting questions; regenerates recommendations |
| `cupping <id> -n "…"` | Free-text tasting notes; regenerates recommendations |
| `cupping <id> --intake-json '{…}'` | The same answers as JSON, for scripts |
| `cupping <id>` | Show the notes recorded for a roast |
| `recommend [id] [-v]` | Recommendations and next-roast actions from the cache |
| `compare [id1 id2]` | Two roasts side by side |
| `list` | Every analyzed roast |
| `bean <name>` | Look up a bean in find-coffee |
| `dossier <bean> [--research] [--alias T] [--no-fetch]` | Research a bean into `beans/<slug>/dossier.json`; `--alias` names the Artisan title it roasts under, `--no-fetch` skips the supplier page |
| `profile <bean> --design` | The designer writes the next profile version |
| `profile <bean> --revise` | The next version from the cupping verdicts (at most 3 bounded changes) |
| `profile <bean> --from-roast <id> [--dev N]` | A version from a logged roast's moves, no model |
| `profile <bean> --drop-bt F [--drop-backstop M:SS]` | Drop when the bean temperature reaches F. Alone: the next version is the latest schedule with only the drop changed (no model). Also combines with `--design`, `--revise`, `--from-roast` |
| `profile <bean> [--version N]` | Show a version; `--set-reference N --roast <id>` marks the one that tasted right |
| `export-alarms <bean> [--version N] [--manual-drop] [--mode paired\|bt\|time] [--cool S] [--no-warmup] [--ear-latency S] [--install-local]` | Artisan `.alrm` + session sheet from the profile. `--cool` sets COOL END seconds after DROP (default 240, 0 for none); `--install-local` loads the set into this machine's Artisan for a Simulator run |
| `sheet <bean> [--version N]` | Regenerate the session sheet |
| `plan [id] --dev 150,90,210 [--profile]` | Contrast set for the next session (FC-to-drop seconds, roasting order); `--profile` uses the designed schedule |

## Understanding Your Output

**Recommendations** come from Claude reading the whole log: every heater and fan
move, the bean-temperature curve, anything you flagged in Artisan, up to three
earlier roasts of the same bean, the later batches of the same day (a contrast
set is judged as a set once its cups are in), and your tasting notes. They name the dial and
the moment. Priorities: `[!!!]` fix first, `[ ! ]` worth improving, `[   ]` info.

**Phase Breakdown** shows each phase's time and rate of rise beside its
percentage, e.g. `Drying: 46% (5:46 @ 26.8 F/min)`.

**First crack, up to three ways.** Your FCs mark, the curve's own estimate
(`FC by curve`, from the steam-release dip in the rate of rise), and, when
the ear recorded the roast, the microphone's (`FC by audio`). Each is shown
as seconds before or after your mark, with a `! check mark` flag when the
gap is over 30 seconds. Without the ear, the curve line is the check on your
mark, good to about 25 seconds.

**Designed vs Executed** appears for a roast that ran on a profile: each
planned move against the logged one, and the drop against the design.

**Ambient** is the air temperature you entered in Artisan. The roaster sits
outdoors until it gets cold, then in the garage, and a cooler day pushes
first crack later, so the advice reads drift across sessions in that light.

**RoR smoothness** rates the rate-of-rise curve, and flags a rising Maillard
RoR, which means heat went in too late.

**Weight loss** appears when you entered the post-roast weight. It is an
outcome of how far the roast went, not a dial.

**CHARGE warning** means CHARGE was not marked; mark it manually next roast.

**Next Roast** lists the changes to make at the machine. **Trend** shows key
metrics for every roast, including how far each FC mark sat from the curve.

## How It Judges a Roast

There are no numeric target bands. Until you have roasted a bean you love, any
target curve is a guess, so the analysis reasons from two things: what the bean
is supposed to taste like versus how it cupped, and theory that holds for any
bean (a smoothly declining rate of rise, no crash or flick at first crack, a
sensible phase balance, drop temperature and weight loss as outcomes of
development). The one fixed number is the 408°F safety eject. Once a roast
tastes right, its curve becomes the reference to match.

## Setup

**This machine.** Python 3.10+ and `uv`:

```bash
uv sync --extra ear
```

Commands run through the `run_roast-analyzer` wrapper, which injects these
environment variables:

| Env var | Purpose |
|---------|---------|
| `ANTHROPIC_API_KEY` | Required for recommendations; without it scans still record metrics |
| `FIND_COFFEE_URL`, `FIND_COFFEE_WRAPPER` | Optional bean-profile lookup via find-coffee |
| `CRACK_CAPTURES_DIR` | Where the ear pushes sidecars; defaults to `ear/captures` |
| `SENTINEL_CAPTURES_DIRS` | Optional: capture dirs of the retired GoPro/R1 visual sentinels |

**Your preferences.** The standing ones the designer and the recommender are
told (Hario Switch only, no dark roast, development capped at 180 s, a 300F
charge of about 200 g) are the `OPERATOR_PREFS` text in
`hottop_reference.py`. Edit it there when one changes.

**Roaster laptop.**

- Log sync: the scripts and systemd unit in `log-sync/` push `.alog` files to
  `roast-logs/` here as Artisan saves them.
- Artisan's settings live in the repo as `artisan/Artisan.conf`, a copy of
  the roaster's `~/.config/artisan-scope/Artisan.conf`. Buttons, sliders,
  alarms, ports, and phases are all in it, so a change is a reviewed diff
  rather than dialog clicks. `DEPLOY_SSH_HOST=roaster artisan/deploy.sh pull`
  fetches the live file, `diff` compares, and `push` installs the repo copy
  (it refuses while Artisan is running, since Artisan rewrites the file on
  exit, and keeps a timestamped backup on the roaster). Start Artisan after a
  push to load it. `uv run python artisan_conf.py show buttons` (or
  `default-buttons`, `sliders`, `alarms`) prints the decoded tables.
- Trying things at the desk: `artisan/deploy.sh local` installs the same
  settings into this machine's Artisan, with roasts saving to
  `~/coffee-roasts-dev`. Open Artisan here, load any log from `roast-logs/`,
  tick Tools → Simulator, and press ON: Artisan replays that roast as live
  data, so an alarm set can be tried with no Hottop attached.
- The between-batch routine (DROP, COOL END, OFF, save, ON, and never the
  CONTROL button) comes from empty-drum tests written up in
  [docs/hottop-handshake-tests.md](docs/hottop-handshake-tests.md).

## Appendix: The Ear

A microphone at the drum that listens for first crack. It works outdoors;
in the garage the shop vac drowns it, so garage roasts run without it. With
a drop on bean temperature nothing depends on it.

On the roaster laptop, once, before the first ON of the day:

```bash
run_ear ear.py listen --bean "Burundi Monge Murambi Hill"
```

The ear records each roast, logs every crack it hears, and syncs the
recording to this machine. When the cracks come fast enough it prints a bold
FIRST CRACK line and rings the bell. That alert lands 15 to 20 seconds after
the burst begins, so treat it as confirmation of your own mark. Leave it
running all day: it rolls into a fresh session after each roast, and waits
up to five minutes after OFF for you to save the log. Ctrl-C stops it. On
the next `full`, the summary shows **FC by audio** next to your mark;
`[offline]` there means the verdict was rebuilt from the recording, and
`none (28 armed cracks, peak 18/min, rule 21)` means it heard cracks but
never densely enough to declare.

With `--push-artisan` the ear marks FCs in Artisan itself. That only matters
for a profile whose drop is timed from first crack, and it has not been
watched on the roaster. If you use it, keep your hands off the FCs button:
one marker per session, never both.

| Command (`run_ear ear.py …`) | What it does |
|---------|-------------|
| `listen --bean X` | Record and log every roast of the day, with the alert |
| `listen --bean X --record-only` | Same without the alert |
| `listen --bean X --push-artisan` | Also mark FCs in Artisan when first crack is declared |
| `listen --bean X --once` | Exit after one roast instead of waiting for the next |
| `level` | Per-second input level and crack count, for mic and gain checks |
| `devices` | List audio inputs |
| `show` | Summarize the latest sidecar |
| `tune FILE.wav --sidecar … --alog …` | Re-run the detector over a recording against the roast's marks |
| `push-test` | Wait for Artisan to connect, push one FCs mark, exit (bench check) |

Setting it up:

- `DEPLOY_SSH_HOST=roaster ear/deploy.sh --full` installs the code and its
  venv (needs `libportaudio2`). Settings live in `~/CodeProjects/ear/ear.conf`;
  template in `ear/ear.conf.example`.
- The EM272 capsule goes in the Sound Blaster's 4-pole headset jack.
- Capture gain is 40 of 60. Set it with `wpctl set-volume <source id> 0.69`
  (the id of the Sound Blaster source is in `wpctl status`), not with
  `alsamixer`: the desktop's audio service puts its own saved volume back at
  login. Check with `run_ear ear.py level`: the empty running drum should
  show no clipping, and a finger snap by the capsule should make the peaks
  jump and the cracks column climb.
- Artisan: Config → Ports → WebSocket at `127.0.0.1:8765`, path `WebSocket`,
  with button actions `send({"event": "ON"})`, `CHARGE`, `DRY`, `FCs`, and
  `OFF`. OFF is what lets the ear link its recording to the saved `.alog`.

## Reference

- Hottop manuals: download from [Hottop USA](https://hottopusa.com/hottop-roasters.html) into `reference/`
- How the code works: [CLAUDE.md](CLAUDE.md)
- Dated records: [docs/automation-plan.md](docs/automation-plan.md) (the plan
  this loop was built from), [docs/review-2026-09-18.md](docs/review-2026-09-18.md),
  [docs/hottop-handshake-tests.md](docs/hottop-handshake-tests.md)
