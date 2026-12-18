"""Local storage and orchestration. Model APIs stay in intelligence.service."""
from __future__ import annotations
from contextlib import contextmanager
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import csv
import json
import math
import sqlite3
import uuid

from intelligence.service import Intelligence, Attributes
from intelligence.globs.trainer import Report
from optimizer.schedule import Project, schedule_projects
from shared.schemas import Task
from paths import DATA, SAMPLE_CSV

CONTEXT = {'Normal':'Normal Routine','Project':'Exam/Project Crunch','Holiday':'Holiday/Vacation'}
OWNERS = {'preethi','clifford','filipi','jenya'}
PROFILES = ('Student','Chronic Procrastinator','Disciplined')
TYPES = ('Work','Study','Meeting','Reading','Composing')

def number(value, low, high, label, integer=False):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not low<=value<=high:
        raise ValueError(f'{label} must be {low}–{high}')
    if integer and int(value)!=value: raise ValueError(f'{label} must be a whole number')
    return int(value) if integer else float(value)

def timestamp(value=None):
    if value is not None and not isinstance(value,str): raise ValueError('Actual timestamp must be ISO date/time text')
    result = datetime.now(timezone.utc) if value is None else datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.tzinfo is None: result=result.astimezone()
    result=result.astimezone(timezone.utc)
    if result>datetime.now(timezone.utc)+timedelta(minutes=1): raise ValueError('Actual timestamps cannot be in the future')
    return result

