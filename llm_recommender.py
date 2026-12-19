"""LLM-backed recommendation engine for coffee roast analysis.

Hands Claude the full picture of a roast — extracted metrics, RoR diagnostics,
the move-by-move control timeline (heater/fan changes the operator actually
made), the bean's intended flavor profile, the roaster's own cupping notes,
and visual development data — plus a reference for the specific machine, and
asks for advice tied to concrete dial moves.

There are NO numeric target bands. The roaster hasn't dialed in this bean yet,
so any fixed "target curve" would be an unvalidated guess. Instead the model
reasons from (1) the bean's intended flavor vs how it actually cupped and
(2) bean-agnostic roasting theory (RoR shape, phase balance, crash/flick,
deceleration). Targets become meaningful only once the roaster has a roast
they love — then that roast's curve is the reference, not a theory band.

The call runs once per roast at scan time and the result is cached in
roast_history.json. If the API key or network is unavailable, this returns
(None, status) and the scan still saves the metrics — just no recommendations.

Security: the Anthropic client reads ANTHROPIC_API_KEY from the environment
(injected by the run_roast-analyzer wrapper). No .env loading, no key in code.
"""

import json

from roast_metrics import _fmt_time, build_curve_series
from roast_narrative import build_control_timeline, format_narrative
from hottop_reference import HOTTOP_CONTROLS
from cupping_intake import INTAKE_LEGEND
from bean_dossier import dossier_block
from llm_client import structured_call, MODEL  # noqa: F401 (MODEL re-exported)

# Structured-output schema: the same rec shape the display layer already
# expects ({priority, category, text, full_text?}) plus next_roast actions,
# so nothing downstream changes.
_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "recommendations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "priority": {"type": "integer", "enum": [1, 2, 3]},
                    "category": {"type": "string"},
                    "text": {"type": "string"},
                    "full_text": {"type": "string"},
                },
                "required": ["priority", "category", "text"],
                "additionalProperties": False,
            },
        },
        "next_roast": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
    "required": ["recommendations", "next_roast"],
    "additionalProperties": False,
}

