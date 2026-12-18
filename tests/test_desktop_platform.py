from datetime import date,timedelta
from pathlib import Path
import copy
import json
import pytest
from workspace_core.service import Platform,TeamService
from workspace_core.demo import create_demo
from workspace_core.planner import minutes,capacity
from optimizer.service import Service

@pytest.fixture
def platform(tmp_path,intelligence):
    p=Platform(tmp_path/'real',intelligence)
    p.entity('workspaces',{'id':'w','name':'Test organization'})
    for key in ('alpha','beta'):
        p.entity('teams',{'id':key,'name':key,'workspaceId':'w'})
        p.team(key).save_member({'id':'m','name':'First Member','skills':['Work'],'dailyMinutes':240})
    return p

def task(key='t',owner='m',**kw):
    return dict(id=key,title='Test task '+key,description='Read the project brief and prepare the required work',owner=owner,status='todo',due=(date.today()+timedelta(days=14)).isoformat(),startDate=date.today().isoformat(),duration=90,sleepHours=7,urgency=5,lifeContext='Normal',taskType='Work',difficulty=5,dependencies=[],tags=['Work'],notes='',**kw)

def test_team_isolation_and_dynamic_members(platform):
    a,b=platform.team('alpha'),platform.team('beta');a.save(task())
    assert not b.list_tasks()
    for i in range(26):a.save_member({'id':f'p{i}','name':f'Member {i}'})
    assert len(a.members())==27
    with pytest.raises(ValueError):b._get('tasks','t')
    assert platform.state('alpha')['tasks'] and not platform.state('beta')['tasks']

def test_archiving_reassigns_preserves_and_restores(platform):
    s=platform.team('alpha');s.save_member({'id':'replacement','name':'Replacement'})
    s.save(task())
    with pytest.raises(ValueError,match='Reassign'):s.remove_member({'id':'m'})
    s.remove_member({'id':'m','reassignTo':'replacement'})
    assert s.list_tasks()[0]['owner']=='replacement'
    assert s._get('members','m')['archived']
    s.save_member({**s._get('members','m'),'archived':False})
    assert 'm' in s.owners

def test_dependencies_cycle_and_cross_team_rejected(platform):
    s=platform.team('alpha');s.save(task('one'));s.save({**task('two'),'dependencies':['one']})
    with pytest.raises(ValueError,match='cycle'):s.save({**task('one'),'dependencies':['two']})
    with pytest.raises(ValueError,match='not in this team'):platform.team('beta').save({**task('elsewhere'),'dependencies':['one']})
    with pytest.raises(ValueError,match='dependent'):s.delete('one')

def test_constrained_schedule_dependencies_and_breaks(platform):
    s=platform.team('alpha');s.save_member({'id':'m','name':'First Member','dailyMinutes':240,'workDays':[0,1,2,3,4],'breaks':[{'start':'10:00','end':'11:00'}]})
    s.save(task('one'));s.save({**task('two'),'dependencies':['one']})
    result=s.plan({'start':(date.today()+timedelta(days=1)).isoformat()})
    assert result['sessions'] and not result['unplaced'];end={};used={}
    for x in sorted(result['sessions'],key=lambda x:(x['date'],x['start'])):
        d=date.fromisoformat(x['date']);a=minutes(x['start']);b=a+x['blockMinutes']
        assert d.weekday()<5 and (b<=600 or a>=660)
        assert a>=end.get(x['date'],0);end[x['date']]=b;used[x['date']]=used.get(x['date'],0)+x['blockMinutes']
        assert used[x['date']]<=240
    one=max((x['date'],minutes(x['start'])+x['blockMinutes']) for x in result['sessions'] if x['taskId']=='one')
    two=min((x['date'],minutes(x['start'])) for x in result['sessions'] if x['taskId']=='two')
    assert one<=two
    s.apply_plan({'proposalId':result['proposalId']});assert s.list_sessions()
    child=next(x for x in s.list_sessions() if x['taskId']=='two')
    with pytest.raises(ValueError,match='prerequisites'):s.start_session({'id':child['id']})

def test_manual_capacity_overlap_and_break_validation(platform):
    s=platform.team('alpha');s.save(task())
    day=date.today()+timedelta(days=1)
    while day.weekday()>4:day+=timedelta(days=1)
    s.save_session({'taskId':'t','date':day.isoformat(),'start':'09:00','duration':60})
    with pytest.raises(ValueError,match='overlap'):s.save_session({'taskId':'t','date':day.isoformat(),'start':'09:30','duration':30})
    with pytest.raises(ValueError,match='break'):s.save_session({'taskId':'t','date':day.isoformat(),'start':'12:10','duration':30})
    with pytest.raises(ValueError,match='capacity'):s.save_session({'taskId':'t','date':day.isoformat(),'start':'13:00','duration':240})

def test_restore_atomic_and_history_archived(platform):
    s=platform.team('alpha');s.save(task());backup=s.snapshot()
    bad=copy.deepcopy(backup);bad['tables']['tasks'][0]['owner']='missing'
    with pytest.raises(ValueError):s.restore(bad)
    assert s.snapshot()['tables']==backup['tables']
    s.save({**task(),'title':'Changed'})
    restored=s.restore(backup)
    assert restored['restored'] and list(s.db_path.parent.glob('before-restore-*.sqlite'))
    assert s.list_tasks()[0]['title']=='Test task t'
    s.remove_member({'id':'m','reassignTo':'none'}) if not s.list_tasks() else None

