"""Private line-delimited IPC backend. No listening socket; stdout is protocol only."""
import sys
protocol=sys.stdout
if __name__=='__main__':sys.stdout=sys.stderr
import bootstrap
import json
import os
import shutil
import traceback
from pathlib import Path
from paths import DATA, MODEL_STASH, SOURCE

# Initialize writable user model storage without replacing an existing model.
MODEL_STASH.mkdir(parents=True,exist_ok=True)
for name in ('tasktype.pkl','difficulty.pkl','procrastination.pkl'):
    source=SOURCE/'intelligence'/'model_stash'/name;dest=MODEL_STASH/name
    if not dest.exists() and source.exists() and source.resolve()!=dest.resolve():shutil.copy2(source,dest)
from intelligence.service import Intelligence
from workspace_core.service import Platform
from workspace_core.demo import create_demo

class Desktop:
    def __init__(self,root=None,intelligence=None):
        self.root=Path(root or DATA);self.intelligence=intelligence or Intelligence();self.real=Platform(self.root,self.intelligence);self.active=self.real
    def call(self,action,data=None):
        data=data or {}
        if action=='demo.enter':self.active=create_demo(self.root/'demo',self.intelligence);return self.active.state()
        if action=='demo.reset':
            if data.get('confirm') is not True:raise ValueError('Confirm demo reset')
            self.active=create_demo(self.root/'demo',self.intelligence,True);return self.active.state()
        if action=='demo.exit':self.active=self.real;return self.active.state()
        if action=='models.setup':
            self.intelligence.setup(__import__('paths').SAMPLE_CSV,lambda m:print(m,file=sys.stderr));return {'ready':True}
        return self.active.dispatch(action,data)

def main():
    app=Desktop()
    for line in sys.stdin:
        try:
            if len(line)>12000000:raise ValueError('Request too large')
            request=json.loads(line)
            result=app.call(request['action'],request.get('data'))
            reply={'ok':True,'result':result}
        except Exception as e:
            traceback.print_exc(file=sys.stderr);reply={'ok':False,'error':str(e)}
        protocol.write(json.dumps(reply,allow_nan=False)+'\n');protocol.flush()
if __name__=='__main__':main()