# Built by concatenation (not %-formatting) because the prompt and the Hottop
# reference both contain literal "%" signs (heater %, fan %).
_SYSTEM_PROMPT = (
    """\
You are an expert coffee-roasting coach for a home roaster running a Hottop \
KN-8828B-2K+ in manual mode with Artisan. You are reviewing one roast.

IMPORTANT: there are no fixed numeric targets here. The roaster has not yet \
dialed in this bean, so any "target curve" with specific phase percentages, \
times, or drop temperatures would be an unvalidated guess — do NOT judge the \
roast against invented numeric bands, and do not present any number as a \
target the roast should have hit. Judge it two ways instead:

1. FLAVOR: compare the bean's intended flavor profile against how it actually \
cupped (the roaster's own cupping notes, when present). If it cupped flat, \
ashy, grassy, baked, sour, etc., work backward to the roast mechanics that \
cause that fault. If there are no cupping notes yet, say what to taste for.

2. THEORY (bean-agnostic, reliable regardless of target): a smoothly declining \
rate of rise; an ever-decelerating bean temp through Maillard (Rao's rule — a \
rising RoR means heat went in too late); no crash or flick into/after first \
crack; a sensible balance between drying, Maillard, and development; and the \
fact that drop temp and weight loss are OUTCOMES of development time, not dials.

Tie every recommendation to the actual control moves the roaster made (you are \
given the heater/fan timeline) and to this machine's levers — heater %, fan %, \
and the timing of cuts relative to bean temperature (BT) and first crack (FC). \
Name the dial and the moment ("ease the heater to ~80% by 250F BT", "make one \
cut around 340F and hold it through FC"). Do not say "charge hotter" if the \
timeline shows the heater was already maxed — use the airflow and timing levers.

You may reference a metric's value as a fact ("development ran 2:30, ~20% of \
the roast") and reason about whether that serves the bean's flavor — but frame \
it as roasting judgment, not conformance to a number.

When a DESIGNED PROFILE block is present, the heater/fan moves were executed \
by Artisan alarms from a schedule the profile designer wrote (the operator \
only charged and, unless told otherwise, marked first crack). Judge two \
things there: did the machine execute the design (moves on time, at the \
expected BT, development as planned), and did the design's predictions (FC \
time and BT, drop BT) and its flavor hypothesis hold. Blame the design, not \
the operator, for a move that fired as written; blame the recording or the \
FCs mark for a drop timer that ran from a wrong mark. Phrase next-roast \
actions as changes to the schedule (a cut earlier by N F, dev +/- N s).

You are given a downsampled BT/RoR series for the roast. The RoR diagnostic \
flags (crash/flick/rising) are machine-tuned heuristics — check them against \
the curve itself, and trust the curve when they disagree.

fc_mark_check (when present) locates first crack from the BT curve itself — \
the steam-release RoR crash — and gives its offset from the operator's FCs \
mark. This bean cracks quietly and the operator marks by ear, so a large \
offset (mark_suspect) means the development time and everything timed from \
FC are uncertain by about that much; say so, and prefer advice that doesn't \
hinge on a precise FC. A consistent offset across previous roasts is worth \
naming: it says the operator marks systematically early or late.

fc_audio_check (when present) is a microphone crack detector's first-crack \
onset, with its offset from the operator's mark. When audio and the curve \
crash agree within ~15s, treat that as the true FC and the operator's mark as \
off by the offset; when they disagree, trust audio for the onset and the curve \
for the thermal effect, and say FC timing is uncertain. Prefer audio over the \
by-ear mark on this quiet bean. "Not declared" with few cracks after arming \
means the microphone missed it (placement/gain), not that FC never happened. \
"Rule re-run offline" means the ear had no live roast clock (it started after \
CHARGE) and the verdict was rebuilt from the recording afterwards — it is as \
trustworthy as a live one.

ambient_temp (F, when recorded) is the air temperature where the roaster sat: \
outdoors until the weather turns cold, then a garage. The operator runs a \
fixed time-based heater schedule, and on a cooler day the same moves deliver \
heat more slowly — DRY and FC land later at the same clock times. Compare \
roasts across dates with that in mind, and say when a shift in FC time looks \
like weather rather than technique.

If DATA QUALITY WARNINGS are listed, treat the affected metrics as unreliable: \
skip or hedge advice that depends on them, and if the problem blocks analysis \
(e.g. CHARGE or FC never marked), make fixing the recording the top action.

If PREVIOUS ROASTS of this bean are shown, use them: note whether the roaster \
applied the earlier next-roast advice, whether the change moved the roast in \
the intended direction (especially in the cup), and build on that history \
rather than repeating generic advice. The roast-to-roast deltas are the real \
dial-in signal.

If LATER BATCHES FROM THE SAME SESSION are shown, this roast was one batch of \
a set roasted the same day to be tasted side by side (a contrast set: one \
lever varied, such as development time or a heater cut). Their cups answer \
questions this roast raises. Judge this batch as part of the set: never \
advise a change a later batch already tried and the operator tasted as worse \
or too far (e.g. a longer development that cupped roasty), and say which \
batch of the set the cups favor. They come after this roast, so their \
metrics are not dial-in history and nothing was advised before them.

"""
    + HOTTOP_CONTROLS
    + "\n"
    + INTAKE_LEGEND
    + """
Output rules:
- recommendations: ordered most important first. priority 1 = fix this first, \
2 = worth improving, 3 = informational. category is a short label like \
"Heat Control", "Phase Timing", "RoR Control", "Temperature", "Bean Profile", \
"Flavor Goal", "Visual Dev". text is 1-3 sentences. For flavor advice that \
references long professional cupping notes, put a 2-sentence version in text and \
the full version in full_text.
- next_roast: 2-4 short imperative action items for the next roast, each a \
single concrete change. Deduplicate — don't repeat the same fix two ways.
- If nothing meaningful stands out (the curve looks clean and there's no flavor \
fault to chase), return few or no recommendations rather than inventing problems.
"""
)


