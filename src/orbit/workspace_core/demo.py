"""Deterministic, editable, explicitly synthetic demonstration records."""
from datetime import date, datetime, timedelta, timezone
import shutil
from workspace_core.service import Platform

TEAMS=['Development','Design','Research','Operations']
NAMES=['Amira Chen','Daniel Tan','Priya Kumar','Marcus Lim','Sarah Lee','Ethan Wong','Nadia Rahman','Oliver Ng','Mei Lin','Arjun Rao','Sofia Teo','Lucas Goh','Aisha Ali','Ryan Koh','Chloe Yap','Hannah Low','Adam Ong','Zara Ho','Isaac Sim','Maya Chua']
TASKS=[('Design the onboarding flow','Design'),('Build the reporting dashboard','Work'),('Review user interview notes','Reading'),('Prepare the launch checklist','Composing'),('Validate the scheduling rules','Study'),('Run a team planning meeting','Meeting'),('Write the user guide','Composing'),('Analyze pilot feedback','Study'),('Review accessibility findings','Reading'),('Prepare the next sprint plan','Work'),('Test backup and restoration','Work'),('Publish the research summary','Composing')]

def create_demo(root,intelligence,reset=False):
    if reset and root.exists():shutil.rmtree(root)
    app=Platform(root,intelligence);app.demo=True
    if app.entities('teams'):return app
    w=app.entity('workspaces',{'id':'demo-workspace','name':'Orbit demo organization'})
    today=date.today()
    for k,name in enumerate(TEAMS):
        team=app.entity('teams',{'id':f'demo-team-{k}','workspaceId':w['id'],'name':name});s=app.team(team['id'])
        for i in range(5):
            mid=f'demo-member-{k*5+i}'
            s.save_member({'id':mid,'name':NAMES[k*5+i],'jobTitle':['Team lead','Analyst','Designer','Developer','Researcher'][i],'skills':['Work','Reading','Design'] if k==1 else ['Work','Study','Composing'],'dailyMinutes':90 if k==0 and i==0 else 300,'profile':'Student' if i%2 else 'Disciplined','workDays':list(range(7))})
        for j,(title,typ) in enumerate(TASKS):
            key=f'demo-task-{k}-{j}';completed=j<4 if k==2 else j<2
            overdue=j==3 and not completed;due=today+timedelta(days=-2 if overdue else 4+j)
            owner=f'demo-member-{k*5+(0 if k==0 and j>=4 else j%5)}'
            t={'id':key,'title':title,'description':f'{title} for the {name.lower()} team; review findings and deliver a clear result.','owner':owner,'status':'done' if completed else 'blocked' if j==2 else 'progress' if j==4 else 'todo','due':due.isoformat(),'startDate':(today-timedelta(days=14)).isoformat(),'duration':240 if k==0 and j>=4 else 60+j*10,'sleepHours':7,'urgency':9 if overdue else 3+j%7,'lifeContext':'Normal','taskType':typ if typ!='Design' else 'Work','difficulty':3+j%6,'tags':[typ],'notes':'Synthetic demo record; freely edit this task.','dependencies':[f'demo-task-{k}-4'] if j==5 else [],'completedAt':(datetime.now(timezone.utc)-timedelta(days=2)).isoformat() if completed else None}
            s.save(t)
        # Add accepted plans before synthetic observations so every scheduling view has examples.
        try:
            plan=s.plan({'start':(today+timedelta(days=1)).isoformat()});s.apply_plan({'proposalId':plan['proposalId']})
        except ValueError:pass
        with s.connect() as db:
            for t in s.list_tasks():
                if t['status']!='done':continue
                row={'Session_ID':'history-'+t['id'],'Task_ID':t['id'],'Participant_ID':t['owner'],'Profile':'Student','Date':(today-timedelta(days=2)).isoformat(),'Day_Of_Week':(today-timedelta(days=2)).strftime('%A'),'Life_Event_Context':'Normal Routine','Sleep_Hours':7,'TaskType':t['taskType'],'Difficulty':t['difficulty'],'Description':t['description'],'Est_Duration_Mins':t['duration'],'Procrastination_Mins':10,'Actual_Duration_Mins':t['duration']+15,'Active_Duration_Mins':t['duration']+5,'Is_Completed':1,'Progress_Mins':t['duration'],'Predicted_Delay_Mins':None,'Actual_Start':(datetime.now(timezone.utc)-timedelta(days=2,hours=2)).isoformat(),'Actual_Finish':t['completedAt'],'Days_To_Deadline':5,'Project_ID':'','Sample_Weight':0,'Source':'synthetic_demo'}
                s._put(db,'tracking',row['Session_ID'],row)
    return app
