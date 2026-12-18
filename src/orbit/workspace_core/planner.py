"""Constraint-aware planning using the existing delay model, with explicit heuristics."""
from datetime import date, datetime, timedelta
import math
import uuid
import pandas as pd

STATUSES = ('backlog','todo','progress','review','done','blocked')

def minutes(value):
    h, m = map(int, value.split(':'))
    if not 0 <= h < 24 or not 0 <= m < 60: raise ValueError('Time must be HH:MM')
    return h * 60 + m

def clock(value): return f'{value//60:02d}:{value%60:02d}'

def capacity(member):
    return math.floor(member['dailyMinutes'] * max(.6, 1 - .08 * max(0, 7 - member['sleepHours'])))

def windows(member, day):
    if day.weekday() not in member['workDays'] or day.isoformat() in member['unavailableDates']: return []
    start, end = minutes(member['dayStart']), minutes(member['dayEnd'])
    spans = [(start, end)]
    for pause in member['breaks']:
        a, b = minutes(pause['start']), minutes(pause['end'])
        spans = [(x, min(a,y)) for x,y in spans if x<a] + [(max(b,x),y) for x,y in spans if y>b]
    return [(a,b) for a,b in spans if b>a]

def topological(tasks):
    pending={t['id']:t for t in tasks};ordered=[];seen=set()
    while pending:
        ready=sorted((t for t in pending.values() if all(d not in pending for d in t.get('dependencies',[]))),key=lambda t:(t['due'],-t['urgency'],t['id']))
        if not ready: raise ValueError('Task dependencies contain a cycle')
        for t in ready: ordered.append(t);seen.add(t['id']);pending.pop(t['id'])
    return ordered

