"""Tick-based one-shot and periodic timers for cooperative embedded loops.

No threads, no wall clock: the caller advances a monotonic tick counter and the
scheduler decides which callbacks are due. That makes the timing behaviour
reproducible in a test and the same in firmware.
"""

from .timer import Scheduler, Timer, period_ticks

__all__ = ["Scheduler", "Timer", "period_ticks"]

__version__ = "0.1.0"
