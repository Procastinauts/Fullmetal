"""Optional real-artifact scenario checks; run: python tests/scenario_matrix.py."""
import sys,os,json,tempfile,itertools,math,time
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
import pandas as pd,numpy as np
ROOT=Path(__file__).resolve().parents[1]
runtime=tempfile.TemporaryDirectory(prefix='orbit-scenarios-')
os.environ['ORBIT_DATA_DIR']=runtime.name
os.environ['ORBIT_MODEL_DIR']=str(Path(runtime.name)/'models')
import shutil
Path(os.environ['ORBIT_MODEL_DIR']).mkdir()
for artifact in (ROOT/'src/orbit/intelligence/model_stash').glob('*.pkl'):
 shutil.copy2(artifact,Path(os.environ['ORBIT_MODEL_DIR'])/artifact.name)
sys.path.insert(0,str(ROOT));import bootstrap
from intelligence.service import Intelligence
from optimizer.service import Service,PROFILES
from intelligence.globs import trainer

svc=Intelligence();model=svc.delay_model
results={'prediction_cases':0,'schedule_cases':0,'invariant_failures':[],'edge_cases':{},'timing':{}}
rows=[]
for profile,day,context,typ,sleep,difficulty,duration in itertools.product(PROFILES,['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],['Normal Routine','Exam/Project Crunch','Holiday/Vacation'],['Work','Study','Meeting','Reading','Composing'],[0,4,7],[1,5,10],[5,90,1440]):
 rows.append(dict(Profile=profile,Day_Of_Week=day,Life_Event_Context=context,TaskType=typ,Sleep_Hours=sleep,Difficulty=difficulty,Est_Duration_Mins=duration))
start=time.perf_counter();pred=model.predict(pd.DataFrame(rows));results['timing']['delay_batch_seconds']=time.perf_counter()-start
results['prediction_cases']=len(rows);results['prediction_range']=[float(pred.min()),float(pred.max())];results['all_predictions_finite_positive']=bool(np.isfinite(pred).all() and (pred>=5).all())
results['prediction_means_by_profile']={p:float(pred[[r['Profile']==p for r in rows]].mean()) for p in PROFILES}

with tempfile.TemporaryDirectory(prefix='orbit-qa-') as folder:
 def make_service():
  s=Service(Path(folder)/(str(time.time_ns())+'.sqlite'),intelligence=svc)
  for owner in ('preethi','clifford','filipi','jenya'):s.save_settings({'owner':owner,'profile':'Student'})
  return s
 def task(key='task',duration=90,days=7,owner='preethi',typ='Work',difficulty=5):
  return dict(id=key,description='TEST: complete the assigned research and prepare the report',duration=duration,owner=owner,status='todo',due=(date.today()+timedelta(days=days+1)).isoformat(),sleepHours=7,urgency=5,lifeContext='Normal',taskType=typ,difficulty=difficulty)
 startday=date.today()+timedelta(days=1)
 for i,(duration,sleep,capacity,days) in enumerate(itertools.product([1,5,30,90,240,241,1440],[0,4,7],[30,240,720],[1,7,30])):
  s=make_service();profile=PROFILES[i%3];s.save_settings({'owner':'preethi','profile':profile})
  t=task(duration=duration,days=days,typ=['Work','Study','Meeting','Reading','Composing'][i%5]);s.save(t)
  request={'start':startday.isoformat(),'dailyMinutes':capacity,'sleepHours':sleep,'dayStart':['00:00','09:00','12:00'][i%3],'lifeContext':['Normal','Project','Holiday'][i%3]}
  # Some deliberately late windows require rejection, not a server crash.
  if s._clock(request['dayStart'])+capacity>1440:continue
  before=time.perf_counter()
  try:
   r=s.plan(request);sessions=r['sessions'];prev={}
   for session in sorted(sessions,key=lambda x:(x['date'],x['start'])):
    assert session['owner']=='preethi'
    assert startday.isoformat()<=session['date']<=t['due']
    a=s._clock(session['start']);assert a>=prev.get(session['date'],0)
    prev[session['date']]=a+session['blockMinutes']
    assert prev[session['date']]<=s._clock(request['dayStart'])+math.floor(capacity*max(.6,1-.08*max(0,7-sleep)))
   s.apply_plan({'proposalId':r['proposalId']})
   assert len(s.list_sessions())==len(sessions)
  except Exception as e:results['invariant_failures'].append({'case':i,'inputs':[duration,sleep,capacity,days],'error':repr(e)})
  results['schedule_cases']+=1
 results['timing']['schedule_matrix_seconds']=time.perf_counter()-start
 # Targeted cases not covered by happy-path tests.
 s=make_service();s.save(task(duration=241,days=30));r=s.plan({'start':startday.isoformat()})
 results['edge_cases']['241_minute_progress_conservation']={'original':241,'credited_if_all_finished':sum(x['progressMinutes'] for x in r['sessions']),'unplaced':len(r['unplaced'])}
 s=make_service();s.save(task(duration=60));r=s.plan({'start':startday.isoformat()});s.apply_plan({'proposalId':r['proposalId']});s.delete('task')
 results['edge_cases']['delete_task_pending_cleanup']={'tasks':len(s.list_tasks()),'sessions':len(s.list_sessions())}
 s=make_service();t=task(duration=90);s.save(t);manual=s.save_session({'taskId':'task','date':date.today().isoformat(),'start':'00:00','duration':30})
 now=datetime.now(timezone.utc);s.start_session({'id':manual['id'],'actualStart':(now-timedelta(minutes=20)).isoformat()});s.finish_session({'id':manual['id'],'actualFinish':(now-timedelta(minutes=1)).isoformat()});s.delete('task')
 try:s.recalibrate({'index':'procrastination'});status='success'
 except Exception as e:status=repr(e)
 results['edge_cases']['deleted_task_tracking_preserved']={'tracking':len(s.list_tracking()),'recalibrate':status}
 s=make_service();s.save(task());manual=s.save_session({'taskId':'task','date':date.today().isoformat(),'start':'00:00','duration':30})
 s.start_session({'id':manual['id'],'actualStart':(now-timedelta(minutes=20)).isoformat()});s.finish_session({'id':manual['id'],'actualFinish':(now-timedelta(minutes=1)).isoformat()})
 results['edge_cases']['completed_session_remaining']=s.list_tasks()[0]['remainingMinutes']
 s.save(task(key='other',owner='clifford'));r=s.plan({'start':startday.isoformat(),'owner':'clifford'});s.apply_plan({'proposalId':r['proposalId']})
 results['edge_cases']['owner_scoped_apply_keeps_other_completed']=any(x['id']==manual['id'] for x in s.list_sessions())
results['timing']['total_seconds']=time.perf_counter()-start
(Path(tempfile.gettempdir())/'orbit_qa_matrix_results.json').write_text(json.dumps(results,indent=2))
print(json.dumps(results,indent=2))

runtime.cleanup()
