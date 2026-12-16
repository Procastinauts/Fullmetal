"""The one object the app talks to. Wires Mark 1 (intelligence) into Mark 2 (scheduling).

    planner = Planner(Intelligence(), profile="Student")
    plan = planner.plan(loose=[task1, task2], projects=[thesis], today=date.today())
    plan.timeline          # what the UI shows
    plan.unplaced_messages # things that did not fit
"""
from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import date

import pandas as pd

from .projects import project_report, schedule_projects, weekly_summary


@dataclass
class Plan:
    timeline: pd.DataFrame
    unplaced: list
    workload: pd.DataFrame
    weekly: pd.DataFrame
    projects: pd.DataFrame

    @property
    def unplaced_messages(self) -> list[str]:
        return [f"Could not fit: {c.task.name}{' ' + c.part if c.part else ''} (due {c.task.deadline})"
                for c in self.unplaced]


class Planner:
    def __init__(self, intelligence, profile: str, daily_minutes: int = 240, day_start: str = "09:00"):
        self.svc, self.profile = intelligence, profile
        self.daily_minutes, self.day_start = daily_minutes, day_start

    def _complete(self, obj, text: str):
        """Mark 1 fills in task_type / difficulty ONLY where they are missing,
        so values the user already confirmed are never overwritten."""
        if obj.task_type and obj.difficulty:
            return obj
        guess = self.svc.suggest(text)
        return dataclasses.replace(obj, task_type=obj.task_type or guess.task_type,
                                   difficulty=obj.difficulty or guess.difficulty)

    def plan(self, loose=(), projects=(), today: date | None = None, done: dict | None = None,
             **scheduler_kw) -> Plan:
        """scheduler_kw: sleep={date: hours}, context={date: 'Exam/Project Crunch'}, off_days={date}, ...
        done={project name or id: est_mins already done} replans from `today`."""
        today = today or date.today()
        loose = [self._complete(t, t.desc) for t in loose]
        projects = [self._complete(p, p.desc or p.name) for p in projects]
        sched, timeline, unplaced = schedule_projects(
            self.svc.delay_model, self.profile, projects, today, loose, done,
            daily_minutes=self.daily_minutes, day_start=self.day_start, **scheduler_kw)
        if sched is None:
            return Plan(pd.DataFrame(), [], pd.DataFrame(), pd.DataFrame(), pd.DataFrame())
        return Plan(timeline, unplaced, sched.workload_summary(),
                    weekly_summary(timeline), project_report(timeline, projects))