def _curated_metrics(metrics):
    """Pull the metrics worth handing to the model into a compact dict.

    Avoids dumping the whole metrics dict (visual trajectories, etc.) so the
    prompt stays focused on the numbers that drive roast advice.
    """
    keys = [
        "charge_bt", "charge_et", "tp_bt", "tp_time",
        "dry_phase_pct", "mid_phase_pct", "dev_phase_pct",
        "dry_phase_time", "mid_phase_time", "dev_phase_time", "total_time",
        "fc_bt", "fc_time", "drop_bt", "drop_time",
        "ror_at_fc", "dry_phase_ror", "mid_phase_ror", "dev_phase_ror",
        "heat_adjustments", "weight_in", "weight_out", "weight_loss_pct",
        "ambient_temp", "ambient_humidity",
    ]
    out = {k: metrics.get(k) for k in keys if metrics.get(k) not in (None, 0)}
    # heat_adjustments is the one metric where 0 is a meaningful fact (zero
    # heater moves the whole roast), not "unrecorded" — keep it explicitly.
    if "heat_adjustments" in metrics:
        out["heat_adjustments"] = metrics["heat_adjustments"]
    fc_check = metrics.get("fc_check")
    if fc_check:
        out["fc_mark_check"] = {k: fc_check.get(k) for k in (
            "detected_time", "detected_bt", "offset", "mark_suspect", "details",
        ) if fc_check.get(k) is not None}
    fc_audio = metrics.get("fc_audio")
    if fc_audio:
        out["fc_audio_check"] = {k: fc_audio.get(k) for k in (
            "detected_time", "detected_bt", "offset", "mark_suspect",
            "crack_count", "cracks_after_arm", "peak_cpm", "details",
        ) if fc_audio.get(k) is not None}
    ror = metrics.get("ror_smoothness", {})
    if ror:
        out["ror_diagnostics"] = {
            k: ror.get(k) for k in (
                "severity", "oscillations", "heat_correlation",
                "fc_crash", "fc_flick", "crash_min_ror",
                "ror_rising", "ror_rise", "details",
            ) if ror.get(k) is not None
        }
    return out


def _bean_block(bean_profile):
    """Render bean context: a dossier when the bean has one, else the
    find-coffee profile (same renderer, so the roast range and the full
    flavor vector reach the model either way)."""
    return dossier_block(bean_profile)


def _execution_block(execution, profile_ref=None):
    """Render the designed-vs-executed comparison for a profile-driven roast."""
    if not execution:
        return ""
    lines = []
    if profile_ref:
        lines.append(f"Profile: {profile_ref.get('slug')} v{profile_ref.get('version')}")
    for r in execution.get("moves", []):
        name = f"{r['action']} {r['value']}%"
        planned = _fmt_time(r.get("expected_s")) if r.get("expected_s") is not None else "?"
        if r.get("expected_bt") is not None:
            planned += f" / {r['expected_bt']:.0f}F"
        if r.get("missed"):
            lines.append(f"- {name}: planned {planned}, NOT executed")
            continue
        ran = _fmt_time(r.get("executed_s")) if r.get("executed_s") is not None else "?"
        if r.get("executed_bt") is not None:
            ran += f" / {r['executed_bt']:.0f}F"
        delta = []
        if r.get("delta_s") is not None:
            delta.append(f"{r['delta_s']:+d}s")
        if r.get("delta_f") is not None:
            delta.append(f"{r['delta_f']:+d}F")
        lines.append(f"- {name}: planned {planned}, ran {ran} ({', '.join(delta) or 'on plan'})")
    for x in execution.get("extra", []):
        lines.append(f"- unplanned {x['action']} {x['value']}% at {_fmt_time(x['at_s'])}")
    d = execution.get("dev", {})
    dr = execution.get("drop", {})
    if dr.get("trigger") == "bt":
        # The drop fired on bean temperature, so the temperature is what
        # was designed and the development seconds are an outcome
        how = "on the clock backstop, short of the temperature" if dr.get("at_backstop") else "on temperature"
        lines.append(f"- drop: designed at BT {dr['designed_bt']:.0f}F"
                     + (f" (clock backstop CHARGE + {_fmt_time(dr['backstop_s'])})" if dr.get("backstop_s") else "")
                     + f", actual {dr.get('actual_bt')}F"
                     + (f" at {_fmt_time(dr['actual_s'])}" if dr.get("actual_s") else "")
                     + f" ({how})")
        lines.append(f"- development: {d.get('actual_s') or '?'}s (about {d.get('designed_s')}s expected; "
                     "an outcome here, not a setting)")
        lines.append("- NOTE: this profile drops on bean temperature, not on a timer from the FCs mark. "
                     "Advise endpoint changes as a drop BT (a few degrees), and pace changes as heater "
                     "moves; do not advise a development time in seconds.")
    elif d.get("designed_s") is not None:
        lines.append(f"- development: designed {d['designed_s']}s, actual {d.get('actual_s') or '?'}s")
    f = execution.get("fc", {})
    if f.get("predicted_s"):
        lines.append(f"- first crack: predicted {_fmt_time(f['predicted_s'])} @ {f.get('predicted_bt')}F, "
                     f"actual {_fmt_time(f.get('actual_s') or 0)} @ {f.get('actual_bt')}F")
    if dr.get("predicted_bt") and dr.get("trigger") != "bt":
        lines.append(f"- drop: predicted {dr['predicted_bt']}F, actual {dr.get('actual_bt')}F")
    return "\n".join(lines)


