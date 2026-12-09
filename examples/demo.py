"""Run a small schedule on a simulated 1 ms tick and print what happened.

Nothing here reads a real clock: the loop passes a tick number to the
scheduler, which is exactly what a cooperative main loop does on a device.

Run with:  python examples/demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from soft_timer import Scheduler, period_ticks

TICK_HZ = 1000
LOOP_TICKS = 50
RUN_TO = 3000


def main():
    log = []
    sched = Scheduler()
    sched.after(250, lambda: log.append((sched.now, "startup")), name="startup")
    blink = sched.every(
        period_ticks(2.0, TICK_HZ), lambda: log.append((sched.now, "blink")), name="blink"
    )
    beat = sched.every(
        period_ticks(1.0, TICK_HZ),
        lambda: log.append((sched.now, "heartbeat")),
        name="heartbeat",
    )

    print("Soft timer scheduler demo (%d Hz tick, %d tick loop pass)" % (TICK_HZ, LOOP_TICKS))
    print()
    print("Registered timers")
    print("  startup    one-shot at tick 250")
    print("  blink      every %d ticks (2 Hz)" % period_ticks(2.0, TICK_HZ))
    print("  heartbeat  every %d ticks (1 Hz)" % period_ticks(1.0, TICK_HZ))
    print()

    for tick in range(LOOP_TICKS, RUN_TO + 1, LOOP_TICKS):
        sched.advance_to(tick)

    print("Event log, ticks 0..%d" % RUN_TO)
    print("   tick  timer")
    for tick, name in log:
        print("  %5d  %s" % (tick, name))
    print()

    print("After the run")
    stats = sched.stats()
    print("  callbacks run: %d" % stats["runs"])
    print("  slots skipped: %d" % stats["skipped"])
    print("  live timers: %d" % stats["timers"])
    print("  blink runs: %d, heartbeat runs: %d" % (blink.runs, beat.runs))
    print("  next deadline: tick %d" % sched.next_deadline())
    print()

    pause = 1200
    paused_from = sched.now
    print("Busy pause: %d ticks in a single advance (default max_catch_up=0)" % pause)
    runs_before = sched.stats()["runs"]
    skips_before = sched.stats()["skipped"]
    sched.advance_to(paused_from + pause)
    stats = sched.stats()
    print("  callbacks run during the pause: %d" % (stats["runs"] - runs_before))
    print("  slots skipped during the pause: %d" % (stats["skipped"] - skips_before))
    print("  next deadline: tick %d" % sched.next_deadline())
    print()

    catch_up = Scheduler(max_catch_up=2)
    seen = []
    catch_up.every(period_ticks(2.0, TICK_HZ), lambda: seen.append(catch_up.now), name="blink")
    catch_up.advance_to(pause)
    print("Same %d tick pause with max_catch_up=2" % pause)
    print("  blink ran at ticks: %s" % " ".join(str(t) for t in seen))
    print("  slots skipped: %d" % catch_up.stats()["skipped"])
    print("  next deadline: tick %d" % catch_up.next_deadline())


if __name__ == "__main__":
    main()
