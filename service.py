"""Task storage and Mark 1 → Mark 2 orchestration. No network calls on import."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from datetime import date, timedelta, datetime
import json
import sqlite3
from contextlib import contextmanager
import math
import pandas as pd
from orbit.intelligence.predictors.delay import ProcrastinationModel
from orbit.intelligence.predictors.text import TextModels
from orbit.optimizer.schedule import Project, schedule_projects
from orbit.shared.schemas import Task

ROOT=Path(__file__).resolve().parent
CONTEXT={'Normal':'Normal Routine','Project':'Exam/Project Crunch','Holiday':'Holiday/Vacation'}
OWNERS={'preethi','clifford','filipi','jenya'}
class Service:
    def __init__(self, db_path=None):
        self.db_path=str(db_path or ROOT/'data/tasks.sqlite')
        Path(self.db_path).parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, record TEXT NOT NULL)')
        self.model=None
        self.text=None
    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.db_path)
        try:
            with db: yield db
        finally: db.close()
    def train(self, legacy_config=None, text_model="minilm"):
        dataset=ROOT/'src/orbit/dataset_sample/chimera.csv'
        if not dataset.is_file():
            raise ValueError('Dataset missing. Run python setup_minilm.py --dataset /path/to/chimera.csv first.')
        data=pd.read_csv(dataset)
        self.model=ProcrastinationModel().fit(data)
        if legacy_config:
            from orbit.intelligence.predictors.legacy import LegacyTextModels
            self.text=LegacyTextModels(legacy_config)
            self.text_source='Original saved text models (experimental)'
        elif text_model=='minilm':
            from orbit.intelligence.predictors.minilm import MiniLMTextModels
            self.text=MiniLMTextModels()
            self.text_source='MiniLM (experimental)'
        elif text_model=='baseline':
            self.text=TextModels().fit(data)
            self.text_source='Text baseline (unvalidated)'
        else:
            raise ValueError('Unknown text model')
        from orbit.intelligence.service import Intelligence
        self.intelligence=Intelligence(text_model=self.text,delay_model=self.model)
    def list_tasks(self):
        with self.connect() as db:
            return [json.loads(row[0]) for row in db.execute('SELECT record FROM tasks ORDER BY id')]
    def save(self,t):
        if not isinstance(t,dict): raise ValueError('Task must be an object')
        if not isinstance(t.get('id'),str) or not 1<=len(t['id'])<=100: raise ValueError('Invalid task ID')
        if not isinstance(t.get('description'),str) or not 21<=len(t['description'].strip())<=500: raise ValueError('Description needs 21–500 characters')
        if t.get('owner') not in OWNERS or t.get('status') not in ('todo','progress','done'): raise ValueError('Choose a valid owner and status')
        date.fromisoformat(t['due'])
        for key,lo,hi in [('duration',1,1440),('sleepHours',0,24),('urgency',1,10)]:
            value=t.get(key)
            if isinstance(value,bool) or not isinstance(value,(float,int)) or not math.isfinite(value) or not lo<=value<=hi: raise ValueError(f'Invalid {key}: expected {lo}–{hi}')
        if int(t['duration'])!=t['duration']: raise ValueError('Duration must be whole minutes')
        if t.get('lifeContext') not in CONTEXT: raise ValueError('Choose life context')
        clean={k:t[k] for k in ('id','description','owner','status','due','duration','sleepHours','urgency','lifeContext')}
        clean['stress']=t.get('stress');clean['demo']=False
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO tasks VALUES (?,?)',(clean['id'],json.dumps(clean)))
        return clean
    def delete(self,task_id):
        with self.connect() as db: db.execute('DELETE FROM tasks WHERE id=?',(task_id,))
    def plan(self,request):
        if self.model is None: raise ValueError('Models are not ready')
        today=date.fromisoformat(request.get('start',date.today().isoformat()))
        if today<date.today(): raise ValueError('Planning must start today or later')
        capacity=int(request.get('dailyMinutes',240));start_time=request.get('dayStart','09:00')
        hh,mm=map(int,start_time.split(':'))
        if not 0<=hh<24 or not 0<=mm<60 or not 30<=capacity<=720 or hh*60+mm+capacity>1440: raise ValueError('Choose 30–720 available minutes within one day')
        if today==date.today() and hh*60+mm < datetime.now().hour*60+datetime.now().minute: raise ValueError('Choose a future start time or start tomorrow')
        selected=request.get('owner','all')
        if selected not in OWNERS|{'all'}: raise ValueError('Unknown member')
        tasks=[t for t in self.list_tasks() if t['status']!='done' and (selected=='all' or t['owner']==selected)]
        sessions=[];unplaced=[];predictions=[]
        for owner in sorted(OWNERS):
            owned=[t for t in tasks if t['owner']==owner];loose=[];projects=[]
            for t in owned:
                due=date.fromisoformat(t['due'])
                if due<today:
                    unplaced.append({'taskId':t['id'],'description':t['description'],'reason':'Deadline is before planning start'});continue
                if (due-today).days>90: raise ValueError('Choose deadlines within 90 days of planning start')
                raw_task=Task(name=t['description'],desc=t['description'],urg=t['urgency'],sleep=t['sleepHours'],est_mins=int(t['duration']),deadline=due,start=today,status=CONTEXT[t['lifeContext']])
                attrs=self.intelligence.suggest(raw_task)
                from orbit.intelligence.service import TASK_LABELS
                typ,diff=TASK_LABELS[attrs.task_type],int(attrs.difficulty)
                predictions.append({'taskId':t['id'],'taskType':typ,'difficulty':diff,'source':self.text_source})
                if t['duration']<=240:
                    loose.append(Task(t['description'],typ,diff,int(t['duration']),due,start=today,task_id=t['id']))
                else:
                    projects.append(Project(t['description'],typ,diff,int(t['duration']),today,due,task_id=t['id']))
            if not loose and not projects: continue
            end=max([p.deadline for p in projects]+[t.deadline for t in loose]);days=[today+timedelta(days=i) for i in range((end-today).days+1)]
            # Daily context is explicit; use a consistent owner setting rather than task order.
            sleep=float(request.get('sleepHours',7));context=request.get('lifeContext','Normal')
            if not math.isfinite(sleep) or not 0<=sleep<=24 or context not in CONTEXT: raise ValueError('Invalid planning context')
            _,plan,missing=schedule_projects(self.model,'Student',projects,today,loose,sleep={d:sleep for d in days},context={d:CONTEXT[context] for d in days},daily_minutes=capacity,day_start=start_time)
            for row in plan.to_dict('records'):
                sessions.append({'taskId':row['Task_ID'],'owner':owner,'date':row['Date'].isoformat(),'start':row['Start_By'],'duration':row['Focus_Mins'],'expectedDelay':row['Expected_Delay_Mins'],'part':row['Task'],'note':row['Note']})
            for c in missing: unplaced.append({'taskId':c.task.task_id,'description':c.task.name,'reason':'Not enough time before deadline','minutes':c.est})
        return {'sessions':sessions,'unplaced':unplaced,'predictions':predictions,'modelInfo':{'delayCVR2':self.model.cv_r2,'textModel':self.text_source,'profile':'Student','projectEstimateMultiplier':1.25}}
