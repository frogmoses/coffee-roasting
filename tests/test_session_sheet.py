"""Session sheet: batches from the contrast lever and the rendered page."""

import alarm_export as ae
import roast_schedule as rs
import session_sheet as ss


def _curve():
    rows = [{"time": 0, "bt": 300.0}, {"time": 30, "bt": 220.0},
            {"time": 60, "bt": 180.0}, {"time": 90, "bt": 172.0}]
    for t in range(120, 721, 30):
        rows.append({"time": t, "bt": round(172.0 + (t - 90) * 0.34, 1)})
    return rows


def _envelope():
    return {"median_curve": _curve(), "tp_time": 90.0, "tp_bt": 172.0, "dry_time": 380.0,
            "ear_latency_s": 18.0, "borrowed_from": None,
            "fc_stats": {"count": 4, "fc_time_mean": 650.0, "fc_time_sd": 20.0,
                         "fc_time_min": 620.0, "fc_time_max": 680.0, "fc_bt_mean": 362.0,
                         "post_fc_rise": 8.0, "post_fc_rise_measured": True}}


def _profile(exported=None):
    sched = rs.new_schedule(
        moves=[{"id": "fan10", "trigger": {"after": "CHARGE", "seconds": 15}, "action": "fan", "value": 10, "why": "chaff"},
               {"id": "h80", "trigger": {"bt": 262}, "action": "heater", "value": 80, "why": "first cut"},
               {"id": "h60", "trigger": {"bt": 303}, "action": "heater", "value": 60, "why": "into FC"}],
        drop_s=140)
    sched = rs.validate_schedule(sched, _envelope())["schedule"]
    return {"slug": "rwanda-test", "bean": "Rwanda Test", "version": 2, "schedule": sched,
            "predicted": {"fc_time_s": 650, "fc_bt": 362, "drop_bt": 381, "confidence": "measured"},
            "flavor_hypothesis": "balanced, a hint of sweetness", "rationale": "Keep the staircase, trim dev.",
            "contrast_lever": {"key": "dev_seconds", "values": [110, 140, 170], "why": "bracket the design"},
            "watch_for": ["a crash after FC"], "validator": {"warnings": ["a lone 10% step"]},
            "based_on": {"kind": "design"}, "exported": exported, "roasts": []}


def test_batches_put_the_design_first_then_short_then_long():
    cards = ss.batches_from_profile(_profile(), _envelope())
    assert [(c["order"], c["label"], c["dev_s"]) for c in cards] == \
           [(1, "planned", 140), (2, "shorter", 110), (3, "longer", 170)]
    assert cards[0]["drop_bt"] == round(362 + 8.0 * 140 / 60)
    assert all(c["margin"] > 10 for c in cards)
    # a profile without a lever still gets its own batch
    prof = _profile()
    prof["contrast_lever"] = None
    assert [c["dev_s"] for c in ss.batches_from_profile(prof, _envelope())] == [140]


