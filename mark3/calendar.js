'use strict';
const SESSION_KEY='procrasti-not-sessions-v1';
let sessions=[];
try{const data=JSON.parse(localStorage.getItem(SESSION_KEY)||'[]');if(Array.isArray(data))sessions=data.filter(s=>s&&typeof s.id==='string'&&typeof s.taskId==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s.date)&&/^\d{2}:\d{2}$/.test(s.start)&&Number.isFinite(s.duration)&&s.duration>0);}catch{}
let weekStart=monday(new Date());
function monday(d){d=new Date(d);d.setHours(12,0,0,0);d.setDate(d.getDate()-((d.getDay()+6)%7));return d;}
function iso(d){return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;}
function minutes(time){const [h,m]=time.split(':').map(Number);return h*60+m;}
function clockTime(n){return `${String(Math.floor(n/60)).padStart(2,'0')}:${String(n%60).padStart(2,'0')}`;}
function storeSessions(){try{localStorage.setItem(SESSION_KEY,JSON.stringify(sessions));}catch{$('status').textContent='Could not save sessions in this browser.';}}
window.removeTaskSessions=id=>{sessions=sessions.filter(s=>s.taskId!==id);storeSessions();};
window.syncCalendarView=()=>{
 const on=view==='calendar';$('calendar-panel').hidden=!on;
 for(const selector of ['.stats','.progress-banner','.task-section'])document.querySelector(selector).hidden=on;
 $('calendar-view').classList.toggle('active',on);$('calendar-view').setAttribute('aria-pressed',String(on));
};
function drawCalendar(){
 const end=new Date(weekStart);end.setDate(end.getDate()+6);
 $('week-label').textContent=`${weekStart.toLocaleDateString(undefined,{day:'numeric',month:'short'})} – ${end.toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'})}`;
 const grid=$('week-grid');grid.replaceChildren();const scope=$('calendar-scope').value;
 for(let i=0;i<7;i++){
  const d=new Date(weekStart);d.setDate(d.getDate()+i);const date=iso(d);const column=el('section',`day-column${date===dateOffset()?' today':''}`);
  const heading=el('button','day-heading',d.toLocaleDateString(undefined,{weekday:'short',day:'numeric'}));heading.setAttribute('aria-label',`Plan a session on ${date}`);heading.onclick=()=>openSession(null,date);column.append(heading);
  for(const task of tasks.filter(t=>t.due===date&&(scope==='all'||t.owner===scope))){const deadline=el('button','deadline',`Due · ${task.description}`);deadline.onclick=()=>openTask(task);column.append(deadline);}
  const relevant=sessions.filter(s=>s.date===date&&tasks.some(t=>t.id===s.taskId&&(scope==='all'||t.owner===scope))).sort((a,b)=>a.start.localeCompare(b.start));
  for(const session of relevant){const task=tasks.find(t=>t.id===session.taskId),member=members.find(m=>m.id===task.owner);const block=el('button',`session-block ${member.color}`);block.append(el('strong','',`${session.start}–${clockTime(minutes(session.start)+session.duration)}`),el('span','',task.description),el('small','',`${member.name} · ${session.duration} min`));block.onclick=()=>openSession(session);column.append(block);}
  const add=el('button','day-add','+ Session');add.onclick=()=>openSession(null,date);column.append(add);grid.append(column);
 }
}
function showCalendar(){view='calendar';render();$('page-title').textContent='Calendar';$('current-section').textContent='Calendar';$('page-description').textContent='';$('team-section').hidden=true;$('team-view').classList.remove('active');$('my-view').classList.remove('active');$('team-view').setAttribute('aria-pressed','false');$('my-view').setAttribute('aria-pressed','false');drawCalendar();}
function openSession(session,date){const options=$('session-task');options.replaceChildren();for(const task of tasks){if(task.status==='done'&&task.id!==session?.taskId)continue;const o=document.createElement('option');o.value=task.id;o.textContent=`${members.find(m=>m.id===task.owner).name}: ${task.description}`;options.append(o);}
 if(!options.options.length){$('status').textContent='Add an open task before planning a session.';return;}
 $('session-id').value=session?.id||'';if(session)options.value=session.taskId;$('session-date').value=session?.date||date||dateOffset();$('session-start').value=session?.start||'09:00';$('session-duration').value=session?.duration||45;$('session-error').textContent='';$('remove-session').hidden=!session;$('session-dialog').showModal();}
$('calendar-view').onclick=showCalendar;$('plan-session').onclick=()=>openSession();$('close-session').onclick=()=>$('session-dialog').close();
$('prev-week').onclick=()=>{weekStart.setDate(weekStart.getDate()-7);drawCalendar();};$('next-week').onclick=()=>{weekStart.setDate(weekStart.getDate()+7);drawCalendar();};$('today-week').onclick=()=>{weekStart=monday(new Date());drawCalendar();};$('calendar-scope').onchange=drawCalendar;
$('session-form').onsubmit=e=>{e.preventDefault();const id=$('session-id').value,task=tasks.find(t=>t.id===$('session-task').value),date=$('session-date').value,start=$('session-start').value,duration=Number($('session-duration').value);const fail=message=>{$('session-error').textContent=message;};if(!task||!date||!start||!Number.isFinite(duration)||duration<5||duration>720||minutes(start)+duration>1440)return fail('Choose a valid session that ends within the same day.');if(date>task.due)return fail('This session is after the task deadline. Choose an earlier date or update the task deadline.');if(sessions.some(s=>s.id!==id&&s.date===date&&tasks.find(t=>t.id===s.taskId)?.owner===task.owner&&minutes(start)<minutes(s.start)+s.duration&&minutes(start)+duration>minutes(s.start)))return fail('This member already has a session at that time. Choose another slot.');const record={id:id||crypto.randomUUID(),taskId:task.id,date,start,duration};const index=sessions.findIndex(s=>s.id===id);if(index<0)sessions.push(record);else sessions[index]=record;storeSessions();weekStart=monday(new Date(date+'T12:00:00'));$('session-dialog').close();showCalendar();$('status').textContent='Work session saved.';};
$('remove-session').onclick=()=>{sessions=sessions.filter(s=>s.id!==$('session-id').value);storeSessions();$('session-dialog').close();drawCalendar();};
