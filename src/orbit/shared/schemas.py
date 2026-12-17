from dataclasses import dataclass
from datetime import date

@dataclass
class Task:
    name: str
    desc:str 
    urg:int  
    sleep:float    
    est_mins: int
    deadline: date
    start: date = None        # earliest allowed day (milestone window start)
    slip_until: date = None   # last-resort day if the window is full (project buffer)
    project: str = ""
    milestone: str = ""
    task_id: str = ""
    final_deadline: date = None   # real deadline, used for the model's Days_To_Deadline
    task_type: str = ""
    difficulty: float = 5
    profile: str = "Student"
    context: str = "Normal Routine"


@dataclass
class Chunk:
    task: Task
    est: int
    part: str
    note: str = ""
