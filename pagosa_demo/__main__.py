"""Local-only operator console for the paced Pagosa demonstration."""
import argparse
import json
import mimetypes
import os
import secrets
import shutil
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from ras_workflow.common import ROOT,read
from . import session
from .sources import KIT

ASSETS=Path(__file__).parent
TOKEN=secrets.token_urlsafe(24)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,code,data,mime='application/json; charset=utf-8'):
        if isinstance(data,(dict,list)):data=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers();self.wfile.write(data)
    def host_ok(self):
        return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def do_GET(self):
        try:
            if not self.host_ok():return self.reply(403,{})
            u=urlsplit(self.path);q=parse_qs(u.query)
            if u.path=='/':
                return self.reply(200,(ASSETS/'index.html').read_text('utf8').replace('DEMO_TOKEN',TOKEN).encode(),'text/html; charset=utf-8')
            if u.path in ('/demo.css','/demo.js','/charts.js'):
                return self.reply(200,(ASSETS/u.path[1:]).read_bytes(),'text/css' if u.path.endswith('css') else 'text/javascript; charset=utf-8')
            if u.path=='/sessions':
                all_sessions=[]
                for p in sorted(session.BASE.glob('*/session.json'),key=lambda p:p.stat().st_mtime,reverse=True):
                    s=read(p);all_sessions.append(dict(id=s['id'],created=s['created'],status=s['status'],count=len(s['done'])))
                return self.reply(200,all_sessions)
            if u.path=='/state':return self.reply(200,session.view(q['id'][0]))
            if u.path=='/artifact':
                p=(ROOT/q['path'][0]).resolve();allowed=(session.folder(q['id'][0]).resolve(),KIT.resolve())
                permitted=p.name in {'Pagosa_review_EN.html','Pagosa_review_CN.html'} or p.suffix.lower() in {'.pdf','.png','.txt','.json','.docx','.tif','.qgz','.rasmap','.qpt','.hdf','.prj'}
                if not any(p.is_relative_to(r) for r in allowed) or not permitted or not p.is_file():raise ValueError('Unavailable artifact')
                size=p.stat().st_size
                self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(p.name)[0] or 'application/octet-stream')
                self.send_header('Content-Length',str(size));self.send_header('X-Content-Type-Options','nosniff')
                if p.suffix=='.html':self.send_header('Content-Security-Policy',"sandbox; default-src 'none'; style-src 'unsafe-inline'")
                self.end_headers()
                with p.open('rb') as f:shutil.copyfileobj(f,self.wfile)
                return
            return self.reply(404,{})
        except (OSError,KeyError,RuntimeError,ValueError) as exc:self.reply(400,{'error':str(exc)})
    def do_POST(self):
        try:
            if not self.host_ok() or self.headers.get('Origin')!='http://'+self.headers['Host'] or not secrets.compare_digest(self.headers.get('X-Demo',''),TOKEN):return self.reply(403,{})
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=256000:return self.reply(413,{})
            data=json.loads(self.rfile.read(length))
            if self.path=='/new':return self.reply(201,{'id':session.new()})
            if self.path=='/folder':
                state=session.view(data['id'])
                delivery=next(r['output'] for r in state['receipts'] if r['step']=='delivery')
                key=data['edition']
                if key not in ('minimal','complete'):raise ValueError('Unknown edition')
                target=(ROOT/delivery[key]['path']).resolve()
                if not target.is_relative_to(session.folder(data['id']).resolve()):raise ValueError('Invalid delivery')
                os.startfile(target);return self.reply(200,{'ok':True})
            if self.path!='/change':return self.reply(404,{})
            session.change(data['id'],data['revision'],data['step'],data['inputs'],data['action'])
            return self.reply(200,{'ok':True})
        except Exception as exc:self.reply(409,{'error':str(exc) or type(exc).__name__})

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=0);p.add_argument('--no-browser',action='store_true');args=p.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    url=f'http://127.0.0.1:{server.server_port}/';print(url,flush=True)
    if not args.no_browser:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