def test_demo_isolated_counts_and_no_training(platform,tmp_path,intelligence):
    platform.team('alpha').save(task());before=platform.state('alpha')
    demo=create_demo(tmp_path/'demo',intelligence)
    assert len(demo.entities('teams'))==4
    assert sum(len(demo.team(t['id']).members()) for t in demo.entities('teams'))==20
    assert sum(len(demo.team(t['id']).list_tasks()) for t in demo.entities('teams'))==48
    demo.team('demo-team-0').save_member({'id':'extra','name':'Extra'})
    assert create_demo(tmp_path/'demo',intelligence,True).state()['demo']
    with pytest.raises(ValueError,match='Demo'):demo.dispatch('models.train',{'teamId':'demo-team-0'})
    assert platform.state('alpha')==before

def test_explanations_do_not_invent_probabilities(platform):
    s=platform.team('alpha');s.save(task())
    p=s.predictions()[0]
    assert p['expectedDelayMinutes']>=0
    assert p['onTimeProbability'] is None and p['delayProbability'] is None
    assert p['inputs']['TaskType']=='Work' and 'Insufficient data' in p['confidence']
    assert p['predictedCompletion'] is None

def test_legacy_migration_keeps_original_sessions(tmp_path,intelligence):
    old=Service(tmp_path/'tasks.sqlite',intelligence);old.save_settings({'owner':'preethi','profile':'Disciplined'})
    old.save(task(owner='preethi'))
    old.save_session({'taskId':'t','date':date.today().isoformat(),'start':'00:00','duration':30})
    before=(tmp_path/'tasks.sqlite').read_bytes();sessions=old.list_sessions()
    p=Platform(tmp_path,intelligence);s=p.team(p.entities('teams')[0]['id'])
    assert (tmp_path/'tasks.sqlite').read_bytes()==before
    assert s.list_sessions()==sessions and s.members()
    assert s.settings()['preethi']['profile']=='Disciplined'

def test_archived_history_backup_and_future_schema_guard(platform,tmp_path):
    import sqlite3
    s=platform.team('alpha');s.save({**task(),'status':'done'})
    s.remove_member({'id':'m'})
    backup=s.snapshot();assert s.restore(backup)['restored'];assert s.members()[0]['archived']
    future=tmp_path/'future.sqlite'
    with sqlite3.connect(future) as db:db.execute('PRAGMA user_version=999')
    with pytest.raises(ValueError,match='newer'):TeamService(future,s.svc)

def test_archiving_workspace_hides_team(platform):
    platform.entity('workspaces',{'id':'w','name':'Test organization','archived':True})
    assert platform.state()['selectedTeam'] is None
    assert not platform.state()['tasks']

def test_restore_retains_deleted_task_history(platform):
    from datetime import datetime,timezone
    s=platform.team('alpha');s.save(task())
    day=date.today()
    while day.weekday()>4:day-=timedelta(days=1)
    # History may precede the current planning window; the original API supports actual timestamps.
    t=s._get('tasks','t');t['startDate']=day.isoformat();s.save(t)
    session=s.save_session({'taskId':'t','date':day.isoformat(),'start':'09:00','duration':30})
    now=datetime.now(timezone.utc);s.start_session({'id':session['id'],'actualStart':(now-timedelta(minutes=10)).isoformat()});s.finish_session({'id':session['id'],'actualFinish':(now-timedelta(minutes=1)).isoformat()})
    s.delete('t');backup=s.snapshot()
    assert s.restore(backup)['restored']
    assert len(s.list_tracking())==1 and len(s.list_sessions())==1 and not s.list_tasks()

def test_cross_member_dependency_and_partial_external_plan(platform):
    s=platform.team('alpha');s.save_member({'id':'other','name':'Other Member','dailyMinutes':240})
    s.save({**task('parent'),'duration':120});s.save({**task('child',owner='other'),'dependencies':['parent']})
    tomorrow=date.today()+timedelta(days=1)
    while tomorrow.weekday()>4:tomorrow+=timedelta(days=1)
    # An incomplete plan for a nonselected member must not release its dependent.
    s.save_session({'taskId':'parent','date':tomorrow.isoformat(),'start':'09:00','duration':30})
    preview=s.plan({'start':tomorrow.isoformat(),'owner':'other'})
    assert not preview['sessions'] and preview['unplaced']
    full=s.plan({'start':tomorrow.isoformat()});assert not full['unplaced']
    parent_end=max((x['date'],minutes(x['start'])+x['blockMinutes']) for x in full['sessions'] if x['taskId']=='parent')
    child_start=min((x['date'],minutes(x['start'])) for x in full['sessions'] if x['taskId']=='child')
    assert parent_end<=child_start


def test_demo_backup_cannot_enter_real_team(platform,tmp_path,intelligence):
    demo=create_demo(tmp_path/'demo-backup',intelligence)
    backup=demo.dispatch('backup',{'teamId':'demo-team-0'})
    assert backup['demo']
    with pytest.raises(ValueError,match='Demo and real'):
        platform.dispatch('restore',{'teamId':'alpha','backup':backup,'confirm':True})
    real=platform.dispatch('backup',{'teamId':'alpha'})
    with pytest.raises(ValueError,match='Demo and real'):
        demo.dispatch('restore',{'teamId':'demo-team-0','backup':real,'confirm':True})
    assert not platform.team('alpha').list_tasks()
