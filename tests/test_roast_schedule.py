"""Schedule shape, validator, timeline conversion, execution comparison."""

import copy
import json

import pytest

import roast_schedule as rs


def _curve():
    """A hot-charge curve: 300F falling to a 172F turning point at 90 s,
    then rising ~0.34 F/s to ~366F at 660 s."""
    rows = [{"time": 0, "bt": 300.0}, {"time": 30, "bt": 220.0},
            {"time": 60, "bt": 180.0}, {"time": 90, "bt": 172.0}]
    for t in range(120, 721, 30):
        rows.append({"time": t, "bt": round(172.0 + (t - 90) * 0.34, 1)})
    return rows


def _envelope():
    return {
        "median_curve": _curve(), "tp_time": 90.0, "tp_bt": 172.0, "dry_time": 380.0,
        "fc_stats": {"count": 4, "fc_time_mean": 650.0, "fc_time_sd": 20.0,
                     "fc_time_min": 620.0, "fc_time_max": 680.0, "fc_bt_mean": 362.0,
                     "post_fc_rise": 8.0, "post_fc_rise_measured": True},
        "borrowed_from": None,
    }


def _schedule(dev=150):
    """The roaster's real staircase as a schedule."""
    return rs.new_schedule(
        charge={"bt": 300, "heater": 100, "fan": 0},
        moves=[
            {"id": "fan10", "trigger": {"after": "CHARGE", "seconds": 15}, "action": "fan", "value": 10},
            {"id": "fan20", "trigger": {"after": "CHARGE", "seconds": 90}, "action": "fan", "value": 20},
            {"id": "h80", "trigger": {"bt": 262}, "action": "heater", "value": 80, "why": "first cut"},
            {"id": "h60", "trigger": {"bt": 303}, "action": "heater", "value": 60, "why": "into FC"},
        ],
        drop_s=dev,
    )


def _timeline():
    """A logged roast executing that staircase (with the 0:00 CHARGE row)."""
    return {
        "start_heater": 100, "start_fan": 0,
        "moves": [
            {"rel_time": 0.0, "bt": 300.0, "control": "Heater", "percentage": 100, "marker": "CHARGE"},
            {"rel_time": 13.0, "bt": 234.0, "control": "Fan", "percentage": 10, "marker": ""},
            {"rel_time": 89.0, "bt": 178.0, "control": "Fan", "percentage": 20, "marker": ""},
            {"rel_time": 267.0, "bt": 266.0, "control": "Heater", "percentage": 80, "marker": ""},
            {"rel_time": 387.0, "bt": 306.0, "control": "Heater", "percentage": 60, "marker": "DRY"},
        ],
        "phase_marks": {},
    }


def test_curve_helpers_round_trip():
    curve = _curve()
    t = rs.time_at_bt(curve, 262)
    assert 350 < t < 380
    assert abs(rs.bt_at_time(curve, t) - 262) < 0.5
    assert rs.time_at_bt(curve, 250) > 90          # never the descent
    assert rs.time_at_bt(curve, 500) is None
    assert rs.bt_at_time(curve, 0) == 300.0
    assert rs.tp_index(curve) == 3


def test_schedule_from_timeline_splits_by_tp_and_fc():
    tl = _timeline()
    tl["moves"].append({"rel_time": 700.0, "bt": 370.0, "control": "Fan", "percentage": 40, "marker": ""})
    sched = rs.schedule_from_timeline(tl, fc_time=650.0, envelope=_envelope(), dev_s=134)
    assert sched["charge"]["heater"] == 100 and sched["charge"]["fan"] == 0
    kinds = [rs.trigger_kind(m["trigger"]) for m in sched["moves"]]
    assert kinds == ["time", "time", "bt", "bt"]
    assert sched["moves"][0]["trigger"] == {"after": "CHARGE", "seconds": 13}
    assert sched["moves"][2]["trigger"] == {"bt": 266}
    assert sched["moves"][2]["expect"] == {"after": "CHARGE", "seconds": 267}
    assert sched["post_fc"] == [dict(sched["post_fc"][0], trigger={"after": "FCs", "seconds": 50})]
    assert sched["drop"] == {"after": "FCs", "seconds": 134}
    assert sched["predicted"]["fc_time_s"] == 650
    assert sched["predicted"]["drop_bt"] == round(362 + 8.0 * 134 / 60)


