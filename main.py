"""Run python main.py. Loopback-only Orbit application."""
import bootstrap
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
import argparse
import os
import json
import threading
import webbrowser
from optimizer.service import Service
from paths import UI

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(UI),**kw)
    def send_json(self,data,status=200):
        body=json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=urlparse(self.path).path;s=self.server.service
        if path=='/api/health':
            result={'ready':self.server.state['phase']=='ready',**self.server.state}
            return self.send_json(result)
        routes={'/api/tasks':s.list_tasks,'/api/sessions':s.list_sessions,
                '/api/settings':s.settings,'/api/tracking':s.list_tracking,'/api/reports':s.reports}
        if path in routes:
            with self.server.lock: result=routes[path]()
            return self.send_json(result)
        if path.startswith('/api/'): return self.send_json({'error':'Not found'},404)
        return super().do_GET()
    def do_POST(self):
        try:
            origin=self.headers.get('Origin')
            if origin and origin!=f'http://{self.headers.get("Host")}': return self.send_json({'error':'Origin not allowed'},403)
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=1000000: raise ValueError('Invalid request size')
            data=json.loads(self.rfile.read(length));path=urlparse(self.path).path
            if not isinstance(data,dict): raise ValueError('Request must be a JSON object')
            if path=='/api/setup':
                if self.server.offline: raise ValueError('Offline mode: run setup online first')
                if self.server.state['phase']=='training': raise ValueError('Setup is already running')
                self.server.state.update(phase='training',messages=[],error='')
                threading.Thread(target=initialize,args=(self.server,),daemon=True).start()
                return self.send_json({'started':True})
            if self.server.state['phase']!='ready' and path not in ('/api/settings',):
                raise ValueError('Complete setup before using the application')
            s=self.server.service
            routes={'/api/tasks':s.save,'/api/plan':s.plan,'/api/plan/apply':s.apply_plan,
                    '/api/settings':s.save_settings,'/api/suggest':s.suggest,
                    '/api/sessions':s.save_session,'/api/sessions/delete':s.delete_session,
                    '/api/start':s.start_session,'/api/finish':s.finish_session,
                    '/api/recalibrate':s.recalibrate,'/api/approve':s.approve}
            with self.server.lock:
                if path=='/api/delete':s.delete(data['id']);result={'ok':True}
                elif path in routes:result=routes[path](data)
                else:return self.send_json({'error':'Not found'},404)
            self.send_json(result or {'ok':True})
        except (ValueError,KeyError,TypeError,OverflowError,FileNotFoundError,RuntimeError) as error:
            self.send_json({'error':str(error)},400)
        except Exception:
            import traceback
            traceback.print_exc();self.send_json({'error':'Server error. Check the terminal.'},500)

def initialize(server):
    def progress(message):
        print(message,flush=True);server.state['messages'].append(message)
    try:
        with server.lock: server.service.setup(progress)
        server.state.update(phase='ready',error='')
    except Exception as error:
        server.state.update(phase='error',error=str(error))
        progress(f'Setup failed: {error}. Check connectivity/dependencies, then retry setup.')

def create_server(port=8767,service=None,offline=False):
    if offline: os.environ['HF_HUB_OFFLINE']='1'
    service=service or Service()
    ready,error=service.svc.ready()
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.service=service;server.lock=threading.RLock();server.offline=offline
    server.state={'phase':'ready' if ready else 'needs_setup','messages':[],'error':error}
    return server

def main():
    parser=argparse.ArgumentParser(description='Orbit local scheduling application')
    parser.add_argument('--port',type=int,default=8767)
    parser.add_argument('--setup',action='store_true',help='Initialize missing models (requires internet once)')
    parser.add_argument('--offline',action='store_true',help='Load local models only; disable downloading/setup')
    parser.add_argument('--open-browser',action='store_true')
    args=parser.parse_args()
    if args.setup and args.offline:parser.error('--setup needs online access; do not combine with --offline')
    server=create_server(args.port,offline=args.offline)
    if args.setup:initialize(server)
    url=f'http://127.0.0.1:{server.server_port}'
    print(f'Orbit: {url} | {server.state["phase"]}',flush=True)
    if args.open_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:print('\nStopped.')
    finally:server.server_close()
if __name__=='__main__':main()
