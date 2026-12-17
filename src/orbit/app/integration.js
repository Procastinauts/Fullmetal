'use strict';
async function api(path,body){
 const response=await fetch(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 let result;try{result=await response.json();}catch{throw Error('Start Orbit with python main.py; a static file server cannot run the API.');}
 if(!response.ok)throw Error(result.error||'Request failed');return result;
}
let proposed=null,plannedOwner='all',memberSettings={};
async function refreshOrbit(){
 const [newTasks,newSessions,prefs]=await Promise.all([api('/api/tasks'),api('/api/sessions'),api('/api/settings')]);
 tasks=newTasks;sessions=newSessions;memberSettings=prefs;render();
}
$('suggest-attributes').onclick=async()=>{
 $('suggest-attributes').disabled=true;$('attribute-status').textContent='Predicting…';
 try{const a=await api('/api/suggest',{description:$('description').value});$('task-type').value=a.task_type;$('task-difficulty').value=Number(a.difficulty.toFixed(1));$('attribute-status').textContent='Experimental suggestion. Correct it if needed, then save.';}
 catch(error){$('attribute-status').textContent=error.message;}finally{$('suggest-attributes').disabled=false;}
};
$('suggest-plan').onclick=()=>{proposed=null;$('plan-start').value=dateOffset(1);$('plan-start').min=dateOffset();$('plan-error').textContent='';$('plan-result').hidden=true;$('planner-dialog').showModal();};
$('close-planner').onclick=()=>$('planner-dialog').close();
$('planner-form').onsubmit=async e=>{
 e.preventDefault();$('generate-plan').disabled=true;$('plan-error').textContent='Planning…';$('plan-result').hidden=true;proposed=null;
 try{
  plannedOwner=$('calendar-scope').value;
  proposed=await api('/api/plan',{start:$('plan-start').value,dayStart:$('plan-time').value,dailyMinutes:Number($('plan-capacity').value),sleepHours:Number($('plan-sleep').value),lifeContext:$('plan-context').value,owner:plannedOwner});
  $('plan-summary').textContent=`${proposed.sessions.length} sessions · ${proposed.unplaced.length} unplaced sessions or tasks · delay CV R² ${proposed.modelInfo.delayCVR2.toFixed(3)} (experimental)`;
  const preview=$('plan-preview');preview.replaceChildren();
  for(const s of proposed.sessions){const m=members.find(m=>m.id===s.owner),p=proposed.predictions.find(p=>p.taskId===s.taskId);preview.append(el('p','preview-session',`${s.date} · ${s.start} · ${m.name}\n${s.part}\n${p.taskType} · difficulty ${p.difficulty.toFixed(1)}/10\n${s.duration} min work · ${s.expectedDelay} min estimated delay`));}
  $('plan-missing').textContent=proposed.unplaced.map(t=>`${t.description}: ${t.reason}`).join('\n');
  $('plan-error').textContent='';$('plan-result').hidden=false;$('apply-plan').disabled=!proposed.sessions.length;
 }catch(error){$('plan-error').textContent=error.message;}finally{$('generate-plan').disabled=false;}
};
$('apply-plan').onclick=async()=>{
 if(!proposed)return;$('apply-plan').disabled=true;
 try{await api('/api/plan/apply',{proposalId:proposed.proposalId});await refreshOrbit();weekStart=monday(new Date($('plan-start').value+'T12:00:00'));$('planner-dialog').close();showCalendar();$('status').textContent='Schedule applied and saved to SQLite.';proposed=null;}
 catch(error){$('plan-error').textContent=error.message;}finally{$('apply-plan').disabled=false;}
};
for(const m of members){const o=document.createElement('option');o.value=m.id;o.textContent=m.name;$('settings-owner').append(o);}
function loadMemberSettings(){const s=memberSettings[$('settings-owner').value];if(!s)return;$('settings-profile').value=s.profile||'';$('settings-sleep').value=s.sleepHours;$('settings-capacity').value=s.dailyMinutes;$('settings-time').value=s.dayStart;$('settings-context').value=s.lifeContext;}
$('open-settings').onclick=async()=>{try{memberSettings=await api('/api/settings');loadMemberSettings();$('settings-error').textContent='';$('settings-dialog').showModal();}catch(error){$('status').textContent=error.message;}};
$('settings-owner').onchange=loadMemberSettings;$('close-settings').onclick=()=>$('settings-dialog').close();
$('settings-form').onsubmit=async e=>{e.preventDefault();try{await api('/api/settings',{owner:$('settings-owner').value,profile:$('settings-profile').value,sleepHours:Number($('settings-sleep').value),dailyMinutes:Number($('settings-capacity').value),dayStart:$('settings-time').value,lifeContext:$('settings-context').value});await refreshOrbit();$('settings-dialog').close();$('status').textContent='Member profile saved.';}catch(error){$('settings-error').textContent=error.message;}};
async function loadModels(){
 const [rows,reports]=await Promise.all([api('/api/tracking'),api('/api/reports')]);
 $('tracking-summary').textContent=`${rows.length} completed sessions recorded. Observations are stored locally; no causal claim about procrastination.`;
 const box=$('model-reports');box.replaceChildren();
 for(const r of reports){const item=el('section','candidate-report');item.append(el('h3','',r.index),el('p','',`${r.metric}: candidate ${r.new_score.toFixed(3)} · live ${r.old_score===null?'none':r.old_score.toFixed(3)}${r.mae===null?'':` · MAE ${r.mae.toFixed(2)}`}`),el('p','',r.note));const button=el('button','secondary','Review & approve replacement');button.onclick=async()=>{if(!confirm('Replace the live model with this candidate? The current model will be backed up.'))return;let allowWorse=false;if(!r.better){allowWorse=confirm('This candidate scored WORSE. Explicitly approve the downgrade?');if(!allowWorse)return;}button.disabled=true;try{await api('/api/approve',{id:r.id,confirm:true,allowWorse});$('model-status').textContent='Approved model loaded. Generate a new schedule to use it.';await loadModels();}catch(error){$('model-status').textContent=error.message;button.disabled=false;}};item.append(button);box.append(item);}
}
$('open-models').onclick=async()=>{$('models-dialog').showModal();try{await loadModels();}catch(error){$('model-status').textContent=error.message;}};
$('close-models').onclick=()=>$('models-dialog').close();
$('recalibrate').onclick=async()=>{$('recalibrate').disabled=true;$('model-status').textContent='Training candidate. The live model is unchanged…';try{await api('/api/recalibrate',{index:$('model-index').value});await loadModels();$('model-status').textContent='Candidate ready. Review the comparison before approving.';}catch(error){$('model-status').textContent=error.message;}finally{$('recalibrate').disabled=false;}};
let healthTimer=null;
async function pollHealth(){
 try{
  const h=await api('/api/health');const ready=h.ready;
  $('setup-panel').hidden=ready;$('run-setup').disabled=h.phase==='training';$('add-task').disabled=!ready;$('suggest-plan').disabled=!ready;$('plan-session').disabled=!ready;
  $('setup-log').textContent=[...(h.messages||[]),h.error||''].join('\n');
  document.querySelector('.notice').textContent=ready?'Local app · tasks, calendar and actual outcomes saved to SQLite · experimental model estimates':h.phase==='training'?'First-time setup running…':'Setup required. Initialize models online once; then this app runs offline.';
  if(ready){await refreshOrbit();clearTimeout(healthTimer);}else if(h.phase==='training')healthTimer=setTimeout(pollHealth,1000);
 }catch(error){document.querySelector('.notice').textContent=error.message;}
}
$('run-setup').onclick=async()=>{$('run-setup').disabled=true;try{await api('/api/setup',{});await pollHealth();}catch(error){$('setup-log').textContent=error.message;$('run-setup').disabled=false;}};
$('add-task').disabled=true;pollHealth();
