"""Team-scoped storage and desktop use cases. No network service required."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from dataclasses import asdict
from contextlib import contextmanager
import csv
import io
import json
import math
import re
import shutil
import sqlite3
import uuid
from optimizer.service import Service, OWNERS, PROFILES, TYPES, CONTEXT, number
from intelligence.service import Intelligence
from paths import DATA
from workspace_core.planner import generate, minutes, windows, capacity, STATUSES, topological

SCHEMA=1

def text(value, label, maximum=500, minimum=1):
    if not isinstance(value,str) or not minimum<=len(value.strip())<=maximum:raise ValueError(f'{label}: enter {minimum}–{maximum} characters')
    return value.strip()

def uid(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',value):raise ValueError('Invalid identifier')
    return value

def strings(value, label, maximum=30):
    if not isinstance(value,list) or len(value)>maximum:raise ValueError(f'{label}: invalid list')
    return list(dict.fromkeys(text(v,label,100) for v in value))

class TeamService(Service):
    def __init__(self,path,intelligence):
        path=Path(path)
        if path.exists():
            with sqlite3.connect(path) as check:version=check.execute('PRAGMA user_version').fetchone()[0]
            if version>SCHEMA:raise ValueError('This database was created by a newer Orbit version')
            if version==0:
                backup=path.with_name('before-desktop-migration.sqlite')
                if not backup.exists():
                    with sqlite3.connect(path) as source,sqlite3.connect(backup) as dest:source.backup(dest)
        super().__init__(path,intelligence,owners=[])
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS members (id TEXT PRIMARY KEY, record TEXT NOT NULL)')
            db.execute(f'PRAGMA user_version={SCHEMA}')
        self.owners={m['id'] for m in self.members() if not m.get('archived')}

    def list_tasks(self):
        return [{**t,'remainingMinutes':0 if t['status']=='done' else t['remainingMinutes']} for t in super().list_tasks()]

    def members(self):return self._list('members')

    def save_member(self,r):
        key=uid(r.get('id') or uuid.uuid4().hex)
        m={'id':key,'name':text(r.get('name'),'Name',100),'jobTitle':text(r.get('jobTitle') or 'Team member','Job title',100),
           'skills':strings(r.get('skills',[]),'Skills'),'archived':bool(r.get('archived',False)),
           'profile':r.get('profile','Student'),'sleepHours':number(r.get('sleepHours',7),0,24,'Sleep hours'),
           'dailyMinutes':number(r.get('dailyMinutes',240),30,720,'Daily capacity',True),
           'dayStart':r.get('dayStart','09:00'),'dayEnd':r.get('dayEnd','18:00'),
           'workDays':r.get('workDays',[0,1,2,3,4]),'breaks':r.get('breaks',[{'start':'12:00','end':'13:00'}]),
           'unavailableDates':strings(r.get('unavailableDates',[]),'Unavailable dates',366),'lifeContext':r.get('lifeContext','Normal'),
           'avatarColor':r.get('avatarColor','#7465e8')}
        if m['profile'] not in PROFILES or m['lifeContext'] not in CONTEXT:raise ValueError('Choose a supported profile/context')
        a,b=minutes(m['dayStart']),minutes(m['dayEnd'])
        if b<=a or m['dailyMinutes']>b-a:raise ValueError('Capacity must fit inside working hours')
        if not isinstance(m['workDays'],list) or not m['workDays'] or any(type(x) is not int or x not in range(7) for x in m['workDays']):raise ValueError('Select working weekdays')
        if not isinstance(m['breaks'],list) or len(m['breaks'])>8:raise ValueError('At most eight breaks')
        for pause in m['breaks']:
            if not isinstance(pause,dict) or not a<=minutes(pause['start'])<minutes(pause['end'])<=b:raise ValueError('Break must fall inside working hours')
        for d in m['unavailableDates']:date.fromisoformat(d)
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',m['avatarColor']):raise ValueError('Invalid avatar color')
        if any(s['owner']==key and s['state']=='running' for s in self.list_sessions()):raise ValueError('Finish running work before changing member availability')
        with self.connect() as db:
            self._put(db,'members',key,m)
            self._put(db,'settings',key,{'owner':key,**{k:m[k] for k in ('profile','sleepHours','dailyMinutes','dayStart','lifeContext')}})
            # Preserve outcomes; invalidate all pending work affected by availability changes.
            for s in self.list_sessions():
                if s['state']=='pending':db.execute('DELETE FROM sessions WHERE id=?',(s['id'],))
            self._changed(db)
        self.owners={x['id'] for x in self.members() if not x['archived']}
        return m

    def remove_member(self,r):
        old=self._get('members',r['id']);active=[t for t in self.list_tasks() if t['owner']==old['id'] and t['status']!='done']
        replacement=r.get('reassignTo')
        if active and (replacement not in self.owners or replacement==old['id']):raise ValueError('Reassign active tasks to another active member before archiving')
        if any(s['owner']==old['id'] and s['state']=='running' for s in self.list_sessions()):raise ValueError('Finish running work first')
        with self.connect() as db:
            for t in active:t['owner']=replacement;self._put(db,'tasks',t['id'],t)
            for s in self.list_sessions():
                if s['state']=='pending':db.execute('DELETE FROM sessions WHERE id=?',(s['id'],))
            old['archived']=True;self._put(db,'members',old['id'],old);self._changed(db)
        self.owners.discard(old['id']);return old

    def save(self,t):
        uid(t.get('id'))
        status=t.get('status','todo')
        if status not in STATUSES:raise ValueError('Unknown task status')
        title=text(t.get('title') or t.get('description','')[:80],'Task title',120)
        dependencies=strings(t.get('dependencies',[]),'Dependencies',100)
        for dependency in dependencies:uid(dependency)
        if t.get('id') in dependencies:raise ValueError('A task cannot depend on itself')
        existing={x['id']:x for x in self.list_tasks()}
        if any(d not in existing for d in dependencies):raise ValueError('Dependency is not in this team')
        start=t.get('startDate') or date.today().isoformat();date.fromisoformat(start)
        if start>t['due']:raise ValueError('Start date must be before due date')
        tags=strings(t.get('tags',[]),'Tags');notes=text(t.get('notes') or ' ','Notes',5000,0)
        test={**t,'dependencies':dependencies};topological([test]+[x for x in existing.values() if x['id']!=t['id']])
        cleaned=super().save({**t,'status':{'done':'done','progress':'progress'}.get(status,'todo')})
        clean={**cleaned,'title':title,'status':status,'startDate':start,'tags':tags,'notes':notes,'dependencies':dependencies,
               'completedAt':t.get('completedAt') or (datetime.now(timezone.utc).isoformat() if status=='done' else None)}
        with self.connect() as db:
            self._put(db,'tasks',clean['id'],clean);self._changed(db)
            # Dependency edits invalidate previews and downstream pending sessions.
            for s in self.list_sessions():
                if s['state']=='pending':db.execute('DELETE FROM sessions WHERE id=?',(s['id'],))
        return clean

    def finish_session(self,r):
        result=super().finish_session(r);t=self._get('tasks',result['Task_ID'])
        if t['status']=='done':
            t['completedAt']=result['Actual_Finish']
            with self.connect() as db:self._put(db,'tasks',t['id'],t)
        return result

    def delete(self,task_id):
        if any(task_id in t.get('dependencies',[]) for t in self.list_tasks()):raise ValueError('Remove references from dependent tasks first')
        super().delete(task_id)

    def plan(self,r):return generate(self,r)

    def save_session(self,r):
        t=self._get('tasks',r['taskId']);m=self._get('members',t['owner'])
        if m['archived'] or t['status'] in ('done','blocked','backlog'):raise ValueError('Task or member is not available for scheduling')
        d=date.fromisoformat(r['date']);a=minutes(r['start']);duration=number(r['duration'],1,720,'Session minutes',True)
        if r['date']<t.get('startDate','0001-01-01'):raise ValueError('Session precedes task start date')
        if not any(x<=a and a+duration<=y for x,y in windows(m,d)):raise ValueError('Session is outside working hours or overlaps a break/unavailable day')
        sessions=[s for s in self.list_sessions() if s['id']!=r.get('id')]
        if sum(s['blockMinutes'] for s in sessions if s['owner']==t['owner'] and s['date']==r['date'])+duration>capacity(m):raise ValueError('Session exceeds the member daily capacity')
        for dep in t.get('dependencies',[]):
            prerequisite=self._get('tasks',dep)
            if prerequisite['status']=='done':continue
            planned=[s for s in sessions if s['taskId']==dep]
            if sum(s['progressMinutes'] for s in planned if s['state']!='done')+sum(x['Progress_Mins'] for x in self.list_tracking() if x['Task_ID']==dep)<prerequisite['duration']:raise ValueError('Schedule the full prerequisite first')
            if any((s['date'],minutes(s['start'])+s['blockMinutes'])>(r['date'],a) for s in planned):raise ValueError('Session precedes its prerequisite')
        # Moving a prerequisite cannot silently invalidate existing dependents.
        if any(t['id'] in other.get('dependencies',[]) and any(s['taskId']==other['id'] and (s['date'],minutes(s['start']))<(r['date'],a+duration) for s in sessions) for other in self.list_tasks()):raise ValueError('Move the dependent sessions first')
        return super().save_session(r)

    def start_session(self,r):
        s=self._get('sessions',r['id']);t=self._get('tasks',s['taskId'])
        if any(self._get('tasks',d)['status']!='done' for d in t.get('dependencies',[])):raise ValueError('Complete prerequisites before starting work')
        return super().start_session(r)

    def predictions(self):
        tasks=self.list_tasks();members={m['id']:m for m in self.members()};sessions=self.list_sessions();rows=[]
        for t in tasks:
            m=members[t['owner']];remaining=t['remainingMinutes'];planned=[s for s in sessions if s['taskId']==t['id'] and s['state']!='done']
            covered=sum(s['progressMinutes'] for s in planned);complete=max((s['date'] for s in planned),default=None) if covered>=remaining and remaining>0 else None
            inputs={'Profile':m['profile'],'Day_Of_Week':date.today().strftime('%A'),'Life_Event_Context':CONTEXT[m['lifeContext']],'Sleep_Hours':m['sleepHours'],'TaskType':t['taskType'],'Difficulty':t['difficulty'],'Est_Duration_Mins':max(1,remaining),'Days_To_Deadline':float('nan')}
            delay=None;error=None
            if remaining>0:
                try:
                    import pandas as pd
                    delay=round(float(self.svc.delay_model.predict(pd.DataFrame([inputs]))[0]),1)
                except (ValueError,RuntimeError,FileNotFoundError,ImportError) as e:error=str(e)
            overload=sum(x['remainingMinutes'] for x in tasks if x['owner']==t['owner'] and x['status']!='done')>capacity(m)*5
            overdue=t['due']<date.today().isoformat() and t['status']!='done'
            blocked=any(self._get('tasks',d)['status']!='done' for d in t.get('dependencies',[]))
            risk='Completed' if t['status']=='done' else 'High' if overdue or overload else 'Needs planning' if not complete else 'Scheduled'
            rows.append({'taskId':t['id'],'title':t['title'],'predictedCompletion':complete,'remainingMinutes':remaining,'expectedDelayMinutes':delay,
                'onTimeProbability':None,'delayProbability':None,'confidence':'Insufficient data — no calibrated uncertainty model',
                'risk':risk,'riskSource':'Calculated planning rules, not an ML probability',
                'reasons':[f"{round(remaining)} minutes of estimated work remain",f"{len(planned)} future/unfinished sessions cover {round(covered)} minutes",'Unfinished prerequisites' if blocked else 'No unfinished prerequisites','Workload exceeds a five-day capacity estimate' if overload else 'Workload checked against five-day capacity'],
                'inputs':{k:v for k,v in inputs.items() if k!='Days_To_Deadline'},'source':'RidgeCV learned delay estimate; calendar finish is calculated from accepted sessions',
                'action':'Review deadlines or redistribute work' if risk=='High' else 'Review suggestions and accept a feasible schedule',
                'limitations':error or 'Delay CV R² is approximately 0.039 on bundled data. This is weak evidence, not a guarantee.'})
        return rows

    def analytics(self):
        tasks=self.list_tasks();tracking=self.list_tracking();sessions=self.list_sessions();today=date.today().isoformat();members=[]
        for m in self.members():
            own=[t for t in tasks if t['owner']==m['id']];observed=[r for r in tracking if r['Participant_ID']==m['id']]
            active=[t for t in own if t['status']!='done'];completed=[t for t in own if t['status']=='done'];dated=[t for t in completed if t.get('completedAt')]
            effort=sum(t['remainingMinutes'] for t in active);cap=capacity(m)*len(m['workDays'])
            members.append({'id':m['id'],'name':m['name'],'remainingMinutes':round(effort,1),'weeklyCapacity':cap,'utilization':round(100*effort/cap,1) if cap else None,'active':len(active),'completed':len(completed),'observations':len(observed),'meanObservedWork':round(sum(r['Active_Duration_Mins'] for r in observed)/len(observed),1) if observed else None,'onTimeRate':round(100*sum(t['completedAt'][:10]<=t['due'] for t in dated)/len(dated),1) if dated else None})
        trend=[]
        for offset in range(-6,8):
            d=(date.today()+timedelta(days=offset)).isoformat()
            trend.append({'date':d,'planned':sum(s['duration'] for s in sessions if s['date']==d),'actual':round(sum(r['Active_Duration_Mins'] for r in tracking if r['Date']==d),1)})
        return {'total':len(tasks),'active':sum(t['status']!='done' for t in tasks),'completed':sum(t['status']=='done' for t in tasks),'overdue':sum(t['due']<today and t['status']!='done' for t in tasks),'members':members,'trend':trend,'note':'Workload uses estimates; historical durations include pauses. These are planning metrics, not employee performance ratings.'}

    def recommendations(self):
        stats={m['id']:m for m in self.analytics()['members']};active=[m for m in self.members() if not m['archived']];result=[]
        for t in self.list_tasks():
            if t['status']=='done':continue
            candidates=[]
            for m in active:
                ratio=stats[m['id']]['remainingMinutes']/max(1,stats[m['id']]['weeklyCapacity'])
                matches=set(x.lower() for x in m['skills']) & set(x.lower() for x in t.get('tags',[])+[t['taskType']])
                candidates.append((ratio-.2*len(matches),m['id'],sorted(matches)))
            if candidates:
                _,mid,matches=min(candidates)
                if mid!=t['owner']:result.append({'taskId':t['id'],'title':t['title'],'from':t['owner'],'to':mid,'reason':f"Lower estimated load/capacity ratio; matching tags: {', '.join(matches) or 'none'}. Rule-based suggestion; check expertise before accepting."})
        return result

    def snapshot(self):
        return {'schema':SCHEMA,'exportedAt':datetime.now(timezone.utc).isoformat(),'tables':{name:self._list(name) for name in ('members','settings','tasks','sessions','tracking')}}

    def restore(self,payload):
        if payload.get('schema')!=SCHEMA or not isinstance(payload.get('tables'),dict):raise ValueError('Unsupported backup schema')
        tables=payload['tables'];required={'members','settings','tasks','sessions','tracking'}
        if set(tables)!=required or any(not isinstance(v,list) or len(v)>50000 for v in tables.values()):raise ValueError('Invalid backup tables')
        # Validate in isolation before touching live records. Never deserialize executable model artifacts.
        stage=self.db_path.with_name('restore-'+uuid.uuid4().hex+'.sqlite')
        try:
            for name in ('members','tasks'):
                keys=[r.get('id') for r in tables[name]]
                if len(set(keys))!=len(keys):raise ValueError('Duplicate backup records')
            check=TeamService(stage,self.svc)
            for m in tables['members']:check.save_member({**m,'archived':False})
            pending=list(tables['tasks'])
            for t in topological(pending):check.save(t)
            tasks={t['id']:t for t in check.list_tasks()};members={m['id']:m for m in check.members()}
            for name in ('sessions','tracking','settings'):
                seen=set()
                for row in tables[name]:
                    key=row.get('Session_ID') if name=='tracking' else row.get('owner') if name=='settings' else row.get('id');uid(key)
                    if key in seen:raise ValueError('Duplicate backup record')
                    seen.add(key)
                    if name=='sessions':
                        historical=row.get('state')=='done' and any(x.get('Session_ID')==row.get('id') for x in tables['tracking'])
                        if (row.get('taskId') not in tasks and not historical) or row.get('owner') not in members or (row.get('state')=='pending' and tasks[row['taskId']]['owner']!=row['owner']):raise ValueError('Orphan or misassigned session')
                        date.fromisoformat(row['date']);minutes(row['start']);number(row['duration'],1,1440,'Session duration');number(row['blockMinutes'],1,1440,'Session block');number(row['progressMinutes'],0,1440,'Progress')
                        if row.get('state') not in ('pending','running','done'):raise ValueError('Unknown session state')
                    elif name=='tracking':
                        if row.get('Participant_ID') not in members:raise ValueError('Unknown historical member')
                        for field in ('Active_Duration_Mins','Progress_Mins','Procrastination_Mins'):number(row[field],0,1000000,field)
                    elif key not in members:raise ValueError('Unknown member settings')
                    elif name=='settings':check.save_settings(row)
            with check.connect() as db:
                for row in tables['sessions']:check._put(db,'sessions',row['id'],row)
            for row in tables['sessions']:
                if row['state']=='pending':check.save_session(row)
            if any(s['state']=='running' for s in self.list_sessions()):raise ValueError('Finish running work before restoring')
            safety=self.db_path.with_name('before-restore-'+uuid.uuid4().hex+'.sqlite')
            with sqlite3.connect(self.db_path) as source,sqlite3.connect(safety) as dest:source.backup(dest)
            with self.connect() as db:
                for name in required:
                    db.execute(f'DELETE FROM {name}')
                    for row in tables[name]:
                        key=row.get('Session_ID') if name=='tracking' else row.get('owner') if name=='settings' else row['id'];self._put(db,name,key,row)
                db.execute('DELETE FROM reports');self._changed(db)
            self.proposals.clear();self.owners={m['id'] for m in self.members() if not m['archived']}
            return {'restored':True,'safetyBackup':safety.name}
        finally:
            if stage.exists():stage.unlink()

class Platform:
    def __init__(self,root=None,intelligence=None):
        self.root=Path(root or DATA);self.root.mkdir(parents=True,exist_ok=True);self.svc=intelligence or Intelligence();self.demo=False;self.cache={}
        self.registry=self.root/'workspaces.sqlite'
        if self.registry.exists():
            check=sqlite3.connect(self.registry)
            try:
                if check.execute('PRAGMA user_version').fetchone()[0]>SCHEMA:raise ValueError('Workspace registry requires a newer Orbit version')
            finally:check.close()
        with self.connect() as db:
            for name in ('workspaces','teams'):db.execute(f'CREATE TABLE IF NOT EXISTS {name} (id TEXT PRIMARY KEY, record TEXT NOT NULL)')
            db.execute(f'PRAGMA user_version={SCHEMA}')
        # Copy, never move/overwrite, the original app database on first migration.
        legacy=self.root/'tasks.sqlite'
        if legacy.exists() and not self.entities('teams'):
            w=self.entity('workspaces',{'name':'Imported Orbit workspace'});t=self.entity('teams',{'name':'Original team','workspaceId':w['id']});target=self.team(t['id'])
            with sqlite3.connect(legacy) as source,sqlite3.connect(target.db_path) as dest:source.backup(dest)
            target=TeamService(target.db_path,self.svc);self.cache[t['id']]=target
            old_settings={r['owner']:r for r in target._list('settings')}
            originals=target.list_sessions()
            for owner in sorted(OWNERS):
                prefs=old_settings.get(owner,{})
                target.save_member({'id':owner,'name':owner.title(),'dayStart':prefs.get('dayStart','09:00'),'dayEnd':'23:59','breaks':[],'workDays':list(range(7)),'profile':prefs.get('profile') or 'Student','sleepHours':prefs.get('sleepHours',7),'dailyMinutes':prefs.get('dailyMinutes',240),'lifeContext':prefs.get('lifeContext','Normal')})
            with target.connect() as db:
                for session in originals:target._put(db,'sessions',session['id'],session)
            # Enrich migrated tasks without invalidating the original pending sessions.
            with target.connect() as db:
                for task in target._list('tasks'):
                    task.update(title=task['description'][:120],dependencies=[],tags=[],notes='',startDate=min(date.today().isoformat(),task['due']),completedAt=None)
                    target._put(db,'tasks',task['id'],task)

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.registry)
        try:
            with db:yield db
        finally:db.close()
    def entities(self,name):
        with self.connect() as db:return [json.loads(x[0]) for x in db.execute(f'SELECT record FROM {name} ORDER BY id')]
    def entity(self,name,r):
        key=uid(r.get('id') or uuid.uuid4().hex);old=next((x for x in self.entities(name) if x['id']==key),{})
        clean={**old,'id':key,'name':text(r.get('name',old.get('name')),name[:-1].title(),100),'archived':bool(r.get('archived',old.get('archived',False)))}
        if name=='teams':
            workspace=r.get('workspaceId',old.get('workspaceId'))
            if workspace not in {x['id'] for x in self.entities('workspaces')}:raise ValueError('Choose a workspace')
            clean['workspaceId']=workspace
        with self.connect() as db:db.execute(f'INSERT OR REPLACE INTO {name} VALUES (?,?)',(key,json.dumps(clean)))
        return clean
    def team(self,key):
        uid(key)
        if key not in {t['id'] for t in self.entities('teams')}:raise ValueError('Team not found')
        if key not in self.cache:self.cache[key]=TeamService(self.root/'teams'/key/'tasks.sqlite',self.svc)
        return self.cache[key]
    def state(self,key=None):
        teams=self.entities('teams');workspaces=self.entities('workspaces')
        active=[t['id'] for t in teams if not t['archived'] and any(w['id']==t['workspaceId'] and not w['archived'] for w in workspaces)]
        selected=key if key in active else next(iter(active),None)
        result={'demo':self.demo,'workspaces':self.entities('workspaces'),'teams':teams,'selectedTeam':selected,'schema':SCHEMA}
        if selected:
            s=self.team(selected);result.update(tasks=s.list_tasks(),sessions=s.list_sessions(),members=s.members(),analytics=s.analytics(),reports=s.reports(),tracking=s.list_tracking())
        else:result.update(tasks=[],sessions=[],members=[],analytics={'total':0,'active':0,'completed':0,'overdue':0,'members':[],'trend':[]},reports=[],tracking=[])
        return result
    def organization(self):return [{**t,'analytics':self.team(t['id']).analytics()} for t in self.entities('teams') if not t['archived'] and any(w['id']==t['workspaceId'] and not w['archived'] for w in self.entities('workspaces'))]
    def dispatch(self,action,r=None):
        r=r or {};key=r.get('teamId')
        if action=='state':return self.state(key)
        if action=='workspaces.save':return self.entity('workspaces',r)
        if action=='teams.save':return self.entity('teams',r)
        if action=='organization':return self.organization()
        if action=='health':return {'ready':self.svc.ready()[0],'error':self.svc.ready()[1]}
        s=self.team(key)
        routes={'members.save':s.save_member,'members.archive':s.remove_member,'tasks.save':s.save,'tasks.delete':lambda x:s.delete(x['id']),
            'suggest':s.suggest,'plan':s.plan,'plan.apply':s.apply_plan,'sessions.save':s.save_session,'sessions.delete':s.delete_session,'sessions.start':s.start_session,'sessions.finish':s.finish_session,
            'predictions':lambda x:s.predictions(),'recommendations':lambda x:s.recommendations(),'backup':lambda x:s.snapshot(),'restore':lambda x:s.restore(x['backup']),
            'models.train':s.recalibrate,'models.approve':s.approve,'tracking':lambda x:s.list_tracking()}
        if action in ('models.train','models.approve') and self.demo:raise ValueError('Demo cannot change real model artifacts')
        if action not in routes:raise ValueError('Unknown desktop action')
        if action=='backup':return {**s.snapshot(),'demo':self.demo,'teamId':key}
        if action=='restore':
            if r.get('confirm') is not True:raise ValueError('Confirm restore explicitly')
            backup=r.get('backup',{})
            synthetic=backup.get('demo',False) or any(row.get('Source')=='synthetic_demo' for row in backup.get('tables',{}).get('tracking',[]))
            if bool(synthetic)!=self.demo:raise ValueError('Demo and real backups cannot be restored into each other')
        return routes[action](r)
