'use strict';
async function api(path,body){
 const response=await fetch(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const result=await response.json();if(!response.ok)throw Error(result.error||'Request failed');return result;
}
let proposed=null,plannedOwner='all';
$('suggest-plan').onclick=()=>{proposed=null;$('plan-start').value=dateOffset(1);$('plan-start').min=dateOffset();$('plan-error').textContent='';$('plan-result').hidden=true;$('planner-dialog').showModal();};
$('close-planner').onclick=()=>$('planner-dialog').close();
$('planner-form').onsubmit=async e=>{
 e.preventDefault();$('generate-plan').disabled=true;$('plan-error').textContent='Planning…';$('plan-result').hidden=true;proposed=null;
 try{
  plannedOwner=$('calendar-scope').value;
  proposed=await api('/api/plan',{start:$('plan-start').value,dayStart:$('plan-time').value,dailyMinutes:Number($('plan-capacity').value),sleepHours:Number($('plan-sleep').value),lifeContext:$('plan-context').value,owner:plannedOwner});
  $('plan-summary').textContent=`${proposed.sessions.length} sessions · ${proposed.unplaced.length} unplaced sessions or tasks`;
  const preview=$('plan-preview');preview.replaceChildren();
  for(const s of proposed.sessions){const m=members.find(m=>m.id===s.owner),prediction=proposed.predictions.find(p=>p.taskId===s.taskId);preview.append(el('p','preview-session',`${s.date} · ${s.start} · ${m.name}\n${s.part}\n${prediction.taskType} · difficulty ${prediction.difficulty}/10 (${prediction.source})\n${s.duration} min work · ${s.expectedDelay} min predicted delay`));}
  $('plan-missing').textContent=proposed.unplaced.map(t=>`${t.description}: ${t.reason}`).join('\n');
  $('plan-error').textContent='';$('plan-result').hidden=false;$('apply-plan').disabled=!proposed.sessions.length;
 }catch(error){$('plan-error').textContent=error.message;}finally{$('generate-plan').disabled=false;}
};
$('apply-plan').onclick=()=>{
 if(!proposed)return;
 sessions=sessions.filter(s=>{const task=tasks.find(t=>t.id===s.taskId);return plannedOwner!=='all'&&task?.owner!==plannedOwner;});
 sessions.push(...proposed.sessions.map(s=>({...s,id:crypto.randomUUID(),generated:true})));
 storeSessions();weekStart=monday(new Date($('plan-start').value+'T12:00:00'));$('planner-dialog').close();showCalendar();$('status').textContent='Schedule applied. Saved in this browser.';proposed=null;
};
(async()=>{
 $('add-task').disabled=true;
 try{tasks=await api('/api/tasks');render();document.querySelector('.notice').textContent='Tasks saved to this computer · Calendar saved in this browser';$('add-task').disabled=false;}
 catch(error){tasks=[];render();document.querySelector('.notice').textContent='Server unavailable. Start the Python app to load tasks.';}
})();
