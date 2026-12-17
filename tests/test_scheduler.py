from datetime import date,timedelta
import pandas as pd
from intelligence.service import Attributes
from optimizer.predict import AutoScheduler
from optimizer.schedule import Project,project_tasks,project_report,schedule_projects,take_input
from shared.schemas import Task

def test_single_task_and_sleep_capacity(intelligence):
    d=date.today()+timedelta(days=1)
    task=Task(name='Read',desc='Read the research paper and list findings',urg=8,sleep=7,est_mins=45,deadline=d+timedelta(days=3),task_type='Reading',difficulty=3)
    sched=AutoScheduler(intelligence.delay_model,'Student',d,4,daily_minutes=240,sleep={d:4})
    assert sched.cap[d]<sched.cap[d+timedelta(days=1)]
    plan,missing=sched.plan([task]);assert len(plan)==1 and not missing
    assert plan.iloc[0].Focus_Mins>=45

def test_project_keywords_report_and_service_reuse(intelligence):
    d=date.today()+timedelta(days=1)
    p=Project('Report','Work',5,300,d,d+timedelta(days=13),task_id='project-id',desc='Prepare research report',sleep=7)
    pieces=project_tasks(p,d);assert pieces and all(t.task_type=='Work' and t.desc==p.desc for t in pieces)
    sched,plan,missing=take_input(intelligence,{'loose':[],'projects':[p]},'Student',d)
    assert not missing and not plan.empty
    assert project_report(plan,[p]).iloc[0].Project=='Report'
    assert plan.Est_Mins.sum()==375
    assert all(x<=sched.cap[k] for k,x in sched.load.items())

def test_empty_plan(intelligence):
    _,plan,missing=schedule_projects(intelligence.delay_model,'Student',[],date.today())
    assert plan.empty and not missing