def test_render_sheet_manual_drop_first_session(tmp_path, monkeypatch):
    monkeypatch.setenv("ROAST_BEANS_DIR", str(tmp_path))
    prof = _profile(exported={"at": "2026-09-14T12:00:00", "mode": "paired", "ear_latency_s": 18.0,
                              "manual_drop": True, "files": ["x/profile-v2.alrm"]})
    rows = ae.schedule_to_alarms(prof["schedule"], _envelope(), manual_drop=True)["rows"]
    html = ss.render_sheet(prof, {"name": "Rwanda Test"}, _envelope(), rows, alarm_file="profile-v2.alrm")
    assert "<title>Rwanda Test v2</title>" in html and "<style>" in html
    assert "Config &rarr; Alarms &rarr; Load <code>profile-v2.alrm</code>" in html
    assert "Do not press CONTROL yourself" in html and "DROP is the panic button" in html
    # charge on the way back up through 300F, never as BT first falls past it
    assert "Charge when BT climbs back through 300F" in html and "pop-up" not in html
    assert "Charge as soon as" not in html
    assert "COOL END" in html and "save the log" in html
    assert "You mark FCs" in html                                 # manual session: one marker
    assert "The alarms run the warm-up" in html and "370F" in html
    assert "Heater -&gt; 80% at BT 262F" in html and "bean temp" in html
    assert "Event Button 3 (Control On)" in html                  # the alarm table
    assert "Batch 1 &middot; planned" in html and "FC + 2:20" in html and "FC + 1:50" in html
    assert "press <strong>DROP at 2:20</strong>" in html           # manual drop, mm:ss
    assert "Hario Switch" in html and "Triangle first" in html and "Would you happily drink it again?" in html
    assert "profile &quot;Rwanda Test&quot; --revise" in html          # escaped in the <pre>
    assert "Note: a lone 10% step" in html
    path = ss.write_sheet("rwanda-test", 2, html)
    assert path == tmp_path / "rwanda-test" / "sheet-v2.html" and path.read_text() == html


def test_render_sheet_timed_drop_and_no_alarms():
    prof = _profile(exported={"at": "2026-09-14T12:00:00", "mode": "paired", "ear_latency_s": 18.0,
                              "manual_drop": False, "files": []})
    html = ss.render_sheet(prof, None, _envelope(), None)
    assert "The DROP alarm fires <strong>2:20</strong>" in html and "minus its 18 s latency" in html
    assert "keep your hands off the FCs button" in html          # ear session: one marker
    assert "Warm up by hand" in html and "row by row" not in html
    env = dict(_envelope(), borrowed_from="Bolivia Caranavi")
    html = ss.render_sheet(prof, None, env, None)
    assert "times come from your <b>Bolivia Caranavi</b> roasts" in html


def test_fan_after_fc_bracket_cards_keep_dev_and_name_the_slider_move():
    prof = _profile(exported={"at": "2026-09-14T12:00:00", "mode": "bt", "ear_latency_s": 0,
                              "manual_drop": True, "files": []})
    base = ss._fan_into_fc(prof["schedule"])                         # the fixture's last pre-FC fan
    prof["contrast_lever"] = {"key": "fan_after_fc", "values": [base, 40, 30], "why": "airflow from FC"}
    cards = ss.batches_from_profile(prof, _envelope())
    assert [c["label"] for c in cards] == ["planned", "fan 40%", "fan 30%"]
    assert {c["dev_s"] for c in cards} == {140}                      # development held fixed
    assert cards[0]["manual_move"] is None and cards[0]["fan_after_fc"] == base
    assert cards[1]["manual_move"] == "at your FCs mark, move the fan slider to 40%"
    html = ss.render_sheet(prof, None, _envelope(), None)
    assert "Batch 2 &middot; fan 40%" in html and "At FCs: fan &rarr; 40%" in html
    assert "move the fan slider to 30%</strong>, then start a stopwatch" in html
    assert "airflow from FC" in html


def _variant_profile():
    """The fixture profile as a heater-move bracket, one alarm set per batch."""
    prof = _profile(exported={"at": "2026-11-23T12:00:00", "mode": "bt", "ear_latency_s": 0,
                              "manual_drop": True, "files": []})
    import copy
    later = copy.deepcopy(prof["schedule"])
    for mv in later["moves"]:
        if mv["id"] == "h60":
            mv["trigger"] = {"bt": 330}
    prof["contrast_lever"] = {"key": "schedule_variants", "why": "late heat both ways", "variants": [
        {"batch": 1, "label": "control", "change": "As v1", "note": "the control", "schedule": prof["schedule"]},
        {"batch": 2, "label": "more late heat", "change": "60% at 330F", "note": "more heat", "schedule": later}]}
    return prof


