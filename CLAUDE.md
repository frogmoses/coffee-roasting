# Coffee Roasting: AI Agent Reference

## CRITICAL: Security Protocol for Development

**BEFORE writing any code that requires credentials, API keys, or environment variables:**

1. 🔴 **MANDATORY**: Read `~/ClaudeWorkspace/.claude/docs/code-secure.md` completely
2. 🔴 **MANDATORY**: Follow the code-secure.md checklist exactly
3. 🔴 **MANDATORY**: Create `.env.example` file (never actual `.env`)
4. 🔴 **MANDATORY**: Create wrapper script first
5. 🔴 **MANDATORY**: Python code NEVER loads .env files (only `os.environ.get()`)
6. 🔴 **MANDATORY**: You must never access .env files in any way.

**Failure to follow this protocol is a security violation.**

See `~/ClaudeWorkspace/.claude/docs/code-secure.md` for complete implementation details.

## Running

Always use the wrapper script (injects secrets):
```bash
run_roast-analyzer analyze.py <command>
```

Roaster side (the ear, see "Ear" below), on the roaster laptop:
```bash
run_ear ear.py listen --bean "<bean>"
```
One `listen` covers a roasting day (it rolls into a new session after each
roast and ignores the OFF from an Artisan restart); `--record-only` silences
the alert, `--once` exits after one roast.

