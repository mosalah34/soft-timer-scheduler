# soft-timer-scheduler

Tick-based one-shot and periodic timers for cooperative embedded loops, in pure Python.

A device main loop does not usually want threads or a real time library. It wants
to ask "what is due now?" against a monotonic tick counter, run those callbacks,
and go back to work. This package does exactly that and nothing else, which also
means the timing behaviour is reproducible in a test.

The clock is the caller's: every call passes an integer tick. Whether a tick is
one millisecond, one timer period, or one loop pass is decided in firmware, not
here.

## What is in the box

| Module | Purpose |
| --- | --- |
| `soft_timer/timer.py` | `Scheduler`, `Timer`, `period_ticks` |

## Quick start

```python
from soft_timer import Scheduler, period_ticks

sched = Scheduler()                      # no catch-up: one run per advance
sched.after(250, lambda: print("boot done"), name="startup")
blink = sched.every(period_ticks(2.0, 1000), lambda: print("blink"), name="blink")

while True:
    now = read_tick_ms()                 # your monotonic tick source
    for timer in sched.advance_to(now):
        pass                             # the callbacks already ran
```

## The two rules that matter

**A periodic timer keeps its phase.** After a run, the next deadline is
`deadline + interval`, not `now + interval`. A callback that runs late does not
push the whole schedule later, so a 2 Hz blink stays on even ticks.

**Missed slots are skipped, not replayed.** If the device was busy and several
slots of a periodic timer are in the past, the timer runs once and the rest are
counted in `Timer.skipped`. `max_catch_up` raises how many extra runs are allowed
per advance, for the cases where you do want to replay them.

```
Scheduler(max_catch_up=0)   interval 10, advance from 0 to 100:
                            runs at tick 10, skipped 9, next deadline 110
Scheduler(max_catch_up=2)   same jump:
                            runs at 10, 20, 30, skipped 7, next deadline 110
```

Bookkeeping happens before the callback is called, so a callback that raises
leaves the timer correctly scheduled for its next slot. Time never goes
backwards: `advance_to` with an earlier tick raises instead of silently doing
nothing.

## Example output

`python examples/demo.py` runs a 1 ms tick through a 50 tick loop pass:

```
Soft timer scheduler demo (1000 Hz tick, 50 tick loop pass)

Registered timers
  startup    one-shot at tick 250
  blink      every 500 ticks (2 Hz)
  heartbeat  every 1000 ticks (1 Hz)

Event log, ticks 0..3000
   tick  timer
    250  startup
    500  blink
   1000  blink
   1000  heartbeat
   1500  blink
   2000  blink
   2000  heartbeat
   2500  blink
   3000  blink
   3000  heartbeat

After the run
  callbacks run: 10
  slots skipped: 0
  live timers: 2
  blink runs: 6, heartbeat runs: 3
  next deadline: tick 3500

Busy pause: 1200 ticks in a single advance (default max_catch_up=0)
  callbacks run during the pause: 2
  slots skipped during the pause: 1
  next deadline: tick 4500

Same 1200 tick pause with max_catch_up=2
  blink ran at ticks: 500 1000
  slots skipped: 0
  next deadline: tick 1500
```

The run is deterministic: the loop feeds fixed tick values, so the log is the
same on every run.

## Tests

```
python -m pytest -q
```

The suite covers one-shot timing, ordering of timers that share a deadline,
period accuracy under uneven advances, skip counting, catch-up limits,
cancellation (including from inside another callback), the no-backwards-time
rule, a raising callback, and the tick-rate helper.

## Notes and limits

- Tick counting is `int`. There is no wrap-around handling: on a device whose
  tick counter rolls over, mask or rebase it before handing it to `advance_to`.
- Callbacks run inline in the caller's context. A slow callback delays every
  later timer in the same advance; the scheduler does not preempt anything.
- No threads, no locks, no interrupts. If a callback is added from an ISR, that
  is outside what this package covers.
- The scheduler is not a power management tool: it does not tell you how long to
  sleep before the next deadline, though `next_deadline()` is there for that.
- Everything runs in CPython on a laptop. Nothing here has been run on hardware,
  and no claims are made about jitter, worst-case latency or memory use.

## Layout

```
soft_timer/          package
tests/               pytest suite
examples/demo.py     the run above
```