def test_validate_accepts_the_real_staircase_and_fills_expectations():
    res = rs.validate_schedule(_schedule(), _envelope())
    assert res["ok"], res["errors"]
    moves = res["schedule"]["moves"]
    assert moves[0]["expect"]["bt"] > 200                       # time move got a BT twin
    assert 350 < moves[2]["expect"]["seconds"] < 380            # BT move got a time twin
    assert res["schedule"]["guards"]["bt_ceiling"] == 398
    assert res["clamped"] == []


def test_validate_snaps_to_the_grid_and_records_it():
    sched = _schedule()
    sched["moves"][2]["value"] = 84
    res = rs.validate_schedule(sched, _envelope())
    assert res["ok"]
    assert res["schedule"]["moves"][2]["value"] == 80
    assert any("84 -> 80" in c for c in res["clamped"])


@pytest.mark.parametrize("mutate, needle", [
    (lambda s: s["moves"].append({"id": "h90", "trigger": {"bt": 340}, "action": "heater", "value": 90}), "rises"),
    (lambda s: s["moves"].insert(3, {"id": "h70", "trigger": {"bt": 265}, "action": "heater", "value": 70}), "one move, not two"),
    (lambda s: s["moves"][2].update(value=50), "more than 30"),
    (lambda s: s["moves"][1].update(value=70), "stalls"),
    (lambda s: s["drop"].update(seconds=200), "outside"),
    (lambda s: s["drop"].update(seconds=30), "outside"),
    (lambda s: s["moves"][1].update(trigger={"bt": 185}), "turning point"),
    (lambda s: s["moves"][3].update(trigger={"bt": 365}), "past first crack"),
    (lambda s: s["moves"][3].update(value=30), "keep at least"),
    (lambda s: s["moves"][2].update(action="drum"), "heater or fan"),
    (lambda s: s["post_fc"].append({"trigger": {"after": "FCs", "seconds": 10}, "action": "heater", "value": 70}), "rises after FC"),
    (lambda s: s["drop"].update(after="DRY"), "timed from FCs"),
])
def test_validate_rejects(mutate, needle):
    sched = _schedule()
    mutate(sched)
    res = rs.validate_schedule(sched, _envelope())
    assert not res["ok"]
    assert any(needle in e for e in res["errors"]), res["errors"]


def test_validate_projects_the_drop_against_the_ceiling():
    env = _envelope()
    env["fc_stats"]["post_fc_rise"] = 20.0        # 362 + 20*3 = 422F
    res = rs.validate_schedule(_schedule(dev=180), env)
    assert not res["ok"] and any("ceiling" in e for e in res["errors"])


def test_validate_warns_on_lone_10_percent_step_and_missing_curve():
    sched = _schedule()
    sched["moves"][2]["value"] = 90
    sched["moves"][3]["value"] = 80
    sched["moves"][3]["trigger"] = {"bt": 278}      # ~47 s after the 262F cut
    res = rs.validate_schedule(sched, _envelope())
    assert res["ok"] and any("single 10% heater step" in w for w in res["warnings"])
    assert any("act like one gradual cut" in w for w in res["warnings"])
    # warnings name moves the way the sheet does, never by their ids
    assert any(w.startswith("Heater 80% at 278F:") for w in res["warnings"])
    res2 = rs.validate_schedule(_schedule(), {})
    assert res2["ok"] and any("no measured roast curve" in w for w in res2["warnings"])


def test_revision_bounds_limit_change_count_and_size():
    base = _schedule()
    # one change inside the bound: fine
    sched = copy.deepcopy(base)
    sched["moves"][2]["trigger"] = {"bt": 275}
    res = rs.validate_schedule(sched, _envelope(), baseline=base)
    assert res["ok"], res["errors"]
    assert [c["kind"] for c in res["schedule"]["changes_from_baseline"]] == ["bt"]
    # one change outside it
    sched["moves"][2]["trigger"] = {"bt": 290}
    res = rs.validate_schedule(sched, _envelope(), baseline=base)
    assert any("bound" in e for e in res["errors"])
    # too many changes at once
    sched = copy.deepcopy(base)
    sched["moves"][0]["value"] = 20
    sched["moves"][1]["value"] = 30
    sched["moves"][2]["trigger"] = {"bt": 270}
    sched["drop"]["seconds"] = 160
    res = rs.validate_schedule(sched, _envelope(), baseline=base)
    assert any("at most 3" in e for e in res["errors"])


