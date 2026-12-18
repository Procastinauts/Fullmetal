"""Optional real-model stdio/reopen smoke test, isolated from user records."""
import json,os,subprocess,tempfile,sys
from pathlib import Path
from datetime import date,timedelta
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--embedding',required=True);args=parser.parse_args()
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='orbit-stdio-') as folder:
 env={**os.environ,'ORBIT_DATA_DIR':folder,'ORBIT_MODEL_DIR':str(Path(folder)/'models'),'ORBIT_EMBEDDING_DIR':str(Path(args.embedding).resolve()),'HF_HUB_OFFLINE':'1'}
 log=open(Path(folder)/'backend.log','w')
 def start():return subprocess.Popen([sys.executable,'-u',str(ROOT/'desktop_rpc.py')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,env=env)
 p=start()
 def call(action,data=None):
  p.stdin.write(json.dumps({'action':action,'data':data or {}})+'\n');p.stdin.flush();line=p.stdout.readline();assert line,'Backend stopped';r=json.loads(line);assert r['ok'],r;return r['result']
 assert call('health')['ready']
 call('workspaces.save',{'id':'w','name':'Persistence test'});call('teams.save',{'id':'t','name':'Real team','workspaceId':'w'});call('members.save',{'teamId':'t','id':'m','name':'Real Member'})
 task={'teamId':'t','id':'x','title':'Real saved task','description':'Review the report and prepare the final group summary','owner':'m','status':'todo','due':(date.today()+timedelta(days=14)).isoformat(),'duration':30,'sleepHours':7,'urgency':5,'lifeContext':'Normal','taskType':'Work','difficulty':5,'dependencies':[],'tags':[]}
 call('tasks.save',task);plan=call('plan',{'teamId':'t','start':(date.today()+timedelta(days=1)).isoformat()});assert plan['sessions'];call('plan.apply',{'teamId':'t','proposalId':plan['proposalId']})
 before=call('state',{'teamId':'t'});call('demo.enter');call('demo.reset',{'confirm':True});call('demo.exit');assert call('state',{'teamId':'t'})==before
 p.stdin.close();assert p.wait(timeout=30)==0
 p=start();assert call('state',{'teamId':'t'})==before
 assert call('health')['ready'];p.stdin.close();assert p.wait(timeout=30)==0
 log.close();print(json.dumps({'stdio_roundtrip':'PASS','real_model_ready':True,'save_plan_apply':True,'demo_reset_isolation':True,'process_shutdown':True,'real_data_after_process_reopen':True}))
