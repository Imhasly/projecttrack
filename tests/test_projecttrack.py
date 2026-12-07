import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import projecttrack as cc


def test_show_counts_in_whole_minutes():
    assert cc.show(0) == "0 h 00 min"
    assert cc.show(59) == "0 h 00 min"
    assert cc.show(7 * 3600 + 35 * 60 + 59) == "7 h 35 min"
    assert cc.show(120 * 3600) == "120 h 00 min"


def test_parse_hours_and_minutes_or_decimal_hours():
    assert cc.parse("7:35") == 7 * 3600 + 35 * 60
    assert cc.parse(" 0:05 ") == 300
    assert cc.parse("7.5") == 7.5 * 3600
    assert cc.parse("7,5") == 7.5 * 3600
    assert cc.parse("12") == 12 * 3600
    assert cc.parse("0") == 0


def test_parse_rejects_nonsense():
    for text in ("", "abc", "7:75", "-2", "1:2:3"):
        assert cc.parse(text) is None


def test_ring_lights_one_segment_per_five_minutes_and_laps_each_hour():
    assert cc.lit_segments(0) == 0
    assert cc.lit_segments(299) == 0
    assert cc.lit_segments(300) == 1
    assert cc.lit_segments(59 * 60) == 11
    assert cc.lit_segments(7 * 3600 + 37 * 60) == 7


DAY, NEXT_DAY = "2026-01-15", "2026-01-16"


def test_clock_counts_only_while_running():
    clock = cc.Clock(600)
    clock.advance(100.0, DAY)
    assert clock.seconds == 600
    clock.start(100.0)
    clock.advance(101.0, DAY)
    clock.advance(102.0, DAY)
    assert clock.seconds == 602
    clock.stop(103.0, DAY)
    clock.advance(200.0, DAY)
    assert clock.seconds == 603


def test_time_asleep_is_not_counted():
    clock = cc.Clock()
    clock.start(0.0)
    clock.advance(1.0, DAY)
    clock.advance(3601.0, DAY)  # the lid was shut for an hour
    clock.advance(3602.0, DAY)
    assert clock.seconds == 2


def test_adjust_does_not_go_below_zero():
    clock = cc.Clock(120)
    clock.adjust(cc.STEP_S, DAY)
    assert clock.seconds == 420
    clock.adjust(-1000, DAY)
    assert clock.seconds == 0


def test_time_is_put_on_the_day_it_was_worked():
    clock = cc.Clock()
    clock.start(0.0)
    clock.advance(60.0, DAY)
    clock.advance(90.0, NEXT_DAY)  # past midnight
    clock.adjust(cc.STEP_S, NEXT_DAY)  # the plus button
    assert clock.days == {DAY: 60, NEXT_DAY: 330}
    assert clock.seconds == 390


def test_a_typed_figure_changes_today_by_the_difference():
    clock = cc.Clock(3600, {DAY: 3600})
    clock.set(2 * 3600, NEXT_DAY)
    assert clock.days == {DAY: 3600, NEXT_DAY: 3600}
    clock.set(1800, NEXT_DAY)  # typed lower: comes off today, never below zero
    assert clock.seconds == 1800 and clock.days == {DAY: 3600, NEXT_DAY: 0}


def test_reset_zeroes_and_pauses_but_keeps_the_days():
    clock = cc.Clock(7200, {DAY: 7200})
    clock.start(0.0)
    clock.reset()
    clock.advance(50.0, DAY)
    assert clock.seconds == 0 and not clock.running and clock.days == {DAY: 7200}


def test_starting_one_project_pauses_the_one_that_was_running():
    alpha, beta = cc.Clock(name="Alpha"), cc.Clock(name="Beta")
    cc.start_only([alpha, beta], alpha, 0.0, DAY)
    alpha.advance(60.0, DAY)
    cc.start_only([alpha, beta], beta, 90.0, DAY)
    for clock in (alpha, beta):
        clock.advance(150.0, DAY)
    assert (alpha.seconds, alpha.running) == (90, False)
    assert (beta.seconds, beta.running) == (60, True)


def test_a_file_from_before_projects_becomes_the_first_project():
    old = {"seconds": 27000, "shown": "7 h 30 min", "x": 5, "days": {DAY: 18000, "2026-01-17": "nonsense"}}
    clocks = cc.clocks_from(old)
    assert [(clock.name, clock.seconds, clock.days) for clock in clocks] == [("Project 1", 27000, {DAY: 18000})]


def test_nothing_saved_is_one_empty_project():
    assert [(clock.name, clock.seconds, clock.days) for clock in cc.clocks_from({})] == [("Project 1", 0, {})]


def test_projects_are_saved_and_read_back():
    clocks = [cc.Clock(3600.4, {DAY: 3600.4, NEXT_DAY: 0.2}, "Alpha"), cc.Clock(name="Beta")]
    again = cc.clocks_from({"projects": cc.saved_projects(clocks)})
    assert [(clock.name, clock.seconds, clock.days) for clock in again] == [
        ("Alpha", 3600, {DAY: 3600}),
        ("Beta", 0, {}),
    ]


def test_title_names_the_running_project_or_adds_them_all_up():
    alone = cc.Clock(60)
    assert cc.headline([alone]) == "0 h 01 min · paused · ProjectTrack"
    alone.start(0.0)
    assert cc.headline([alone]) == "0 h 01 min · running · ProjectTrack"  # one project: as it always was
    alpha, beta = cc.Clock(7 * 3600, name="Alpha"), cc.Clock(1800, name="Beta")
    assert cc.headline([alpha, beta]) == "7 h 30 min · paused · ProjectTrack"
    beta.start(0.0)
    assert cc.headline([alpha, beta]) == "Beta 0 h 30 min · running · ProjectTrack"


def test_export_has_a_row_for_each_project_on_each_day_it_was_worked():
    alpha = cc.Clock(0, {NEXT_DAY: 5400, DAY: 3600 * 7.5, "2026-01-17": 59}, "Alpha")
    beta = cc.Clock(0, {DAY: 900}, "Beta")
    assert cc.export_rows([alpha, beta]) == [
        (DAY, "Alpha", 7.5, "7:30"),
        (DAY, "Beta", 0.25, "0:15"),
        (NEXT_DAY, "Alpha", 1.5, "1:30"),
    ]  # by day, then in the order of the clocks; under a minute is left out


def test_export_file_opens_in_a_spreadsheet(tmp_path):
    path = tmp_path / "hours.csv"
    cc.write_export([cc.Clock(0, {DAY: 3600}, "Alpha, Ltd")], path)
    assert path.read_text(encoding="utf-8-sig").splitlines() == [
        "Date,Project,Hours,Time",
        f'{DAY},"Alpha, Ltd",1.0,1:00',
    ]


def test_moving_a_project_swaps_it_with_its_neighbour_and_stops_at_the_ends():
    order = ["a", "b", "c"]
    assert cc.moved(order, "b", -1) == ["b", "a", "c"]
    assert cc.moved(order, "b", +1) == ["a", "c", "b"]
    assert cc.moved(order, "a", -1) == order and cc.moved(order, "c", +1) == order


def test_last_days_are_newest_first_with_gaps_as_zero():
    from datetime import date

    recent = cc.last_days({"2026-01-15": 100, "2026-01-13": 50, "2025-12-01": 999}, date(2026, 1, 15))
    assert len(recent) == cc.HISTORY_DAYS
    assert recent[:3] == [(date(2026, 1, 15), 100), (date(2026, 1, 14), 0), (date(2026, 1, 13), 50)]
    assert sum(worked for _day, worked in recent) == 150
