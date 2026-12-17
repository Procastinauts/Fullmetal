using System;
using System.IO;
using System.Net;
using System.Text;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;

class OrbitWindow : Form {
    Label status = new Label();
    Button open = new Button();
    Process backend;
    string data, root, url = "http://127.0.0.1:8767";
    bool closing;
    static object logLock = new object();
    public OrbitWindow() {
        Text = "Orbit — Procastinots"; ClientSize = new Size(460,220);
        StartPosition = FormStartPosition.CenterScreen; MaximizeBox = false;
        Font = new Font("Segoe UI",10); BackColor = Color.FromArgb(247,246,252);
        Label title = new Label { Text="Orbit is starting",Font=new Font("Segoe UI",18,FontStyle.Bold),Location=new Point(24,22),Size=new Size(410,36) };
        status.Location=new Point(24,70);status.Size=new Size(410,65);status.Text="Loading your local models…";
        open.Text="Open dashboard";open.Location=new Point(24,155);open.Size=new Size(180,38);open.Enabled=false;
        open.Click+=delegate { OpenBrowser(); };
        Button stop=new Button {Text="Close Orbit",Location=new Point(224,155),Size=new Size(180,38)};
        stop.Click+=delegate { Close(); };
        Controls.AddRange(new Control[]{title,status,open,stop});
        FormClosing+=delegate {closing=true;Stop();};
        Shown+=delegate {new Thread(delegate(){try {Start(false);if(!closing)BeginInvoke((Action)delegate {title.Text="Orbit is running";status.Text="Use the browser dashboard.\nClose this window when you have finished.";open.Enabled=true;OpenBrowser();});}catch(Exception e){Log(e.ToString());if(!closing)BeginInvoke((Action)delegate {title.Text="Orbit could not start";status.Text=e.Message+"\nDetails: "+Path.Combine(data,"orbit.log");});}}){IsBackground=true}.Start();};
    }
    void Log(string message) {if(data==null)return;lock(logLock)File.AppendAllText(Path.Combine(data,"orbit.log"),DateTime.Now+" "+message+Environment.NewLine);}
    void OpenBrowser(){Process.Start(new ProcessStartInfo(url){UseShellExecute=true});}
    object Api(string path,object body) {
        using(WebClient client=new WebClient()) {
            client.Proxy=null;client.Encoding=Encoding.UTF8;
            client.Headers[HttpRequestHeader.ContentType]="application/json";
            string value=body==null?client.DownloadString(url+path):client.UploadString(url+path,new JavaScriptSerializer().Serialize(body));
            return new JavaScriptSerializer().DeserializeObject(value);
        }
    }
    void Start(bool smoke) {
        root=AppDomain.CurrentDomain.BaseDirectory;
        data=smoke?Path.Combine(Path.GetTempPath(),"Orbit-Smoke-"+Guid.NewGuid().ToString("N")):Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Orbit-Procastinots");
        Directory.CreateDirectory(data);Directory.CreateDirectory(Path.Combine(data,"models"));
        string stash=Path.Combine(root,"application","src","orbit","intelligence","model_stash");
        foreach(string name in new[]{"tasktype.pkl","difficulty.pkl","procrastination.pkl"}) {
            string target=Path.Combine(data,"models",name);if(!File.Exists(target))File.Copy(Path.Combine(stash,name),target);
        }
        ProcessStartInfo start=new ProcessStartInfo(Path.Combine(root,"runtime","python.exe"),"\""+Path.Combine(root,"application","main.py")+"\" --offline --port 8767");
        start.WorkingDirectory=Path.Combine(root,"application");start.UseShellExecute=false;start.CreateNoWindow=true;
        start.RedirectStandardOutput=true;start.RedirectStandardError=true;
        start.EnvironmentVariables["ORBIT_DATA_DIR"]=data;start.EnvironmentVariables["ORBIT_MODEL_DIR"]=Path.Combine(data,"models");
        start.EnvironmentVariables["ORBIT_EMBEDDING_DIR"]=Path.Combine(root,"embedding");start.EnvironmentVariables["PYTHONUTF8"]="1";
        backend=new Process {StartInfo=start};backend.OutputDataReceived+=delegate(object sender,DataReceivedEventArgs e){if(e.Data!=null)Log(e.Data);};
        backend.ErrorDataReceived+=delegate(object sender,DataReceivedEventArgs e){if(e.Data!=null)Log(e.Data);};
        backend.Start();backend.BeginOutputReadLine();backend.BeginErrorReadLine();
        bool ready=false;
        for(int i=0;i<180&&!closing;i++) {
            if(backend.HasExited)throw new Exception("The local server stopped. Please check orbit.log.");
            try {Dictionary<string,object> health=(Dictionary<string,object>)Api("/api/health",null);ready=health.ContainsKey("ready")&&(bool)health["ready"];if(ready)break;}
            catch(WebException){}
            Thread.Sleep(500);
        }
        if(!ready&&!closing)throw new Exception("Startup timed out. Port 8767 may already be in use.");
        if(smoke) {
            Dictionary<string,object> suggestion=(Dictionary<string,object>)Api("/api/suggest",new {description="Read a research paper and summarise the main findings"});
            if(!suggestion.ContainsKey("task_type"))throw new Exception("Real model suggestion failed");
            Api("/api/settings",new {owner="preethi",profile="Student"});
            Api("/api/tasks",new {id="smoke-task",description="Read research papers and write a summary for the group",owner="preethi",status="todo",due=DateTime.Today.AddDays(10).ToString("yyyy-MM-dd"),duration=30,sleepHours=7,urgency=5,lifeContext="Normal",taskType="Reading",difficulty=4});
            Dictionary<string,object> plan=(Dictionary<string,object>)Api("/api/plan",new {owner="preethi",start=DateTime.Today.AddDays(1).ToString("yyyy-MM-dd")});
            if(((ICollection)plan["sessions"]).Count==0)throw new Exception("Save-to-schedule path failed");
            Api("/api/plan/apply",new Dictionary<string,object>{{"proposalId",plan["proposalId"]}});
            if(((ICollection)Api("/api/sessions",null)).Count==0)throw new Exception("Session persistence failed");
            Log("Native Windows smoke test PASS");
        }
    }
    void Stop(){try{if(backend!=null&&!backend.HasExited){backend.Kill();backend.WaitForExit(10000);}}catch{} }
    [STAThread] static int Main(string[] args) {
        bool smoke=Array.IndexOf(args,"--smoke-test")>=0;
        if(smoke) {
            OrbitWindow app=new OrbitWindow();try{app.Start(true);app.Stop();Directory.Delete(app.data,true);return 0;}catch(Exception e){app.Log(e.ToString());app.Stop();return 1;}
        }
        bool created;using(Mutex mutex=new Mutex(true,"Local\\OrbitProcastinotsDesktop",out created)) {
            if(!created){Process.Start(new ProcessStartInfo("http://127.0.0.1:8767"){UseShellExecute=true});return 0;}
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);Application.Run(new OrbitWindow());mutex.ReleaseMutex();
        }
        return 0;
    }
}
