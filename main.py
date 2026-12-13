"""Run: python main.py --port 8767. Local-only prototype server."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, unquote
import argparse,json,threading
from service import Service, ROOT

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/'src/orbit/app'),**kw)
    def send_json(self,data,status=200):
        body=json.dumps(data,allow_nan=False).encode();self.send_response(status)
        self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/api/tasks': return self.send_json(self.server.service.list_tasks())
        if path=='/api/health': return self.send_json({'ready':True,'storage':'SQLite','model':self.server.service.text_source})
        if path.startswith('/api/'): return self.send_json({'error':'Not found'},404)
        return super().do_GET()
    def do_POST(self):
        try:
            origin=self.headers.get('Origin')
            if origin and origin!=f'http://{self.headers.get("Host")}': return self.send_json({'error':'Origin not allowed'},403)
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=100000: raise ValueError('Invalid request size')
            data=json.loads(self.rfile.read(length));path=urlparse(self.path).path
            with self.server.lock:
                if path=='/api/tasks': result=self.server.service.save(data)
                elif path=='/api/plan': result=self.server.service.plan(data)
                elif path=='/api/delete': self.server.service.delete(data['id']);result={'ok':True}
                else: return self.send_json({'error':'Not found'},404)
            self.send_json(result)
        except (ValueError,KeyError,TypeError,OverflowError) as e: self.send_json({'error':str(e)},400)
        except Exception:
            import traceback;traceback.print_exc();self.send_json({'error':'Server error. Check terminal.'},500)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8767);parser.add_argument('--legacy-config',help='Confirmed configuration for original text models');parser.add_argument('--text-model',choices=['minilm','baseline'],default='minilm');args=parser.parse_args()
    service=Service();print('Training included prototype models…',flush=True);service.train(args.legacy_config,args.text_model)
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);server.service=service;server.lock=threading.Lock()
    print(f'Ready: http://127.0.0.1:{args.port} | Delay CV R²: {service.model.cv_r2:.3f}',flush=True)
    server.serve_forever()
if __name__=='__main__': main()