def test_diff_schedules_names_the_change_kinds():
    base = _schedule()
    new = copy.deepcopy(base)
    new["moves"].pop()                                  # removed a heater move
    new["moves"][0]["trigger"] = {"after": "CHARGE", "seconds": 30}
    new["drop"]["seconds"] = 120
    kinds = sorted(c["kind"] for c in rs.diff_schedules(new, base))
    assert kinds == ["dev", "removed", "seconds"]


def test_compare_execution_reports_deltas_missed_and_extra():
    sched = rs.validate_schedule(_schedule(), _envelope())["schedule"]
    tl = _timeline()
    tl["moves"].append({"rel_time": 500.0, "bt": 330.0, "control": "Fan", "percentage": 30, "marker": ""})
    tl["moves"] = [m for m in tl["moves"] if not (m["control"] == "Fan" and m["percentage"] == 20)]
    metrics = {"fc_time": 660.0, "fc_bt": 361.0, "drop_bt": 384.0, "dev_phase_time": 152.0}
    res = rs.compare_execution(sched, tl, metrics, _envelope())
    by_id = {r["id"]: r for r in res["moves"]}
    assert by_id["fan20"]["missed"] and res["missed"] == 1
    assert by_id["fan10"]["delta_s"] == -2
    assert by_id["h80"]["executed_bt"] == 266.0 and by_id["h80"]["delta_f"] == 4
    assert res["extra"] == [{"action": "fan", "value": 30, "at_s": 500.0, "bt": 330.0}]
    assert res["dev"]["delta_s"] == 2
    assert res["fc"]["actual_s"] == 660.0
    assert "3/4 moves executed" in res["summary"] and "1 unplanned" in res["summary"]


def test_schedule_rows_and_summary_render():
    sched = rs.validate_schedule(_schedule(), _envelope())["schedule"]
    rows = rs.schedule_rows(sched, _envelope())
    assert rows[0]["phase"] == "charge" and rows[-1]["phase"] == "drop"
    assert rows[3]["text"].startswith("Heater -> 80% at BT 262F")
    assert rows[-1]["when"] == "FC+2:30"
    assert rs.staircase_summary(sched) == "charge H100/F0 F10@0:15 F20@1:30 H80@262F H60@303F DROP@FC+150s"
    json.dumps(sched)                                       # JSON-clean


def _variant_profile():
    """A heater-move bracket: the control, its 60% cut moved later, and the
    control plus an extra 50% cut (one alarm set per batch)."""
    env = _envelope()
    control = rs.validate_schedule(_schedule(), env)["schedule"]
    later = copy.deepcopy(control)
    for mv in later["moves"]:
        if mv["id"] == "h60":
            mv["trigger"] = {"bt": 330}
            mv.pop("expect", None)
    later = rs.validate_schedule(later, env)["schedule"]
    extra = copy.deepcopy(control)
    extra["moves"].append({"id": "h50", "trigger": {"bt": 340}, "action": "heater", "value": 50})
    extra = rs.validate_schedule(extra, env)["schedule"]
    variants = [{"batch": 1, "label": "control", "schedule": control},
                {"batch": 2, "label": "later cut", "schedule": later},
                {"batch": 3, "label": "extra cut", "schedule": extra}]
    return {"slug": "t", "version": 2, "schedule": control, "envelope_snapshot": env,
            "contrast_lever": {"key": "schedule_variants", "variants": variants}}