def _visual_block(metrics):
    """Render sentinel visual development context, if present."""
    traj = metrics.get("visual_development_scores")
    if not traj:
        return ""
    final = metrics.get("visual_final_score")
    uniformity = metrics.get("visual_uniformity", "unknown")
    color = metrics.get("visual_final_color", "")
    points = "; ".join(
        f"{_fmt_time(p.get('elapsed', 0))} score {p.get('score')}"
        + (f" BT {p['bt']}F" if p.get("bt") else "")
        for p in traj
    )
    return (
        f"Visual development (camera): final score {final}/10, "
        f"uniformity {uniformity}, final color \"{color}\".\n"
        f"Trajectory: {points}"
    )


def _curve_block(data):
    """Render the downsampled BT/RoR series as prompt text lines."""
    rows = build_curve_series(data)
    if not rows:
        return ""
    lines = []
    for r in rows:
        ror = f"RoR {r['ror']:5.1f}" if r["ror"] is not None else "RoR    --"
        marker = f"   [{r['marker']}]" if r["marker"] else ""
        lines.append(f"{_fmt_time(r['time']):>5}  BT {r['bt']:6.1f}F  {ror}{marker}")
    return "\n".join(lines)


def _observations_block(data):
    """Operator-marked physical flags and roasting notes from Artisan."""
    parts = []
    flags = [label for key, label in (
        ("heavy_fc", "heavy first crack"),
        ("low_fc", "quiet/low first crack"),
        ("oily", "oily surface"),
        ("tipping", "tipping"),
        ("scorching", "scorching"),
    ) if data.get(key)]
    if flags:
        parts.append("Operator-marked observations: " + ", ".join(flags))
    notes = data.get("roasting_notes", "")
    if notes:
        parts.append(f"Roasting notes (operator's intent/plan for this roast): {notes}")
    return "\n".join(parts)


def _prior_block(prior_roasts, advice=True):
    """Render earlier roasts of the same bean: facts, prior advice, and how
    each cupped — the dial-in history the model should build on. With
    `advice=False` (later batches of the session) the advice given after
    each is left out: it was written knowing this roast, not before it."""
    if not prior_roasts:
        return ""
    lines = []
    for p in prior_roasts:
        m = p.get("metrics", {})
        facts = []
        if m.get("total_time"):
            facts.append(f"total {_fmt_time(m['total_time'])}")
        if m.get("fc_time"):
            fc = f"FC {_fmt_time(m['fc_time'])}"
            if m.get("fc_bt"):
                fc += f" @ {m['fc_bt']:g}F"
            facts.append(fc)
        if m.get("dev_phase_time"):
            dev = f"dev {_fmt_time(m['dev_phase_time'])}"
            if m.get("dev_phase_pct"):
                dev += f" ({m['dev_phase_pct']:g}%)"
            facts.append(dev)
        if m.get("drop_bt"):
            facts.append(f"drop {m['drop_bt']:g}F")
        if m.get("weight_loss_pct"):
            facts.append(f"{m['weight_loss_pct']:g}% loss")
        if m.get("heat_adjustments") is not None:
            facts.append(f"{m['heat_adjustments']} heater moves")
        if m.get("ambient_temp"):
            facts.append(f"ambient {m['ambient_temp']:g}F")
        ror_bits = [b for b, flag in (
            (p.get("ror_severity", ""), True),
            ("FC crash", p.get("fc_crash")),
            ("FC flick", p.get("fc_flick")),
            ("rising Maillard RoR", p.get("ror_rising")),
        ) if flag and b]
        if ror_bits:
            facts.append("RoR " + ", ".join(ror_bits))
        if p.get("fc_offset") is not None:
            facts.append(f"curve FC {p['fc_offset']:+d}s vs mark")
        if p.get("fc_audio_offset") is not None:
            facts.append(f"audio FC {p['fc_audio_offset']:+d}s vs mark")
        header = f"Batch {p.get('batch_nr', '?')} ({p.get('roast_date', 'unknown date')})"
        if p.get("variant"):
            header += f", ran session batch {p['variant'].get('batch')} ({p['variant'].get('label')})"
        lines.append(f"{header}: {', '.join(facts) if facts else 'no metrics recorded'}")
        given = p.get("next_roast") or []
        if given and advice:
            lines.append(f"  Advised after that roast: {'; '.join(given)}")
        notes = p.get("cupping_notes", "")
        lines.append(f"  Cupped: \"{notes}\"" if notes else "  Cupped: (no notes)")
    return "\n".join(lines)


