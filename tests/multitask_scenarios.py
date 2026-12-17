"""Optional deterministic multi-member workload checks using isolated databases."""
import os,sys,tempfile,random,json,math,time
from pathlib import Path
from datetime import date,timedelta
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));import bootstrap
from intelligence.service import Intelligence
from optimizer.service import Service
rng=random.Random(913);svc=Intelligence();cases=0;tasks_count=0;placed=0;unplaced=0;failures=[]
with tempfile.TemporaryDirectory(prefix='orbit-multitask-') as folder:
 for scenario in range(24):
  s=Service(Path(folder)/f'{scenario}.sqlite',intelligence=svc);prefs={}
  for k,owner in enumerate(['preethi','clifford','filipi','jenya']):
   prefs[owner]=s.save_settings({'owner':owner,'profile':['Student','Disciplined','Chronic Procrastinator'][k%3],'sleepHours':[4,7,9,6][k],'dailyMinutes':[90,180,240,480][k]})
  originals={}
  for n in range(24):
   owner=list(prefs)[n%4];duration=rng.choice([5,30,60,120,240,241,333,600]);key=f't{n}'
   t={'id':key,'description':f'TEST scenario {scenario} task {n}: prepare and review project work','owner':owner,'status':'todo','due':(date.today()+timedelta(days=rng.choice([2,5,14,30]))).isoformat(),'duration':duration,'sleepHours':7,'urgency':rng.randint(1,10),'lifeContext':'Normal','taskType':['Work','Study','Reading','Meeting','Composing'][n%5],'difficulty':rng.randint(1,10)}
   s.save(t);originals[key]=t;tasks_count+=1
  try:
   r=s.plan({'start':(date.today()+timedelta(days=1)).isoformat()});by_day={}
   for entry in r['sessions']:
    t=originals[entry['taskId']];assert entry['date']<=t['due'] and entry['owner']==t['owner']
    by_day.setdefault((entry['owner'],entry['date']),[]).append(entry)
   for (owner,d),entries in by_day.items():
    previous_end=s._clock(prefs[owner]['dayStart']);used=0
    for entry in sorted(entries,key=lambda x:x['start']):
     start=s._clock(entry['start']);assert start>=previous_end
     previous_end=start+entry['blockMinutes'];used+=entry['blockMinutes']
    cap=math.floor(prefs[owner]['dailyMinutes']*max(.6,1-.08*max(0,7-prefs[owner]['sleepHours'])))
    assert used<=cap
   for key,t in originals.items():
    planned=sum(x['progressMinutes'] for x in r['sessions'] if x['taskId']==key)
    scale=t['duration']/round(t['duration']*1.25) if t['duration']>240 else 1
    missing=sum(x.get('minutes',0)*scale for x in r['unplaced'] if x['taskId']==key)
    assert abs(planned+missing-t['duration'])<1e-5,(key,planned,missing,t['duration'])
   placed+=len(r['sessions']);unplaced+=len(r['unplaced'])
  except Exception as e:failures.append({'scenario':scenario,'error':repr(e)})
  cases+=1
print(json.dumps({'multi_task_scenarios':cases,'tasks':tasks_count,'placed_sessions':placed,'unplaced_chunks':unplaced,'failures':failures},indent=2))