def generate(service, request):
    start=date.fromisoformat(request.get('start',(date.today()+timedelta(days=1)).isoformat()))
    if start<date.today(): raise ValueError('Choose today or a future start date')
    selected=request.get('owner','all')
    if selected!='all' and selected not in service.owners: raise ValueError('Unknown member')
    members={m['id']:m for m in service.members()};tasks=service.list_tasks();by_id={t['id']:t for t in tasks}
    existing=service.list_sessions()
    if any(s['state']=='running' for s in existing): raise ValueError('Finish running sessions before replanning')
    chosen=[t for t in tasks if t['status'] not in ('done','backlog','blocked','review') and (selected=='all' or t['owner']==selected)]
    # Completed sessions and other members are never replaced. Pending selected sessions are previewed anew.
    occupied={};used={};finish={};out=[];missing=[];prediction_cache={}
    for s in existing:
        if s['state']=='pending' and (selected=='all' or s['owner']==selected): continue
        key=(s['owner'],s['date']);a=minutes(s['start']);b=a+s['blockMinutes']
        occupied.setdefault(key,[]).append((a,b));used[key]=used.get(key,0)+s['blockMinutes']
        finish[s['taskId']]=max(finish.get(s['taskId'],(date.min,0)),(date.fromisoformat(s['date']),b))
    for tid in list(finish):
        kept=[s for s in existing if s['taskId']==tid and s['state']=='pending' and not (selected=='all' or s['owner']==selected)]
        if tid not in by_id or sum(s['progressMinutes'] for s in kept)<by_id[tid]['remainingMinutes']:finish.pop(tid,None)
    for t in topological(chosen):
        mid=t['owner'];m=members.get(mid);reason=None
        if not m or m.get('archived'): reason='Member is archived; reassign this task'
        elif m.get('profile') is None: reason='Choose a member profile before planning'
        if reason: missing.append({'taskId':t['id'],'description':t['description'],'reason':reason});continue
        due=date.fromisoformat(t['due']);earliest=max(start,date.fromisoformat(t.get('startDate') or start.isoformat()))
        if (due-start).days>90: raise ValueError('Planning horizon is limited to 90 days; use an earlier task due date')
        blocked=[d for d in t.get('dependencies',[]) if by_id[d]['status']!='done' and d not in finish]
        # A partially placed predecessor cannot release its dependent task.
        blocked += [d for d in t.get('dependencies',[]) if any(x['taskId']==d for x in missing)]
        if blocked: missing.append({'taskId':t['id'],'description':t['description'],'reason':'A prerequisite is unfinished or cannot be fully scheduled'});continue
        dependency_end=max((finish[d] for d in t.get('dependencies',[]) if by_id[d]['status']!='done'),default=(date.min,0))
        remaining=math.ceil(t['remainingMinutes']);n=math.ceil(remaining/60) if remaining else 0
        sizes=[remaining//n+(i<remaining%n) for i in range(n)] if n else []
        last=dependency_end
        for i,size in enumerate(sizes):
            options=[]
            for offset in range(max(0,(due-earliest).days+1)):
                d=earliest+timedelta(days=offset)
                if d<last[0]: continue
                row={'Profile':m['profile'],'Day_Of_Week':d.strftime('%A'),'Life_Event_Context':{'Normal':'Normal Routine','Project':'Exam/Project Crunch','Holiday':'Holiday/Vacation'}[m['lifeContext']],'Sleep_Hours':m['sleepHours'],'TaskType':t['taskType'],'Difficulty':t['difficulty'],'Est_Duration_Mins':size,'Days_To_Deadline':float('nan')}
                cache_key=(m['profile'],m['lifeContext'],m['sleepHours'],t['taskType'],t['difficulty'],size)
                if cache_key not in prediction_cache:
                    rows=[{**row,'Day_Of_Week':day} for day in ('Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday')]
                    prediction_cache[cache_key]=service.svc.delay_model.predict(pd.DataFrame(rows))
                delay=float(prediction_cache[cache_key][d.weekday()])
                block=size+math.ceil(min(30,delay*.25))+10
                key=(mid,d.isoformat());cap=capacity(m)
                if used.get(key,0)+block>cap: continue
                for a,b in windows(m,d):
                    cursor=max(a,last[1] if d==last[0] else 0)
                    if d==date.today(): cursor=max(cursor,datetime.now().hour*60+datetime.now().minute+1)
                    for x,y in sorted(occupied.get(key,[])):
                        if y<=cursor:continue
                        if cursor+block<=x:break
                        cursor=max(cursor,y)
                    if cursor+block<=b:
                        cost=delay+60*((used.get(key,0)+block)/cap)**2+offset*2
                        options.append((cost,d,cursor,block,delay));break
            if not options:
                missing.append({'taskId':t['id'],'description':t['description'],'minutes':size,'reason':'No slot within working hours, breaks, capacity, dependencies and deadline'});continue
            _,d,a,block,delay=min(options)
            key=(mid,d.isoformat());occupied.setdefault(key,[]).append((a,a+block));used[key]=used.get(key,0)+block;last=(d,a+block)
            s={'id':uuid.uuid4().hex,'taskId':t['id'],'owner':mid,'date':d.isoformat(),'start':clock(a),'duration':size,'blockMinutes':block,'estimatedMinutes':size,'progressMinutes':size,'expectedDelay':round(delay,2),'part':f"{t.get('title',t['description'])} · {i+1}/{n}",'note':'Deadline/priority order; lowest delay/load cost among feasible slots. Includes delay slack and 10-minute break.','project':'','profile':m['profile'],'sleepHours':m['sleepHours'],'lifeContext':row['Life_Event_Context'],'state':'pending'}
            out.append(s)
        if not any(x['taskId']==t['id'] for x in missing):finish[t['id']]=last
    token=uuid.uuid4().hex
    result={'proposalId':token,'revision':service.revision(),'owner':selected,'sessions':out,'unplaced':missing,'predictions':[], 'modelInfo':{'delayCVR2':float(service.svc.delay_model.cv_r2),'textModel':'Static embeddings; user corrections retained','policy':'Greedy constrained planner; not globally optimal'}}
    service.proposals[token]=result
    if len(service.proposals)>20:service.proposals.pop(next(iter(service.proposals)))
    return result
