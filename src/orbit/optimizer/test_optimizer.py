"""Run: pytest tests/test_optimizer.py   (uses a stub Mark 1, so no models or downloads needed)"""
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from optimizer.planner import Planner
from optimizer.projects import MAX_PROJECT_SHARE, Project, schedule_projects
from optimizer.scheduler import AutoScheduler
from shared.schemas import Task

TODAY = date(2026, 12, 14)          # a Monday
d = lambda n: TODAY + timedelta(days=n)


class StubModel:
    high_risk, mean_sleep, overrun = {"Student": 60}, {"Student": 7.0}, {"Student": 5}
    def predict(self, rows):
        return 20 + 4 * rows["Difficulty"].to_numpy(float)


class StubIntelligence:
    delay_model = StubModel()
    def suggest(self, text):
        from types import SimpleNamespace
        return SimpleNamespace(task_type="Work", difficulty=5)


def task(name, mins, due, **kw):
    return Task(name=name, desc=name, urg=3, sleep=7.0, est_mins=mins, deadline=due,
                task_type="Work", difficulty=5, **kw)


def test_loose_tasks_placed_within_window_and_capacity():
    sched, plan, unplaced = schedule_projects(StubModel(), "Student", [], TODAY,
                                              [task("a", 200, d(3)), task("b", 60, d(1))])
    assert not unplaced
    assert (plan["Date"] <= plan["Deadline"]).all()
    assert all(sched.load[x] <= sched.cap[x] + 1e-9 for x in sched.days)


def test_sleep_and_context_change_capacity():
    normal = AutoScheduler(StubModel(), "Student", TODAY, 3)
    tired = AutoScheduler(StubModel(), "Student", TODAY, 3, sleep={d(0): 4})
    holiday = AutoScheduler(StubModel(), "Student", TODAY, 3, context={d(0): "Holiday/Vacation"})
    assert tired.cap[d(0)] < normal.cap[d(0)]
    assert holiday.cap[d(0)] < normal.cap[d(0)]


def test_project_spread_report_and_task_id():
    p = Project("Thesis", "Work", 5, 600, TODAY, d(20), task_id="T-1")
    sched, plan, unplaced = schedule_projects(StubModel(), "Student", [p], TODAY)
    assert not unplaced and (plan["Project"] == "T-1").all()
    for (proj, day), mins in sched.proj_load.items():
        assert mins <= MAX_PROJECT_SHARE * sched.cap[day] + 1e-9
    assert plan["Date"].max() <= p.deadline
    from optimizer.projects import project_report
    assert len(project_report(plan, [p])) == 1          # used to come back empty when task_id was set


def test_timeline_columns_are_stable():
    _, plan, _ = schedule_projects(StubModel(), "Student", [], TODAY, [task("a", 30, d(2))])
    assert list(plan.columns) == ["Task_ID", "Date", "Day", "Start_By", "End", "Project", "Milestone",
                                  "Task", "Type", "Difficulty", "Est_Mins", "Focus_Mins", "Block_Mins",
                                  "Expected_Delay_Mins", "Delay_Risk", "Deadline", "Note"]


def test_planner_fills_only_missing_attributes_and_replans():
    t = Task(name="x", desc="write essay", urg=2, sleep=7, est_mins=60, deadline=d(2),
             task_type="", difficulty=8)                      # type missing, difficulty confirmed
    p = Project("Thesis", "", 0, 600, TODAY, d(20), desc="thesis writing")
    planner = Planner(StubIntelligence(), "Student")
    plan = planner.plan(loose=[t], projects=[p], today=TODAY)
    assert set(plan.timeline["Type"]) == {"Work"}
    assert 8 in set(plan.timeline["Difficulty"])             # the confirmed value survived
    replan = planner.plan(projects=[p], today=d(7), done={"Thesis": 300})
    assert replan.timeline["Date"].min() >= d(7)
    assert planner.plan(today=TODAY).timeline.empty
