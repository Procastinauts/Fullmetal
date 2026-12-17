import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import r2_score
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


CAT = ["Profile", "Day_Of_Week", "Life_Event_Context", "TaskType"]
NUM = ["Sleep_Hours", "Difficulty", "Est_Duration_Mins"]
class ProcrastinationModel:
    """
    Stage 1 - base model, trained on non-project records (rows without a Project_ID):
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
        self.adj, self.adj_profiles = None, []
        required = CAT + NUM + ['Procrastination_Mins','Actual_Duration_Mins']
        missing = set(required) - set(df.columns)
        if missing: raise ValueError(f'Missing training columns: {sorted(missing)}')
        if df[required].isna().any().any(): raise ValueError('Training rows contain missing required values')
        numeric = NUM + ['Procrastination_Mins','Actual_Duration_Mins']
        if not np.isfinite(df[numeric].to_numpy(float)).all(): raise ValueError('Training rows contain non-finite numbers')
        df = df.reset_index(drop=True)
        proj = df["Project_ID"].fillna("").ne("") if "Project_ID" in df else pd.Series(False, index=df.index)
        base = df[~proj].reset_index(drop=True)
        if len(base) < 10: raise ValueError('At least 10 non-project task records are required')
        X, y = base[CAT + NUM], base["Procrastination_Mins"].to_numpy()

        # Participant-held-out score; data provenance must be verified separately.
        # Single-user (local-first) data has no other participants -> shuffled K-fold instead.
        groups = base["Participant_ID"] if "Participant_ID" in base else pd.Series(0, index=base.index)
        if groups.nunique() >= 2:
            folds = GroupKFold(n_splits=min(5, groups.nunique())).split(X, y, groups)
        else:
            folds = KFold(n_splits=min(5, len(base)), shuffle=True, random_state=42).split(X, y)
        scores = []
        for tr, te in folds:
            m = clone(self.pipe).fit(X.iloc[tr], y[tr])
            if len(te) >= 2:
                scores.append(r2_score(y[te], m.predict(X.iloc[te])))
        self.cv_r2 = float(np.mean(scores)) if scores else 0.0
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