def test_execution_picks_the_batch_whose_schedule_the_roast_ran():
    from roast_analysis import execution_for_profile
    prof = _variant_profile()
    metrics = {"fc_time": 660.0, "fc_bt": 361.0, "drop_bt": 384.0, "dev_phase_time": 150.0}
    # the logged 60% cut at 306F is the control's 303F cut
    res = execution_for_profile(prof, _timeline(), metrics)
    assert res["variant"] == {"batch": 1, "label": "control"} and res["missed"] == 0
    assert res["summary"].startswith("ran batch 1 (control); ")
    # a 60% cut at 331F is batch 2's
    tl = _timeline()
    tl["moves"][-1].update(rel_time=470.0, bt=331.0)
    assert execution_for_profile(prof, tl, metrics)["variant"]["batch"] == 2
    # an extra 50% cut is batch 3's
    tl = _timeline()
    tl["moves"].append({"rel_time": 560.0, "bt": 341.0, "control": "Heater", "percentage": 50, "marker": ""})
    res = execution_for_profile(prof, tl, metrics)
    assert res["variant"]["batch"] == 3 and res["missed"] == 0 and not res["extra"]
    # a profile without variants is compared with its own schedule
    plain = dict(prof, contrast_lever={"key": "dev_seconds", "values": [120, 150]})
    assert "variant" not in execution_for_profile(plain, _timeline(), metrics)


# --- Drop on bean temperature ---

def test_bt_drop_derives_the_expected_dev_and_a_clock_backstop():
    # FC expected 650 s at 362F, rising 8 F/min: 378F is 2:00 after FC
    sched = rs.with_bt_drop(_schedule(), 378, _envelope())
    assert rs.drop_kind(sched) == "bt" and rs.drop_kind(_schedule()) == "time"
    assert sched["drop"] == {"after": "FCs", "seconds": 120, "bt": 378, "backstop_s": 840}
    assert rs.project_drop_bt(sched, _envelope()) == 378.0
    res = rs.validate_schedule(sched, _envelope())
    assert res["ok"], res["errors"]
    assert res["schedule"]["drop"] == sched["drop"]
    # the validator fills a missing backstop and re-derives the seconds
    bare = _schedule()
    bare["drop"] = {"bt": 378, "seconds": 999}
    res = rs.validate_schedule(bare, _envelope())
    assert res["ok"] and res["schedule"]["drop"] == sched["drop"]
    # an explicit backstop is kept
    kept = rs.with_bt_drop(_schedule(), 378, _envelope(), backstop_s=900)
    assert rs.validate_schedule(kept, _envelope())["schedule"]["drop"]["backstop_s"] == 900
    assert rs.drop_text(kept) == "DROP at BT 378F (about FC + 2:00) or CHARGE + 15:00, whichever first"
    assert rs.drop_text(_schedule()) == "DROP at FC + 2:30"
    # a timed drop never keeps a stray backstop
    timed = _schedule()
    timed["drop"]["backstop_s"] = 900
    assert "backstop_s" not in rs.validate_schedule(timed, _envelope())["schedule"]["drop"]


def test_bt_drop_is_bounded_by_first_crack_the_ceiling_and_the_backstop():
    env = _envelope()
    check = lambda sched: rs.validate_schedule(sched, env)
    # at the crack: refused
    res = check(rs.with_bt_drop(_schedule(), 364, env))
    assert any("above first crack" in e for e in res["errors"])
    # at the safety ceiling: refused
    res = check(rs.with_bt_drop(_schedule(), 398, env))
    assert any("ceiling" in e for e in res["errors"])
    # where every roasty cup was dropped: allowed, with a warning
    res = check(rs.with_bt_drop(_schedule(), 381, env))
    assert res["ok"] and any("roasty" in w for w in res["warnings"])
    # an expected development past the timed-drop cap only warns
    res = check(rs.with_bt_drop(_schedule(), 390, env))            # 28F / 8 = 3:30
    assert res["ok"] and any("outside the usual" in w for w in res["warnings"])
    # a backstop before development could happen: refused
    res = check(rs.with_bt_drop(_schedule(), 378, env, backstop_s=680))
    assert any("backstop" in e for e in res["errors"])
    # a backstop right on the expected drop: a slow day drops on the clock
    res = check(rs.with_bt_drop(_schedule(), 378, env, backstop_s=780))
    assert res["ok"] and any("backstop" in w for w in res["warnings"])
    # no first-crack time anywhere: no backstop, and it says so
    res = rs.validate_schedule(rs.with_bt_drop(_schedule(), 378), None)
    assert "backstop_s" not in res["schedule"]["drop"]
    assert any("no first-crack time" in w for w in res["warnings"])


