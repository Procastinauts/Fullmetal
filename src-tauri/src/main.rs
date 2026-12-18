#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::{io::{BufRead, BufReader, Write}, path::PathBuf, process::{Child,ChildStdin,ChildStdout,Command,Stdio}, sync::Mutex};
use tauri::{Manager, State};
use serde_json::{Value,json};

struct Backend { child:Child, input:ChildStdin, output:BufReader<ChildStdout> }
impl Drop for Backend { fn drop(&mut self) { let _=self.child.kill(); let _=self.child.wait(); } }
#[derive(Default)] struct Runtime(Mutex<Option<Backend>>);
const ACTIONS:&[&str]=&["state","health","workspaces.save","teams.save","organization","members.save","members.archive","tasks.save","tasks.delete","suggest","plan","plan.apply","sessions.save","sessions.delete","sessions.start","sessions.finish","predictions","recommendations","backup","restore","models.train","models.approve","models.setup","tracking","demo.enter","demo.reset","demo.exit"];
fn start(app:&tauri::AppHandle)->Result<Backend,String> {
    let resource=app.path().resource_dir().map_err(|e|e.to_string())?.join("Orbit");
    let data=std::env::var_os("ORBIT_DATA_DIR").map(PathBuf::from).unwrap_or_else(||std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(std::env::temp_dir).join("Orbit-Procastinots"));
    std::fs::create_dir_all(&data).map_err(|e|e.to_string())?;
    let log=std::fs::OpenOptions::new().create(true).append(true).open(data.join("desktop.log")).map_err(|e|e.to_string())?;
    let mut cmd=Command::new(resource.join("runtime/python.exe"));
    cmd.arg("-u").arg(resource.join("application/desktop_rpc.py"))
       .current_dir(&resource).env("ORBIT_DATA_DIR",&data).env("ORBIT_MODEL_DIR",data.join("models"))
       .env("ORBIT_EMBEDDING_DIR",resource.join("embedding")).env("HF_HUB_OFFLINE","1").env("PYTHONUTF8","1")
       .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::from(log));
    #[cfg(target_os="windows")] { use std::os::windows::process::CommandExt; cmd.creation_flags(0x08000000); }
    let mut child=cmd.spawn().map_err(|e|format!("Cannot start the bundled model service: {e}. Reinstall Orbit; your local data will remain."))?;
    let input=child.stdin.take().ok_or("Backend input unavailable")?;
    let output=BufReader::new(child.stdout.take().ok_or("Backend output unavailable")?);
    Ok(Backend{child,input,output})
}
fn request(app:&tauri::AppHandle,state:&Runtime,action:String,data:Value)->Result<Value,String>{
    if !ACTIONS.contains(&action.as_str()) { return Err("Unknown desktop operation".into()); }
    let mut guard=state.0.lock().map_err(|_|"Backend lock unavailable")?;
    if guard.is_none(){*guard=Some(start(app)?);}
    let backend=guard.as_mut().unwrap();
    let payload=serde_json::to_string(&json!({"action":action,"data":data})).map_err(|e|e.to_string())?;
    if payload.len()>12_000_000 {return Err("Request exceeds the 12 MB backup limit".into());}
    writeln!(backend.input,"{payload}").and_then(|_|backend.input.flush()).map_err(|_|"Model service stopped. Close and reopen Orbit.")?;
    let mut line=String::new();
    backend.output.read_line(&mut line).map_err(|e|e.to_string())?;
    if line.is_empty(){*guard=None;return Err("Model service stopped unexpectedly. Close and reopen Orbit; see desktop.log in your local data folder.".into());}
    let reply:Value=serde_json::from_str(&line).map_err(|_|"Invalid model response; see desktop.log")?;
    if reply["ok"]==true {Ok(reply["result"].clone())}else{Err(reply["error"].as_str().unwrap_or("Operation failed").to_string())}
}
#[tauri::command]
async fn orbit_request(app:tauri::AppHandle,state:State<'_,Runtime>,action:String,data:Value)->Result<Value,String>{
    // Blocking model work runs off the webview thread. Rust owns the child; frontend cannot spawn arbitrary programs.
    let handle=app.clone();drop(state);
    tauri::async_runtime::spawn_blocking(move||request(&handle,&handle.state::<Runtime>(),action,data)).await.map_err(|e|e.to_string())?
}
#[tauri::command]
async fn export_document(name:String,content:String)->Result<bool,String>{
    if content.len()>12_000_000 || !["Orbit-team-backup.json","Orbit-tasks.csv","Orbit-observations.csv"].contains(&name.as_str()){return Err("Invalid export".into());}
    tauri::async_runtime::spawn_blocking(move||{
        let path=rfd::FileDialog::new().set_file_name(&name).save_file();
        match path {Some(p)=>{std::fs::write(p,content).map_err(|e|e.to_string())?;Ok(true)},None=>Ok(false)}
    }).await.map_err(|e|e.to_string())?
}
#[tauri::command]
async fn import_document()->Result<Option<String>,String>{
    tauri::async_runtime::spawn_blocking(||{
        let path=rfd::FileDialog::new().add_filter("Orbit JSON backup",&["json"]).pick_file();
        match path {Some(p)=>{if std::fs::metadata(&p).map_err(|e|e.to_string())?.len()>12_000_000{return Err("Backup exceeds 12 MB".into());}Ok(Some(std::fs::read_to_string(p).map_err(|e|e.to_string())?))},None=>Ok(None)}
    }).await.map_err(|e|e.to_string())?
}
#[tauri::command]
fn native_smoke_result(app:tauri::AppHandle,passed:bool,message:String)->Result<(),String>{
    if !std::env::args().any(|a|a=="--smoke-test"){return Err("Test callback is disabled".into());}
    if let Ok(path)=std::env::var("ORBIT_SMOKE_REPORT"){std::fs::write(path,&message).map_err(|e|e.to_string())?;}
    app.exit(if passed{0}else{1});Ok(())
}
fn main(){
    tauri::Builder::default().plugin(tauri_plugin_single_instance::init(|app,_args,_cwd|{
        if let Some(window)=app.get_webview_window("main"){let _=window.show();let _=window.set_focus();}
    })).manage(Runtime::default()).invoke_handler(tauri::generate_handler![orbit_request,export_document,import_document,native_smoke_result])
    .setup(|app|{
        if std::env::args().any(|a|a=="--smoke-test"){
            let handle=app.handle().clone();
            std::thread::spawn(move||{
                let outcome=(||->Result<Value,String>{
                    let state=handle.state::<Runtime>();
                    let health=request(&handle,&state,"health".into(),json!({}))?;
                    if health["ready"]!=true{return Err(format!("Models not ready: {health}"));}
                    let demo=request(&handle,&state,"demo.enter".into(),json!({}))?;
                    if demo["teams"].as_array().map_or(0,|v|v.len())!=4{return Err("Demo teams missing".into());}
                    let team=demo["selectedTeam"].as_str().ok_or("No demo team")?;
                    let predictions=request(&handle,&state,"predictions".into(),json!({"teamId":team}))?;
                    if predictions.as_array().map_or(0,|v|v.len())<10{return Err("Predictions missing".into());}

                    Ok(json!({"native":true,"models":true,"demo":true,"predictions":true}))
                })();
                if let Err(error)=outcome {
                    let _=native_smoke_result(handle,false,error);return;
                }
                let script=r#"(async()=>{try{
                    for(let i=0;i<100 && !window.__TAURI__?.core;i++)await new Promise(r=>setTimeout(r,100));
                    const invoke=window.__TAURI__.core.invoke;
                    const snapshot=await invoke('orbit_request',{action:'state',data:{}});
                    if(snapshot.teams.length!==4)throw Error('WebView IPC demo state missing');
                    for(let i=0;i<100 && document.querySelectorAll('nav button').length<9;i++)await new Promise(r=>setTimeout(r,100));
                    if(document.querySelectorAll('nav button').length!==9)throw Error('Native navigation did not render');
                    await invoke('orbit_request',{action:'demo.exit',data:{}});
                    await invoke('native_smoke_result',{passed:true,message:'PASS: installed native window, frontend IPC, bundled models, demo, predictions, navigation and shutdown'});
                }catch(e){await window.__TAURI__.core.invoke('native_smoke_result',{passed:false,message:String(e)});}})();"#;
                if let Some(window)=handle.get_webview_window("main"){
                    if let Err(e)=window.eval(script){let _=native_smoke_result(handle,false,e.to_string());}
                }else{let _=native_smoke_result(handle,false,"Native window missing".into());}
            });
        }
        Ok(())
    })
    .on_window_event(|window,event|{if matches!(event,tauri::WindowEvent::Destroyed){let state=window.state::<Runtime>();if let Ok(mut guard)=state.0.lock(){*guard=None;};}})
    .build(tauri::generate_context!()).expect("Unable to initialize Orbit desktop")
    .run(|app,event|{if matches!(event,tauri::RunEvent::Exit){let state=app.state::<Runtime>();if let Ok(mut guard)=state.0.lock(){*guard=None;};}});
}