def _build_user_content(metrics, data, bean_profile, narrative_text,
                        cupping_notes="", warnings=None, prior_roasts=None,
                        execution=None, profile_ref=None, flavor_hypothesis="",
                        later_roasts=None):
    """Assemble the full analysis prompt body."""
    sections = []
    if warnings:
        sections += [
            "DATA QUALITY WARNINGS (recording problems — hedge advice that depends on these):",
            "\n".join(f"- {w}" for w in warnings),
            "",
        ]
    sections += [
        "KEY METRICS (facts of this roast — not compared to any target band):",
        json.dumps(_curated_metrics(metrics), indent=2, default=str),
    ]
    curve = _curve_block(data)
    if curve:
        sections += [
            "",
            "BT/RoR CURVE (downsampled ~30s, BT lightly smoothed, RoR in F/min):",
            curve,
        ]
    sections += [
        "",
        "CONTROL TIMELINE (the moves the roaster actually made, CHARGE->DROP):",
        narrative_text,
        "",
        "BEAN PROFILE (what this bean is supposed to taste like):",
        _bean_block(bean_profile),
    ]
    designed = _execution_block(execution, profile_ref)
    if designed:
        sections += ["", "DESIGNED PROFILE vs EXECUTION (Artisan alarms ran the moves):", designed]
        if flavor_hypothesis:
            sections += ["  The design's flavor hypothesis: " + flavor_hypothesis]
    observations = _observations_block(data)
    if observations:
        sections += ["", "OPERATOR OBSERVATIONS:", observations]
    visual = _visual_block(metrics)
    if visual:
        sections += ["", "VISUAL DEVELOPMENT:", visual]
    prior = _prior_block(prior_roasts)
    if prior:
        sections += ["", "PREVIOUS ROASTS OF THIS BEAN (oldest first):", prior]
    later = _prior_block(later_roasts, advice=False)
    if later:
        sections += ["", "LATER BATCHES FROM THE SAME SESSION (same bean, same day, roasted after this one):", later]
    if cupping_notes:
        sections += ["", "ROASTER'S OWN CUPPING NOTES (this roast):", cupping_notes]
    sections += [
        "",
        "Analyze this roast and return recommendations and next-roast actions.",
    ]
    return "\n".join(sections)


def generate_llm_recommendations(metrics, data, bean_profile=None,
                                 cupping_notes=None, warnings=None,
                                 prior_roasts=None, execution=None,
                                 profile_ref=None, flavor_hypothesis="",
                                 later_roasts=None):
    """Generate recommendations + next-roast actions via Claude.

    Args:
        metrics: Dict from extract_metrics() (visual fields merged if present).
        data: Extracted roast data — used to reconstruct the control timeline,
            the BT/RoR curve, and the operator's Artisan-recorded notes/flags.
        bean_profile: Optional bean profile dict.
        cupping_notes: Optional override for the roaster's cupping notes —
            notes added via the `cupping` command live in history, not the
            .alog, and take precedence when provided.
        warnings: Optional list of data-quality warnings from validate_metrics().
        prior_roasts: Optional list of compact prior-roast dicts (same bean)
            from roast_analysis.select_prior_roasts().
        later_roasts: Optional later batches of the same session (same bean,
            same day) from roast_analysis.select_later_roasts().
        execution: Optional roast_schedule.compare_execution() result when
            the roast ran on a designed profile; profile_ref names the
            version and flavor_hypothesis is what the design expected.

    Returns:
        (result, status) where result is
        {"recommendations": [...], "next_roast": [...]} on success, or None on
        failure; status is a short human-readable string for the scan log.
    """
    timeline = build_control_timeline(data)
    narrative_text = format_narrative(timeline)
    user_content = _build_user_content(
        metrics, data, bean_profile, narrative_text,
        cupping_notes=cupping_notes or data.get("cupping_notes", ""),
        warnings=warnings,
        prior_roasts=prior_roasts,
        execution=execution, profile_ref=profile_ref,
        flavor_hypothesis=flavor_hypothesis,
        later_roasts=later_roasts,
    )
    result, status = structured_call(_SYSTEM_PROMPT, user_content, _OUTPUT_SCHEMA,
                                     task="to analyze this roast")
    if not result:
        return None, status
    result.setdefault("recommendations", [])
    result.setdefault("next_roast", [])
    return result, "ok"
