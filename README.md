> **Run the integrated prototype:** see [INTEGRATION.md](INTEGRATION.md) for setup, current folders, model results and limitations. The architecture below describes the planned structure.

# 🪐 Orbit (Procrastinaut App)

> ⚠️ **PROTOTYPE NOTICE**
> The current repository structure is intentionally simplified for easy understanding and navigation while we prototype. **Do not hardcode or cement any filepaths yet**—or at least keep track of them if you do, as the directory layout will evolve.

---

## 🏗️ System Architecture ("Marks")

Orbit is organized into three core functional layers:

1. **Mark 3 (`frontend`)** – The user-facing UI and online connection layer.
2. **Mark 2 (`optimizer`)** – The scheduling optimizer that uses procrastination estimates and real-time tracking to automatically shift and adapt to an individual's or team's habits.
3. **Mark 1 (`intelligence`)** – The prediction models (forecasting procrastination minutes, completion likelihood, task type, and difficulty) alongside the internal database used to continuously recalibrate and tailor models to each user and team.

---

## 🤝 Contributor Guidelines

* **Announce Before Committing:** Always post in the group chat before pushing commits to avoid merge conflicts and overlapping work.
* **Commit Clarity:** Ensure every commit has a clear purpose and that all contributors understand what the change does and how it supports Orbit.

---

## 🎯 Target Repository Structure

Once we move past the prototype phase, the goal is to transition into this unified layout:

```text
orbit/
├── frontend/
│   └── mark3_ui/
│       ├── components/
│       ├── views/
│       │   ├── individual/
│       │   └── team/
│       └── services/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── mark1_intelligence/
│   │   │   ├── models/
│   │   │   ├── calibration/
│   │   │   └── pipelines/
│   │   └── mark2_optimizer/
│   │       ├── engine/
│   │       ├── shifter/
│   │       └── team_sync/
│   │
│   └── database/
│       ├── models/
│       └── migrations/
│
├── shared/
├── tests/
└── README.md
```