def test_bt_drop_changes_are_diffed_and_bounded_as_a_temperature():
    env = _envelope()
    timed = rs.validate_schedule(_schedule(), env)["schedule"]
    by_bt = rs.validate_schedule(rs.with_bt_drop(timed, 378, env), env)["schedule"]
    # switching the form is one unbounded change
    changes = rs.diff_schedules(by_bt, timed)
    assert [c["kind"] for c in changes] == ["drop_trigger"]
    assert rs.validate_schedule(by_bt, env, baseline=timed)["ok"]
    # moving the temperature is a drop_bt change, limited to +/-5F
    near = rs.with_bt_drop(by_bt, 375, env)
    res = rs.validate_schedule(near, env, baseline=by_bt)
    assert res["ok"] and [c["kind"] for c in res["schedule"]["changes_from_baseline"]] == ["drop_bt"]
    far = rs.with_bt_drop(by_bt, 370, env)
    res = rs.validate_schedule(far, env, baseline=by_bt)
    assert any("drop BT" in e and "bound" in e for e in res["errors"])
    # the derived seconds and backstop are not changes of their own
    same = copy.deepcopy(by_bt)
    same["drop"]["seconds"] = 60
    assert rs.diff_schedules(same, by_bt) == []


def test_bt_drop_execution_is_judged_on_temperature():
    env = _envelope()
    sched = rs.validate_schedule(rs.with_bt_drop(_schedule(), 378, env), env)["schedule"]
    metrics = {"fc_time": 660.0, "fc_bt": 361.0, "drop_bt": 378.6, "dev_phase_time": 131.0,
               "drop_time": 791.0}
    res = rs.compare_execution(sched, _timeline(), metrics, env)
    assert res["drop"]["trigger"] == "bt" and res["drop"]["designed_bt"] == 378.0
    assert res["drop"]["delta_f"] == 0.6 and res["drop"]["at_backstop"] is False
    assert "drop 379F vs 378F designed" in res["summary"]
    assert "dev 131s (120s expected)" in res["summary"]
    # a stalled roast that ran to the backstop short of the temperature
    slow = dict(metrics, drop_bt=369.0, drop_time=841.0, dev_phase_time=181.0)
    res = rs.compare_execution(sched, _timeline(), slow, env)
    assert res["drop"]["at_backstop"] is True and "on the clock backstop" in res["summary"]
    # rows and the one-line summary name the temperature
    rows = rs.schedule_rows(sched, env)
    assert rows[-1]["kind"] == "bt" and rows[-1]["bt"] == 378.0
    assert rows[-1]["text"] == "DROP at BT 378F or CHARGE + 14:00"
    assert rs.staircase_summary(sched).endswith("DROP@378F|CHARGE+14:00")


def test_bt_drop_execution_is_shown_and_told_to_the_recommender_as_a_temperature():
    import llm_recommender
    from roast_display import display_execution
    env = _envelope()
    sched = rs.validate_schedule(rs.with_bt_drop(_schedule(), 378, env), env)["schedule"]
    metrics = {"fc_time": 660.0, "fc_bt": 361.0, "drop_bt": 378.6, "dev_phase_time": 131.0,
               "drop_time": 791.0}
    res = rs.compare_execution(sched, _timeline(), metrics, env)
    block = llm_recommender._execution_block(res, {"slug": "rwanda-test", "version": 3})
    assert "drop: designed at BT 378F (clock backstop CHARGE + 14:00), actual 378.6F at 13:11 (on temperature)" in block
    assert "do not advise a development time in seconds" in block
    assert "development: designed" not in block
    box = display_execution(res)
    assert "Drop: designed at 378F, actual 378.6F (+1F)" in box and "Development: expected 120s" in box
    # a timed drop reads as it always did
    timed = rs.validate_schedule(_schedule(), env)["schedule"]
    block = llm_recommender._execution_block(rs.compare_execution(timed, _timeline(), metrics, env))
    assert "development: designed 150s, actual 131.0s" in block and "drops on bean temperature" not in block