class Service:
    def __init__(self, db_path=None, intelligence=None, owners=None):
        self.db_path=Path(db_path or DATA/'tasks.sqlite')
        self.db_path.parent.mkdir(parents=True,exist_ok=True)
        self.svc=intelligence or Intelligence()
        self.proposals={}
        self.owners = set(OWNERS if owners is None else owners)
        with self.connect() as db:
            for table in ('tasks','sessions','settings','tracking','reports'):
                db.execute(f'CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, record TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS meta (id TEXT PRIMARY KEY, value INTEGER NOT NULL)')
            db.execute("INSERT OR IGNORE INTO meta VALUES ('revision',0)")

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.db_path)
        try:
            with db: yield db
        finally: db.close()

    @staticmethod
    def _put(db,table,key,value):
        db.execute(f'INSERT OR REPLACE INTO {table} VALUES (?,?)',(key,json.dumps(value,allow_nan=False)))

    def _list(self,table):
        with self.connect() as db: return [json.loads(r[0]) for r in db.execute(f'SELECT record FROM {table} ORDER BY id')]

    def _get(self,table,key):
        if not isinstance(key,str) or not 1<=len(key)<=100: raise ValueError('Invalid record ID')
        with self.connect() as db: row=db.execute(f'SELECT record FROM {table} WHERE id=?',(key,)).fetchone()
        if row is None: raise ValueError(f'{table[:-1].title()} not found')
        return json.loads(row[0])

    def revision(self):
        with self.connect() as db: return db.execute("SELECT value FROM meta WHERE id='revision'").fetchone()[0]

    @staticmethod
    def _changed(db): db.execute("UPDATE meta SET value=value+1 WHERE id='revision'")

    def health(self):
        ready,error=self.svc.ready()
        return {'ready':ready,'error':error,'storage':'SQLite tasks, sessions and observations',
                'model':'Static embeddings + RidgeCV delay (experimental)','revision':self.revision()}

    def setup(self,progress=print): self.svc.setup(SAMPLE_CSV,progress)

    def list_tasks(self):
        rows=self.list_tracking()
        return [{**t,'remainingMinutes':max(0,round(t['duration']-sum(r.get('Progress_Mins',0) for r in rows if r['Task_ID']==t['id']),2))} for t in self._list('tasks')]
    def list_sessions(self): return self._list('sessions')
    def list_tracking(self): return self._list('tracking')

    def settings(self):
        saved={r['owner']:r for r in self._list('settings')}
        return {o:saved.get(o,{'owner':o,'profile':None,'sleepHours':7,'dailyMinutes':240,'dayStart':'09:00','lifeContext':'Normal'}) for o in sorted(self.owners)}

    def save_settings(self,r):
        if r.get('owner') not in self.owners or r.get('profile') not in PROFILES: raise ValueError('Choose a member and profile')
        clean={'owner':r['owner'],'profile':r['profile'],
            'sleepHours':number(r.get('sleepHours',7),0,24,'Sleep hours'),
            'dailyMinutes':number(r.get('dailyMinutes',240),30,720,'Daily minutes',True),
            'dayStart':r.get('dayStart','09:00'),'lifeContext':r.get('lifeContext','Normal')}
        self._clock(clean['dayStart'])
        if clean['lifeContext'] not in CONTEXT: raise ValueError('Unknown life context')
        if self._clock(clean['dayStart'])+clean['dailyMinutes']>1440: raise ValueError('Availability ends after midnight')
        with self.connect() as db:
            self._put(db,'settings',clean['owner'],clean);self._changed(db)
        return clean

    def suggest(self,r):
        desc=r.get('description','')
        if not isinstance(desc,str) or not 21<=len(desc.strip())<=500: raise ValueError('Description needs 21–500 characters')
        return asdict(self.svc.suggest(desc.strip()))

    def save(self,t):
        if not isinstance(t,dict): raise ValueError('Task must be an object')
        if not isinstance(t.get('id'),str) or not 1<=len(t['id'])<=100: raise ValueError('Invalid task ID')
        desc=t.get('description')
        if not isinstance(desc,str) or not 21<=len(desc.strip())<=500: raise ValueError('Description needs 21–500 characters')
        if t.get('owner') not in self.owners or t.get('status') not in ('todo','progress','done'): raise ValueError('Choose a valid owner and status')
        date.fromisoformat(t['due'])
        clean={k:t[k] for k in ('id','owner','status','due')}
        clean.update(description=desc.strip(),duration=number(t.get('duration'),1,1440,'Duration',True),
            sleepHours=number(t.get('sleepHours'),0,24,'Sleep hours'),urgency=number(t.get('urgency'),1,10,'Urgency',True),
            lifeContext=t.get('lifeContext'),demo=False)
        if clean['lifeContext'] not in CONTEXT: raise ValueError('Choose life context')
        clean['stress']=None if t.get('stress') is None else number(t['stress'],1,10,'Stress',True)
        if t.get('taskType'):
            if t['taskType'] not in TYPES: raise ValueError('Choose a valid task type')
            attrs=Attributes(t['taskType'],number(t.get('difficulty'),1,10,'Difficulty'))
        else: attrs=self.svc.suggest(clean['description'])
        clean.update(taskType=attrs.task_type,difficulty=attrs.difficulty)
        task=self.svc.fill(self._task(clean),attrs)
        clean.update(taskType=task.task_type,difficulty=task.difficulty)
        with self.connect() as db:
            for row in db.execute('SELECT id,record FROM sessions').fetchall():
                s=json.loads(row[1])
                if s['taskId']==t['id']:
                    if s.get('state')=='running': raise ValueError('Finish the running session before editing this task')
                    if s.get('state','pending')=='pending': db.execute('DELETE FROM sessions WHERE id=?',(row[0],))
            self._put(db,'tasks',clean['id'],clean);self._changed(db)
        return clean

    def delete(self,task_id):
        if not isinstance(task_id,str) or not 1<=len(task_id)<=100: raise ValueError('Invalid task ID')
        with self.connect() as db:
            for key,record in db.execute('SELECT id,record FROM sessions').fetchall():
                s=json.loads(record)
                if s['taskId']==task_id:
                    if s.get('state')=='running': raise ValueError('Finish the running session before deleting the task')
                    if s.get('state','pending')=='pending': db.execute('DELETE FROM sessions WHERE id=?',(key,))
            db.execute('DELETE FROM tasks WHERE id=?',(task_id,));self._changed(db)

    @staticmethod
    def _task(t,remaining=None):
        return Task(name=t['description'],desc=t['description'],urg=t['urgency'],sleep=t['sleepHours'],
            est_mins=t['duration'] if remaining is None else remaining,deadline=date.fromisoformat(t['due']),
            task_id=t['id'],task_type=t.get('taskType',''),difficulty=t.get('difficulty',5),
            context=CONTEXT[t['lifeContext']])

    @staticmethod
    def _clock(time):
        try: h,m=map(int,time.split(':'))
        except (ValueError,AttributeError): raise ValueError('Time must be HH:MM')
        if not 0<=h<=23 or not 0<=m<=59: raise ValueError('Invalid time')
        return h*60+m

    def plan(self,r):
        today=date.fromisoformat(r.get('start',date.today().isoformat()))
        if today<date.today(): raise ValueError('Planning must start today or later')
        selected=r.get('owner','all')
        if selected not in self.owners|{'all'}: raise ValueError('Unknown member')
        tasks=[t for t in self.list_tasks() if t['status']!='done' and (selected=='all' or t['owner']==selected)]
        if any(s.get('state')=='running' and (selected=='all' or s['owner']==selected) for s in self.list_sessions()):
            raise ValueError('Finish running sessions before replanning')
        tracking=self.list_tracking();settings=self.settings();sessions=[];unplaced=[];predictions=[]
        for owner in sorted(self.owners):
            owned=[t for t in tasks if t['owner']==owner]
            if not owned: continue
            prefs=settings[owner]
            if prefs['profile'] is None: raise ValueError(f'Choose a profile for {owner} in Member settings first')
            capacity=number(r.get('dailyMinutes',prefs['dailyMinutes']),30,720,'Daily minutes',True)
            start_time=r.get('dayStart',prefs['dayStart']);clock=self._clock(start_time)
            if clock+capacity>1440: raise ValueError('Availability ends after midnight')
            if today==date.today() and clock<datetime.now().hour*60+datetime.now().minute: raise ValueError('Choose a future start time or start tomorrow')
            sleep=number(r.get('sleepHours',prefs['sleepHours']),0,24,'Planning sleep')
            context=r.get('lifeContext',prefs['lifeContext'])
            if context not in CONTEXT: raise ValueError('Unknown planning context')
            loose=[];projects=[]
            for t in owned:
                if not t.get('taskType'):
                    unplaced.append({'taskId':t['id'],'description':t['description'],'reason':'Open task details and confirm task type/difficulty first'});continue
                due=date.fromisoformat(t['due'])
                if due<today:
                    unplaced.append({'taskId':t['id'],'description':t['description'],'reason':'Deadline is before planning start'});continue
                if (due-today).days>90: raise ValueError('Choose deadlines within 90 days of planning start')
                done=sum(x.get('Progress_Mins',0) for x in tracking if x['Task_ID']==t['id'])
                remaining=max(0,math.ceil(t['duration']-done-1e-6))
                if not remaining: continue
                task=self.svc.fill(self._task(t,remaining),Attributes(t['taskType'],t['difficulty']))
                predictions.append({'taskId':t['id'],'taskType':task.task_type,'difficulty':task.difficulty,'source':'Static embedding models (experimental)'})
                if remaining<=240: loose.append(task)
                else: projects.append(Project(name=task.name,desc=task.desc,urg=task.urg,sleep=task.sleep,
                    task_type=task.task_type,difficulty=task.difficulty,total_est_mins=remaining,
                    start=today,deadline=due,task_id=t['id']))
            if not loose and not projects: continue
            end=max([p.deadline for p in projects]+[t.deadline for t in loose])
            days=[today+timedelta(days=i) for i in range((end-today).days+1)]
            _,plan,missing=schedule_projects(self.svc.delay_model,prefs['profile'],projects,today,loose,
                sleep={d:sleep for d in days},context={d:CONTEXT[context] for d in days},daily_minutes=capacity,day_start=start_time)
            project_effort = {p.task_id: (p.total_est_mins, round(p.total_est_mins * 1.25)) for p in projects}
            for row in plan.to_dict('records'):
                raw, inflated = project_effort.get(row['Task_ID'], (1, 1))
                sessions.append({'id':uuid.uuid4().hex,'taskId':row['Task_ID'],'owner':owner,'date':row['Date'].isoformat(),
                    'start':row['Start_By'],'duration':row['Focus_Mins'],'blockMinutes':row['Block_Mins'],
                    'estimatedMinutes':row['Est_Mins'],'progressMinutes':row['Est_Mins'] * raw / inflated,
                    'expectedDelay':row['Expected_Delay_Mins'],'part':row['Task'],'note':row['Note'],'project':row['Project'],
                    'profile':prefs['profile'],'sleepHours':sleep,'lifeContext':CONTEXT[context],'state':'pending'})
            for c in missing: unplaced.append({'taskId':c.task.task_id,'description':c.task.name,
                'reason':'Cannot fit under the current capacity, buffer and project-spread rules','minutes':c.est})
        token=uuid.uuid4().hex
        result={'proposalId':token,'revision':self.revision(),'owner':selected,'sessions':sessions,'unplaced':unplaced,'predictions':predictions,
            'modelInfo':{'delayCVR2':self.svc.delay_model.cv_r2,'textModel':'Static embeddings; corrections retained','projectEstimateMultiplier':1.25}}
        self.proposals[token]=result
        if len(self.proposals)>20: self.proposals.pop(next(iter(self.proposals)))
        return result

    def apply_plan(self,r):
        plan=self.proposals.get(r.get('proposalId'))
        if not plan: raise ValueError('Preview expired; generate another')
        if plan['revision']!=self.revision(): raise ValueError('Tasks, profiles or tracking changed; generate another preview')
        with self.connect() as db:
            for key,record in db.execute('SELECT id,record FROM sessions').fetchall():
                s=json.loads(record)
                if s.get('state','pending')=='pending' and (plan['owner']=='all' or s['owner']==plan['owner']):
                    db.execute('DELETE FROM sessions WHERE id=?',(key,))
            for s in plan['sessions']: self._put(db,'sessions',s['id'],s)
            self._changed(db)
        self.proposals.clear()
        return self.list_sessions()

    def save_session(self,r):
        t=self._get('tasks',r['taskId']);day=date.fromisoformat(r['date']);start=self._clock(r['start'])
        duration=number(r['duration'],1,720,'Session minutes',True)
        if day>date.fromisoformat(t['due']) or start+duration>1440: raise ValueError('Session must finish before the deadline and midnight')
        key=r.get('id') or uuid.uuid4().hex
        if not isinstance(key,str) or not 1<=len(key)<=100: raise ValueError('Invalid session ID')
        for s in self.list_sessions():
            if s['id']==key and s.get('state','pending')!='pending': raise ValueError('A started session cannot be edited')
            if s['id']!=key and s['owner']==t['owner'] and s['date']==r['date']:
                other=self._clock(s['start'])
                if start<other+s.get('blockMinutes',s['duration']) and start+duration>other: raise ValueError('This member has an overlapping session')
        prefs=self.settings()[t['owner']]
        if prefs['profile'] is None: raise ValueError('Choose the member profile first')
        s={'id':key,'taskId':t['id'],'owner':t['owner'],'date':r['date'],'start':r['start'],'duration':duration,
            'blockMinutes':duration,'estimatedMinutes':duration,'progressMinutes':duration,'expectedDelay':None,
            'part':t['description'],'note':'Manual session','project':'','profile':prefs['profile'],
            'sleepHours':t['sleepHours'],'lifeContext':CONTEXT[t['lifeContext']],'state':'pending'}
        with self.connect() as db: self._put(db,'sessions',key,s);self._changed(db)
        return s

    def delete_session(self,r):
        s=self._get('sessions',r['id'])
        if s.get('state','pending')!='pending': raise ValueError('Started or completed observations are retained')
        with self.connect() as db: db.execute('DELETE FROM sessions WHERE id=?',(s['id'],));self._changed(db)

    def start_session(self,r):
        s=self._get('sessions',r['id'])
        if s.get('state','pending')!='pending': raise ValueError('Session has already started')
        if any(x.get('state')=='running' and x['owner']==s['owner'] for x in self.list_sessions()): raise ValueError('This member already has a running session')
        s.update(state='running',actualStart=timestamp(r.get('actualStart')).isoformat())
        with self.connect() as db: self._put(db,'sessions',s['id'],s);self._changed(db)
        return s

    def finish_session(self,r):
        s=self._get('sessions',r['id'])
        if s.get('state')!='running': raise ValueError('Start this session before finishing it')
        finish=timestamp(r.get('actualFinish'));start=timestamp(s['actualStart'])
        if finish<=start: raise ValueError('Finish must follow start')
        elapsed=(finish-start).total_seconds()/60
        planned=datetime.fromisoformat(s['date']+'T'+s['start']).astimezone(timezone.utc)
        delay=max(0,(start-planned).total_seconds()/60)
        t=self._get('tasks',s['taskId'])
        row={'Session_ID':s['id'],'Task_ID':t['id'],'Participant_ID':s['owner'],'Profile':s['profile'],
            'Date':start.date().isoformat(),'Day_Of_Week':planned.astimezone().strftime('%A'),
            'Life_Event_Context':s['lifeContext'],'Sleep_Hours':s['sleepHours'],'TaskType':t['taskType'],
            'Difficulty':t['difficulty'],'Description':t['description'],'Est_Duration_Mins':s['estimatedMinutes'],
            'Procrastination_Mins':delay,'Actual_Duration_Mins':elapsed+delay,'Active_Duration_Mins':elapsed,
            'Is_Completed':1,'Progress_Mins':s['progressMinutes'],'Predicted_Delay_Mins':s['expectedDelay'],
            'Actual_Start':s['actualStart'],'Actual_Finish':finish.isoformat(),'Project_ID':s['project'],
            'Days_To_Deadline':max(0,(date.fromisoformat(t['due'])-planned.date()).days),
            'Sample_Weight':1,'Source':'observed_start_delay_proxy'}
        s.update(state='done',actualFinish=finish.isoformat())
        done=sum(x['Progress_Mins'] for x in self.list_tracking() if x['Task_ID']==t['id'])+s['progressMinutes']
        t['status']='done' if done>=t['duration']-1e-6 else 'progress'
        with self.connect() as db:
            self._put(db,'tracking',s['id'],row);self._put(db,'sessions',s['id'],s);self._put(db,'tasks',t['id'],t);self._changed(db)
        return row

    def export_tracking(self):
        rows=sorted(self.list_tracking(),key=lambda row:row.get('Actual_Finish',row.get('Date','')))
        if not rows: raise ValueError('Record at least one completed session first')
        path=self.db_path.parent/'tracking.csv'
        with path.open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
        return path

    def recalibrate(self,r):
        index=r.get('index','procrastination')
        if index not in ('procrastination','task_type','difficulty'): raise ValueError('Unknown model')
        report=self.svc.recalibrate(index,SAMPLE_CSV,self.export_tracking())
        key=uuid.uuid4().hex;record=asdict(report);record['candidate']=str(report.candidate)
        with self.connect() as db: self._put(db,'reports',key,record)
        return self._report(key,record)

    @staticmethod
    def _report(key,record):
        return {'id':key,**{k:v for k,v in record.items() if k not in ('candidate','digest','live_digest')},
            'better':record['old_score'] is None or record['new_score']>=record['old_score'],
            'note':'Candidate only. Comparison is approximate; live training may overlap evaluation data. Improvement is not guaranteed.'}

    def reports(self):
        with self.connect() as db: return [self._report(k,json.loads(v)) for k,v in db.execute('SELECT id,record FROM reports')]

    def approve(self,r):
        if r.get('confirm') is not True: raise ValueError('Explicit approval is required')
        record=self._get('reports',r['id'])
        if record['old_score'] is not None and record['new_score']<record['old_score'] and r.get('allowWorse') is not True:
            raise ValueError('Candidate scored worse. Keep the live model, or explicitly allow the downgrade.')
        record['candidate']=Path(record['candidate']);self.svc.approve(Report(**record))
        with self.connect() as db: db.execute('DELETE FROM reports WHERE id=?',(r['id'],));self._changed(db)
        return {'approved':True,'index':record['index']}
