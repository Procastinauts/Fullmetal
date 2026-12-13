from dataclasses import dataclass
from datetime import date

@dataclass
class Task:
    name: str
    task_type: str = ""
    difficulty: int = 1
    est_mins: int = 0
    deadline: date = None
    start: date = None
    slip_until: date = None
    project: str = ""
    milestone: str = ""
    task_id: str = ""
    final_deadline: date = None
    desc: str = ""
    urg: int = 5
    sleep: float = 7.0
    profile: str = "Student"
    status: str = "Normal Routine"

    def __post_init__(self):
        if not self.desc: self.desc=self.name

@dataclass
class Chunk:
    task: Task
    est: int
    part: str
    note: str = ""
