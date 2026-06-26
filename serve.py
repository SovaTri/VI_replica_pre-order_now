"""
GTA6 官网本地镜像 v2 — 零修改方案
完全不修改HTML，保留所有原始URL。
CSS/JS/图片从本地archive服务，RSC payload原样保留。
"""
import http.server, socketserver, os, sys, re, urllib.parse, subprocess, time

LOCALE = sys.argv[1] if len(sys.argv) > 1 else 'en'
PORT = 7000 if LOCALE == 'en' else 7001
DIR = f'archive/{LOCALE}'

# Full file cache
FILE_CACHE = {}
MEDIA_CACHE = {}

for root, dirs, files in os.walk(DIR):
    for f in files:
        fp = os.path.join(root, f).replace('\\', '/')
        rel = fp.replace(os.path.abspath(DIR).replace('\\', '/') + '/', '')
        FILE_CACHE[rel] = fp
        FILE_CACHE[rel.lower()] = fp
        if f.lower().endswith(('.jpg','.jpeg','.png','.webp','.svg','.gif','.mp4','.webm','.woff','.woff2','.js','.css','.json')):
            MEDIA_CACHE[f.lower()] = fp

print(f'[{LOCALE.upper()}] {len(FILE_CACHE)//2} files indexed')

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIR, **kwargs)
    
    def do_GET(self):
        path = self.path.split('?')[0]
        
        # Root → VI/index.html
        if path in ('/', '/VI', '/VI/'):
            self.path = '/VI/index.html'
            return super().do_GET()
        
        # _next/data → .html redirect (SPA navigation)
        if '/_next/data/' in path:
            clean = path
            for pfx in ('/VI/_next/data/', '/_next/data/'):
                if clean.startswith(pfx):
                    clean = clean[len(pfx):]
                    break
            clean = re.sub(r'\.json$', '', clean)
            parts = clean.split('/', 2)
            if len(parts) >= 3:
                clean = parts[2]
            clean = clean or 'index'
            self.path = '/VI/' + clean + '.html'
            return super().do_GET()
        
        # Extension-less → .html
        if not os.path.splitext(path)[1]:
            clean = path.lstrip('/')
            for test in [clean + '.html', 'VI/' + clean.lstrip('VI/') + '.html']:
                if test in FILE_CACHE:
                    self.path = '/' + test
                    return super().do_GET()
        
        return super().do_GET()

def main():
    print(f'\nGTA6 Mirror v2 — {LOCALE.upper()}')
    print(f'  Local:  http://localhost:{PORT}')
    print(f'  Offline-ready: all resources served from archive/')
    print(f'  ({len(FILE_CACHE)//2} files indexed)')
    print()
    socketserver.TCPServer.allow_reuse_address = True
    try:
        with socketserver.TCPServer(("0.0.0.0", PORT), Handler) as httpd:
            print(f'  Server ready on port {PORT}')
            httpd.serve_forever()
    except OSError as e:
        print(f'  ERROR: {e}')
        print(f'  Port {PORT} may be in use. Try another port.')
        sys.exit(1)

if __name__ == '__main__':
    main()
