"""
Long-project scheduling on top of auto_scheduler.py.

Project -> milestones (sequential windows) -> work sessions (<= 90 min).

What is added for multi-week work
  * Milestones: auto weekly, or your own [(label, share_of_effort, due_date)].
  * Estimate inflation: long-project estimates run over, so effort is scaled.
  * Reserved buffer: the last ~15% of the window is kept free for slips.
  * Spread: max one deep session per project per day (+ spread penalty),
    so a project never takes over a day or turns into a last-week crunch.
  * Several projects + loose tasks share the same daily capacity.
  * Deadline-distance is neutralised when choosing days (see auto_scheduler).
  * replan(): re-run mid-project from today with minutes already done.

Usage: python project_scheduler.py chimera_projects.csv
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
import math
import sys

import pandas as pd
from orbit.optimizer.predict import AutoScheduler
from orbit.shared.schemas import Task
from orbit.intelligence.predictors.delay import ProcrastinationModel

# Heuristics (assumptions, tune freely)
ESTIMATE_INFLATION = 1.25   # multiply the user's project estimate
BUFFER_SHARE = 0.15         # share of the window reserved for slips (min 1 day)
MILESTONE_DAYS = 7          # auto milestone length
MAX_PROJECT_SHARE = 0.65    # max share of a day's capacity one project may use
W_SPREAD = 25               # extra cost for stacking a project on one day


@dataclass
class Project:
    name: str
    task_type: str
    difficulty: int
    total_est_mins: int
    start: date
    deadline: date
    task_id: str = ""
    milestones: list = None   # optional [(label, share_of_effort, due_date), ...]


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


def project_tasks(p: Project, today: date, done_mins: int = 0):
    """Turn a project into milestone tasks (the scheduler splits them into sessions)."""
    start = max(p.start, today)
    if p.deadline < start:
        raise ValueError("Project deadline precedes its start")
    window = (p.deadline - start).days + 1
    buffer_days = max(1, math.ceil(BUFFER_SHARE * window)) if window > 3 else 0
    last_work_day = max(start, p.deadline - timedelta(days=buffer_days))
    remaining = max(0, p.total_est_mins - done_mins) * ESTIMATE_INFLATION
    tasks = []
    for label, share, ws, we in milestone_plan(p, start, last_work_day):
        mins = round(remaining * share)
        if mins > 0:
            tasks.append(Task(f"{p.name} - {label}", p.task_type, p.difficulty, mins,
                              deadline=we, start=ws, slip_until=p.deadline,
                              project=p.task_id or p.name, milestone=label, final_deadline=p.deadline, task_id=p.task_id))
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


def schedule_projects(model, profile, projects, today, loose_tasks=None, done=None, **kw):
    """Plan projects (+ optional loose tasks). done = {project_name: est_mins_already_done}."""
    if not projects and not loose_tasks:
        return None, pd.DataFrame(), []
    last = max([p.deadline for p in projects] + [t.deadline for t in (loose_tasks or [])])
    sched = ProjectScheduler(model, profile, today, (last - today).days + 1, **kw)
    tasks = list(loose_tasks or [])
    for p in projects:
        tasks += project_tasks(p, today, (done or {}).get(p.name, 0))
    plan, unplaced = sched.plan(tasks)
    return sched, plan, unplaced


# ----------------------------------------------------------------- reports
def weekly_summary(plan):
    w = plan.assign(Week=pd.to_datetime(plan["Date"]).dt.to_period("W").dt.start_time.dt.date)
    return w.groupby("Week").agg(Sessions=("Task", "size"), Focus_Mins=("Focus_Mins", "sum"),
                                 Block_Mins=("Block_Mins", "sum"),
                                 Avg_Expected_Delay=("Expected_Delay_Mins", "mean")).round(0)


def project_report(plan, projects):
    rows = []
    for p in projects:
        s = plan[plan["Project"] == p.name]
        if s.empty:
            continue
        last = max(s["Date"])
        rows.append({"Project": p.name, "Deadline": p.deadline, "Sessions": len(s),
                     "First": min(s["Date"]), "Last": last,
                     "Buffer_Days_Left": (p.deadline - last).days,
                     "Outside_Window": int((s["Note"] != "").sum()),
                     "Avg_Delay": round(s["Expected_Delay_Mins"].mean())})
    return pd.DataFrame(rows)


def take_input(data:pd.DataFrame,tasks:list,profile:str,today:date):
    model = ProcrastinationModel().fit(data)
    loose = tasks['loose']
    projects= tasks['projects']
    return schedule_projects(model,profile,projects,today,loose)
# -------------------------------------------------------------------- demo
# if __name__ == "__main__":
#     data = pd.read_csv("chimera.csv")
#     # model = ProcrastinationModel().fit(data)
#     # print(f"Cross-validated R^2 (real short tasks): {model.cv_r2:.3f}")
#     # prof = ["Chronic Procrastinator", "Student", "Disciplined"]
#     # print("Learned deadline-distance factor on delay (project sessions only):")
#     # print(pd.DataFrame({f"{n}d to deadline": model.deadline_factor(prof, [n] * 3) for n in (0, 3, 14, 28)},
#     #                    index=prof).round(2).to_string(), "\n")

#     # today = date.today()
    # d = lambda n: today + timedelta(days=n)
    # projects = [
    #     Project("Thesis chapter", "Composing", 8, 900, today, d(27)),
    #     Project("Group presentation", "Work", 6, 400, today, d(13),
    #             milestones=[("Research", 0.4, d(6)), ("Slides", 0.4, d(10)), ("Rehearsal", 0.2, d(12))]),
    # ]
    # loose = [Task("Dentist admin + forms", "Work", 2, 45, d(3)),
    #          Task("Weekly reading", "Reading", 4, 90, d(9))]

    # pd.set_option("display.width", 220, "display.max_columns", 30)
    # sched, plan, unplaced = schedule_projects(model, "Student", projects, today, loose)
    # print(plan[["Date", "Day", "Start_By", "End", "Task", "Difficulty", "Focus_Mins",
    #             "Expected_Delay_Mins", "Note"]].head(14).to_string(index=False), "\n   ...\n")
    # print("Per week:\n", weekly_summary(plan).to_string(), "\n")
    # print("Per project:\n", project_report(plan, projects).to_string(index=False), "\n")
    # for c in unplaced:
    #     print(f"Could not fit: {c.task.name} {c.part} (due {c.task.deadline})")

    # # One week in: thesis is behind (only 100 of the planned minutes done) -> re-plan from today
    # print("\n--- Replan after 7 days (Thesis: 100 min done, Presentation: 150 min done) ---")
    # _, plan2, un2 = schedule_projects(model, "Student", projects, d(7),
    #                                   done={"Thesis chapter": 100, "Group presentation": 150})
    # print(weekly_summary(plan2).to_string())
    # print(project_report(plan2, projects).to_string(index=False))
    # for c in un2:
    #     print(f"Could not fit: {c.task.name} {c.part} (due {c.task.deadline})")