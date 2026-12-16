"""Mark 2 core: places task sessions on days using Mark 1's delay predictions.

Mark 2 never imports Mark 1. It only needs an object shaped like `DelayModel`
(Intelligence().delay_model is one).

For every session it asks Mark 1 "how long will I procrastinate if I do this on day X?" for all
candidate days at once, then picks the day with the lowest cost
(predicted delay + overload + fatigue + deadline risk).
"""
from __future__ import annotations

import math
from datetime import date, datetime, timedelta
from typing import Protocol

import numpy as np
import pandas as pd

from shared.schemas import Chunk, Task

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DEFAULT_CONTEXT = "Normal Routine"

# Heuristics (not learned: the dataset has no capacity info). Tune freely.
CONTEXT_FACTOR = {"Normal Routine": 1.0, "Exam/Project Crunch": 1.15, "Holiday/Vacation": 0.7}
MAX_CHUNK = 90          # split tasks longer than this (mins) into sessions
BREAK_MINS = 10
BUFFER_FRACTION = 0.25  # share of predicted delay reserved as slack (capped)
MAX_BUFFER = 30
WARMUP_PROFILES = {"Chronic Procrastinator", "Student"}   # start the day with an easy win

# Cost weights
W_LOAD = 60           # penalty for filling a day to 100% of capacity
W_FATIGUE = 12        # per (sleep deficit below 7h) x (difficulty / 10)
W_DEADLINE_DAY = 30   # discourage working on the deadline day itself
W_LATER = 2           # tiny nudge towards earlier days so work isn't deferred

# The deadline-distance effect is held at this neutral value when CHOOSING a day; otherwise the
# scheduler would exploit "people delay less right before a deadline" and push everything late.
REF_DAYS_TO_DEADLINE = 3


class DelayModel(Protocol):
    """What Mark 2 needs from Mark 1."""
    high_risk: dict     # profile -> delay (mins) above which a session is flagged HIGH
    mean_sleep: dict    # profile -> typical sleep hours
    overrun: dict       # profile -> typical extra minutes beyond estimate + delay

    def predict(self, rows: pd.DataFrame) -> np.ndarray: ...


def _order(t: Task):
    return (t.deadline, -t.urg, -t.difficulty)


