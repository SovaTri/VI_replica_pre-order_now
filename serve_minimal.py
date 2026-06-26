"""最小修改测试：只做路径替换，不加任何CSS/JS注入"""
import http.server, socketserver, os, sys, re, urllib.parse, subprocess

LOCALE = sys.argv[1] if len(sys.argv) > 1 else 'en'
PORT = 9090
DIR = f'archive/{LOCALE}'

PATH_CACHE = {}
for root, dirs, files in os.walk(DIR):
    for f in files:
        fp = os.path.join(root, f).replace('\\', '/')
        rel = fp[len(os.path.abspath(DIR).replace('\\', '/'))+1:]
        PATH_CACHE[rel] = fp
        PATH_CACHE[rel.lower()] = fp

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIR, **kwargs)
    
    def find_local_file(self, path):
        path = path.lstrip('/')
        if path in PATH_CACHE: return PATH_CACHE[path]
        if path.lower() in PATH_CACHE: return PATH_CACHE[path.lower()]
        # Try VI/ prefix variations
        v = path.replace('VI/', '', 1) if path.startswith('VI/') else None
        if v and v in PATH_CACHE: return PATH_CACHE[v]
        v = 'VI/' + path if not path.startswith('VI/') else None
        if v and v in PATH_CACHE: return PATH_CACHE[v]
        return None
    
    def do_GET(self):
        path = self.path.split('?')[0]
        
        if path in ('/', '', '/VI', '/VI/'):
            fp = os.path.join(DIR, 'VI', 'index.html')
            if os.path.exists(fp):
                with open(fp, 'r', encoding='utf-8') as f:
                    content = f.read()
                # ONLY path replacement - NO injection
                content = content.replace('https://www.rockstargames.com/VI/', '/VI/')
                content = content.replace('https://www.rockstargames.com/VI', '/VI')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write(content.encode('utf-8'))
                return
        
        # File lookup
        local = self.find_local_file(path)
        if not local and not os.path.splitext(path)[1]:
            local = self.find_local_file(path + '.html')
        
        if local:
            if local.endswith('.html'):
                with open(local, 'r', encoding='utf-8') as f:
                    content = f.read()
                content = content.replace('https://www.rockstargames.com/VI/', '/VI/')
                content = content.replace('https://www.rockstargames.com/VI', '/VI')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.end_headers()
                self.wfile.write(content.encode('utf-8'))
                return
            else:
                self.directory = DIR
                self.path = '/' + os.path.relpath(local, DIR).replace('\\', '/')
                return super().do_GET()
        
        self.send_error(404)

if __name__ == '__main__':
    print(f'[MINIMAL] {LOCALE} on http://localhost:9090 (path replace ONLY, no injection)')
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        httpd.serve_forever()
