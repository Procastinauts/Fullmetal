"""Optional real-model frontend walkthrough. Test bridge replaces only Tauri transport."""
import argparse,json,os,sys,tempfile,threading
from pathlib import Path
from datetime import date,timedelta
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
parser=argparse.ArgumentParser();parser.add_argument('--embedding',required=True);parser.add_argument('--browser',required=True);args=parser.parse_args()
ROOT=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='orbit-native-ui-') as folder:
 os.environ.update(ORBIT_DATA_DIR=folder,ORBIT_MODEL_DIR=str(Path(folder)/'models'),ORBIT_EMBEDDING_DIR=str(Path(args.embedding).resolve()),HF_HUB_OFFLINE='1')
 sys.path.insert(0,str(ROOT));import bootstrap
 from desktop_rpc import Desktop
 from playwright.sync_api import sync_playwright
 app=Desktop();assert app.call('health')['ready']
 class Static(SimpleHTTPRequestHandler):
  def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT/'src/orbit/desktop'),**kw)
  def log_message(self,*a):pass
 server=ThreadingHTTPServer(('127.0.0.1',0),Static);threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=args.browser,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
   page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.expose_function('__ORBIT_TEST_BRIDGE__',lambda action,data:app.call(action,data))
   page.goto(f'http://127.0.0.1:{server.server_port}');page.get_by_text('Create My Workspace',exact=True).wait_for()
   page.get_by_text('Create My Workspace',exact=True).click();page.get_by_label('Name',exact=True).fill('QA Organization');page.get_by_role('button',name='Save changes',exact=True).click()
   page.get_by_label('Name',exact=True).fill('QA Development');page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   page.locator('[data-page="members"]').first.click();page.get_by_role('button',name='Add member').click();page.get_by_label('Full name',exact=True).fill('QA Member');page.get_by_label('Skills (comma separated)').fill('Work, Study');page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   for label in ['QA Research','QA Dependent']:
    page.get_by_role('button',name='New task').click();page.get_by_label('Task title',exact=True).fill(label);page.get_by_label('Description',exact=True).fill('Read the research brief and prepare a complete project summary.')
    if label=='QA Research':page.get_by_role('button',name='Suggest type & difficulty').click();page.get_by_text('Experimental suggestion.',exact=False).wait_for()
    page.screenshot(path='/tmp/orbit-native-form.png');page.get_by_label('Task type',exact=True).select_option('Work');page.get_by_label('Difficulty (1–10)').fill('5')
    if label=='QA Dependent':page.locator('select[name=dependencies]').select_option(label='QA Research')
    page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   real=app.call('state');team=real['selectedTeam'];assert len(real['tasks'])==2 and len(real['members'])==1
   page.locator('[data-page="tasks"]').first.click();page.get_by_role('button',name='Board',exact=True).click();assert page.locator('.kanban-column').count()==6
   page.locator('[data-drag-task]').filter(has_text='QA Dependent').drag_to(page.locator('[data-drop-status="review"]'));page.wait_for_timeout(100)
   assert next(t for t in app.call('state',{'teamId':team})['tasks'] if t['title']=='QA Dependent')['status']=='review'
   page.locator('[data-drag-task]').filter(has_text='QA Dependent').drag_to(page.locator('[data-drop-status="todo"]'));page.wait_for_timeout(100)
   page.get_by_role('button',name='List',exact=True).click();page.get_by_label('Search tasks').fill('Dependent');assert page.locator('tbody tr').count()==1;page.get_by_label('Search tasks').fill('')
   page.locator('[data-page="schedule"]').first.click();page.get_by_role('button',name='Suggest schedule').click();page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#preview').wait_for(state='visible');page.get_by_role('button',name='Accept proposed schedule').click();page.locator('#preview').wait_for(state='hidden')
   after=app.call('state',{'teamId':team});assert len(after['sessions'])>=2
   first=sorted(after['sessions'],key=lambda s:(s['date'],s['start']))[0]
   page.locator('#calendar-date').fill(first['date']);page.locator('#calendar-date').dispatch_event('change')
   page.locator(f'[data-drag-session="{first['id']}"]').drag_to(page.locator(f'[data-drop-date="{first['date']}"]'));page.locator('#editor').wait_for(state='visible');page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   page.locator('[data-action=session-start]').first.click();page.get_by_role('button',name='Finish & record',exact=True).click();page.locator('#confirm-yes').click();page.locator('#confirm-dialog').wait_for(state='hidden');page.wait_for_timeout(200)
   assert app.call('tracking',{'teamId':team})
   for item in ['overview','members','teams','predictions','analytics','demo','settings']:
    page.locator(f'[data-page="{item}"]').first.click()
    if item=='predictions':page.get_by_text('Why this prediction?',exact=True).first.wait_for();page.get_by_text('Why this prediction?',exact=True).first.click();page.get_by_text('Actual model inputs',exact=True).first.wait_for()
   page.get_by_role('button',name='Switch light / dark theme').click();assert page.locator('body').evaluate('(el)=>el.classList.contains("dark")');assert page.locator('body').evaluate('(el)=>getComputedStyle(el).backgroundColor')=='rgb(21, 24, 36)'
   page.get_by_role('button',name='Export team JSON',exact=True).click()
   backup=app.call('backup',{'teamId':team});changed={**after['tasks'][0],'title':'Changed before restore'};app.call('tasks.save',{'teamId':team,**changed})
   page.get_by_role('button',name='Import / restore JSON').click();page.locator('#import-file').set_input_files({'name':'restore.json','mimeType':'application/json','buffer':json.dumps(backup).encode()});page.locator('#confirm-yes').click();page.locator('#confirm-dialog').wait_for(state='hidden');page.wait_for_timeout(150)
   assert 'Changed before restore' not in [x['title'] for x in app.call('state',{'teamId':team})['tasks']]
   # Exercise team CRUD and UI isolation, plus member archive/reassignment/restore.
   page.locator('[data-page="teams"]').first.click()
   page.locator(f'[data-action="team-edit"][data-id="{team}"]').click();page.get_by_label('Name',exact=True).fill('QA Development revised');page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   page.get_by_role('button',name='Team',exact=False).filter(has_text='＋ Team').click()
   page.get_by_label('Name',exact=True).fill('QA Separate Team');page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   separate=app.call('state')['teams'];other=next(t['id'] for t in separate if t['id']!=team)
   assert not app.call('state',{'teamId':other})['tasks']
   page.locator('#team-switch').select_option(team)
   page.locator('[data-page="members"]').first.click();page.get_by_role('button',name='Add member').click();page.get_by_label('Full name',exact=True).fill('QA Replacement');page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   current=app.call('state',{'teamId':team});original=next(m for m in current['members'] if m['name']=='QA Member');replacement=next(m for m in current['members'] if m['name']=='QA Replacement')
   page.locator(f'[data-action="member-archive"][data-id="{original['id']}"]').click();page.get_by_label('Reassign active tasks to',exact=True).select_option(replacement['id']);page.get_by_role('button',name='Save changes',exact=True).click();page.locator('#editor').wait_for(state='hidden')
   assert app.real.team(team)._get('members',original['id'])['archived']
   assert all(t['owner']==replacement['id'] for t in app.real.team(team).list_tasks() if t['status']!='done')
   page.locator(f'[data-action="member-restore"][data-id="{original['id']}"]').click();page.wait_for_timeout(100)
   assert not app.real.team(team)._get('members',original['id'])['archived']
   # Real team files remain unchanged throughout demo mutation/reset.
   before=app.real.state(team)
   page.locator('[data-page="demo"]').first.click();page.get_by_role('button',name='Explore Demo',exact=True).click();page.locator('#demo-banner').wait_for(state='visible')
   assert app.active.demo
   for _ in range(6):page.locator('[data-action=tour-next]').click()
   page.locator('[data-page="demo"]').first.click();page.get_by_role('button',name='Try conflict detection',exact=True).click();page.get_by_text('Conflict check:',exact=False).wait_for()
   page.locator('#team-switch').select_option('demo-team-1');page.wait_for_timeout(100);assert app.active.state('demo-team-1')['members']
   page.locator('#demo-banner [data-action=demo-reset]').click();page.locator('#confirm-yes').click();page.locator('#confirm-dialog').wait_for(state='hidden')
   page.locator('#demo-banner [data-action=demo-exit]').click();page.locator('#demo-banner').wait_for(state='hidden');assert app.real.state(team)==before
   page.reload();page.get_by_text('Local engine ready',exact=True).wait_for();assert len(app.call('state',{'teamId':team})['tasks'])==2
   page.screenshot(path=str(Path(tempfile.gettempdir())/'orbit-native-overview.png'),full_page=True)
   assert not errors,errors
   print(json.dumps({'frontend':'PASS','real_models':True,'onboarding':True,'tasks':True,'dependencies':True,'scheduling':True,'kanban_drag':True,'calendar_drag_review':True,'tracking':True,'all_navigation':True,'team_edit_switch_isolation':True,'member_archive_reassign_restore':True,'backup_restore':True,'demo_isolation':True,'reload_persistence':True,'js_errors':errors}))
   browser.close()
 finally:server.shutdown();server.server_close()
