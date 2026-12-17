from datetime import date,datetime,timedelta,timezone
from pathlib import Path
import json
import threading
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import pytest
from optimizer.service import Service
from main import create_server

@pytest.fixture
def service(tmp_path,intelligence):
    s=Service(tmp_path/'tasks.sqlite',intelligence=intelligence)
    for owner in ('preethi','clifford'):s.save_settings({'owner':owner,'profile':'Student'})
    return s

def task(key='one',duration=90,owner='preethi',days=5):
    return dict(id=key,description='Prepare the project report and review findings',owner=owner,status='todo',
        due=(date.today()+timedelta(days=days)).isoformat(),duration=duration,sleepHours=7,urgency=5,lifeContext='Normal',stress=None,
        taskType='Work',difficulty=5)

def test_save_schedule_persist_and_stale_preview(service):
    for t in (task(),task('two',450),task('three',owner='clifford')):service.save(t)
    r=service.plan({'start':(date.today()+timedelta(days=1)).isoformat()})
    assert r['sessions'] and len(r['predictions'])==3
    service.apply_plan({'proposalId':r['proposalId']})
    assert Service(service.db_path,service.svc).list_sessions()==service.list_sessions()
    for owner in ('preethi','clifford'):
        values=[s for s in service.list_sessions() if s['owner']==owner]
        by_day={}
        for s in values:
            t=service._get('tasks',s['taskId']);assert s['date']<=t['due']
            by_day.setdefault(s['date'],[]).append(s)
        for sessions in by_day.values():
            end=0
            for s in sorted(sessions,key=lambda x:x['start']):
                start=service._clock(s['start']);assert start>=end;end=start+s['blockMinutes']
            assert end<=9*60+240
    r=service.plan({'start':(date.today()+timedelta(days=1)).isoformat()})
    service.save(task('four'))
    with pytest.raises(ValueError,match='changed'):service.apply_plan({'proposalId':r['proposalId']})

def test_tracking_recalibrate_explicit_approval(service):
    service.save(task())
    s=service.save_session({'taskId':'one','date':date.today().isoformat(),'start':'00:00','duration':45})
    now=datetime.now(timezone.utc)
    service.start_session({'id':s['id'],'actualStart':(now-timedelta(minutes=20)).isoformat()})
    service.finish_session({'id':s['id'],'actualFinish':(now-timedelta(minutes=1)).isoformat()})
    assert len(service.list_tracking())==1
    assert service.list_tasks()[0]['remainingMinutes']==45
    assert service.list_tasks()[0]['status']=='progress'
    with pytest.raises(ValueError):service.finish_session({'id':s['id']})
    r=service.recalibrate({'index':'procrastination'})
    assert len(service.reports())==1
    with pytest.raises(ValueError,match='Explicit'):service.approve({'id':r['id']})
    assert service.approve({'id':r['id'],'confirm':True,'allowWorse':True})['approved']
    assert not service.reports()

def test_empty_overdue_capacity_owner_and_validation(service):
    tomorrow=(date.today()+timedelta(days=1)).isoformat()
    assert not service.plan({'start':tomorrow})['sessions']
    service.save(task(days=-1));assert service.plan({'start':tomorrow})['unplaced']
    with pytest.raises(ValueError):service.save(task(duration=1441))
    service.save(task('valid',240));service.save(task('other',owner='clifford'))
    result=service.plan({'start':tomorrow,'dailyMinutes':30,'owner':'preethi'})
    assert result['unplaced'] and not result['sessions']
    with pytest.raises(ValueError):service.plan({'dayStart':'23:00','dailyMinutes':240})
    with pytest.raises(ValueError):service.save_settings({'owner':'preethi','profile':'Invalid'})
    service.save(task('unknown-owner',owner='jenya'))
    with pytest.raises(ValueError,match='profile'):service.plan({'start':tomorrow})

def test_manual_overlap_started_edit_and_actual_validation(service):
    service.save(task())
    s=service.save_session({'taskId':'one','date':date.today().isoformat(),'start':'00:00','duration':45})
    with pytest.raises(ValueError,match='overlap'):service.save_session({'taskId':'one','date':s['date'],'start':'00:10','duration':30})
    with pytest.raises(ValueError,match='future'):service.start_session({'id':s['id'],'actualStart':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()})
    service.start_session({'id':s['id'],'actualStart':(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()})
    with pytest.raises(ValueError,match='running'):service.save(task())
    with pytest.raises(ValueError,match='running'):service.delete('one')

def test_http_routes_and_no_exposed_database(service):
    server=create_server(0,service=service,offline=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    root=f'http://127.0.0.1:{server.server_port}'
    def call(path,body=None):
        req=Request(root+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        with urlopen(req) as r:return json.load(r)
    try:
        assert call('/api/health')['ready']
        assert b'Weekly planner' in urlopen(root).read()
        call('/api/tasks',task())
        assert len(call('/api/tasks'))==1
        r=call('/api/plan',{'start':(date.today()+timedelta(days=1)).isoformat()})
        assert call('/api/plan/apply',{'proposalId':r['proposalId']})
        with pytest.raises(HTTPError):call('/api/setup',{})
        with pytest.raises(HTTPError):urlopen(root+'/data/tasks.sqlite')
    finally:server.shutdown();server.server_close()

@pytest.mark.parametrize('duration',[241,333,599])
def test_project_rounding_credits_exact_original_effort(service,duration):
    service.save(task(duration=duration,days=30))
    result=service.plan({'start':(date.today()+timedelta(days=1)).isoformat(),'dailyMinutes':720})
    assert not result['unplaced']
    assert sum(s['progressMinutes'] for s in result['sessions'])==pytest.approx(duration)