def test_variant_bracket_cards_and_sheet_load_one_set_per_batch():
    prof = _variant_profile()
    env = _envelope()
    rows = {v["batch"]: ae.schedule_to_alarms(v["schedule"], env, mode="bt", manual_drop=True)["rows"]
            for v in prof["contrast_lever"]["variants"]}
    batch_rows = {1: ("p-v2-bt-batch1.alrm", rows[1]), 2: ("p-v2-bt-batch2.alrm", rows[2])}
    cards = ss.batches_from_profile(prof, env, batch_rows=batch_rows)
    assert [(c["order"], c["label"], c["dev_s"], c["alarm_file"]) for c in cards] == \
           [(1, "control", 140, "p-v2-bt-batch1.alrm"), (2, "more late heat", 140, "p-v2-bt-batch2.alrm")]
    html = ss.render_sheet(prof, None, env, rows[1], alarm_file="p-v2-bt-batch1.alrm", batch_rows=batch_rows)
    assert "Load batch 1's set, <code>p-v2-bt-batch1.alrm</code>" in html
    assert "Every batch today has its own alarm set" in html
    assert "<strong>load the next batch's alarm set</strong>" in html      # between batches
    assert "only the heater moves change" in html and "60% at 330F" in html
    assert "Load <code>p-v2-bt-batch2.alrm</code>" in html                   # on batch 2's card
    assert "Batch 2: p-v2-bt-batch2.alrm" in html and "BT &gt; 330F" in html  # its own table
    assert "late heat both ways" in html
    # a single-set sheet never mentions per-batch loading
    plain = ss.render_sheet(_profile(), None, env, rows[1], alarm_file="p.alrm")
    assert "next batch's alarm set" not in plain and "Alarm sets <b>one per batch" not in plain


# --- Drop on bean temperature ---

def _bt_profile(exported, lever=None):
    prof = _profile(exported)
    env = _envelope()
    prof["schedule"] = rs.validate_schedule(rs.with_bt_drop(prof["schedule"], 378, env), env)["schedule"]
    prof["contrast_lever"] = lever
    return prof


def test_bt_drop_sheet_tells_the_operator_to_watch_bt_not_a_stopwatch():
    prof = _bt_profile({"at": "2026-12-19T10:00:00", "mode": "paired", "ear_latency_s": 0,
                        "manual_drop": True, "files": ["x/profile-v2.alrm"]})
    cards = ss.batches_from_profile(prof, _envelope())
    assert len(cards) == 1 and cards[0]["drop_at_bt"] == 378.0 and cards[0]["backstop_s"] == 840
    rows = ae.schedule_to_alarms(prof["schedule"], _envelope(), manual_drop=True)["rows"]
    html = ss.render_sheet(prof, None, _envelope(), rows, cards, alarm_file="profile-v2.alrm")
    assert "Drop at <b>378F bean temperature</b>" in html and "14:00 on the clock" in html
    assert "Press DROP when BT reads 378F." in html
    assert "nothing is timed from it" in html and "Weigh every batch out" in html
    assert "stopwatch at" not in html and "Mark it, then the timer runs" not in html
    assert "Every batch drops at the same bean temperature" in html
    # alarm-driven drop: the row does it, and the ear is not needed for it
    auto = _bt_profile({"at": "2026-12-19T10:00:00", "mode": "paired", "ear_latency_s": 18,
                        "manual_drop": False, "files": []})
    html = ss.render_sheet(auto, None, _envelope(), None, ss.batches_from_profile(auto, _envelope()))
    assert "The DROP alarm fires when BT reaches 378F" in html
    assert "keep your hands off the FCs button" not in html


def test_bt_drop_ignores_a_development_bracket():
    # development seconds are an outcome of a BT drop, so they cannot be bracketed
    prof = _bt_profile(None, lever={"key": "dev_seconds", "values": [110, 140, 170], "why": "x"})
    cards = ss.batches_from_profile(prof, _envelope())
    assert [c["label"] for c in cards] == ["planned"] and cards[0]["drop_at_bt"] == 378.0
