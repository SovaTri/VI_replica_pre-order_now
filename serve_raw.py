"""无注入版测试服务器——用于隔离动画问题"""
import http.server
import socketserver
import os, sys

LOCALE = sys.argv[1] if len(sys.argv) > 1 else 'en'
PORT = 9000 if LOCALE == 'en' else 9001
DIR = f'archive/{LOCALE}'

# 构建路径缓存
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
    
    def do_GET(self):
        path = self.path.split('?')[0]
        
        # 根路径 → VI/index.html（原始HTML，不注入任何修复）
        if path in ('/', '/VI', '/VI/'):
            self.path = '/VI/index.html'
            return super().do_GET()
        
        # 无后缀 → .html
        if not os.path.splitext(path)[1]:
            for ext in ['.html', '']:
                test = (path + ext).lstrip('/')
                if test in PATH_CACHE:
                    self.path = '/' + test
                    return super().do_GET()
        
        return super().do_GET()

if __name__ == '__main__':
    print(f'[RAW] {LOCALE} server on http://localhost:{PORT} (NO injected fixes)')
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        httpd.serve_forever()
