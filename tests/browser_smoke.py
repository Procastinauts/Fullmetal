from datetime import datetime,timedelta
import json
from playwright.sync_api import sync_playwright
import os,sys,threading,tempfile,shutil,argparse
from pathlib import Path
parser=argparse.ArgumentParser()
parser.add_argument("--embedding",type=Path,required=True,help="Local embedding folder from first setup")
parser.add_argument("--browser",help="Optional Chromium executable")
args=parser.parse_args()
runtime=tempfile.TemporaryDirectory(prefix="orbit-browser-")
shutil.copytree(args.embedding,Path(runtime.name)/"embedding")
os.environ["ORBIT_DATA_DIR"]=runtime.name
os.environ["ORBIT_MODEL_DIR"]=str(Path(runtime.name)/"models")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import bootstrap
from main import create_server
server=create_server(0,offline=False)
threading.Thread(target=server.serve_forever,daemon=True).start()
root=f'http://127.0.0.1:{server.server_port}'
errors=[]
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,**({'executable_path':args.browser} if args.browser else {}))
 page=browser.new_page(viewport={'width':1440,'height':1000})
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('dialog',lambda d:d.accept())
 page.goto(root)
 page.wait_for_function("document.querySelector('.notice').textContent.includes('Setup required')")
 page.click('#run-setup')
 page.wait_for_function("document.querySelector('.notice').textContent.includes('SQLite')",timeout=120000)
 page.click('#open-settings');page.select_option('#settings-profile','Student');page.click('#settings-form button.primary');page.wait_for_selector('#settings-dialog',state='hidden')
 page.click('#add-task');page.fill('#description','Read an AI research paper and summarise its main findings for the team')
 page.select_option('#life-context','Normal');page.fill('#sleep-hours','7');page.select_option('#urgency','5')
 page.click('#suggest-attributes');page.wait_for_function("document.querySelector('#task-type').value !== ''")
 page.select_option('#task-type','Reading');page.fill('#task-difficulty','4')
 page.click('#task-form button[type=submit]');page.wait_for_selector('#task-dialog',state='hidden')
 page.click('#calendar-view');page.click('#suggest-plan');page.click('#generate-plan')
 page.wait_for_selector('#plan-result',state='visible');assert page.locator('#plan-preview .preview-session').count()>0
 page.click('#apply-plan');page.wait_for_selector('#planner-dialog',state='hidden')
 page.reload();page.wait_for_function("sessions.length > 0");page.click('#calendar-view');assert page.locator('.session-block').count()>0
 page.click('#plan-session');page.fill('#session-date',datetime.now().strftime('%Y-%m-%d'));page.fill('#session-start','00:00');page.fill('#session-duration','30')
 page.click('#session-form button[type=submit]');page.wait_for_selector('#session-dialog',state='hidden')
 page.locator('.session-block').filter(has_text='00:00').first.click()
 page.fill('#actual-time',(datetime.now()-timedelta(minutes=20)).strftime('%Y-%m-%dT%H:%M'));page.click('#start-work');page.wait_for_selector('#session-dialog',state='hidden')
 page.locator('.session-block').filter(has_text='00:00').first.click()
 page.fill('#actual-time',(datetime.now()-timedelta(minutes=1)).strftime('%Y-%m-%dT%H:%M'));page.click('#finish-work');page.wait_for_selector('#session-dialog',state='hidden')
 page.click('#open-models');page.wait_for_function("document.querySelector('#tracking-summary').textContent.startsWith('1 completed')")
 page.click('#recalibrate');page.wait_for_selector('.candidate-report',timeout=30000);page.locator('.candidate-report button').click()
 page.wait_for_function("document.querySelector('#model-status').textContent.includes('Approved')")
 page.click('#close-models');page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(Path(runtime.name)/'mobile.png'),full_page=True)
 assert not errors,errors
 print(json.dumps({'browser':'chromium','result':'PASS','checks':['first-run setup UI','onboarding','real text suggestion','correction','task save','schedule preview','apply','reload persistence','manual session','actual start/finish','candidate train','explicit approval','mobile screenshot'],'page_errors':errors}))
 browser.close()

server.shutdown();server.server_close();runtime.cleanup()
