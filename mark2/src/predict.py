"""
Auto-scheduler core: reduces procrastination and balances workload.

1. ProcrastinationModel learns expected delay (mins) from history using
   Profile, Day_Of_Week, Life_Event_Context, Sleep_Hours, TaskType,
   Difficulty, Est_Duration_Mins (+ optionally Days_To_Deadline).
2. AutoScheduler splits tasks into sessions, then places each session on the
   day with the lowest cost (predicted delay + overload + fatigue + deadline risk).
3. Each day is ordered (easy warm-up for high procrastinators), with breaks.

Long projects are handled in project_scheduler.py, which builds on this file.
Quick demo: python auto_scheduler.py chimera.csv
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import sys

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

# ----------------------------------------------------------------- settings
CAT = ["Profile", "Day_Of_Week", "Life_Event_Context", "TaskType"]
NUM = ["Sleep_Hours", "Difficulty", "Est_Duration_Mins"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# Heuristics (NOT learned: the dataset has no capacity info). Tune freely.
BASE_CAPACITY = {d: 300 for d in DAYS[:5]} | {"Saturday": 180, "Sunday": 120}  # focus mins/day
CONTEXT_FACTOR = {"Normal Routine": 1.0, "Exam/Project Crunch": 1.15, "Holiday/Vacation": 0.7}
MAX_CHUNK = 90          # split tasks longer than this (mins) into sessions
BREAK_MINS = 10
BUFFER_FRACTION = 0.25  # share of predicted delay reserved as slack (capped)
MAX_BUFFER = 30
DAY_START = "09:00"
WARMUP_PROFILES = {"Chronic Procrastinator", "Student"}   # start the day with an easy win

# Cost weights
W_LOAD = 60           # penalty for filling a day to 100% of capacity
W_FATIGUE = 12        # per (sleep deficit below 7h) x (difficulty / 10)
W_DEADLINE_DAY = 30   # discourage working on the deadline day itself
W_LATER = 2           # tiny nudge towards earlier days so work isn't deferred

# When choosing a day, the deadline-distance effect is held at this neutral value.
# Otherwise the scheduler would "exploit" the fact that people delay less right
# before a deadline, and push everything to the last minute.
REF_DAYS_TO_DEADLINE = 3


# ------------------------------------------------------------------- model
class ProcrastinationModel:
    """
    Stage 1 - base model, trained ONLY on real short tasks (rows without a Project_ID):
              Profile, Day_Of_Week, Life_Event_Context, Sleep_Hours, TaskType,
              Difficulty, Est_Duration_Mins  ->  expected delay (mins).
    Stage 2 - deadline-distance factor, learned from project sessions (if the data has
              them). Per profile, it scales stage 1 by how far the project deadline is.
              Synthetic rows carry low Sample_Weight; real project logs (weight 1) take
              over once you append them. Applied to project sessions only.
    """
    def __init__(self):
        pre = ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore"), CAT),
            ("num", StandardScaler(), NUM),
        ])
        self.pipe = make_pipeline(pre, RidgeCV(alphas=np.logspace(-1, 3, 20)))
        self.adj, self.adj_profiles = None, []
        self.overrun, self.mean_sleep, self.high_risk = {}, {}, {}
        self.cv_r2 = None

    def _adj_X(self, profiles, days):
        d = np.asarray(days, float)
        shape = [np.log1p(d), np.exp(-d / 2)]          # slow build-up + last-days pressure
        profiles, cols = np.asarray(profiles), []
        for p in self.adj_profiles:
            m = (profiles == p).astype(float)
            cols += [m, m * shape[0], m * shape[1]]
        return np.column_stack(cols)

    def fit(self, df: pd.DataFrame):
        df = df.reset_index(drop=True)
        proj = df["Project_ID"].fillna("").ne("") if "Project_ID" in df else pd.Series(False, index=df.index)
        base = df[~proj].reset_index(drop=True)
        X, y = base[CAT + NUM], base["Procrastination_Mins"].to_numpy()

        # Honest score: real short tasks, held-out participants
        scores = []
        for tr, te in GroupKFold(n_splits=5).split(X, y, base["Participant_ID"]):
            m = clone(self.pipe).fit(X.iloc[tr], y[tr])
            scores.append(r2_score(y[te], m.predict(X.iloc[te])))
        self.cv_r2 = float(np.mean(scores))
        self.pipe.fit(X, y)

        extra = base["Actual_Duration_Mins"] - base["Est_Duration_Mins"] - base["Procrastination_Mins"]
        self.overrun = extra.groupby(base["Profile"]).median().clip(lower=0).to_dict()
        self.mean_sleep = base.groupby("Profile")["Sleep_Hours"].mean().to_dict()
        self.high_risk = base.groupby("Profile")["Procrastination_Mins"].quantile(0.75).to_dict()

        if proj.any():                                   # stage 2
            pr = df[proj]
            ratio = pr["Procrastination_Mins"] / np.clip(self.pipe.predict(pr[CAT + NUM]), 5, None)
            w = pr["Sample_Weight"].to_numpy() if "Sample_Weight" in pr else None
            self.adj_profiles = sorted(pr["Profile"].unique())
            self.adj = RidgeCV(alphas=np.logspace(-2, 2, 10), fit_intercept=False).fit(
                self._adj_X(pr["Profile"], pr["Days_To_Deadline"]), ratio, sample_weight=w)
        return self

    def deadline_factor(self, profiles, days):
        """Multiplier on the base delay for project sessions (1.0 = no change)."""
        profiles, days = np.atleast_1d(profiles), np.atleast_1d(days).astype(float)
        f = np.ones(len(days))
        if self.adj is not None:
            ok = ~np.isnan(days) & np.isin(profiles, self.adj_profiles)
            if ok.any():
                f[ok] = np.clip(self.adj.predict(self._adj_X(profiles[ok], days[ok])), 0.5, 2.0)
        return f

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        base = np.clip(self.pipe.predict(rows[CAT + NUM]), 5, None)
        if self.adj is not None and "Days_To_Deadline" in rows:
            base = base * self.deadline_factor(rows["Profile"].to_numpy(),
                                               rows["Days_To_Deadline"].to_numpy(float))
        return np.clip(base, 5, None)


# ------------------------------------------------------------------- tasks
@dataclass
class Task:
    name: str
    task_type: str            # Work / Study / Meeting / Reading / Composing
    difficulty: int           # 1-10
    est_mins: int
    deadline: date
    start: date = None        # earliest allowed day (milestone window start)
    slip_until: date = None   # last-resort day if the window is full (project buffer)
    project: str = ""
    milestone: str = ""
    final_deadline: date = None   # real deadline, used for the model's Days_To_Deadline


@dataclass
class Chunk:
    task: Task
    est: int
    part: str
    note: str = ""


def split(task: Task):
    n = int(np.ceil(task.est_mins / MAX_CHUNK))
    sizes = [task.est_mins // n + (1 if i < task.est_mins % n else 0) for i in range(n)]
    return [Chunk(task, s, f"{i + 1}/{n}" if n > 1 else "") for i, s in enumerate(sizes)]


# --------------------------------------------------------------- scheduler
class AutoScheduler:
    def __init__(self, model: ProcrastinationModel, profile: str, start: date,
                 horizon_days: int = 7, sleep: dict = None, context: dict = None,
                 off_days: set = None):
        """
        sleep:    {date: expected hours of sleep}  (default: profile's historical mean)
        context:  {date: Life_Event_Context}       (default: Normal Routine)
        off_days: set of dates with no work
        """
        self.m, self.profile = model, profile
        self.sleep, self.context = sleep or {}, context or {}
        self.days = [start + timedelta(days=i) for i in range(horizon_days)
                     if (start + timedelta(days=i)) not in (off_days or set())]
        self.high_risk = model.high_risk.get(profile, 90)
        self.load = {d: 0 for d in self.days}
        self.cap = {d: self._capacity(d) for d in self.days}

    # inputs -------------------------------------------------------------
    def _sleep(self, d):   return self.sleep.get(d, self.m.mean_sleep.get(self.profile, 7.0))
    def _context(self, d): return self.context.get(d, "Normal Routine")

    def _capacity(self, d):
        sleep_factor = np.clip(1 - 0.08 * max(0, 7 - self._sleep(d)), 0.6, 1.0)
        return BASE_CAPACITY[d.strftime("%A")] * CONTEXT_FACTOR[self._context(d)] * sleep_factor

    # prediction (vectorised over candidate days) ------------------------
    def _predict_days(self, c: Chunk, days):
        """Returns (true expected delay, delay used for choosing a day)."""
        final = c.task.final_deadline or c.task.deadline
        rows = []
        for ref in (False, True):
            for d in days:
                rows.append({
                    "Profile": self.profile, "Day_Of_Week": d.strftime("%A"),
                    "Life_Event_Context": self._context(d), "TaskType": c.task.task_type,
                    "Sleep_Hours": self._sleep(d), "Difficulty": c.task.difficulty,
                    "Est_Duration_Mins": c.est,
                    "Days_To_Deadline": (np.nan if not c.task.project else
                                         REF_DAYS_TO_DEADLINE if ref else max(0, (final - d).days))})
        p = self.m.predict(pd.DataFrame(rows))
        return p[:len(days)], p[len(days):]

    def _focus(self, c):
        """Focused work time = estimate + the profile's typical overrun."""
        return c.est + self.m.overrun.get(self.profile, 0)

    def _block(self, c, procr):
        """Capacity used = focus + a slack buffer sized by expected delay.
        (Counting the whole delay would make plans infeasible; the delay is what
        the start-by times and nudges are meant to shrink.)"""
        return self._focus(c) + min(BUFFER_FRACTION * procr, MAX_BUFFER)

    def _cost(self, c, d, procr, block):
        load = (self.load[d] + block) / self.cap[d]
        fatigue = max(0, 7 - self._sleep(d)) * c.task.difficulty / 10
        days_left = (c.task.deadline - d).days
        return (procr + W_LOAD * load ** 2 + W_FATIGUE * fatigue
                + (W_DEADLINE_DAY if days_left == 0 else 0)
                + W_LATER * (d - self.days[0]).days
                + self._extra_cost(c, d))

    # hooks for subclasses ----------------------------------------------
    def _extra_cost(self, c, d): return 0.0
    def _allowed(self, c, d, block): return True
    def _commit(self, c, d, block): pass

    def _window(self, c):
        t = c.task
        return [d for d in self.days if (t.start is None or d >= t.start) and d <= t.deadline]

    def _fallback(self, c):
        t = c.task
        if t.slip_until is None:
            return []
        win = set(self._window(c))
        return [d for d in self.days if d <= t.slip_until and d not in win]

    # main ---------------------------------------------------------------
    def _options(self, c, days):
        if not days:
            return []
        true_p, cost_p = self._predict_days(c, days)
        out = []
        for d, procr, cp in zip(days, true_p, cost_p):
            block = self._block(c, procr)
            if self.load[d] + block <= self.cap[d] and self._allowed(c, d, block):
                out.append((self._cost(c, d, cp, block), d, float(procr), block))
        return out

    def plan(self, tasks):
        chunks = [c for t in tasks for c in split(t)]
        chunks.sort(key=lambda c: (c.task.deadline, -c.task.difficulty))
        placed, unplaced = [], []
        for c in chunks:
            options = self._options(c, self._window(c))
            if not options:
                options = self._options(c, self._fallback(c))
            if not options:
                unplaced.append(c)
                continue
            _, d, procr, block = min(options, key=lambda o: o[0])
            t = c.task
            if t.start and d < t.start:
                c.note = "worked ahead"
            elif d > t.deadline:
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
        groups = {}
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
            items.sort(key=lambda p: (p[1].task.deadline, -p[1].task.difficulty))
            if self.profile in WARMUP_PROFILES and len(items) > 1:
                easy = min(items, key=lambda p: (p[1].task.difficulty, p[1].est))
                items.remove(easy)
                items.insert(0, easy)
            clock = datetime.combine(d, datetime.strptime(DAY_START, "%H:%M").time())
            for _, c, procr, block in items:
                focus = self._focus(c)
                rows.append({
                    "Date": d, "Day": d.strftime("%a"),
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
                clock += timedelta(minutes=round(block) + BREAK_MINS)
        return pd.DataFrame(rows)

    def workload_summary(self):
        return pd.DataFrame({
            "Day": [d.strftime("%a") for d in self.days],
            "Planned_Mins": [round(self.load[d]) for d in self.days],
            "Capacity_Mins": [round(self.cap[d]) for d in self.days],
            "Utilisation_%": [round(100 * self.load[d] / self.cap[d]) for d in self.days],
        }, index=self.days)


# -------------------------------------------------------------------- demo
# if __name__ == "__main__":
#     data = pd.read_csv("chimera.csv")
#     model = ProcrastinationModel().fit(data)
#     print(f"Cross-validated R^2: {model.cv_r2:.3f} (low: predictions are tendencies)\n")

#     today = date.today()
#     d = lambda n: today + timedelta(days=n)
#     tasks = [
#         Task("Finish API refactor",         "Work",      9, 240, d(4)),
#         Task("Study AI frameworks paper",   "Study",     7, 150, d(5)),
#         Task("Sprint planning meeting",     "Meeting",   4,  60, d(1)),
#         Task("Read whitepaper on AI ethics", "Reading",  6,  90, d(6)),
#         Task("Write project report",        "Composing", 8, 180, d(6)),
#         Task("Review stakeholder feedback", "Work",      3,  45, d(2)),
#     ]
#     sched = AutoScheduler(model, "Chronic Procrastinator", today, 7,
#                           sleep={d(1): 5.5},
#                           context={d(3): "Exam/Project Crunch", d(5): "Holiday/Vacation"})
#     plan, unplaced = sched.plan(tasks)
#     pd.set_option("display.width", 220, "display.max_columns", 30)
#     print(plan.drop(columns=["Project", "Milestone", "Note"]).to_string(index=False))
#     print("\nWorkload balance:\n", sched.workload_summary().to_string())
#     for c in unplaced:
#         print(f"Could not fit: {c.task.name} {c.part} (due {c.task.deadline})")