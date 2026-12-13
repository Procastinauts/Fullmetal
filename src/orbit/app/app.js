'use strict';
// Local team UI. No authentication, shared backend or predictor is connected.
const $ = id => document.getElementById(id);
const KEY = 'procrasti-not-team-v2';
const members = [
  {id:'preethi',name:'Preethi',initial:'P',color:'violet'},
  {id:'clifford',name:'Clifford',initial:'C',color:'blue'},
  {id:'filipi',name:'Filipi',initial:'F',color:'rose'},
  {id:'jenya',name:'Jenya',initial:'J',color:'green'}
];
const statuses = {todo:'To do',progress:'In progress',done:'Completed'};
let view='team', memberFilter='all', statusFilter='all';
function dateOffset(offset=0){const d=new Date();d.setDate(d.getDate()+offset);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;}
function demoTasks(){return [
  ['Draft the task dashboard','preethi',2,120,'progress'],
  ['Review the task entry form','preethi',4,60,'todo'],
  ['Check predictor inputs and outputs','clifford',3,90,'progress'],
  ['Test the prediction pipeline','clifford',5,120,'todo'],
  ['Create the task database tables','filipi',3,90,'progress'],
  ['Review dataset columns','jenya',1,60,'done']
].map((t,i)=>({id:`demo-${i}`,description:t[0],owner:t[1],due:dateOffset(t[2]),duration:t[3],status:t[4],demo:true}));}
let tasks=[];
try {
 const saved=localStorage.getItem(KEY);
 if(saved!==null){const parsed=JSON.parse(saved);if(!Array.isArray(parsed))throw Error('Invalid saved data');tasks=parsed.filter(t=>t&&typeof t.id==='string'&&typeof t.description==='string'&&members.some(m=>m.id===t.owner)&&Object.hasOwn(statuses,t.status)&&/^\d{4}-\d{2}-\d{2}$/.test(t.due)&&Number.isFinite(t.duration)&&t.duration>0);}
 else {
  tasks=demoTasks();
  // Preserve entries made in the previous personal prototype.
  const old=JSON.parse(localStorage.getItem('procrasti-not-ui-v1')||'[]');
  if(Array.isArray(old))old.forEach(t=>{if(t&&typeof t.description==='string'&&Number.isFinite(t.duration)&&/^\d{4}-\d{2}-\d{2}$/.test(t.due))tasks.push({...t,owner:'preethi',status:t.done?'done':'todo',demo:t.description.startsWith('Demo:')});});
  localStorage.setItem(KEY,JSON.stringify(tasks));
 }
}catch{$('status').textContent='Saved data could not be loaded. This session starts empty.';}
function el(tag,cls,text){const e=document.createElement(tag);e.className=cls;if(text!==undefined)e.textContent=text;return e;}
function save(){try{localStorage.setItem(KEY,JSON.stringify(tasks));}catch{$('status').textContent='Unable to save in this browser. Export tasks before closing.';}}
function hours(items){return `${Number((items.filter(t=>t.status!=='done').reduce((n,t)=>n+t.duration,0)/60).toFixed(1))}h`;}
function avatar(m){return el('span',`avatar ${m.color}`,m.initial);}
for(const m of members){for(const id of ['owner','member-filter']){const o=document.createElement('option');o.value=m.id;o.textContent=m.name;$(id).append(o);}}
function render(){
 if(typeof window.syncCalendarView==='function')window.syncCalendarView();
 const scope=tasks.filter(t=>view!=='my'||t.owner==='preethi');
 $('page-title').textContent=view==='calendar'?'Calendar':view==='team'?'Overview':view==='tasks'?'Tasks':'My tasks'; $('current-section').textContent=$('page-title').textContent;
 $('page-description').textContent=view==='calendar'?'':view==='team'?'':view==='tasks'?'':'Tasks assigned to Preethi.';
 $('team-section').hidden=view!=='tasks';$('member-filter').parentElement.hidden=view!=='tasks';
 $('overview-panel').hidden=view!=='team';document.querySelector('.task-section').hidden=!['tasks','my'].includes(view);
 document.querySelector('.stats').hidden=false;document.querySelector('.progress-banner').hidden=false;
 $('tasks-view').classList.toggle('active',['tasks','my'].includes(view));$('tasks-view').setAttribute('aria-pressed',String(['tasks','my'].includes(view)));
 renderOverview();
 $('team-view').classList.toggle('active',view==='team');$('my-view').classList.toggle('active',view==='my');
 $('team-view').setAttribute('aria-pressed',String(view==='team'));$('my-view').setAttribute('aria-pressed',String(view==='my'));
 const completed=scope.filter(t=>t.status==='done').length;const percent=scope.length?Math.round(completed/scope.length*100):0;$('progress-percent').textContent=percent+'%';$('progress-bar').style.width=percent+'%';$('progress-message').textContent=completed+' of '+scope.length+' tasks complete';$('total-count').textContent=scope.length;$('progress-count').textContent=scope.filter(t=>t.status==='progress').length;$('done-count').textContent=scope.filter(t=>t.status==='done').length;$('hours-count').textContent=hours(scope);
 const cards=$('members');cards.replaceChildren();
 for(const m of members){const own=tasks.filter(t=>t.owner===m.id),done=own.filter(t=>t.status==='done').length;const card=el('button',`member-card${memberFilter===m.id?' selected':''}`);card.setAttribute('aria-label',`View ${m.name}'s tasks`);card.setAttribute('aria-pressed',String(memberFilter===m.id));const top=el('div','member-top');const identity=el('div','member-name',m.name);identity.append(el('span','member-sub',`${own.length} task${own.length===1?'':'s'}`));top.append(avatar(m),identity);const metrics=el('div','member-metrics');metrics.append(el('span','',`${done}/${own.length} complete`),el('span','',`${hours(own)} left`));const track=el('div','progress-track');const fill=el('div','progress-fill');fill.style.width=`${own.length?done/own.length*100:0}%`;track.append(fill);card.append(top,metrics,track);card.onclick=()=>{view='tasks';memberFilter=memberFilter===m.id?'all':m.id;$('member-filter').value=memberFilter;statusFilter='all';$('search').value='';render();document.querySelector('.task-section').scrollIntoView({behavior:'smooth',block:'start'});};cards.append(card);}
 const query=$('search').value.trim().toLowerCase();
 const visible=scope.filter(t=>(view==='my'||memberFilter==='all'||t.owner===memberFilter)&&(statusFilter==='all'||t.status===statusFilter)&&t.description.toLowerCase().includes(query)).sort((a,b)=>$('sort-tasks').value==='urgency'?(b.urgency??0)-(a.urgency??0)||a.due.localeCompare(b.due):$('sort-tasks').value==='duration'?a.duration-b.duration:a.due.localeCompare(b.due));$('visible-count').textContent=visible.length+' task'+(visible.length===1?'':'s')+' shown';
 $('list-title').textContent=view==='my'?'Assigned to me':memberFilter==='all'?'All tasks':`${members.find(m=>m.id===memberFilter).name}’s tasks`;
 $('empty').hidden=!!visible.length;$('export').disabled=!scope.length;
 const list=$('task-list');list.replaceChildren();
 for(const t of visible){const row=el('tr','');const name=el('td','task-name',t.description);if(t.demo)name.append(el('small','','Demo task'));const m=members.find(m=>m.id===t.owner);const owner=el('td','');const ownerContent=el('div','owner-cell');ownerContent.append(avatar(m),el('span','',m.name));owner.append(ownerContent);const due=el('td',`date-cell${t.due<dateOffset()&&t.status!=='done'?' overdue':''}`,new Date(`${t.due}T12:00:00`).toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'}));const estimate=el('td','estimate-cell',`${t.duration} min`);const state=el('td','');state.append(el('span',`status-pill ${t.status}`,statuses[t.status]));const actions=el('td','');const edit=el('button','details-button','Details');edit.setAttribute('aria-label',`Edit ${t.description}`);edit.onclick=()=>openTask(t);actions.append(edit);row.append(name,owner,due,estimate,state,actions);list.append(row);}
 document.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.filter===statusFilter)));
 if(view==='calendar'&&typeof drawCalendar==='function')drawCalendar();
}
function openTask(task){$('task-form').reset();$('form-error').textContent='';$('dialog-title').textContent=task?'Task details':'Add task';$('task-id').value=task?.id||'';$('description').value=task?.description||'';$('owner').value=task?.owner||(view==='my'?'preethi':memberFilter==='all'?'preethi':memberFilter);$('task-status').value=task?.status||'todo';$('due').value=task?.due||dateOffset(1);const total=task?.duration||60;$('duration-hours').value=Math.floor(total/60);$('duration-minutes').value=total%60;$('life-context').value=task?.lifeContext||'';$('sleep-hours').value=task?.sleepHours??'';$('urgency').value=task?.urgency??'';$('stress').value=task?.stress??'';updateDueDay();$('delete-task').hidden=!task;$('task-dialog').showModal();}
$('add-task').onclick=()=>openTask();$('close-dialog').onclick=()=>$('task-dialog').close();
$('task-form').onsubmit=async e=>{
 e.preventDefault();
 const description=$('description').value.trim(), h=Number($('duration-hours').value), minutes=Number($('duration-minutes').value), duration=h*60+minutes, due=$('due').value;
 const sleepHours=Number($('sleep-hours').value), urgency=Number($('urgency').value), stress=$('stress').value===''?null:Number($('stress').value), lifeContext=$('life-context').value;
 if(description.length<=20){$('form-error').textContent='Please use more than 20 characters for the description.';return;}
 if(!due||!Number.isInteger(h)||!Number.isInteger(minutes)||h<0||minutes<0||minutes>59||duration<1||duration>1440){$('form-error').textContent='Choose a due date and a work estimate between 1 minute and 24 hours.';return;}
 if(!['Project','Holiday','Normal'].includes(lifeContext)||$('sleep-hours').value===''||sleepHours<0||sleepHours>24||!Number.isInteger(urgency)||urgency<1||urgency>10||(stress!==null&&(!Number.isInteger(stress)||stress<1||stress>10))){$('form-error').textContent='Complete the context, sleep and urgency fields.';return;}
 const id=$('task-id').value, existing=tasks.find(t=>t.id===id);
 const values={description,duration,due,owner:$('owner').value,status:$('task-status').value,lifeContext,sleepHours,urgency,stress,dueDay:weekday(due)};
 const record={id:existing?.id||crypto.randomUUID(),...values,demo:false};
 try{await api('/api/tasks',record);}catch(error){$('form-error').textContent=error.message;return;}
 if(existing)Object.assign(existing,record);else tasks.push(record);
 $('status').textContent=existing?'Task updated.':'Task added.';save();render();$('task-dialog').close();
};
$('delete-task').onclick=async()=>{const id=$('task-id').value;try{await api('/api/delete',{id});}catch(error){$('form-error').textContent=error.message;return;}tasks=tasks.filter(t=>t.id!==id);window.removeTaskSessions?.(id);save();render();$('task-dialog').close();$('status').textContent='Task deleted.';};
$('team-view').onclick=()=>{view='team';memberFilter='all';$('member-filter').value='all';statusFilter='all';$('search').value='';render();};
$('my-view').onclick=()=>{view='my';statusFilter='all';$('search').value='';render();};
$('member-filter').onchange=()=>{memberFilter=$('member-filter').value;render();};$('search').oninput=render;
for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{statusFilter=b.dataset.filter;render();};
function csvCell(v){let s=String(v);if(/^\s*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';}
$('export').onclick=()=>{const scope=tasks.filter(t=>view!=='my'||t.owner==='preethi');const rows=[['Task','Owner','Due date','Due weekday','Estimated minutes','Life context','Sleep hours','Urgency','Stress','Status','Demo record'],...scope.map(t=>[t.description,members.find(m=>m.id===t.owner).name,t.due,weekday(t.due),t.duration,t.lifeContext??'',t.sleepHours??'',t.urgency??'',t.stress??'',statuses[t.status],t.demo?'Yes':'No'])];const url=URL.createObjectURL(new Blob(['\uFEFF'+rows.map(r=>r.map(csvCell).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=view==='team'?'team-tasks.csv':'my-tasks.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
render();

function weekday(value){return value?new Date(`${value}T12:00:00`).toLocaleDateString('en-GB',{weekday:'long'}):'';}
function updateDueDay(){$('due-day').textContent=weekday($('due').value);}
$('due').addEventListener('change',updateDueDay);
for(const id of ['urgency','stress'])for(let n=1;n<=10;n++){const o=document.createElement('option');o.value=n;o.textContent=n;$(id).append(o);}
$('cancel-task').onclick=()=>$('task-dialog').close();
$('header-my-tasks').onclick=()=>$('my-view').click();

$('sort-tasks').onchange=render;
for(const [i,filter] of [[0,'all'],[1,'progress'],[2,'done']]){const card=document.querySelectorAll('.stats > div')[i];card.setAttribute('role','button');card.tabIndex=0;card.setAttribute('aria-label','Show '+(filter==='all'?'all':statuses[filter])+' tasks');const activate=()=>{view='tasks';statusFilter=filter;memberFilter='all';$('member-filter').value='all';$('search').value='';render();document.querySelector('.task-section').scrollIntoView({behavior:'smooth'});};card.onclick=activate;card.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();activate();}};}

// Overview is deliberately limited to three open tasks; full records live in Tasks.
function renderOverview(){
 const list=$('priority-list');list.replaceChildren();
 const open=tasks.filter(t=>t.status!=='done').sort((a,b)=>a.due.localeCompare(b.due)||(b.urgency||0)-(a.urgency||0));
 if(!open.length){list.append(el('p','overview-empty','All clear. Add a task when you’re ready.'));return;}
 for(const t of open.slice(0,3)){
  const m=members.find(m=>m.id===t.owner),button=el('button','focus-task');
  const date=new Date(t.due+'T12:00:00'),badge=el('span','date-badge'+(t.due<dateOffset()?' late':''));badge.append(el('strong','',date.getDate()),el('small','',date.toLocaleDateString('en-GB',{month:'short'})));
  const body=el('span','focus-body');body.append(el('strong','',t.description),el('small','',`${m.name} · ${t.duration} min${t.demo?' · Demo':''}`));
  const label=t.due<dateOffset()?'Overdue':t.due===dateOffset()?'Due today':statuses[t.status];
  body.append(el('span','focus-status',label));button.append(badge,body,el('span','focus-arrow','↗'));button.onclick=()=>openTask(t);list.append(button);
 }
}
$('tasks-view').onclick=()=>{view='tasks';memberFilter='all';statusFilter='all';$('member-filter').value='all';$('search').value='';render();};
$('overview-all').onclick=()=>$('tasks-view').click();
$('overview-plan').onclick=()=>$('calendar-view').click();
