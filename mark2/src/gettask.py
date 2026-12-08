from datetime import date
import pandas as pd 

from predict import Task
from schedule import Project

LIMIT_MINS = 240   # 4 hours


def collect_inputs():
    projects, loose = [], []
    print("Add your tasks. Press Ctrl+C at any time to stop.\n")
    while True:
        try:
            name = input("Task name: ").strip()
            task_type = input("Type (Work / Study / Meeting / Reading / Composing): ").strip()
            difficulty = int(input("Difficulty (1-10): "))
            est_mins = int(input("Estimated total time in minutes: "))
            deadline = date.fromisoformat(input("Deadline (YYYY-MM-DD): ").strip())

            if est_mins < LIMIT_MINS:
                loose.append(Task(name, task_type, difficulty, est_mins, deadline))
                print(f"-> added '{name}' as a loose task\n")
                continue

            start_text = input("Start date (YYYY-MM-DD, Enter = today): ").strip()
            start = date.fromisoformat(start_text) if start_text else date.today()

            milestones = []
            print("Milestones (optional). Leave the label empty to finish.")
            while True:
                label = input("  Milestone name: ").strip()
                if not label:
                    break
                share = float(input("  Share of the work (e.g. 0.4 for 40%): "))
                due = date.fromisoformat(input("  Due date (YYYY-MM-DD): ").strip())
                milestones.append((label, share, due))

            projects.append(Project(name, task_type, difficulty, est_mins, start, deadline,
                                    milestones=milestones or None))
            print(f"-> added '{name}' as a project\n")

        except ValueError:
            print("That input wasn't valid, skipping this task.\n")
        except (KeyboardInterrupt, EOFError):
            print("\nDone.")
            break
    return projects, loose


if __name__ == "__main__":
    projects, loose = collect_inputs()
    print(f"\n{len(projects)} project(s), {len(loose)} loose task(s)")
    pd.to_csv(projects)
    pd.to_csv(loose)
    for p in projects:
        print("  Project:", p)
    for t in loose:
        print("  Loose:  ", t)