**Current practice (operator's decision, 2026-12-19): roasts run without the
ear.** In the garage a shop vac exhausts the smoke and deafens it (see "Shop
vac" under "Ear"). Do not plan a roast day, an export or advice around an ear
verdict or `--push-artisan`; the FCs mark is by hand, graded afterwards by
the curve check, and the drop is on bean temperature (see "Drop on bean
temperature"), which needs no mark at all. The session sheet still prints
the ear steps (left in at the operator's request); the README tells him to
skip them. A roast day is: load the `.alrm`, ON, START + CHARGE, mark FCs,
DROP at the sheet's BT or backstop, COOL END, OFF, save, ON.

## Project Structure

```
coffee-roasting/
├── analyze.py              # CLI entry point (argparse dispatch)
├── roast_parser.py         # .alog file parsing via ast.literal_eval()
├── roast_metrics.py        # Metric extraction, RoR analysis, curve series for LLM, SAFETY_EJECT_BT (no target bands)
├── roast_analysis.py       # Analysis orchestration, prior-roast selection, rec refresh, roast comparison
├── roast_narrative.py      # CHARGE->DROP control-timeline reconstruction (heater/fan moves)
├── cupping_intake.py       # Structured tasting questions (QUESTIONS, run_intake, intake_to_text, INTAKE_LEGEND)
├── roast_plan.py           # Contrast-set planner: same recipe through FC, varied FC->DROP seconds (or a designed schedule)
├── roast_schedule.py       # Schedule shape {trigger, action, value}, validator, timeline/envelope -> schedule, execution check
├── machine_envelope.py     # What this Hottop measurably does (staircase, median curve, FC stats, ear latency); borrow for a new bean
├── bean_dossier.py         # Bean research: find-coffee + supplier page (+ optional web brief) -> beans/<slug>/dossier.json
├── profile_designer.py     # LLM designs/revises a schedule inside the validator's rules; repair round; staircase fallback
├── roast_profile.py        # Versioned profiles per bean (beans/<slug>/profile-vN.json), reference, roast links, verdicts
├── alarm_export.py         # Schedule -> Artisan alarm rows -> .alrm (plural keys) / [Alarms] (singular keys)
├── session_sheet.py        # Printable roast-day page from a profile version (beans/<slug>/sheet-vN.html)
├── llm_client.py           # structured_call / research_call: the fail-soft Claude calls (MODEL lives here)
├── llm_recommender.py      # LLM recommender: prompt assembly (incl. designed-vs-executed block) via llm_client
├── hottop_reference.py     # HOTTOP_CONTROLS, HOTTOP_DYNAMICS (measured lag/heat-soak/ambient), OPERATOR_PREFS for the prompts
├── beans/                  # Per-bean dossier, profile versions, reference.json, alarms/*.alrm, sheet-vN.html (committed)
├── roast_display.py        # Terminal formatting with Unicode box-drawing
├── coffee_lookup.py        # find-coffee API client with auto server lifecycle
├── sentinel_loader.py      # Session-JSON discovery/matching (shared), sentinel visual extraction
├── crack_loader.py         # Ear sidecar (crack_*.json) matching -> metrics["fc_audio"]
├── ear/                    # Roaster-side microphone first-crack detector (rsynced to the roaster)
│   ├── ear.py                  # CLI: listen [--push-artisan] | level | devices | show | tune | push-test
│   ├── crack_detector.py       # numpy click detector + FirstCrackTracker + DETECTOR_DEFAULTS
│   ├── audio_capture.py        # sounddevice stream -> queue -> WAV (stdlib wave)
│   ├── ear_session.py          # WS events, arming, sidecar, rsync, alert (sentinel.py analogue)
│   ├── artisan_sync.py         # Artisan WebSocket server (copy of gopro/artisan_sync.py)
│   ├── tune.py                 # Offline: WAV + .alog -> crack timeline, FC vs mark, sweeps
│   ├── hottop_probe.py         # Hottop 2K+ serial probe (Artisan's 36-byte protocol, no Artisan; pyserial)
│   ├── alert.py / ear_display.py / fake_artisan.py / deploy.sh / ear.conf.example
│   └── captures/               # crack_*.json + crack_*.wav (gitignored)
├── .env.example            # Secret/env-var template (incl. ANTHROPIC_API_KEY); never commit .env
├── artisan_conf.py         # Read/write Artisan's Qt-INI settings file; decoded button/slider/alarm views; CLI
├── artisan/                # Artisan settings under version control
│   ├── Artisan.conf            # Copy of roaster:~/.config/artisan-scope/Artisan.conf (the reviewed truth)
│   └── deploy.sh               # pull | diff | push | local (dev copy) | push-alarms <slug> (beans/<slug>/alarms + sheets -> roaster)
├── tests/                  # pytest suite (run: uv run pytest tests/)
├── pyproject.toml          # Package config (requires-python >=3.10, deps: requests, anthropic; dev: pytest)
├── log-sync/               # Artisan log sync scripts for roaster machine
│   ├── artisan-sync-watch.sh   # inotifywait watcher (systemd service)
│   ├── artisan-sync.sh         # rsync to dev machine
│   ├── artisan-sync.conf.example  # Config template (copy to .conf, fill in)
│   └── artisan-sync.service    # systemd user unit
├── docs/                   # Dated records: automation-plan.md (the plan, now built), review-2026-09-18.md, hottop-handshake-tests.md (+ results); rwanda-contrast-session.html is the retired hand-written sheet
├── roast-logs/             # .alog and .png files from Artisan (gitignored)
├── roast_history.json      # Persistent analysis results (gitignored)
└── reference/              # Hottop PDF manuals (gitignored)
```

## CLI Command -> Code Mapping

Dispatch table at the bottom of `analyze.py`. Each command maps to a `cmd_*` function:

| Command | Function | Key flow |
|---------|----------|----------|
| `full` | `cmd_full()` | `cmd_scan()` -> `display_roast_summary()` -> `display_bean_profile()` -> `display_recommendations()` -> `display_next_roast()` -> `display_trend()` |
| `scan` | `cmd_scan()` | `scan_roast_logs()` -> `parse_alog()` -> `extract_roast_data()` -> `lookup_bean()` -> `match_sentinel_to_roast()` -> `enrich_trajectory_with_temps()` -> `match_crack_to_roast()` -> `extract_audio_data()` -> `select_prior_roasts()` -> `analyze_roast()` -> `save_history()` |
| `show` | `cmd_show()` | `resolve_roast_id()` -> `display_roast_summary()` -> `display_bean_profile()` |
| `compare` | `cmd_compare()` | `compare_roasts()` -> `display_roast_comparison()` |
| `recommend` | `cmd_recommend()` | `display_recommendations()` -> `display_next_roast()` (recs + `next_roast` read from cached history) |
| `cupping` | `cmd_cupping()` | Read/write `cupping_notes` in history — free text (`--notes`), guided intake (`--intake`), or `--intake-json`; on write, `refresh_recommendations()` re-runs the LLM with the notes (fails soft, keeps cached recs) |
| `plan` | `cmd_plan()` | `build_contrast_plan()` -> `display_contrast_plan()`; deterministic, no LLM/network |
| `list` | `cmd_list()` | `get_sorted_analyses()` -> `display_roast_list()` |
| `bean` | `cmd_bean()` | `lookup_bean()` -> `extract_bean_profile()` -> `display_bean_profile()` |
| `dossier` | `cmd_dossier()` | `_dossier_for()`: `load_dossier()` or `build_dossier()` (find-coffee + `fetch_product_page`) [+ `research_bean()`] -> `save_dossier()` |
| `profile` | `cmd_profile()` | `--design`: `_design_version()` -> `envelope_for()` -> `design_profile()` (fallback `schedule_from_envelope()`) -> `save_profile()`; `--revise`: `_revise_version()` -> `revise_profile()`; `--from-roast`: `schedule_from_timeline()` -> `validate_schedule()`; `--set-reference`; `--drop-bt F [--drop-backstop M:SS]` with any of those, or alone: `_drop_bt_version()` -> `with_bt_drop()` -> `validate_schedule()` -> `save_profile()` (no LLM); else `display_profile()` |
| `export-alarms` | `cmd_export_alarms()` | `schedule_to_alarms()` -> `write_alrm()` -> `mark_exported()` -> `render_sheet()`; `--install-local` -> `rows_to_conf()` into this machine's Artisan.conf |
| `sheet` | `cmd_sheet()` | `render_sheet()` from the stored export settings |

CLI flags: `--force` (scan/full), `--verbose/-v` (recommend/full), `--notes/-n`, `--intake/-i`, `--intake-json` (cupping), `--dev` (plan; comma-separated FC->DROP seconds in roasting order, default `150,90,210`), `--profile` (plan; the designed schedule as the recipe), `--debug` (global; print traceback on errors). `profile`: `--design`, `--revise`, `--from-roast ID`, `--dev N` (FC->DROP seconds for `--from-roast` / the design baseline), `--drop-bt F`, `--drop-backstop M:SS`, `--version N`, `--set-reference N --roast ID`. `dossier`: `--research`, `--alias TITLE`, `--no-fetch` (skip the supplier page). `export-alarms`: `--version N`, `--mode paired|bt|time` (default: `bt` for a contrast session or a borrowed envelope, else `paired`), `--manual-drop`, `--ear-latency S|auto`, `--no-warmup`, `--cool S` (COOL END seconds after DROP, default 240, 0 = none), `--install-local`. `sheet`: `--version N`. Argparse lives at the bottom of `analyze.py`; the README command table is the user-facing copy.

Scan also links each roast to the profile version exported before it
(`_profile_for_roast()` -> `roast_profile.match_profile_to_roast()`), passes
it to `analyze_roast(profile=)` so `execution` (designed vs executed) reaches
the LLM and history, and records the roast on the profile (`attach_roast`).
`cupping` records the verdict on that version (`attach_verdict`).

Roast ID resolution (`resolve_roast_id()`): exact match -> batch number -> partial name (case-insensitive, most recent roast wins on multiple matches).

Scan behaviors:
- Only top-level `roast-logs/*.alog` are scanned. Non-roast Artisan logs
  (e.g. a warm-up recorded as its own log, which has no CHARGE) go in
  `roast-logs/not-roasts/` so they stay out of history
- A corrupt `.alog` is skipped with a warning instead of aborting the scan
- Roast ID collisions (same batch/title/date from a different file) get a `_HHMM` suffix instead of silently overwriting
- `--force` re-scan preserves `cupping_notes` (and the structured `cupping_intake`) previously added via the `cupping` command **and feeds them into the LLM prompt** (they take precedence over the .alog's Artisan-typed notes)
- `cmd_compare` errors on an unresolvable given ID instead of silently substituting the latest roasts (defaults to the two most recent only when IDs are omitted)
- `save_history()` writes atomically (temp file + `os.replace`)

## Data Flow

```
.alog file
  -> roast_parser.parse_alog()           # ast.literal_eval() -> raw dict
  -> roast_parser.extract_roast_data()   # pull fields, decode events
  -> roast_metrics.extract_metrics()     # phase %, temps, RoR, heat changes, fc_check (curve-detected FC)
  -> roast_metrics.add_visual_metrics()  # merge sentinel data if available (retired sentinels)
  -> roast_metrics.add_audio_metrics()   # merge the ear's fc_audio if a crack sidecar matched
  -> roast_narrative.build_control_timeline() # reconstruct heater/fan moves
  -> llm_recommender.generate_llm_recommendations()  # claude-opus-4-8 -> recs + next_roast
  -> roast_display.*                     # Unicode box-drawing output
  -> roast_history.json                  # persisted to disk (recs + next_roast cached)
```

There is no target-comparison step — numeric target bands were removed (see
"No Target Bands" below). Recommendations and next-roast actions are produced by
the LLM recommender **at scan time** and cached in `roast_history.json`.
The `recommend`/`full` commands display the cached output; `scan --force`
regenerates it, and — the important loop — `cupping --notes` regenerates it via
`roast_analysis.refresh_recommendations()`, so the model re-judges the roast
against how it actually tasted (flavor is the primary signal, and scan-time recs
predate cupping). If the API key or network is unavailable the recommender fails
soft — the metrics are still saved, recommendations are just empty (the scan log
prints the reason via `llm_status`; a failed cupping-refresh keeps the cached recs).

Parallel enrichment during scan:
- `coffee_lookup.lookup_bean()` — queries find-coffee API for bean profile
- `crack_loader.match_crack_to_roast()` + `extract_audio_data()` — the ear's microphone first-crack verdict (see "Ear" below) -> `metrics["fc_audio"]`
- `sentinel_loader.match_sentinel_to_roast()` — finds visual data by UUID (deterministic) or date/time (fallback)
- `sentinel_loader.enrich_trajectory_with_temps()` — adds BT/ET from .alog to each visual trajectory point

## No Target Bands

There are **no numeric target bands**. The previous `DEFAULT_TARGETS`/`TARGETS`
dict, the `targets.json` override file, and `compare_to_targets()` were removed.
Judging a roast against fixed phase-percentage / time / temperature ranges was
abandoned because the roaster has not yet dialed in a bean — those bands were
unvalidated theory-plus-limited-history guesses presented as ground truth, so a
deviation got stamped `!! HIGH`/`!! LOW` against a number that had no empirical
backing.

What replaces them:
- **Theory** (bean-agnostic, reliable regardless of any target): RoR shape
  (smooth decline, ever-decelerating bean temp per Rao, no crash/flick), phase
  balance, and the fact that drop temp and weight loss are *outcomes* of
  development time. This still lives in `roast_metrics.assess_ror_smoothness()`
  and in the LLM system prompt.
- **Flavor**: the bean's intended flavor profile (find-coffee) vs how it
  actually cupped (the roaster's own cupping notes). This is the real signal —
  the gap between intended and actual taste.
- The metrics themselves (phase %, times, temps, RoR) are still extracted and
  shown as **facts** (in `display_roast_summary`), just not compared to bands.

**Path to grounded targets (future):** once the roaster has a roast they love,
*that* roast's curve becomes the reference ("match the one that tasted great"),
replacing theory guesses. Not yet implemented — would touch the cupping workflow
and history schema.

`SAFETY_EJECT_BT = 408` in `roast_metrics.py` is the one fixed reference kept —
a physical safety ceiling, not a taste target. The Hottop manual's 395F figure
is wrong; 408F is the real ejection point on this machine. (The BT display also
alerts at 356F = FC imminent.) Metrics of 0/-1 still mean "event not recorded".

## RoR Smoothness Analysis (`roast_metrics.py`)

`assess_ror_smoothness(data, heat_adjustment_count=0)` uses **phase-segmented oscillation counting**:

- **Drying phase (CHARGE→DRY)**: Skipped — TP recovery naturally causes direction changes
- **Maillard phase (DRY→FCs)**: Counted — this is where heat control matters most
- **Development phase (FCs→DROP)**: Counted normally
- **Fallback**: if `timeindex[1] == 0` (DRY not recorded), full CHARGE→DROP window with original thresholds

The ~30s RoR smoothing window is derived from the actual sampling interval (median of `timex` deltas), not a hardcoded point count.

**BT smoothing**: Artisan logs raw BT quantized to a coarse probe grid (~0.3-0.6F steps plus occasional spikes). Before any RoR is computed, BT is passed through a light centered moving average (~10s span, derived from the sampling interval via `smooth_half`) so the quantization staircase doesn't surface as phantom oscillation or false crash/flick. The ~10s smooth sits well under the 30s RoR window, so real crashes/flicks survive. All RoR analysis in `assess_ror_smoothness()` reads from this smoothed curve (`bt_s`); the displayed phase RoR figures come from Artisan's own `computed` fields and are unaffected.

Phase-segmented thresholds (lower since drying excluded): smooth ≤2, moderate 3-4, oscillating 5+.
Full-window fallback thresholds: smooth ≤3, moderate 4-6, oscillating 7+.

**FC crash/flick detection** (Rao/Cropster): within 90s after FCs, a crash = RoR falls ≥8 F/min from its FC value to below 5 F/min; a flick = RoR first sags ≥5 F/min below its FC value (`FLICK_MIN_SAG`), then climbs back ≥3 F/min off that minimum (`FLICK_MIN_REBOUND`). The sag gate is what keeps a gently wobbling, no-heat-input curve (e.g. FC 11 → 8 → 14) from being mis-flagged as a flick — the rebound alone is not enough. Heuristic thresholds tuned for this machine.

**Maillard deceleration check** (Rao's 2nd rule — "the bean temp shall always decelerate"): `_max_sustained_rise()` walks the Maillard (DRY→FCs) RoR series tracking the gain from the running trough to each later point; the biggest such trough→peak climb is the Maillard rise. `ror_rising` is set when that climb is ≥`DECEL_MIN_RISE` (4 F/min) **and** sustained ≥`DECEL_MIN_DURATION` (40s, past the ~30s RoR window) — so a brief blip or quantization wobble doesn't trip it. A continuously declining curve keeps setting new troughs, so the rise stays ~0. This is distinct from oscillation (wobble, which a monotonic *rising* curve would not register) and from the post-FC flick (a point event). Only computed in phase mode — the fallback (no DRY) can't exclude the drying climb, so `ror_rising` stays False there.

Return dict fields:
- `oscillations`: total direction changes (maillard + dev only, or full-window if fallback)
- `maillard_oscillations`, `dev_oscillations`: per-phase counts
- `severity`: "smooth", "moderate", "oscillating", or "unknown"
- `heat_correlation`: "low_input" (≤4 heat changes) or "high_input" (≥5)
- `fc_crash`, `fc_flick`: booleans; `crash_min_ror`: post-FC RoR minimum when crashed
- `ror_rising`: boolean — Maillard RoR climbed instead of declining (Rao's 2nd rule); `ror_rise`: magnitude of the sustained Maillard climb in F/min
- `ror_min`, `ror_max`, `ror_mean`: RoR range stats
- `details`: human-readable summary string

`extract_metrics()` computes `heat_adjustments` first, then passes the count to `assess_ror_smoothness()`. Weight loss is zeroed when `weightout` is 0 (Artisan reports a garbage 100%).

**Curve-detected first crack** (`detect_fc_from_curve(data)`): first crack releases steam and the RoR drops 3-7 F/min within ~20s of onset (seen on all 13 logged roasts). The detector finds the steepest `FC_DETECT_DROP_SPAN` (30s) RoR drop while BT is inside `FC_DETECT_BT_BAND` (350-372F; a prior — every by-ear mark on this machine fell 358-366F, and outside the band the ~380F late-dev nosedive looks identical) and reports `offset` = detected minus marked FC seconds, `mark_suspect` when |offset| > `FC_MARK_TOLERANCE` (30s). Uses the same interval-derived BT smoothing and 30s RoR window as the rest of the RoR analysis, plus a ~10s smoothing of the RoR itself. The span was 20s until 2026-11-26: a heater cut's delayed dip is short and steep, and on #28 it won at 351F, 54 s before a correct mark; at 30s the crack's longer, deeper fall wins. Validated on this roaster's logs (23 roasts): median offset +2s, 20/23 within 30s, within 25s of the ear's verdict on all six roasts it heard — so it is a consistency check on a by-ear mark (the bean cracks quietly), not ground truth. Stored as `metrics["fc_check"]` (None if the curve never enters the band), shown as `FC by curve:` in the summary, as the `FCoff` column in `display_trend`, passed to the LLM as `fc_mark_check`, and carried into `select_prior_roasts()` as `fc_offset` so a systematic early/late mark is visible across roasts.

**Curve series for the LLM**: `build_curve_series(data, step=30)` downsamples the CHARGE→DROP curve into `{time, bt, ror, marker}` rows — one per ~30s plus one at each recorded phase boundary (CHARGE/DRY/FCs/DROP) — using the same interval-derived ~10s BT smoothing and ~30s RoR window as `assess_ror_smoothness()`. Rendered into the LLM prompt by `llm_recommender._curve_block()` so the model can verify the heuristic flags against the curve itself. `ror` is None until a full lookback window fits inside the roast.

## Recommendation Engine (LLM)

Recommendations are generated by an LLM, not a fixed-template engine. The old
template engine (per-metric `if HIGH/LOW: emit string` rules) was removed
because it could flag *what* was off target but never explain *how* to fix it
on this machine — it discarded the control timeline (the actual heater/fan
moves) and reduced it to a single `heat_adjustments` integer.

### Flow

`roast_analysis.analyze_roast()` builds metrics, then calls
`llm_recommender.generate_llm_recommendations(metrics, data, bean_profile,
cupping_notes=, warnings=, prior_roasts=)` `llm_recommender.py`. That function:

1. Reconstructs the CHARGE->DROP control timeline from `data` via
   `roast_narrative.build_control_timeline()` / `format_narrative()`.
2. Assembles the prompt: data-quality warnings from `validate_metrics()` (so
   the model hedges advice built on bad recordings), a curated metrics dict
   shown as *facts* (incl. `ror_diagnostics` from `ror_smoothness`;
   `heat_adjustments` is kept even at 0 — zero moves is a meaningful fact), a
   **downsampled BT/RoR curve** (`roast_metrics.build_curve_series()`, ~30s
   rows + phase-boundary rows, same smoothing as the RoR analysis — lets the
   model verify the heuristic crash/flick/rising flags against the curve
   itself), the control timeline, the bean's intended flavor profile,
   operator observations (Artisan's `heavy_fc`/`low_fc`/`oily`/`tipping`/
   `scorching` flags + `roasting_notes` intent), visual development, up to 3
   **previous roasts of the same bean** (key facts, the advice given after
   each, and how each cupped — from `roast_analysis.select_prior_roasts()`),
   and the operator's own cupping notes. **No target bands** — the prompt
   explicitly tells the model there are no fixed numeric targets and to judge
   by theory + flavor instead.
3. Calls `claude-opus-4-8` with **structured output** (`output_config.format`
   with `_OUTPUT_SCHEMA`, effort `high`, adaptive thinking, non-streaming,
   `max_tokens=16000` — thinking counts against it; a `max_tokens` stop is
   reported as truncation, not a parse failure).
4. Returns `({"recommendations": [...], "next_roast": [...]}, status)` or
   `(None, status)` on any failure.

`analyze_roast()` stores `recommendations`, `next_roast`, and `llm_status` in
the analysis dict (persisted to history). The display layer is unchanged — the
model is instructed to emit the same rec shape it already consumed.

`roast_analysis.refresh_recommendations(analysis, history)` re-runs the same
call for an already-analyzed roast (re-parses `source_file` for the timeline
and curve, reuses cached metrics/bean profile/warnings, passes the history's
cupping notes). `cmd_cupping` calls it after saving notes — this closes the
flavor loop. Fails soft: on any error the cached recs stay untouched.

`roast_analysis.select_prior_roasts(history, roast_id, title, roast_date,
batch_nr, limit=3)` picks earlier roasts of the same bean (title match,
case-insensitive; ordered by (date, batch)) and compacts each to key metrics +
prior `next_roast` advice + cupping notes (`_compact_roast`). This is the incremental path toward
"match the roast you loved" — the model sees the dial-in sequence, not one
roast in isolation.

`select_later_roasts()` adds the later batches of the same bean from the
same day (the rest of a contrast session), rendered as "LATER BATCHES FROM
THE SAME SESSION" without their advice, and the system prompt says to judge
the batch as part of the set and never advise a change a later batch already
tried and cupped worse. Passed by `refresh_recommendations()` (cupping) and by
scan (present on a `--force` re-scan). Added 2026-11-23 after the re-cup of
#28 advised a 383-386F drop that #30 (379F) had already shown too roasty.

### What the model is told (`_SYSTEM_PROMPT`, `hottop_reference.py`)

- Tie every rec to the actual control moves and to this machine's levers
  (heater %, fan %, timing of cuts relative to BT and FC). Name the dial and the
  moment ("ease the heater to ~80% by 250F BT"); don't say "charge hotter" when
  the timeline shows the heater was already maxed.
- There are no fixed numeric targets; judge two ways — (1) flavor: the bean's
  intended profile vs how it actually cupped, and (2) bean-agnostic theory
  (declining RoR, ever-decelerating bean temp, no crash/flick, phase balance).
  Drop temp and weight loss are *outcomes* of dev time; translate into
  time-after-FC or heat-timing changes. A metric value may be cited as a fact,
  not as conformance to a band.
- The RoR diagnostic flags are machine-tuned heuristics — check them against
  the provided BT/RoR curve and trust the curve when they disagree.
- Data-quality warnings mean the affected metrics are unreliable — hedge or
  skip advice that depends on them; if recording problems block analysis, make
  fixing the recording the top action.
- Previous roasts of the bean are the dial-in history — note whether earlier
  advice was applied and whether it worked (especially in the cup), and build
  on the roast-to-roast deltas instead of repeating generic advice.
- `hottop_reference.py:HOTTOP_CONTROLS` is prepended as machine background
  (heater/fan/drum/damper behavior, 340-345F cut point, 356F FC indicator,
  408F safety eject).

### Output contract (`_OUTPUT_SCHEMA`)

JSON schema enforced via structured output:
- `recommendations`: list of `{priority (1|2|3), category, text, full_text?}` —
  the exact dict shape `roast_display.display_recommendations()` renders
  (`full_text` shown under `--verbose`). Ordered most important first.
- `next_roast`: list of 2-4 short imperative action strings, rendered by
  `display_next_roast()`.

### Control timeline (`roast_narrative.py`)

`build_control_timeline(data)` walks the decoded `events` plus the `heater`/`fan`
profile arrays, bounded to CHARGE->DROP (so the post-drop cooling ramp and
sensor garbage are excluded), and returns `{moves, start_heater, start_fan,
phase_marks}`. Each move is `{rel_time, bt, control, percentage, marker}` where
`marker` annotates CHARGE/DRY/FCs/DROP. `format_narrative()` renders it as the
prompt text block (e.g. `6:31  BT 300F  Heater -> 90%   [DRY]`). This is the
input the old engine threw away.

### Failure modes (fail soft)

`generate_llm_recommendations()` returns `(None, status)` — never raises into the
scan — for: anthropic SDK not installed, no API credentials, API/network error,
model refusal, output truncated at `max_tokens`, or unparseable output.
`cmd_scan` prints the non-"ok" status as `!! recommendations skipped: <reason>`.
The metrics are still saved. A failed `refresh_recommendations()` (e.g. from
`cupping --notes`) keeps the previously cached recommendations and reports why.

## Cupping Intake & Contrast Planner

The operator is not a trained cupper and said so: free-text flavor-wheel notes
were coming back empty ("no discernible profile"). Two pieces replace vocabulary
with perception and experiment design:

**`cupping_intake.py`** — `QUESTIONS` is an ordered list of {key, prompt,
choices}: brew method, rest days, `balance` (-2 sour .. +2 roasty; the
development axis), `astringency` (0-3), `sweetness` (0-3), `body` (-1..1),
`preference` vs previous batch (worse/same/better/na), `drink_again`
(yes/meh/no), free `notes`. `run_intake(ask, say, defaults)` prompts on the
terminal (blank skips, invalid re-asks). `defaults` is {key: value} the
caller already knows, shown as `[value]` after the prompt and taken on a
blank answer; `cmd_cupping` passes `rest_days` =
`days_since_roast(entry["roast_date"])` (today minus the roast date; None
for a missing or future date), since the roast log already has the date. It
stays a question because the cup may have been tasted on an earlier day
than the intake is typed in. `brew` defaults the same way to
`DEFAULT_BREW` ("switch", shown by its label as `[Hario Switch]`): he
brews every cup on the Switch. `--intake-json` without `rest_days` or
`brew` gets the same values filled in. Enter through every question still
saves nothing.
`normalize_intake(dict)` validates JSON/script
input (accepts values, 1-based menu numbers, or label prefixes);
`intake_to_text()` renders one paragraph. `cmd_cupping` stores the dict as
`cupping_intake` in history AND writes the rendered paragraph to
`cupping_notes`, so the LLM loop and `select_prior_roasts()` need no schema
change. `INTAKE_LEGEND` is appended to the LLM system prompt so the model reads
the axes as roast mechanics (sour = under-developed, roasty = over, astringent =
uneven/scorched) and weights the preference answers above descriptors.

**`roast_plan.py`** — `build_contrast_plan(history, roast_id, dev_times)`
takes the anchor roast's actual control moves (re-parses `source_file`,
splits them at FC into shared pre-FC moves and "FC+Ns" post-FC moves), pools
FC time/BT stats over every roast of the same title, measures the same-day
batch-position FC shift (drum heat-soak), and projects the drop BT for each
FC->DROP duration from the bean's measured post-FC rise (fallback
`DEFAULT_POST_FC_RISE_F_PER_MIN = 9.5`, measured Aug 2026), flagging any batch
within `EJECT_MARGIN_F` of `SAFETY_EJECT_BT`. `dev_times` order = roasting
order; default `(150, 90, 210)` puts the control first so it is roasted under
the same cold-drum conditions as history's first-of-day batches. The only
lever varied is FC->DROP seconds because timing from FC insulates the
experiment from heat-soak drift (a warmer drum moves FC earlier, but "N seconds
after FC" still means the same thing). Deterministic — no LLM. Rendered by
`roast_display.display_contrast_plan()`.

Measured machine facts behind this (from roasts #8-#20): a single -10% heater
step shows up in ET only after ~60-70s and is within BT-RoR noise for 2+
minutes; identical manual schedules still spread FC by ~90s; later batches on
the same day reach FC 15-35s sooner.

## Profile-First Roasting (`roast_schedule.py`, `machine_envelope.py`, `bean_dossier.py`, `profile_designer.py`, `roast_profile.py`, `alarm_export.py`, `session_sheet.py`)

Approved 2026-09-14 (plan: `~/.claude/plans/this-project-began-with-snug-fountain.md`).
The system designs the roast; the operator loads, charges, marks first crack
(until the ear pushes it), and tastes. The old "cupped reference roast first"
gate of `docs/automation-plan.md` was replaced by validator + Simulator; the
reference emerges from the loop (`profile --set-reference`).

**Schedule** (`roast_schedule.py`): `{charge{bt,heater,fan,warmup}, moves[{id,
trigger, expect, action, value, why}], post_fc[], drop{after:"FCs", seconds},
guards{bt_ceiling 398, fc_min_bt 350}, predicted{fc_time_s,
fc_bt, drop_bt, confidence}}`. A trigger is `{"bt": F}` or `{"after":
CHARGE|DRY|FCs, "seconds": N}`; `expect` is the twin in the other unit,
filled from the envelope's median curve (`fill_expectations`,
`time_at_bt`/`bt_at_time`). Fan moves are clock-triggered, heater cuts
BT-triggered (`schedule_from_timeline`, `schedule_from_envelope`). DROP is
timed from FCs by default, or fires on bean temperature (see "Drop on bean
temperature" below). `validate_schedule(schedule, envelope, prefs, baseline,
max_changes)` -> `{ok, errors, warnings, clamped, schedule}`: 10% grid
(clamped), heater never rises, step <= 30 (10 = warning), heater gap < 60 s
warning / < 20 s error, fan <= 60, last heater >= 40, BT triggers >= TP+20F
and < FC-5F, <= 8 pre-FC moves, dev 60-180 s (`DEV_CAP_S`, he hates dark
roast), projected drop < 398F, and with a `baseline` at most `max_changes`
(3 for revisions, 6 for a first design) each within `REVISION_BOUNDS`
(+/-20F, +/-30 s, +/-20%, +/-30 s dev). `diff_schedules` pairs heater moves
by level and fan moves by position. `compare_execution(schedule, timeline,
metrics)` pairs designed moves with logged ones -> per-move deltas, missed,
extra, dev/FC/drop predicted vs actual, `summary`. `RULES_TEXT` is the
rules in words for the designer's prompt.

**Drop on bean temperature** (built 2026-12-19, at the operator's request
after the Burundi v2 session). `drop: {"after": "FCs", "seconds": 168,
"bt": 375, "backstop_s": 930}`: with `bt` present the drop fires when BT
reaches it, or at CHARGE + `backstop_s` if the roast stalls short of it,
whichever first, and `seconds` is only the development the validator
expects (re-derived on every validation from the bean's FC BT and post-FC
rise; never a trigger). Why: a timer from FCs is only as good as the mark
(70 s early on #31, 26 s on #33, the ear heard neither), while over 13
rated cups on two beans the preferred ones all dropped at 374-376F whatever
their development seconds. Helpers in `roast_schedule.py`: `drop_kind()`
("bt"/"time"), `with_bt_drop(schedule, bt, envelope, backstop_s)`,
`expected_dev_s()`, `default_backstop_s()` (expected FC + expected dev +
`DROP_BACKSTOP_SLACK_S` 60 s, rounded up to 15 s; the FC time is the later
of the measured mean and the design's prediction), `drop_text()`,
`project_drop_bt()` returns the trigger. Validator: drop BT >= expected FC
BT + 5F and < the 398F ceiling (errors), >= `DROP_BT_ROASTY` 379F warns
(every roasty-rated cup was dropped there or above), an expected dev
outside 60-180 s only warns, the backstop must be at least a minute after
expected FC (error) and warns under 30 s after the expected drop; a timed
drop has its `backstop_s` stripped. `diff_schedules`: timer <-> BT is one
unbounded `drop_trigger` change, a moved temperature is `drop_bt` (+/-5F in
`REVISION_BOUNDS`), the derived seconds are never a change.
`compare_execution` adds `drop.trigger/designed_bt/delta_f/backstop_s/
at_backstop` (dropped on the clock, short of the temperature) and marks
`dev.expected_only`; the summary reads "drop 376F vs 375F designed; dev
168s (165s expected)". The recommender's designed-vs-executed block then
tells the model to advise a drop BT and heater moves, not development
seconds. **The operator chooses the drop form, not the designer:**
`design_profile`/`revise_profile(drop_bt=, drop_backstop_s=)` apply it to
the baseline (so it never counts against the change budget), `_to_schedule`
carries a baseline's `bt`/`backstop_s` into every design, and the prompt
says the drop is fixed and `dev_seconds` is not a contrast lever. A
`dev_seconds` lever on a BT-drop profile gives one card
(`batches_from_profile`). Known rough edge: the expected dev and the
default backstop come from `roast_plan.fc_stats` means, which the Burundi's
stalled #33 and mis-marked #31 drag (3:16 and 16:00, where #28 really took
2:48 to 376F); pass `--drop-backstop 15:30` for that bean. A `drop_bt`
contrast lever (372/375/378) does not exist yet; a bracket on the endpoint
would be built by hand as `schedule_variants`.

**Envelope** (`machine_envelope.py`): `build_envelope(history, title)` re-parses
the last 6 roasts of the bean: `staircase` (median time/BT per heater/fan
level), `median_curve` (30 s buckets), charge/TP/DRY medians, `fc_stats`
(from `roast_plan.fc_stats`), `heat_soak_shift`, `ambient`, `dev_history`
with intake verdicts, `ear_latency_s` (median declared-minus-onset over the
sidecars, default 18 s). `borrow_envelope` takes the most recent bean with
>= 3 roasts for a new bean (`borrowed_from`); `envelope_for` chooses.

**Dossier** (`bean_dossier.py`): find-coffee record -> `beans/<slug>/dossier.json`.
Since 2026-11-01 find-coffee stores the product page's Specs table and Farm
Notes as named fields; `coffee_lookup.extract_bean_profile()` passes them
through as `specs` (`SPEC_KEYS`) and `fields_from_find_coffee()` maps them
(process, region, cultivar -> variety, arrival, grade, appearance = density
and screen, roast notes, altitude from the Farm Notes prose via
`altitude_from_text`, excerpt = cupping notes + farm notes), so no page is
fetched (`specs_source: "find-coffee"`). A record without specs (an old
server, or a purchase not yet backfilled) falls back to fetching the Sweet
Maria's page and the stdlib HTML parser (`specs_source: "page"`). Either
way the dossier carries `roast_range`
(`parse_roast_recommendation`, e.g. "City to Full City+") and
`target_level` (lower-middle of the range, capped at Full City). Optional
`research_bean` uses `llm_client.research_call` (web search tool, plain text
+ URLs). `dossier_block` renders the prompt block for both the designer and
the recommender (which used to drop `attributes` and the 12-flavor vector);
`find_dossier_for_title` matches Artisan titles via slug/aliases and scan
prefers the dossier over a live lookup.

**Designer** (`profile_designer.py`): `design_profile(dossier, envelope,
prior_versions, baseline=staircase)` and `revise_profile(profile, dossier,
envelope, verdicts, reference)` call `llm_client.structured_call` with
`_DESIGN_SCHEMA` (schedule in the model's shape with `kind`-tagged triggers,
predicted, roast_level_target, flavor_hypothesis, contrast_lever,
watch_for, changes_from_baseline, rationale), a system prompt made of the
stance + `RULES_TEXT` + `HOTTOP_CONTROLS` + `HOTTOP_DYNAMICS` +
`OPERATOR_PREFS` + `INTAKE_LEGEND`, and a user prompt of dossier block,
envelope JSON (borrowed note), baseline, prior versions with execution and
verdicts, and the verdicts. `_to_schedule` converts, the validator bounds
it, one repair round with the errors, then `(None, status)`; the CLI falls
back to `schedule_from_envelope`. `_best_dev` picks the baseline dev from
the best-cupped roast.

**Profiles** (`roast_profile.py`): `beans/<slug>/profile-vN.json` (`new_profile`,
`save_profile` numbers versions, `mark_exported`, `attach_roast`,
`attach_verdict`, `set_reference`/`get_reference`, `match_profile_to_roast`
= latest version first exported before the roast's date/time (`exported.first_at`,
kept across re-exports so correcting a version's alarm file does not unlink
its roasts); `ROAST_BEANS_DIR` overrides the root for tests). Status: draft -> exported -> roasted ->
cupped -> reference / superseded. A contrast set on the heater moves
themselves (not the drop timer) is `contrast_lever: {key:
"schedule_variants", why, variants: [{batch, label, change, note,
schedule}]}`, batch 1 being the profile's own `schedule`
(`schedule_variants()`); export writes one alarm set per batch
(`variant_suffix`: `profile-vN-bt-batch2.alrm`, BT-only), the sheet gives
each batch a card naming its file plus a load-before-ON step and one alarm
table per batch, and scan judges the roast against the batch whose
schedule its logged moves fit best (`roast_analysis.execution_for_profile`:
fewest missed/extra, then smallest BT error), stored as
`execution.variant` and on the profile's roast link. Burundi v2
(2026-11-23) is the first: development fixed at 2:45, the 60% cut at 321F
vs 340F vs an extra 50% cut at 345F.

**Alarm export** (`alarm_export.py`, verified against Artisan 4.0.0
`canvas.py`): a row fires on EITHER its time offset OR its temperature
condition (so "BT > 262 or CHARGE+4:28" is one row); guards are stored
0-based; From-ON rows evaluate while merely ON. Rows: a "roast started"
marker (From CHARGE, BT > 0) that But-Not guards every From-ON warm-up row
(control on = Event Button "3", motor on / door close / stirrer off =
Event Button "1,5,8", heater 100 and fan 0 at ON+5 s unless the preheat row
fired, BT > 370 -> heater 0 + fan 100, BT < 300 If-Alarm that -> fan 0 +
heater 100; the operator charges by eye on the rising side, as #21-24 and
#27 were, not as BT first falls past 300, while the drum is still cooling
and BT falls another 16-50F); a "past the turning point" marker (BT < lowest trigger
- 10) that If-Alarm guards the BT rows (BT falls from 300F first); clock
rows for the fan moves; an "FC possible" marker (BT > 350)
guarding the post-FC rows and the DROP row (From FC START + dev - ear
latency; omitted with `manual_drop`; for a BT drop it is instead ONE row,
`From CHARGE, BT > drop BT or CHARGE + backstop`, same guard, no ear
latency, no FCs mark involved, also omitted with `manual_drop`);
BT > 398 -> DROP unconditional; COOL END at DROP + 240 s. **No row opens a
pop-up** (removed 2026-11-26 at the operator's request: a pop-up is a
dialog to click away right when CHARGE or FCs must be pressed). The
"CHARGE NOW" pop-up and the marker that armed it, the 356F "FC imminent"
pop-up, and the 372F "no FCs mark yet?" nag are gone; a test asserts no
`ACT_POPUP` row is exported, and the `fc_popup_bt` guard was dropped from
`DEFAULT_GUARDS` (old profiles still carry it; it is ignored). The From-ON
rows are: button 3 "Control On" at ON+1 s, buttons "1,5,8" (motor on,
door close, stirrer off) at ON+3 s, heater 100 and fan 0 at ON+5 s (both
But-Not the preheat row), then the preheat and cool rows above. The descent
marker is `BT < lowest trigger - 10 or CHARGE + 45 s`. `.alrm` = 11 plural keys (`write_alrm`/`read_alrm`);
`rows_to_conf` writes the singular `[Alarms]` keys (>= 2 rows).
`describe_rows` prints them 1-based like the dialog.

**Sheet** (`session_sheet.py`): `render_sheet(profile, dossier, envelope,
alarm_rows, batches, alarm_file)`; `batches_from_profile` orders the
contrast set design-first. Exported and regenerated by `export-alarms`
and `sheet`.

**Quantifiers off.** `[Quantifiers] quantifieractive` is absent from the repo
settings, which is Artisan's default of all off (it was `1, 0, 0, 1`: heater
and fan; the explicit `0, 0, 0, 0` pushed on 2026-09-18 was dropped by
Artisan's exit-time rewrite as a default value, and `deploy.sh pull` on
2026-10-26 adopted that form so `deploy.sh diff` is clean). Artisan's quantifiers re-log the
smoothed heater/fan channel as slider moves; a hand slider move blocks them
for 45 s (`recordsliderevent`) but an alarm slider move does not
(`processAlarm` -> `moveslider` + `fireslideraction` only), so every alarm
cut was followed by phantom `Q98/Q95/Q92/Q90` events that bounced the
slider (seen in the 2026-09-14 Simulator run, where the channel is the
replayed recording). No Hottop command was sent (`quantifieraction` is off)
but the log and the execution check were polluted. `deploy.sh local` sets
it off in the dev copy too and `export-alarms` warns when it is active.

**Roast day** (decided 2026-09-14, revised 2026-09-18): load the `.alrm`,
ON; the first From-ON row presses the "Control On" custom button (slot 3,
Hottop command `control(1)` = super-user + control + drum), because the
driver discards every command until control is active and the From-ON
rows fire seconds after ON; CONTROL is never pressed by hand (releasing
control turns the Hottop off). Warm-up by alarms (motor on, door closed,
stirrer off, heater 100 / fan 0), START + CHARGE by hand, first session
with `--manual-drop` (FCs and DROP by hand, latency 0), between batches
DROP / COOL END (always: it closes the door and stops the drum) / OFF /
save / ON (no Keep ON: autosave is off and a manual ON fires the From-ON
rows). DROP is the panic button, never OFF (recording off = no alarm
evaluates, heater stays). The descent marker has a clock twin at
CHARGE+45 s so a late CHARGE mark still arms the staircase; a contrast session exports `bt` mode by default
so the bracket's batches share the same cuts. With a BT drop the sheet's
first-crack section changes: mark FCs for the record only, and either the
DROP row fires at the temperature or (`--manual-drop`) the operator presses
DROP when BT reads it, or at the backstop clock time; it also asks for
weight-out on every batch (the second check on the endpoint). The review that produced
these is `docs/review-2026-09-18.md`. Build order A-G and gates are in the
plan file; step B is a dev-machine Artisan Simulator run with
`export-alarms --install-local`.

## Ear: Microphone First-Crack Detector (`ear/`, `crack_loader.py`)

The current bean cracks quietly and the operator marks FCs by ear; every
development decision is timed from that mark. The curve check grades the mark
to ~±25 s after the fact. The ear hears the event itself. Item #2 of the agreed
automation sequence (curve check -> mic -> plant model -> optimizer).

**Where it runs.** `ear/` is rsynced verbatim to the roaster laptop
(`roaster`, coffee-man, Linux Mint 22.2, Python 3.12, uv, PipeWire, Artisan
4.0.0) as `~/CodeProjects/ear/` by `ear/deploy.sh` (`--full` creates the venv:
numpy, sounddevice, websockets; needs `libportaudio2`). Run via `~/.local/bin/run_ear`,
which `set -a; source`s `~/CodeProjects/ear/ear.conf` (no secrets, so it lives
beside the code like `log-sync/artisan-sync.conf`; template
`ear/ear.conf.example`) and execs `.venv/bin/python` — code reads only
`os.environ`. Both were created over ssh on 2026-09-04.
Mic: Smart Clippy EM272Z1 (plug-in-power capsule, TRS plug) through a Sound
Blaster Play! 3 USB card (ALSA card 1 "S3") — in the card's **4-pole headset
jack**; the mono mic jack reads a dead -63 dBFS floor with this capsule.
Capture gain is 40/60 (+20 dB) on the card's Mic Capture Volume, set with
`wpctl set-volume <Sound Blaster source id> 0.69` (2026-12-19). WirePlumber
owns that control and restores its own saved volume at login, so a bare
`amixer cset` is undone at the next boot: the September setting of 45 lasted
one session and every recording from 2026-09-13 to 2026-11-26 ran at 60/60
and hit full scale. `run_ear ear.py level` prints per-second RMS/peak/>3 kHz
share/cracks for jack and gain checks. PipeWire's default source is the laptop's
internal mic, so `EAR_DEVICE=Sound Blaster` selects the card by name. The ear
is now Artisan's WebSocket server on 8765 (the GoPro/R1 visual sentinels are
retired; don't run both).

**Session (`ear_session.py`).** Artisan connects on ON -> recording starts
(48 kHz mono int16 WAV via stdlib `wave`; ~86 MB per 15 min) so the drum/fan
floor is established before CHARGE. Events give the roast clock (CHARGE =
`charge_epoch`), arm the FC rule (DRY; fallback CHARGE+480 s or `--arm-at`),
mark DROP (sidecar saved + pushed; recording stops at DROP+`EAR_POST_DROP_S`
and the WAV is pushed), and OFF links the freshly written `.alog`
(`_link_alog`: only a file whose mtime is at or after the session's CHARGE
counts, polled for up to `EAR_LINK_WAIT_S` until it parses with a stable
mtime — Artisan writes the file when the operator saves, not at OFF, and on
the first live day the newest file at OFF time was still the previous
roast's) then re-saves/pushes. Unlike the sentinel, the server stays up after DROP until OFF
or `EAR_OFF_TIMEOUT_S`, so the UUID link actually lands. `--record-only`
suppresses alerts (first sessions); `--record-now` starts recording without
Artisan and treats recording start as CHARGE (bench tests); an explicit
`--arm-at N` also lowers the rule's `min_elapsed_s` to N so `--arm-at 0`
bench runs can declare. `run_ear` lets variables already in the environment
override `ear.conf`, so inline overrides such as `EAR_CAPTURES_DIR=/tmp/x`
work. Ctrl-C finalizes.
**Late start.** If DRY or FCs arrives before any CHARGE (the ear was started
after the charge — batch #25 on 2026-09-13 came up 136 s late after two
false starts and never armed a single crack), `_adopt_late_clock()` sets a
provisional `rule_epoch` = now - `ARM_FALLBACK_S`, arms the rule, and counts
cracks from there so FC can still be declared live (alert says "now"). The
sidecar then carries `charge_source: "missing"`, `charge_epoch: null`, and
null `elapsed` on cracks/armed/fc_detected (`clock: "provisional"`), keeping
the epochs so `crack_loader` re-anchors from the .alog's `roastepoch`.
**Restart dance.** The operator restarts Artisan (and the Hottop) between
batches rather than waiting for the Hottop's ready screen, to keep the drum
hot. The driver-side cause is verified in Artisan 4.0.0 source
(`docs/hottop-handshake-tests.md`): control is released only below 350F
(silently refused above), OFF keeps the Hottop connection alive while
control is on, RESET never touches it, ON reuses a surviving connection,
and a CONTROL press that releases control stops the loop but leaves the
dead object so ON cannot reconnect until Artisan exits. Whether the
firmware also refuses commands until its ready screen is unmeasured;
`ear/hottop_probe.py` (pyserial, same 36-byte frames as
`artisanlib/hottop.py`, logs every frame incl. the undecoded bytes to
`captures/hottop_probe_*.log`) exists to measure it with an empty drum,
and `[Device] device_logging=true` in the repo settings makes Artisan log
every frame to `~/.local/share/artisan-scope/Artisan/artisan.log`
(800 KB rotation, ~20 min of frames). So an OFF that arrives before any
CHARGE is a restart, not a roast: the
ear drops that OFF and keeps listening, and on the next Artisan connect it
discards the pre-roast recording (`_discard_capture`) so the WAV starts at
the real ON. After a real roast (OFF received, linked, pushed) `run_session`
rolls straight into a fresh session on the same port, so one `listen` covers
a roasting day; `--once` exits after one roast, Ctrl-C ends everything.
Tested 2026-09-13 with a bare OFF followed by two `fake_artisan.py --fast`
roasts against one listen (two sidecars, no restart).
**DROP is optional.** Artisan's DROP button runs Hottop commands (flap,
stirrer, heat off, fan) and cannot also send a WebSocket message, so no
sidecar has a drop event; the sidecar is first saved at OFF and the
recording runs to OFF (a longer WAV, nothing else). Don't wire it. At OFF the
sidecar is saved and pushed unlinked first, then `_link_alog` waits up to
`EAR_LINK_WAIT_S` (default 300 s; Ctrl-C skips) for Artisan's save — the
operator saves after typing notes, and batch #24 on 2026-09-13 was saved 2.5
min after OFF, past the old 30 s poll — and re-pushes once linked. A failed
link prints the newest .alog and its mtime against the session start.
Sidecar `ear/captures/crack_YYYY-MM-DD_HHMM.json`: session_id, bean, roast_uuid,
batch_nr, mode, artisan_events (lowercase, s since CHARGE), charge_epoch,
charge_source, armed {elapsed, source}, capture {device, sample_rate,
start_epoch, wav_file, duration_s, peak_dbfs, clipped_blocks, overflows},
detector (params), fc_rule, cracks [{epoch, stream_time, elapsed, peak_db,
dur_ms, flatness, armed}], fc_detected | null, notes.

**Detector (`crack_detector.py`, numpy only).** Per 100 ms block: 512-sample
frames at hop 128 (2.7 ms), Hann, batched rfft, band energy 3-12 kHz in dB
(motor/fan/harmonics live below ~2 kHz, cracks are broadband past 10 kHz).
Adaptive floor = 20th percentile of the last 2 s of frame levels, frozen while
a burst is open. Onset when level > floor + `thresh_db` (12). A burst is
accepted as a crack if 1 <= dur <= 30 ms and spectral flatness at its peak
>= 0.15 (rejects the Hottop's 356F panel beep, speech, fan surges, handling);
rejected long/tonal bursts blank onsets for 300 ms; onsets within 40 ms merge.
Reported onset = center of the first hot frame. `detect_cracks()` is the
offline wrapper over the same `ClickDetector.feed()` path (block-size parity
is tested). `FirstCrackTracker(n=7, window_s=20, min_elapsed_s=540)` declares
FC once when n accepted cracks fall in the rolling window (the gate sits
just under the earliest measured FC, 556 s; a late-started ear on a
provisional clock alerts but never pushes) (tuned 2026-09-04:
the drum makes 3-4 clicks/min at any heater setting, FC runs 20-30/min;
4-in-20s fired on that trickle 1-2 min early, 7-in-20s matched the curve
crash within 2-6 s on all three roasts); onset = first
crack in that window; pre-arm cracks are recorded but never counted
(drying-phase tumble). Second crack is not distinguished (declares once; SC is
minutes later). `DETECTOR_DEFAULTS` are starting points — `thresh_db`, `band`,
`max_dur_ms`, `min_flatness`, `n`/`window_s` must be tuned on real recordings
with `ear/tune.py` (crack histogram from CHARGE with DRY/FCs/DROP marks, FC
verdict vs mark, `--sweep thresh=8,10,12,14` / `n=` / `window=`, `--plot`;
`--min-elapsed 0` lets the rule fire on short bench clips). Known true-click
risk: heater relay clicks; the rate rule is the only live defense.

**Analyzer side.** `crack_loader.py` reads `CRACK_CAPTURES_DIR` at call time
(default `ear/captures` in this repo, where the roaster pushes),
matches by roastUUID then date/closest HH:MM (shared helpers
`sentinel_loader.find_session_logs` / `match_session_to_roast` /
`load_json_cached`), re-anchors elapsed from crack epochs and the `.alog`'s
`roastepoch` (`roast_parser` now exposes `roast_epoch`; it is Artisan's ON
time, so CHARGE = `roast_epoch + timex[charge_idx]` — measured 135-165 s
later on the first live day) if the WebSocket was down, and reduces the sidecar to `metrics["fc_audio"]`: detected_time,
detected_bt, first_crack_time, mark_time, offset (detected - mark, same
convention and `FC_MARK_TOLERANCE` as `fc_check`), mark_suspect, crack_count,
cracks_after_arm, peak_cpm, capture stats, details. Shown as `FC by audio:` in
the summary under `FC by curve:`, passed to the LLM as `fc_audio_check` (prompt:
audio + curve agreeing within ~15 s is the true FC; prefer audio over the
by-ear mark; "not declared" with few cracks means the mic missed it), and
carried into prior roasts as `fc_audio_offset`. When the sidecar has no live
verdict, `extract_audio_data()` re-runs the same rate rule offline
(`run_fc_rule()`, pure Python, params from the sidecar's `fc_rule`) over the
re-anchored crack times, arming at the sidecar's arm time when it had a
roast clock, else the .alog's DRY mark, else CHARGE+480 s
(`_effective_arm()`); a verdict from this path is tagged
`detected_source: "offline"` and shown as `[offline]`. Miss or hit,
`peak_cpm`/`peak_cpm_time` (densest 20 s window, `peak_crack_rate()`) and
`rule_cpm` say how close the recording came (batch #25, 2026-09-13: 18/min
against the rule's 21/min).

**Phases.** A (built): record-only + sidecar + rsync + tune.py + analyzer
integration. B (done 2026-09-04): rule retuned to 7-in-20s on the first
recordings; a real-FC regression fixture is still owed. C (done): alerts on
by default, `--record-only` to silence. D (built 2026-09-14, `--push-artisan`
or `EAR_PUSH_ARTISAN=1`, default off, never in record-only): when the rule
declares, `ArtisanServer.push_fc()` sends `FC_PUSH_MESSAGE`
(`{"pushMessage":"addEvent","data":{"event":"firstCrackBeginningEvent"}}`,
Artisan 4.0.0's `wsport.py` defaults; the roaster sets only the port) from
the audio thread via `run_coroutine_threadsafe` on the live socket; the
sidecar records `fc_pushed {epoch, sent, latency_s}`. `ear.py push-test`
waits for Artisan and pushes once (bench: local Artisan in Simulator mode).
Artisan honours the push only while FCs is unmarked; the exported DROP row
is `dev - ear_latency`. Not yet watched on the roaster.
Clipping (every session from 2026-09-13 on) was the capture gain back at
maximum; fixed 2026-12-19, see "Where it runs". It was under 0.01% of samples
and not the cause of any miss.
**Shop vac (garage season).** In the garage the operator runs a shop vac to
exhaust smoke, switched on around first crack. It is a steady ~512 Hz tone
plus hiss that lifts the 3-12 kHz floor ~5 dB; cracks sit 13-17 dB over the
quiet floor, so none clears the 12 dB threshold and the ear heard nothing on
#31-33 (2026-11-26). `thresh` 10 or 8 declares on drum noise at 9:00 instead,
so it cannot be tuned around. With the vac running the ear is record-only:
no alert worth trusting, never `--push-artisan`. Outdoors it is unaffected.

**Tests.** `tests/test_ear_detector.py` (synthetic brown noise + hum with
injected 3 ms clicks, a 4 kHz beep, a 150 ms burst, a noise ramp; block-size
and int16/float parity; tracker rules) needs numpy (`pytest.importorskip`;
`uv sync --extra ear`). `tests/test_crack_loader.py` covers matching,
offsets, re-anchoring, metrics merge, prior roasts, and the scan seam.

## Artisan Settings Under Version Control (`artisan/`, `artisan_conf.py`)

Artisan stores every setting in one Qt QSettings INI file, read at start and
rewritten on exit, and only non-default keys are written (the roaster's file
is ~200 lines). `artisan/Artisan.conf` is the repo copy;
`DEPLOY_SSH_HOST=roaster artisan/deploy.sh pull|diff|push` syncs it. `push`
runs `artisan_conf.py check`, refuses if an Artisan process is running on
the roaster (the exit-time rewrite would clobber it; the `artisan-sync`
watcher is filtered out of that check), scrubs for credential-looking keys,
backs up the remote file as `.bak-<stamp>`, and copies. Artisan must then
be started to load it.

`artisan_conf.py` is line-preserving: `ArtisanConf.load/save` keep every
line byte-exact and only `set`/`set_list` re-encode a value. Values starting
with `@` (`@ByteArray`, `@Variant`, `@Point`: geometry, colors, extra-device
lists) are opaque and never parsed. Qt's INI escaping is mirrored by
`parse_value`/`format_value`: lists join with `, `; an element containing
`,` `;` `=` or edge spaces is double-quoted; `\\` `\"` `\n` `\r` `\t` and
`\xHH` escapes apply quoted or not; `\x` consumes hex digits greedily as
Qt does. `roundtrip_mismatches()` (CLI `check`) re-encodes every non-opaque
key and reports any that would change; it is clean on the roaster's file
and a test asserts it stays so.

Decoded views (`default_buttons()`, `custom_buttons()`, `sliders()`,
`alarms()`; CLI `show ...`) use per-control code tables because each control
indexes a different combobox list in `artisanlib/events.py`: default
buttons (`[DefaultButtons] buttonactions`, `extrabuttonactions` for
ON/OFF/SAMPLING) use `buttonActionTypes` (8 = Hottop Command, 21 = WebSocket
Command); custom buttons (`[ExtraEventButtons] extraeventsactions`) store
Artisan's canonical action code = `custom_button_actions` index, +1 above 6
(8 Hottop Heater, 9 Hottop Fan, 10 Hottop Command, 22 WebSocket); sliders
(`[Sliders] slideractions`) use `sliderActionTypes` (5 Hottop Heater,
6 Hottop Fan). On this roaster slider 1 = Fan -> Hottop Fan, slider 4 =
Heater -> Hottop Heater; custom event types 0-3 are Fan/Drum/Damper/Heater,
4 none, 5-8 the relative (±) variants. Alarms live under `[Alarms]` as
parallel lists (`alarmflag`, `alarmguard`, `alarmnegguard`, `alarmtime` =
From event, `alarmoffset`, `alarmcond`, `alarmsource`, `alarmtemperature`,
`alarmaction`, `alarmbeep`, `alarmstrings`) with the encodings in
`ALARM_FROM/COND/SOURCE/ACTIONS` (same as the `.alrm` export; see
`docs/automation-plan.md`). Other keys worth knowing, all under `[General]`
unless noted: `KeepON`, `autoCharge`, `autoDrop` (the roaster has
`autoDry=true`), `[WebSocket]` `charge_message`, `drop_message`,
`addEvent_message`, `pushMessage_node`, `event_node`, `FCs_node` etc.,
`STARTonCHARGE`, `OFFonDROP`; `[General] backgroundPlaybackEvents`,
`[Alarms] loadAlarmsFromProfile`. Qt serialises a ONE-element list as an
opaque `@Variant(...)` (the roaster's `extradevices`, a one-row alarm
table), so the decoded views show `<opaque>` for such a column and a table
the tool writes needs at least two rows. A key absent from the file is at Artisan's
default; `set` appends it inside its section (creating the section at the
end if needed).

**Local development copy.** Artisan 4.0.0 is installed on this machine too
(`/usr/bin/artisan`, which execs `.../share/artisan/artisan` — the string
both running-guards match). `artisan/deploy.sh local` installs the repo
copy into `~/.config/artisan-scope/Artisan.conf` here with only the
machine-specific keys rewritten: autosave/profile paths -> `~/coffee-roasts-dev`
(`ARTISAN_DEV_ROASTS`; never `roast-logs/`, or simulator runs would be
scanned as roasts), the roaster's recent-file keys removed, batch prefix
`dev#`. The Hottop device (id 53) is kept so the dialogs match the roaster;
with a profile loaded and Tools -> Simulator checked, Artisan replays it as
live data and `canvas.py` skips the Hottop serial connection (`if not
bool(self.aw.simulator) and self.device == 53`). Device 18 is Artisan's
NONE/manual device. Local Artisan connects to a local `ear.py listen` on
8765 exactly as the roaster does.

Tests: `tests/test_artisan_conf.py` (Qt escaping cases, sample and real-file
round trips, decoded views against the roaster's setup, in-place edits, CLI).

## Display Layer (`roast_display.py`)

Box width: 72 for recommendations/comparisons/next-roast, 62 for summaries/trends.

Key functions:
- `_visual_summary()` — one-line trajectory interpretation (steady/stalled/rapid jump)
- `display_roast_summary()` — temps (+ CHARGE warning if `charge_bt` is missing), phases with time+RoR annotation, RoR, phase-grouped visual scores, cupping notes. The weight line shows `in -> out (X% loss)` once `weight_out` is entered, otherwise just `in`.
- `display_bean_profile()` — cupping notes, flavor bars, cupping chart scores
- `display_recommendations()` — priority legend + wrapped rec text; uses `full_text` when `verbose=True`
- `display_next_roast()` — numbered action items
- `display_roast_comparison()` — side-by-side delta table; direction is descriptive only (increased/decreased/unchanged), since with no target there's no "better/worse" verdict
- `display_trend()` — all roasts in a compact metric table
- `display_roast_list()` — batch #, date, title, time, drop temp
- `display_contrast_plan()` — printable contrast set: shared schedule, batches with projected drop BT, notes

**Phase breakdown time/RoR annotation fields**: `dry_phase_time`/`dry_phase_ror`, `mid_phase_time`/`mid_phase_ror`, `dev_phase_time`/`dev_phase_ror` (all populated by `extract_metrics()` in `roast_metrics.py`). Note the development RoR field is `dev_phase_ror`, not `finish_phase_ror` — the internal Artisan field name is `finishphase` but the extracted metric is keyed `dev_phase_ror`.

**CHARGE data-quality warning**: `display_roast_summary()` surfaces `! CHARGE temperature not recorded - mark CHARGE manually next roast.` when `metrics["charge_bt"]` is 0/missing. This is in addition to the aggregate warnings at the top of the summary box. Does not mutate history — display-time only.

RoR smoothness line shows heat context: `moderate (natural curve variation)` for low-input, `moderate (3 heat changes)` for high-input/unknown. When `ror_rising` is set, a follow-up line flags it: `! RoR rising in Maillard (+X F/min) - should decelerate` (Rao's 2nd rule).

## .alog Technical Details

Artisan saves roast data as Python dict literals (not JSON). Parsed with `ast.literal_eval()`.

### Key fields

- `timeindex` = `[CHARGE, DRY_END, FCs, FCe, SCs, SCe, DROP, COOL]` as indices into `timex`; 0 means "not recorded" (except CHARGE)
- `temp2` = BT (bean temperature), `temp1` = ET (environment temperature)
- `specialeventstype`: 0=Fan, 1=Drum, 2=Damper, 3=Heater
- Event value decoding: `percentage = (value - 1) * 10`
- `extratemp1[0]` = heater profile, `extratemp2[0]` = fan profile
- `roastisodate` = ISO date string (e.g., "2026-02-06")
- `roasttime` = time string (e.g., "16:34")
- `computed` = Artisan's pre-calculated metrics (phase times, RoR, temps at events)

### Roast ID format

Built in `roast_parser.py`: `{batch_nr}_{title}_{roastisodate}` (e.g., `1_Ethiopia Gerba Hechere_2026-02-06`).

### Computed fields used

Extracted in `roast_metrics.extract_metrics()`:
- Phase times: `totaltime`, `dryphasetime`, `midphasetime`, `finishphasetime`
- Temperatures: `CHARGE_BT`, `CHARGE_ET`, `TP_BT`, `TP_time`, `DRY_BT`, `FCs_BT`, `FCs_time`, `DROP_BT`, `DROP_time`, `MET`
- RoR: `fcs_ror`, `dry_phase_ror`, `mid_phase_ror`, `finish_phase_ror`, `total_ror`
- Deltas: `dry_phase_delta_temp`, `mid_phase_delta_temp`, `finish_phase_delta_temp`
- Other: `AUC`, `weightin`, `weightout`, `weight_loss`

### Extracted roast data fields

`extract_roast_data()` (`roast_parser.py`) also pulls: `title`, `roastbatchnr`, `roastUUID`, `weight`, `machinesetup`/`roastertype`, `mode` (F/C), `roastingnotes`, `cuppingnotes`, `flavors`/`flavorlabels`, `heavyFC`, `lowFC`, `oily`, `tipping`, `scorching`, and the Roast Properties
ambient fields `ambientTemp` -> `ambient_temp`, `ambient_humidity` (0 when left
blank). The roaster sits outdoors until the weather turns cold, then in a
garage; ambient is carried into `metrics`, the summary box (`Ambient: 69F`),
the LLM facts, and prior-roast lines, because on the fixed time-based
schedule a cooler day delivers heat more slowly (DRY and FC land later:
FC drifted 9:16 on 2026-07-31 -> ~11:00 on 2026-09-13 at 69F). Enter it in
Artisan's Roast Properties so `scan --force` keeps it.

## find-coffee Integration

find-coffee (`~/CodeProjects/find-coffee`) owns everything about Sweet
Maria's: the catalog, stock, purchases, and similarity. This repo reads it
and never scrapes the catalog itself.

- API: `GET /api/purchased_coffees?name=<search>` — case-insensitive LIKE match
- Returns: cupping_notes, 12 flavor scores (floral, berry, citrus, honey, sugar, caramel, fruit, cocoa, nut, rustic, spice, body), 10 cupping chart scores (dry_fragrance, wet_aroma, brightness, flavor, body, finish, sweetness, clean_cup, complexity, uniformity), and the spec fields (origin, region, process, drying_method, arrival_date, cultivar, grade, appearance, roast_recommendation, farm_notes, ...)
- Also available, not yet called from here: `GET /api/similar?name=<bean>&n=5` (in-stock matches for a purchase, even a sold-out one: notes + flavor chart + specs, with reasons) and `GET /api/coffees?name=&in_stock=1` (catalog records with specs). From a terminal: `run_find-coffee -m find_coffee.cli similar "<bean>" --refresh` when a bean runs out
- find-coffee's catalog refresh (`scrape`, `similar --refresh`) reads Sweet Maria's with the Chrome installed on the dev machine, headless and undisguised, because the site answers plain script requests with HTTP 429 (since late 2026). Nothing in this repo triggers a refresh: `coffee_lookup.py` only reads the stored records through the API. The find-coffee website has a top menu with Search and Purchases; the Purchases page lists what was bought, each lot's stock today, and in-stock matches per bean. Details: find-coffee's own CLAUDE.md
- `coffee_lookup.py` checks if find-coffee is running, starts it via `FIND_COFFEE_WRAPPER` if not (on the port parsed from `FIND_COFFEE_URL`, default 5000), queries, then kills the process (only if we started it)
- Fallback search: if no results, retries with first 2 words of the bean name (`coffee_lookup.py`)
- Env vars (all required for bean lookup to work, no defaults):
  - `FIND_COFFEE_URL` — API base URL (e.g., `http://localhost:5000`)
  - `FIND_COFFEE_WRAPPER` — path to wrapper script that starts the server
- If either env var is missing, bean lookup is silently skipped

## Full Roasting Pipeline

This project is the analysis endpoint for a multi-machine pipeline. Three
paths carry data from the roaster laptop to this dev machine: Artisan roast
logs (always), the ear's crack sidecars + WAVs (live since Sept 2026), and the
visual sentinels' JSON (retired — the GoPro/R1 code paths still work, but
outdoor lighting made the scoring unreliable and nothing runs them now; the
ear owns Artisan's WebSocket port 8765).

### Pipeline overview

```
ROASTER MACHINE                              DEV MACHINE
─────────────────                            ───────────────
Artisan (.alog)                              coffee-roasting/roast-logs/
  │                                              ↑
  ├─ inotifywait ──→ artisan-sync.sh ──rsync─────┘
  │  (log-sync/, systemd user service)
  │
  └─ button events (ON/CHARGE/DRY/FCs/DROP/OFF)
       │ ws://127.0.0.1:8765
       ▼
Ear (~/CodeProjects/ear, run_ear)            coffee-roasting/ear/captures/
  mic → click detector → crack_*.json + .wav     ↑
  └─ rsync at DROP / OFF ──────────────────────┘
     OFF: reads newest .alog → roastUUID        crack_loader.py matches by UUID,
                                                else date/closest HH:MM
                                                → metrics["fc_audio"]

(retired) Sentinel JSON ── rsync ──→ gopro/captures/ or r1-eye/captures/
                                     sentinel_loader.py via SENTINEL_CAPTURES_DIRS
```

### Component 1: Artisan log sync (`log-sync/`)

Runs on the **roaster machine** as a systemd user service. Watches for new/modified `.alog` and `.png` files and rsyncs them to the dev machine.

| File | Role |
|------|------|
| `artisan-sync-watch.sh` | inotifywait loop on `LOCAL_PATH`, triggers sync on `.alog`/`.png` changes (2s debounce) |
| `artisan-sync.sh` | rsync `.alog` + `.png` files to `REMOTE_USER@REMOTE_HOST:REMOTE_PATH` |
| `artisan-sync.conf.example` | Config template — copy to `artisan-sync.conf` and fill in SSH details |
| `artisan-sync.service` | systemd user unit to run the watcher |

Config vars (in `artisan-sync.conf`):
- `REMOTE_USER`, `REMOTE_HOST` — SSH target (dev machine)
- `REMOTE_PATH` — destination directory (e.g., `/path/to/coffee-roasting/roast-logs`)
- `LOCAL_PATH` — Artisan's save directory on the roaster
- `FILE_PATTERN` — `*.alog *.png`

### Component 2: Sentinel visual capture (external projects — retired)

Two interchangeable camera systems produce identical sentinel JSON files during roasting. Both ran on the **roaster machine** alongside Artisan; neither is used now (see above), and they must not run while the ear is up (same port).

| Project | Device | Capture method | Repo |
|---------|--------|---------------|------|
| [gopro](https://github.com/frogmoses/gopro) | GoPro Hero 13 | USB-C SDK HTTP commands | `~/CodeProjects/gopro` |
| [r1-eye](https://github.com/frogmoses/r1-eye) | Rabbit R1 (jailbroken) | ADB camera shutter | `~/CodeProjects/r1-eye` |

Both sentinels:
1. Run a WebSocket server (port 8765) that Artisan connects to as a client
2. Receive roast events (CHARGE, DRY, FCs, DROP, OFF, etc.) from Artisan button actions
3. Capture images at phase-adaptive intervals (drying: 30s, maillard: 20s, development: 10s)
4. Send each image to Claude Vision API for color/development scoring
5. On OFF event: read the newest `.alog` from `ARTISAN_SAVE_DIR` (default `~/coffee-roasts`) to extract `roastUUID` and `roastbatchnr` for deterministic linking
6. Save session data to `captures/sentinel_YYYY-MM-DD_HHMM.json`

**Artisan OFF button config**: Must have a WebSocket Command action: `send({"event": "OFF"})`. This triggers `.alog` linking — without it, sentinel falls back to date/time matching.

### Component 3: Sentinel log push to dev machine

Each sentinel has a `_push_log()` method that rsyncs the JSON file to the dev machine after DROP (or on Ctrl+C). This is best-effort — a failed push is non-fatal.

| Project | Env var | Example value |
|---------|---------|---------------|
| gopro | `SENTINEL_RSYNC_DEST` | `user@devmachine:~/CodeProjects/gopro/captures/` |
| r1-eye | `R1_PUSH_ADDRESS` | `user@devmachine:~/CodeProjects/r1-eye/captures/` |

r1-eye also has a manual fallback: `sync_captures.sh` pulls sentinel JSON/PNG files from the roaster via rsync (requires SSH alias "roaster" in `~/.ssh/config`).

### Component 4: Sentinel loader (`sentinel_loader.py`)

Reads sentinel JSON files from the dev machine and matches them to roast logs for analysis.

**Env var:** `SENTINEL_CAPTURES_DIRS` — colon-separated paths to sentinel capture directories on this machine. If unset, visual data is silently skipped.

Example: `SENTINEL_CAPTURES_DIRS=/home/brian/CodeProjects/gopro/captures:/home/brian/CodeProjects/r1-eye/captures`

### Sentinel JSON schema

Both projects produce identical JSON:

```json
{
  "session_id": "2026-02-28_1518",
  "bean_name": "Ethiopia Yirgacheffe",
  "roast_uuid": "d97e026e9c814453b8290999e3138e69",
  "batch_nr": 8,
  "artisan_events": {"charge": 0.0, "dry": 270.5, "fcs": 450.2, "drop": 570.8, "off": 580.0},
  "observations": [
    {
      "elapsed_seconds": 1.5,
      "phase": "drying",
      "type": "vision",
      "image_file": "captures/sentinel_20260228_151800.jpg",
      "color_assessment": "Pale green, raw unroasted beans",
      "development_score": 1,
      "uniformity": "Consistent color across all visible beans"
    }
  ]
}
```

`roast_uuid` and `batch_nr` are populated when the OFF event is received (Artisan saves the `.alog` on OFF, sentinel reads it). Empty/zero if OFF was not configured or not pressed.

Development score scale (1-10): green → pale yellow → tan → cinnamon → city → full city → dark → Vienna → French → Italian.

Sentinel JSON files are parsed once and cached by path+mtime (`_sentinel_cache`), since UUID matching scans every file per roast. `detect_plateau(trajectory, min_run=3)` is the shared stall detector used by `_visual_summary()` (display); the analysis-side visual reasoning now lives in the LLM prompt (visual trajectory + uniformity are passed via `llm_recommender._visual_block()`).

### Session matching logic (`sentinel_loader.match_session_to_roast`)

Shared by the sentinel loader and `crack_loader.py`; both session kinds name
files `<prefix>YYYY-MM-DD_HHMM.json` (`find_session_logs(dirs, prefix)`,
`load_json_cached(path)` with an mtime cache):

1. **UUID match (deterministic)**: if the `.alog` has a `roastUUID`, scan all session JSONs for a matching `roast_uuid` field — an exact 1:1 link
2. **Date match (fallback)**: `session_id[:10]` vs the `.alog` `roastisodate`
3. **Time tiebreak**: multiple matches on the same date → closest HH:MM wins (`roast_time[:5]`, since `.alog` times carry seconds)
4. **Last resort**: latest session on that date
5. If both gopro and r1-eye sessions exist for the same roast, whichever matches first wins — no merging

`match_sentinel_to_roast()` and `match_crack_to_roast()` are thin wrappers over this.

### Visual metrics added to analysis

| Metric | Source | Description |
|--------|--------|-------------|
| `visual_source` | `_infer_source_label()` | "GoPro", "r1-eye", or "Sentinel" (from file path) |
| `visual_development_scores` | `extract_visual_data()` | List of `{elapsed, score, phase, bt, et}` trajectory points |
| `visual_final_score` | Last non-zero `development_score` | 1-10 scale |
| `visual_uniformity` | `_classify_uniformity()` | excellent, good, moderate, poor, unknown |
| `visual_score_count` | Count of scored captures | Number of trajectory points |
| `visual_final_color` | Last observation's `color_assessment` | Text description |

Trajectory points are enriched with BT/ET from the `.alog` by `enrich_trajectory_with_temps()`. These temperatures are passed into the LLM prompt (`_visual_block()`) so visual advice has actionable BT context.

### Visual reasoning

Visual development is fed to the LLM recommender as part of the prompt
(`llm_recommender._visual_block()`): final score, uniformity, final color, and
the BT-enriched score trajectory. The model decides what (if anything) to
recommend from it — e.g. a score plateau (stall), a rapid score jump (too
aggressive), poor uniformity (drum/charge), or a high score with short
development (surface scorching). There is no separate template trigger function
anymore. `detect_plateau()` is still used display-side by `_visual_summary()`.

### Visual display features

- Timeline grouped by phase (Drying/Maillard/Development) instead of flat list
- Source label inferred from path ("GoPro" or "r1-eye") instead of hardcoded
- One-line interpretive summary via `_visual_summary()`: "Steady progression 2→8", "Stalled at 5 during maillard", "Rapid jump to 8 at 5:30"

## History File

`roast_history.json` (gitignored) — keyed by roast ID. Each entry contains:
- `roast_id`, `title`, `roast_date`, `batch_nr`
- `metrics` dict (all extracted metrics)
- `recommendations` list (LLM-generated recs; empty if the LLM was unavailable)
- `next_roast` list (2-4 LLM-generated action strings)
- `llm_status` string (`"ok"` or the reason recs were skipped)
- `bean_profile` dict or null
- `cupping_notes`, `roasting_notes`
- `cupping_intake` dict (only when entered via `cupping --intake`/`--intake-json`; preserved across `--force`)
- `warnings` list (data-quality warnings from `validate_metrics()`)
- `metrics["fc_check"]` (curve-detected FC vs mark) and `metrics["fc_audio"]` (ear verdict; only when a sidecar matched)
- `metrics["ambient_temp"]`, `metrics["ambient_humidity"]` (Artisan Roast Properties; 0 = not entered)
- `source_file` (path to .alog)
- `control_timeline` (`roast_narrative.build_control_timeline()` output, persisted so planners need not re-parse)
- `profile_ref` `{slug, version}` and `execution` (`roast_schedule.compare_execution()`), only when the roast ran on an exported profile version

Loaded/saved by `load_history()`/`save_history()` in `analyze.py`.

## Coding Conventions

- No Python typing (per workspace CLAUDE.md) — the LLM structured-output schema
  uses a raw JSON Schema dict (`_OUTPUT_SCHEMA`), not Pydantic, to stay typing-free
- Always provide comments
- Use `uv` for package management (`uv add`, not pip)
- Secrets via `run_roast-analyzer` wrapper, never in code. `ANTHROPIC_API_KEY`
  (for the LLM recommender) and the find-coffee vars are injected by the wrapper
  and read only via the environment — the Anthropic SDK reads the key itself; no
  `.env` loading. See `.env.example`.
- Run tests with `uv run pytest tests/` — pure-function tests over synthetic
  roast curves; no network or real roast-logs needed. The scan/CLI tests stub
  `roast_analysis.generate_llm_recommendations` so they never call the API.
  `uv sync --extra ear` installs numpy/sounddevice so the ear detector tests
  run (they `importorskip` numpy otherwise). The analyzer itself stays
  numpy-free; only `ear/` uses numpy.
- Never give a non-secret settings file the dot-env extension (the ear's
  settings file is `ear.conf` for this reason): the secrets hook blocks any
  shell command whose text contains that extension, file names included.
