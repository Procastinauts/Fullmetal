### NOTE THAT THE CURRENT REPO STRUCUTRE IS INEFFICIENT AND IS JUST FOR EASY UNDERSTANDING AND NAVIGATION AS WE ARE STILL PROTOTYPING
# PLEASE KEEP THIS IN MIND SO DON'T CEMENT ANY FILEPATHS OR ATLEAST TAKE NOTE WHEN YOU DO

## This is the full repo of the procrastinaut app, the working name for now will be Orbit.
## The strucutre is contained in different sections called marks:
# 1. Mark3 contains the frontend ui and how it connects to users online
# 2. Mark2 contains the scheduling optimizer, the uses estimates of procrastination and real time tracking to auto shift and adjust to a team's or individual's procrastination habits
# 3. Mark1 contains the prediction models for procrastination minutes, completion, task type and difficulty. It also contains the internal database that is used to constantly recalibrate and tailor the model to each team and user.

### WHEN MAKING ANY COMMITS PLEASE ANNOUNCE BEFOREHAND IN THE GROUP CHAT TO AVOID ANY CLASHES
### ALL CONTRIBUTORS MUST UNDERSTAND WHAT EACH NEW COMMIT MEANS AND HOW IT SUPPORTS ORBIT

## THE HOPE IS THAT THE FINAL REPO STRUCUTRE WILL LOOK LIKE THIS 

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