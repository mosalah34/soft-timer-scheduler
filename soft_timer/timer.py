"""A small timer scheduler driven by a caller-supplied tick counter."""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

MAX_FIRES_PER_ADVANCE = 10000


def period_ticks(rate_hz: float, tick_hz: float) -> int:
    """Ticks between events for a rate, rounded to the nearest whole tick."""
    if rate_hz <= 0:
        raise ValueError("rate_hz must be positive")
    if tick_hz <= 0:
        raise ValueError("tick_hz must be positive")
    ticks = int(round(tick_hz / rate_hz))
    if ticks < 1:
        raise ValueError(
            "rate_hz %s is faster than one event per tick at %s Hz" % (rate_hz, tick_hz)
        )
    return ticks


class Timer:
    """One scheduled callback.

    ``deadline`` is an absolute tick value on the caller's clock. For a periodic
    timer ``interval`` is set and the deadline keeps moving forward by whole
    intervals, so the phase never drifts no matter how late the callback runs.
    """

    __slots__ = (
        "name",
        "deadline",
        "interval",
        "callback",
        "cancelled",
        "runs",
        "skipped",
        "seq",
    )

    def __init__(
        self,
        name: str,
        deadline: int,
        interval: Optional[int],
        callback: Callable[[], None],
        seq: int,
    ) -> None:
        self.name = name
        self.deadline = deadline
        self.interval = interval
        self.callback = callback
        self.cancelled = False
        self.runs = 0
        self.skipped = 0
        self.seq = seq

    @property
    def periodic(self) -> bool:
        return self.interval is not None

    def __repr__(self) -> str:
        kind = "every %d" % self.interval if self.periodic else "once"
        return "Timer(%r, %s, deadline=%d, runs=%d)" % (
            self.name,
            kind,
            self.deadline,
            self.runs,
        )


class Scheduler:
    """Holds timers and runs the ones that are due.

    ``max_catch_up`` is how many extra runs of a periodic timer may happen in one
    advance, beyond the one that is already due. The default of 0 means a timer
    runs once per advance and any further missed slots are counted in
    ``Timer.skipped`` and dropped, which is what you want on a device that was
    busy: replaying a hundred blink phases at once is worse than skipping them.
    """

    def __init__(self, max_catch_up: int = 0) -> None:
        if max_catch_up < 0:
            raise ValueError("max_catch_up must be >= 0")
        self.max_catch_up = max_catch_up
        self.now = 0
        self.total_runs = 0
        self.total_skipped = 0
        self._timers: List[Timer] = []
        self._seq = 0

    # -- registration ------------------------------------------------------

    def after(self, delay: int, callback: Callable[[], None], name: str = "") -> Timer:
        """Run ``callback`` once, ``delay`` ticks from now."""
        if delay < 0:
            raise ValueError("delay must be >= 0")
        return self._add(delay, None, callback, name)

    def every(
        self, interval: int, callback: Callable[[], None], name: str = ""
    ) -> Timer:
        """Run ``callback`` every ``interval`` ticks, first at now + interval."""
        if interval < 1:
            raise ValueError("interval must be >= 1")
        return self._add(interval, interval, callback, name)

    def _add(
        self,
        delay: int,
        interval: Optional[int],
        callback: Callable[[], None],
        name: str,
    ) -> Timer:
        if not callable(callback):
            raise TypeError("callback must be callable")
        self._seq += 1
        timer = Timer(
            name or "timer-%d" % self._seq,
            self.now + int(delay),
            interval,
            callback,
            self._seq,
        )
        self._timers.append(timer)
        return timer

    def cancel(self, timer: Timer) -> bool:
        """Mark a timer cancelled. Returns False if it was already cancelled."""
        if timer.cancelled:
            return False
        timer.cancelled = True
        return True

    # -- inspection --------------------------------------------------------

    def pending(self) -> List[Timer]:
        """Live timers, soonest deadline first, ties in creation order."""
        return sorted(
            (t for t in self._timers if not t.cancelled),
            key=lambda t: (t.deadline, t.seq),
        )

    def next_deadline(self) -> Optional[int]:
        live = self.pending()
        return live[0].deadline if live else None

    # -- running -----------------------------------------------------------

    def advance_to(self, now: int) -> List[Timer]:
        """Move the clock to ``now`` and run everything that comes due.

        Returns the timers that ran, in the order they ran. Time never goes
        backwards, so an earlier value is rejected rather than ignored.

        A periodic timer runs at most ``1 + max_catch_up`` times per call. Any
        slots still in the past after that are counted in ``Timer.skipped`` and
        dropped, and the deadline moves to the first slot after ``now``.
        """
        now = int(now)
        if now < self.now:
            raise ValueError(
                "time must not go backwards (now=%d, requested=%d)" % (self.now, now)
            )
        cap = 1 + self.max_catch_up
        fired = {}
        ran: List[Timer] = []
        while True:
            due = [
                t
                for t in self._timers
                if not t.cancelled
                and t.deadline <= now
                and fired.get(id(t), 0) < cap
            ]
            if not due:
                break
            due.sort(key=lambda t: (t.deadline, t.seq))
            timer = due[0]
            self.now = timer.deadline
            self._fire(timer)
            fired[id(timer)] = fired.get(id(timer), 0) + 1
            ran.append(timer)
            if len(ran) > MAX_FIRES_PER_ADVANCE:
                raise RuntimeError(
                    "more than %d timers fired in one advance, is a callback "
                    "rescheduling itself with zero delay?" % MAX_FIRES_PER_ADVANCE
                )

        for timer in self._timers:
            if not timer.cancelled and timer.periodic and timer.deadline <= now:
                missed = (now - timer.deadline) // timer.interval + 1
                timer.skipped += missed
                self.total_skipped += missed
                timer.deadline += missed * timer.interval

        self.now = now
        self._timers = [t for t in self._timers if not t.cancelled]
        return ran

    def _fire(self, timer: Timer) -> None:
        """Advance the timer's own bookkeeping, then call the callback.

        The bookkeeping happens first so a callback that raises cannot stall
        the timer: it is already scheduled for its next slot.
        """
        timer.runs += 1
        self.total_runs += 1
        if timer.periodic:
            timer.deadline += timer.interval
        else:
            timer.cancelled = True
        timer.callback()

    # -- diagnostics -------------------------------------------------------

    def stats(self) -> Dict[str, int]:
        """Totals for a heartbeat log."""
        return {
            "timers": len(self.pending()),
            "runs": self.total_runs,
            "skipped": self.total_skipped,
        }
