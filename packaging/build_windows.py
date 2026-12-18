"""Build a portable Windows folder around official embedded CPython; no user Python needed."""
from pathlib import Path
import os,shutil,subprocess,sys,urllib.request,zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'dist'/'Orbit'
PYTHON_VERSION='3.12.10'

def run(*args):subprocess.run(args,check=True)

def main():
    if sys.platform!='win32':raise SystemExit('Run on Windows (the GitHub workflow does this).')
    OUT.mkdir(parents=True,exist_ok=True)
    runtime=OUT/'runtime';runtime.mkdir(exist_ok=True)
    archive=ROOT/'build-python.zip'
    urllib.request.urlretrieve(f'https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip',archive)
    with zipfile.ZipFile(archive) as z:z.extractall(runtime)
    (runtime/'python312._pth').write_text('python312.zip\n.\nLib/site-packages\n../application\n../application/src/orbit\nimport site\n')
    lock=ROOT/'build-requirements.txt'
    lock.write_bytes(subprocess.check_output([sys.executable,'-m','pip','freeze','--all']))
    wheels=ROOT/'build-wheels';wheels.mkdir(exist_ok=True)
    run(sys.executable,'-m','pip','download','--no-deps','--dest',str(wheels),'--extra-index-url','https://download.pytorch.org/whl/cpu','-r',str(lock))
    run(sys.executable,'-m','pip','install','--no-index','--find-links',str(wheels),'--target',str(runtime/'Lib'/'site-packages'),'-r',str(lock))
    app=OUT/'application';app.mkdir(exist_ok=True)
    for name in ('main.py','desktop_rpc.py','bootstrap.py','README.md','VALIDATION.md','UPGRADE.md'):
        shutil.copy2(ROOT/name,app/name)
    shutil.copytree(ROOT/'src'/'orbit',app/'src'/'orbit',dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__','.vscode','legacy','*.candidate','*.bak'))
    shutil.copy2(lock,OUT/'DEPENDENCIES.txt')
    (OUT/'START HERE.txt').write_text('ORBIT — PROCASTINOTS\n\n1. Extract the entire ZIP.\n2. Double-click Orbit.exe.\n3. The dashboard opens in your browser. Keep the small Orbit window open.\n\nNo Python, VS Code, terminal or internet setup is needed.\nData is saved in your Windows Local AppData\\Orbit-Procastinots folder.\nClose the Orbit window to stop the application.\nThis is an unsigned student prototype with experimental predictions.\n',encoding='utf-8')
    if '--stage-only' in sys.argv:
        (OUT/'START HERE.txt').write_text('ORBIT NATIVE DESKTOP\n\nLaunch Orbit from the Windows Start Menu or desktop shortcut.\nThis folder contains bundled model and Python resources, not a browser application.\nYour records are saved separately in Windows Local AppData.\n',encoding='utf-8')
    # The same embedder used by the included schema-2 text pipelines.
    os.environ['ORBIT_DATA_DIR']=str(OUT)
    sys.path.insert(0,str(ROOT));import bootstrap
    from intelligence.service import Intelligence
    Intelligence().install_embedding()
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET'/'Framework64'/'v4.0.30319'/'csc.exe'
    if '--stage-only' not in sys.argv:
        run(str(compiler),'/nologo','/target:winexe','/reference:System.Windows.Forms.dll','/reference:System.Drawing.dll',
        '/reference:System.Web.Extensions.dll','/out:'+str(OUT/'Orbit.exe'),str(ROOT/'packaging'/'OrbitLauncher.cs'))
    # Include the redistributable C runtime DLLs available on the build runner.
    for name in ('vcruntime140.dll','vcruntime140_1.dll','msvcp140.dll','concrt140.dll'):
        source=Path(os.environ['WINDIR'])/'System32'/name
        if source.exists():shutil.copy2(source,runtime/name)
    run(str(runtime/'python.exe'),'-c','import numpy,sklearn,torch,sentence_transformers; print("Portable runtime imports OK")')
    if '--stage-only' in sys.argv:
        print('Staged portable runtime for the Tauri installer')
        return
    result=subprocess.run([str(OUT/'Orbit.exe'),'--smoke-test'],timeout=180)
    if result.returncode:raise SystemExit('Native Windows application smoke test failed')
    shutil.make_archive(str(ROOT/'dist'/'Orbit-Windows'),'zip',ROOT/'dist','Orbit')
    print('Created dist/Orbit-Windows.zip')
if __name__=='__main__':main()
