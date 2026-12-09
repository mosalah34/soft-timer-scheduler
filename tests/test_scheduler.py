import pytest

from soft_timer import Scheduler, period_ticks


def test_one_shot_runs_at_its_deadline_only():
    log = []
    s = Scheduler()
    s.after(5, lambda: log.append("x"), name="once")
    s.advance_to(4)
    assert log == []
    s.advance_to(5)
    assert log == ["x"]
    s.advance_to(50)
    assert log == ["x"]


def test_timers_on_the_same_tick_run_in_creation_order():
    log = []
    s = Scheduler()
    s.after(5, lambda: log.append("first"), name="first")
    s.after(5, lambda: log.append("second"), name="second")
    s.advance_to(5)
    assert log == ["first", "second"]


def test_periodic_timer_runs_once_per_interval():
    log = []
    s = Scheduler()
    s.every(10, lambda: log.append(s.now))
    for t in range(10, 51, 10):
        s.advance_to(t)
    assert log == [10, 20, 30, 40, 50]


def test_periodic_timer_does_not_drift_when_advanced_unevenly():
    log = []
    s = Scheduler(max_catch_up=10)
    timer = s.every(10, lambda: log.append(s.now))
    s.advance_to(15)
    s.advance_to(45)
    assert log == [10, 20, 30, 40]
    assert timer.deadline == 50


def test_one_run_per_advance_by_default():
    log = []
    s = Scheduler()
    timer = s.every(10, lambda: log.append(s.now))
    s.advance_to(15)
    s.advance_to(45)
    assert log == [10, 20]
    assert timer.skipped == 2
    assert timer.deadline == 50


def test_a_long_pause_skips_missed_slots_and_counts_them():
    log = []
    s = Scheduler()
    timer = s.every(10, lambda: log.append(s.now))
    s.advance_to(100)
    assert log == [10]
    assert timer.runs == 1
    assert timer.skipped == 9
    assert timer.deadline == 110


def test_catch_up_runs_the_missed_slots():
    log = []
    s = Scheduler(max_catch_up=2)
    timer = s.every(10, lambda: log.append(s.now))
    s.advance_to(100)
    assert log == [10, 20, 30]
    assert timer.runs == 3
    assert timer.skipped == 7
    assert timer.deadline == 110


def test_cancelled_timer_never_runs():
    log = []
    s = Scheduler()
    timer = s.every(10, lambda: log.append("tick"))
    assert s.cancel(timer) is True
    s.advance_to(100)
    assert log == []
    assert s.pending() == []


def test_cancelling_twice_reports_false():
    s = Scheduler()
    timer = s.after(5, lambda: None)
    assert s.cancel(timer) is True
    assert s.cancel(timer) is False


def test_a_callback_can_cancel_another_timer():
    log = []
    s = Scheduler()
    victim = s.after(20, lambda: log.append("victim"))
    s.after(10, lambda: s.cancel(victim))
    s.advance_to(30)
    assert log == []


def test_time_may_not_go_backwards():
    s = Scheduler()
    s.advance_to(10)
    with pytest.raises(ValueError):
        s.advance_to(9)


def test_bad_registration_arguments_are_rejected():
    s = Scheduler()
    with pytest.raises(ValueError):
        s.after(-1, lambda: None)
    with pytest.raises(ValueError):
        s.every(0, lambda: None)
    with pytest.raises(TypeError):
        s.after(5, "not callable")
    with pytest.raises(ValueError):
        Scheduler(max_catch_up=-1)


def test_pending_and_next_deadline_are_ordered():
    s = Scheduler()
    s.after(30, lambda: None, name="late")
    s.after(10, lambda: None, name="early")
    assert [t.name for t in s.pending()] == ["early", "late"]
    assert s.next_deadline() == 10
    s.advance_to(100)
    assert s.pending() == []
    assert s.next_deadline() is None


def test_a_raising_callback_leaves_the_timer_rescheduled():
    calls = []

    def boom():
        calls.append(1)
        raise RuntimeError("callback failed")

    s = Scheduler()
    timer = s.every(10, boom)
    with pytest.raises(RuntimeError):
        s.advance_to(10)
    assert calls == [1]
    assert timer.runs == 1
    assert timer.deadline == 20


def test_stats_count_runs_and_skips():
    s = Scheduler()
    s.every(10, lambda: None)
    s.after(5, lambda: None)
    s.advance_to(100)
    stats = s.stats()
    assert stats["runs"] == 2
    assert stats["skipped"] == 9
    assert stats["timers"] == 1


def test_period_ticks_from_a_rate():
    assert period_ticks(2.0, 1000) == 500
    assert period_ticks(1.0, 1000) == 1000
    assert period_ticks(0.5, 1000) == 2000
    with pytest.raises(ValueError):
        period_ticks(0, 1000)
    with pytest.raises(ValueError):
        period_ticks(1.0, 0)
    with pytest.raises(ValueError):
        period_ticks(5000, 1000)
