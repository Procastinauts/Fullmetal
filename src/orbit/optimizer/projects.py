"""Long-project scheduling on top of scheduler.py.

Project -> milestones (sequential windows) -> work sessions (<= 90 min).
Adds: milestones (auto weekly or user-defined), estimate inflation, a reserved end-of-window
buffer, at most MAX_PROJECT_SHARE of a day per project, and replanning with minutes already done.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from shared.schemas import Task
from .scheduler import AutoScheduler, DelayModel

ESTIMATE_INFLATION = 1.25   # long-project estimates run over
BUFFER_SHARE = 0.15         # share of the window reserved for slips (min 1 day)
MILESTONE_DAYS = 7          # auto milestone length
MAX_PROJECT_SHARE = 0.65    # max share of a day's capacity one project may use
W_SPREAD = 25               # extra cost for stacking a project on one day


@dataclass
class Project:
    name: str
    task_type: str            # "" -> Mark 1 guesses it from desc
    difficulty: int           # 0  -> Mark 1 guesses it from desc
    total_est_mins: int
    start: date
    deadline: date
    task_id: str = ""
    milestones: list = None   # optional [(label, share_of_effort, due_date), ...]
    desc: str = ""            # text for Mark 1's guesses (falls back to name)
    urg: int = 3
    sleep: float = 7.0

    @property
    def key(self) -> str:
        """Value of the Project column for this project's sessions."""
        return self.task_id or self.name


def milestone_plan(p: Project, start: date, last_day: date):
    """[(label, share, window_start, window_end)] with sequential windows."""
    if p.milestones:
        ms = [(l, s, min(due, last_day)) for l, s, due in p.milestones if due >= start]
        if ms:
            total, out, cur = sum(s for _, s, _ in ms), [], start
            for l, s, due in ms:
                out.append((l, s / total, cur, max(cur, due)))
                cur = max(cur, due) + timedelta(days=1)
            return out
    window = (last_day - start).days + 1
    n = max(1, round(window / MILESTONE_DAYS))
    out, cur = [], start
    for i in range(n):
        end = last_day if i == n - 1 else start + timedelta(days=round((i + 1) * window / n) - 1)
        out.append((f"M{i + 1}", 1 / n, cur, end))
        cur = end + timedelta(days=1)
    return out


def project_tasks(p: Project, today: date, done_mins: int = 0) -> list[Task]:
    """Turn a project into milestone Tasks (the scheduler splits them into sessions)."""
    start = max(p.start, today)
    if p.deadline < start:
        raise ValueError(f"Project {p.name!r}: deadline {p.deadline} precedes its start {start}")
    window = (p.deadline - start).days + 1
    buffer_days = max(1, math.ceil(BUFFER_SHARE * window)) if window > 3 else 0
    last_work_day = max(start, p.deadline - timedelta(days=buffer_days))
    remaining = max(0, p.total_est_mins - done_mins) * ESTIMATE_INFLATION
    tasks = []
    for label, share, ws, we in milestone_plan(p, start, last_work_day):
        mins = round(remaining * share)
        if mins > 0:
            tasks.append(Task(
                name=f"{p.name} - {label}", desc=f"{p.desc or p.name} - {label}",
                urg=p.urg, sleep=p.sleep, est_mins=mins, deadline=we, start=ws,
                slip_until=p.deadline, project=p.key, milestone=label, task_id=p.task_id,
                final_deadline=p.deadline, task_type=p.task_type, difficulty=p.difficulty))
    return tasks


class ProjectScheduler(AutoScheduler):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.proj_load = defaultdict(float)

    def _allowed(self, c, d, block):
        p = c.task.project
        return not p or self.proj_load[(p, d)] + block <= MAX_PROJECT_SHARE * self.cap[d]

    def _commit(self, c, d, block):
        if c.task.project:
            self.proj_load[(c.task.project, d)] += block

    def _extra_cost(self, c, d):
        p = c.task.project
        return W_SPREAD * self.proj_load[(p, d)] / self.cap[d] if p else 0.0


def schedule_projects(model: DelayModel, profile: str, projects, today: date,
                      loose_tasks=None, done=None, **kw):
    """Plan projects (+ optional loose tasks). done = {project name or id: est_mins already done}.
    Returns (scheduler, timeline, unplaced)."""
    projects, loose = list(projects or []), list(loose_tasks or [])
    if not projects and not loose:
        return None, pd.DataFrame(), []
    last = max([p.deadline for p in projects] + [t.deadline for t in loose])
    sched = ProjectScheduler(model, profile, today, (last - today).days + 1, **kw)
    done = done or {}
    tasks = list(loose)
    for p in projects:
        tasks += project_tasks(p, today, done.get(p.name, done.get(p.key, 0)))
    plan, unplaced = sched.plan(tasks)
    return sched, plan, unplaced


# ----------------------------------------------------------------- reports
def weekly_summary(plan: pd.DataFrame) -> pd.DataFrame:
    if plan.empty:
        return pd.DataFrame()
    w = plan.assign(Week=pd.to_datetime(plan["Date"]).dt.to_period("W").dt.start_time.dt.date)
    return w.groupby("Week").agg(Sessions=("Task", "size"), Focus_Mins=("Focus_Mins", "sum"),
                                 Block_Mins=("Block_Mins", "sum"),
                                 Avg_Expected_Delay=("Expected_Delay_Mins", "mean")).round(0)


def project_report(plan: pd.DataFrame, projects) -> pd.DataFrame:
    rows = []
    for p in projects:
        s = plan[plan["Project"] == p.key] if not plan.empty else plan
        if s.empty:
            continue
        last = max(s["Date"])
        rows.append({"Project": p.name, "Deadline": p.deadline, "Sessions": len(s),
                     "First": min(s["Date"]), "Last": last,
                     "Buffer_Days_Left": (p.deadline - last).days,
                     "Outside_Window": int((s["Note"] != "").sum()),
                     "Avg_Delay": round(s["Expected_Delay_Mins"].mean())})
    return pd.DataFrame(rows)
