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

base_dir_fwd = os.path.abspath(DIR).replace('\\', '/')

for root, dirs, files in os.walk(os.path.abspath(DIR)):
    for f in files:
        fp = os.path.join(root, f).replace('\\', '/')
        rel = fp.replace(base_dir_fwd + '/', '')
        FILE_CACHE[rel] = fp
        FILE_CACHE[rel.lower()] = fp
        if f.lower().endswith(('.jpg','.jpeg','.png','.webp','.svg','.gif','.mp4','.webm','.woff','.woff2','.js','.css','.json')):
            MEDIA_CACHE[f.lower()] = fp

print(f'[{LOCALE.upper()}] {len(FILE_CACHE)//2} files indexed')

class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        self._base_dir = DIR
        super().__init__(*args, directory=DIR, **kwargs)
    
    def _serve_file(self, local_path):
        """直接服务文件"""
        try:
            with open(local_path, 'rb') as f:
                data = f.read()
        except:
            self.send_error(404)
            return
        
        # 根据扩展名设置Content-Type
        ext = os.path.splitext(local_path)[1].lower()
        ctype = {
            '.html': 'text/html; charset=utf-8',
            '.css': 'text/css', '.js': 'application/javascript',
            '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
            '.png': 'image/png', '.svg': 'image/svg+xml',
            '.webp': 'image/webp', '.gif': 'image/gif',
            '.mp4': 'video/mp4', '.webm': 'video/webm',
            '.woff': 'font/woff', '.woff2': 'font/woff2',
            '.json': 'application/json',
        }.get(ext, 'application/octet-stream')
        
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'public, max-age=31536000')
        self.end_headers()
        self.wfile.write(data)
    
    def find_file(self, path):
        """查找文件：先精确匹配，再路径变体，最后.html后缀"""
        path = path.lstrip('/')
        
        # 精确匹配
        if path in FILE_CACHE:
            return FILE_CACHE[path]
        if path.lower() in FILE_CACHE:
            return FILE_CACHE[path.lower()]
        
        # 去掉/添加 VI/ 前缀
        for v in [
            path.replace('VI/', '', 1) if path.startswith('VI/') else None,
            'VI/' + path if not path.startswith('VI/') else None,
        ]:
            if v is None: continue
            if v in FILE_CACHE: return FILE_CACHE[v]
            if v.lower() in FILE_CACHE: return FILE_CACHE[v.lower()]
        
        # 添加 .html
        for base in [path, path.replace('VI/', '', 1) if path.startswith('VI/') else None]:
            if base is None: continue
            html = base + '.html'
            if html in FILE_CACHE: return FILE_CACHE[html]
            if 'VI/' + html in FILE_CACHE: return FILE_CACHE['VI/' + html]
        
        return None
    
    def do_GET(self):
        path = self.path.split('?')[0]
        print(f"  [{self.command}] {path}")  # 打印每个请求
        
        # Root → VI/index.html
        if path in ('/', '/VI', '/VI/'):
            fp = os.path.join(DIR, 'VI', 'index.html')
            if os.path.exists(fp):
                return self._serve_file(fp)
        
        # _next/data redirect → .html
        if '/_next/data/' in path:
            clean = path
            for pfx in ('/VI/_next/data/', '/_next/data/'):
                if clean.startswith(pfx):
                    clean = clean[len(pfx):]
                    break
            clean = re.sub(r'\.json$', '', clean)
            parts = clean.split('/', 2)
            clean = parts[2] if len(parts) >= 3 else (clean or 'index')
            path = '/VI/' + clean
            fp = self.find_file(path)
            if not fp:
                fp = self.find_file(path + '.html')
            if fp:
                return self._serve_file(fp)
        
        # 文件查找
        fp = self.find_file(path)
        if fp:
            return self._serve_file(fp)
        
        # HTML fallback
        if not os.path.splitext(path)[1]:
            fp = self.find_file(path + '.html')
            if fp:
                return self._serve_file(fp)
        
        self.send_error(404)

def main():
    print(f'\nGTA6 Mirror v2 — {LOCALE.upper()}')
    print(f'  Local:  http://localhost:{PORT}')
    print(f'  Offline-ready: all resources served from archive/')
    print(f'  ({len(FILE_CACHE)//2} files indexed)')
    print()
    socketserver.TCPServer.allow_reuse_address = True
    try:
        with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
            print(f'  Server ready on port {PORT}')
            httpd.serve_forever()
    except OSError as e:
        print(f'  ERROR: {e}')
        print(f'  Port {PORT} may be in use. Try another port.')
        sys.exit(1)

if __name__ == '__main__':
    main()
