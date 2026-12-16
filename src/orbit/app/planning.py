"""Turns the UI's /api/plan request into Mark 2 (Planner) + Mark 1 (Intelligence) calls."""
from __future__ import annotations

import logging
import re
import threading
from collections import defaultdict
from datetime import date, timedelta

from optimizer.planner import Planner
from optimizer.projects import Project
from shared.schemas import Task

from .server import ApiError

log = logging.getLogger("orbit.planning")

DEFAULT_PROFILE = "Student"      # change with: python -m desktop.app --profile "Chronic Procrastinator"
LONG_TASK_MINS = 240             # longer tasks become projects (milestones, 25% extra estimate, end buffer)
# UI wording -> the Life_Event_Context values the delay model was trained on
CONTEXT = {"Normal": "Normal Routine", "Project": "Exam/Project Crunch", "Holiday": "Holiday/Vacation"}


class Services:
    def __init__(self, store):
        self.store, self._svc, self._lock = store, None, threading.Lock()

    @property
    def intelligence(self):
        with self._lock:
            if self._svc is None:
                from intelligence.service import Intelligence
                self._svc = Intelligence()
            return self._svc

    def warm_up(self) -> None:
        """Load the slow stuff in the background so the first 'Suggest schedule' isn't slow."""
        try:
            svc = self.intelligence
            svc.embedder
            svc.delay_model
            svc._get("task_type"); svc._get("difficulty")
        except Exception as e:
            log.info("Warm-up skipped: %s", e)

    def profile_for(self, member: str) -> str:
        return self.store.get(f"profile:{member}") or self.store.get("profile") or DEFAULT_PROFILE

    def plan(self, body) -> dict:
        return build_plan(self, body)


def _short(text: str, n: int = 60) -> str:
    return text if len(text) <= n else text[:n - 1] + "…"


def build_plan(sv: Services, body) -> dict:
    try:
        start = date.fromisoformat(body["start"])
        cap, sleep_h = int(body["dailyMinutes"]), float(body["sleepHours"])
        ctx, day_start, owner = CONTEXT[body["lifeContext"]], body["dayStart"], body.get("owner", "all")
        if not (30 <= cap <= 720 and 0 <= sleep_h <= 24 and re.fullmatch(r"\d{2}:\d{2}", day_start)):
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise ApiError(400, "Check the planning fields.") from None

    records = {t["id"]: t for t in sv.store.tasks() if t["status"] != "done" and owner in ("all", t["owner"])}
    unplaced, by_owner = [], defaultdict(list)
    for t in records.values():
        if date.fromisoformat(t["due"]) < start:
            unplaced.append({"description": t["description"], "reason": "Deadline is before the plan start"})
        else:
            by_owner[t["owner"]].append(t)

    sessions, predictions = [], {}
    for member, items in by_owner.items():
        loose, projects = [], []
        for t in items:
            urg = int(t.get("urgency") or 3)
            sleep = 7.0 if t.get("sleepHours") is None else float(t["sleepHours"])
            due = date.fromisoformat(t["due"])
            if t["duration"] > LONG_TASK_MINS:
                projects.append(Project(name=_short(t["description"]), task_type="", difficulty=0,
                                        total_est_mins=int(t["duration"]), start=start, deadline=due,
                                        task_id=t["id"], desc=t["description"], urg=urg, sleep=sleep))
            else:
                loose.append(Task(name=_short(t["description"]), desc=t["description"], urg=urg, sleep=sleep,
                                  est_mins=int(t["duration"]), deadline=due, task_id=t["id"]))
        last = max(date.fromisoformat(t["due"]) for t in items)
        days = [start + timedelta(days=i) for i in range((last - start).days + 1)]
        planner = Planner(sv.intelligence, sv.profile_for(member), daily_minutes=cap, day_start=day_start)
        try:
            plan = planner.plan(loose, projects, start,
                                sleep={d: sleep_h for d in days}, context={d: ctx for d in days})
        except FileNotFoundError as e:
            raise ApiError(409, f"Prediction models are not trained yet. {e}") from None

        for r in plan.timeline.itertuples():
            sessions.append({"taskId": r.Task_ID, "owner": member, "date": r.Date.isoformat(),
                             "start": r.Start_By, "duration": int(r.Focus_Mins), "part": r.Task,
                             "expectedDelay": int(r.Expected_Delay_Mins)})
            predictions.setdefault(r.Task_ID, {"taskId": r.Task_ID, "taskType": str(r.Type),
                                               "difficulty": int(r.Difficulty), "source": "Mark 1 model"})
        missed = defaultdict(int)
        for c in plan.unplaced:
            missed[c.task.task_id] += 1
        for tid, n in missed.items():
            unplaced.append({"description": records[tid]["description"],
                             "reason": f"{n} session{'s' if n > 1 else ''} did not fit before the deadline"})

    sessions.sort(key=lambda s: (s["date"], s["start"]))
    return {"sessions": sessions, "unplaced": unplaced, "predictions": list(predictions.values())}
