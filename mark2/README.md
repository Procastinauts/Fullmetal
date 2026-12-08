This is Mark2 the auto scheduling section of this project
to use it first you must first provide a dataset for this model to properly predict the optimal schedule and "From schedule import ProcrastinationModel", and then ProcrastinationModel.fit(on your data set).

from there it create the optimal schedule based on what it can infer from the past datasets 

projects = [
    Project("Thesis chapter", "Composing", 8, 900, today, d(27)),
    Project("Group presentation", "Work", 6, 400, today, d(13),
        milestones=[("Research", 0.4, d(6)), ("Slides", 0.4, d(10)), ("Rehearsal", 0.2, d(12))]),
    ]
loose = [Task("Dentist admin + forms", "Work", 2, 45, d(3)),
            Task("Weekly reading", "Reading", 4, 90, d(9))]

## this part we must make ourselves either in mark 1 or 2 layer
All tasks are split into two categories loose tasks where at maximum only last less than 4 hours (240 minutes worth of estimated time), and project tasks which are greater than 4 hours, and then the user can either split into milestones or complete in one go without milestones (set a limit for estimated time to never be more than 1 day/24 hours worth/1440 minutes or the user can adjust)

## Things to improve on/really restructured
1.Predict.py overall okay just need to general as most things such as dataclasses are decentralized & unorganized
2.schedule.py the model can be saved to the predictior folder in mark 1, that need to be taken accounted for
3.gettask.py overall doesnt work as intended, need to have proper input ui, tbh better to be attached to mark 1 instead of mark 2
4.main.py must be the input point from mark 1 and mark 2, where main.py receives all the tasks, outputs the predicitons of difficulty, tasktype from mark 1 and outputs the optimized schedule in mark 2

## Summary
Restructure all files in mark 2, move the prediciton model to mark 1 folders, create proper UI input (make dates, descriptions easy to inputs)