def split(task: Task) -> list[Chunk]:
    n = max(1, math.ceil(task.est_mins / MAX_CHUNK))
    sizes = [task.est_mins // n + (1 if i < task.est_mins % n else 0) for i in range(n)]
    return [Chunk(task, s, f"{i + 1}/{n}" if n > 1 else "") for i, s in enumerate(sizes)]


class AutoScheduler:
    def __init__(self, model: DelayModel, profile: str, start: date, horizon_days: int = 7,
                 sleep: dict | None = None, context: dict | None = None,
                 off_days: set | None = None, daily_minutes: int = 240, day_start: str = "09:00"):
        """
        sleep:    {date: expected hours of sleep}  (default: the profile's historical mean)
        context:  {date: Life_Event_Context}       (default: Normal Routine)
        off_days: set of dates with no work
        """
        self.m, self.profile = model, profile
        self.daily_minutes, self.day_start = daily_minutes, day_start
        self.sleep, self.context = sleep or {}, context or {}
        off = off_days or set()
        self.days = [start + timedelta(days=i) for i in range(horizon_days)
                     if start + timedelta(days=i) not in off]
        self.high_risk = model.high_risk.get(profile, 90)
        self.load = {d: 0.0 for d in self.days}
        self.cap = {d: self._capacity(d) for d in self.days}

    # ---- per-day inputs ---------------------------------------------------
    def _sleep(self, d):
        return self.sleep.get(d, self.m.mean_sleep.get(self.profile, 7.0))

    def _context(self, d):
        return self.context.get(d, DEFAULT_CONTEXT)

    def _capacity(self, d):
        sleep_factor = float(np.clip(1 - 0.08 * max(0, 7 - self._sleep(d)), 0.6, 1.0))
        return self.daily_minutes * sleep_factor * CONTEXT_FACTOR.get(self._context(d), 1.0)

    # ---- Mark 1 predictions (vectorised over candidate days) --------------
    def _predict_days(self, c: Chunk, days):
        """Returns (true expected delay, delay used for choosing a day)."""
        t = c.task
        final = t.final_deadline or t.deadline
        rows = []
        for ref in (False, True):
            for d in days:
                if not t.project:
                    to_deadline = np.nan
                elif ref:
                    to_deadline = REF_DAYS_TO_DEADLINE
                else:
                    to_deadline = max(0, (final - d).days)
                rows.append({
                    "Profile": self.profile, "Day_Of_Week": DAYS[d.weekday()],
                    "Life_Event_Context": self._context(d), "TaskType": t.task_type,
                    "Sleep_Hours": self._sleep(d), "Difficulty": t.difficulty,
                    "Est_Duration_Mins": c.est, "Days_To_Deadline": to_deadline})
        p = np.asarray(self.m.predict(pd.DataFrame(rows)), dtype=float)
        return p[:len(days)], p[len(days):]

    def _focus(self, c: Chunk):
        """Focused work time = estimate + the profile's typical overrun."""
        return c.est + self.m.overrun.get(self.profile, 0)

    def _block(self, c: Chunk, procr):
        """Capacity used = focus + a slack buffer sized by expected delay. (Counting the whole delay
        would make plans infeasible; the delay is what start-by times and nudges try to shrink.)"""
        return self._focus(c) + min(BUFFER_FRACTION * procr, MAX_BUFFER)

    def _cost(self, c: Chunk, d, procr, block):
        load = (self.load[d] + block) / self.cap[d]
        fatigue = max(0, 7 - self._sleep(d)) * c.task.difficulty / 10
        return (procr + W_LOAD * load ** 2 + W_FATIGUE * fatigue
                + (W_DEADLINE_DAY if (c.task.deadline - d).days == 0 else 0)
                + W_LATER * (d - self.days[0]).days
                + self._extra_cost(c, d))

    # ---- hooks for subclasses ---------------------------------------------
    def _extra_cost(self, c, d): return 0.0
    def _allowed(self, c, d, block): return True
    def _commit(self, c, d, block): pass

    # ---- candidate days ----------------------------------------------------
    def _window(self, c: Chunk):
        t = c.task
        return [d for d in self.days if (t.start is None or d >= t.start) and d <= t.deadline]

    def _fallback(self, c: Chunk):
        t = c.task
        if t.slip_until is None:
            return []
        win = set(self._window(c))
        return [d for d in self.days if d <= t.slip_until and d not in win
                and (t.start is None or d >= t.start)]

    def _options(self, c: Chunk, days):
        if not days:
            return []
        true_p, cost_p = self._predict_days(c, days)
        out = []
        for d, procr, cp in zip(days, true_p, cost_p):
            block = self._block(c, procr) + BREAK_MINS
            if self.load[d] + block <= self.cap[d] and self._allowed(c, d, block):
                out.append((self._cost(c, d, cp, block), d, float(procr), block))
        return out

    # ---- main --------------------------------------------------------------
    def plan(self, tasks: list[Task]):
        """Returns (timeline DataFrame, unplaced chunks)."""
        chunks = [c for t in tasks for c in split(t)]
        chunks.sort(key=lambda c: _order(c.task))
        placed, unplaced = [], []
        for c in chunks:
            options = self._options(c, self._window(c)) or self._options(c, self._fallback(c))
            if not options:
                unplaced.append(c)
                continue
            _, d, procr, block = min(options, key=lambda o: o[0])
            if d > c.task.deadline:
                c.note = "used buffer"
            self.load[d] += block
            self._commit(c, d, block)
            placed.append((d, c, procr, block))
        self._renumber(chunks, placed)
        return self._timeline(placed), unplaced

    @staticmethod
    def _renumber(chunks, placed):
        """Label sessions 1/n, 2/n ... in the order they will actually happen."""
        when = {id(c): d for d, c, _, _ in placed}
        groups: dict = {}
        for c in chunks:
            groups.setdefault(id(c.task), []).append(c)
        for g in groups.values():
            g.sort(key=lambda c: when.get(id(c), date.max))
            for i, c in enumerate(g):
                c.part = f"{i + 1}/{len(g)}" if len(g) > 1 else ""

    def _timeline(self, placed):
        rows = []
        for d in sorted({p[0] for p in placed}):
            items = [p for p in placed if p[0] == d]
            items.sort(key=lambda p: _order(p[1].task))
            if self.profile in WARMUP_PROFILES and len(items) > 1:
                easy = min(items, key=lambda p: (p[1].task.difficulty, p[1].est))
                items.remove(easy)
                items.insert(0, easy)
            clock = datetime.combine(d, datetime.strptime(self.day_start, "%H:%M").time())
            for _, c, procr, block in items:
                focus = self._focus(c)
                rows.append({
                    "Task_ID": c.task.task_id, "Date": d, "Day": d.strftime("%a"),
                    "Start_By": clock.strftime("%H:%M"),
                    "End": (clock + timedelta(minutes=focus)).strftime("%H:%M"),
                    "Project": c.task.project, "Milestone": c.task.milestone,
                    "Task": c.task.name + (f" [{c.part}]" if c.part else ""),
                    "Type": c.task.task_type, "Difficulty": c.task.difficulty,
                    "Est_Mins": c.est, "Focus_Mins": round(focus), "Block_Mins": round(block),
                    "Expected_Delay_Mins": round(procr),
                    "Delay_Risk": "HIGH" if procr > self.high_risk else "normal",
                    "Deadline": c.task.deadline, "Note": c.note,
                })
                clock += timedelta(minutes=math.ceil(block))
        return pd.DataFrame(rows)

    def workload_summary(self):
        return pd.DataFrame({
            "Day": [d.strftime("%a") for d in self.days],
            "Planned_Mins": [round(self.load[d]) for d in self.days],
            "Capacity_Mins": [round(self.cap[d]) for d in self.days],
            "Utilisation_%": [round(100 * self.load[d] / self.cap[d]) for d in self.days],
        }, index=self.days)
