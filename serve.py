"""
GTA6 官网本地镜像服务器 — 融合全部 9 种已验证错误修复
用法:
    python serve.py en    → http://localhost:8000 (英文版)
    python serve.py zh    → http://localhost:8001 (中文版)
"""
import http.server
import socketserver
import os
import sys
import re
import json
import urllib.parse
import subprocess
import threading

# ============ 配置 ============
LOCALE = sys.argv[1] if len(sys.argv) > 1 else 'en'
PORT = 8080 if LOCALE == 'en' else 8081
DIRECTORY = f'archive/{LOCALE}'
RESOURCE_DIRS = [DIRECTORY]

# CDN hosts for remote fallback
CDN_HOSTS = [
    "https://www.rockstargames.com",
    "https://media-rockstargames-com.akamaized.net",
    "https://videos.rockstargames.com",
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

# ============ 全路径缓存（解决性能问题）============
PATH_CACHE = {}       # rel_path → abs_path 精确映射
IMAGE_CACHE = {}      # filename → abs_path 模糊匹配

def build_all_caches():
    """启动时一次性遍历所有文件，建立两级缓存"""
    file_count = 0
    for base_dir in RESOURCE_DIRS:
        if not os.path.exists(base_dir):
            continue
        base_dir_abs = os.path.abspath(base_dir).replace('\\', '/')
        for root, dirs, files in os.walk(base_dir):
            for f in files:
                fp = os.path.join(root, f).replace('\\', '/')
                # 全路径缓存: 去掉 base_dir 前缀的相对路径
                rel = fp
                for bd in RESOURCE_DIRS:
                    bd_abs = os.path.abspath(bd).replace('\\', '/')
                    if rel.startswith(bd_abs + '/'):
                        rel = rel[len(bd_abs)+1:]
                        break
                PATH_CACHE[rel] = fp
                PATH_CACHE[rel.lower()] = fp  # 大小写不敏感
                
                # 文件名缓存（图片/媒体/字体）
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif',
                                        '.mp4', '.webm', '.woff', '.woff2', '.json', '.js', '.css')):
                    IMAGE_CACHE[f.lower()] = fp
                file_count += 1
    print(f"[cache] {file_count} files indexed ({len(PATH_CACHE)} path entries)")


# ============ 注入修复脚本（诊断版——带可见面板）============
INJECTED_FIXES = r"""
<style>
._2qmne33 { opacity: 0 !important; pointer-events: none !important; }
/* 诊断面板 */
#gta6-diag {
    position: fixed; bottom: 10px; right: 10px; z-index: 999999;
    background: rgba(0,0,0,0.85); color: #0f0; font: 11px monospace;
    padding: 10px 14px; border-radius: 6px; max-width: 420px;
    border: 1px solid #333; pointer-events: auto;
}
#gta6-diag .err { color: #f44; }
#gta6-diag .warn { color: #fa0; }
#gta6-diag .ok { color: #0f0; }
#gta6-diag button { 
    margin-top: 6px; padding: 4px 10px; font: 10px monospace;
    background: #333; color: #fff; border: 1px solid #555; cursor: pointer;
}
</style>
<div id="gta6-diag">
    <div id="gta6-diag-content">Initializing...</div>
    <button onclick="document.getElementById('gta6-diag').remove()">Close</button>
</div>
<script>
(function(){
    'use strict';
    var diag = document.getElementById('gta6-diag-content');
    var lines = [];
    function log(msg, cls) { lines.push('<span class=\"'+(cls||'')+'\">'+msg+'</span>'); diag.innerHTML = lines.join('<br>'); }
    
    log('=== GTA6 Mirror Diag ===', '');
    log('URL: ' + location.href, '');
    log('Time: ' + new Date().toLocaleTimeString(), '');
    
    // Check key elements after hydration
    function checkState() {
        var mask = document.querySelector('._2qmne33');
        var poster = document.querySelector('[class*=\"poster\"]');
        var shards = document.querySelectorAll('[class*=\"shard\"], [src*=\"shard\"]');
        var imgs = document.querySelectorAll('img');
        var lazyImgs = document.querySelectorAll('img[loading=\"lazy\"]');
        
        log('--- State ---', '');
        log('._2qmne33 mask: ' + (mask ? 'EXISTS' : 'GONE'), mask ? 'warn' : 'ok');
        if (mask) {
            var style = window.getComputedStyle(mask);
            log('  opacity: ' + style.opacity + '  pointerEvents: ' + style.pointerEvents, '');
            log('  data-loading: ' + mask.getAttribute('data-loading'), '');
        }
        log('Poster element: ' + (poster ? 'YES' : 'NO'), poster ? 'ok' : 'err');
        log('Shard elements: ' + shards.length, shards.length > 0 ? 'ok' : 'err');
        log('Total <img>: ' + imgs.length, '');
        log('Lazy <img>: ' + lazyImgs.length, lazyImgs.length > 0 ? 'warn' : 'ok');
        
        // Check for React errors
        var errDiv = document.querySelector('[class*=\"error\"], [class*=\"Error\"]');
        if (errDiv) log('React error element FOUND!', 'err');
    }
    
    // Check at multiple intervals
    setTimeout(function(){ log('--- 1s ---', ''); checkState(); }, 1000);
    setTimeout(function(){ log('--- 3s ---', ''); checkState(); }, 3000);
    setTimeout(function(){ log('--- 6s ---', ''); checkState(); }, 6000);
    setTimeout(function(){ 
        log('--- 10s ---', ''); 
        checkState();
        log('FINAL: React hydrated=' + (!!document.querySelector('._2qmne33') ? 'mask still present (may block)' : 'mask gone'), '');
    }, 10000);
    
    /* === 实时截获：所有新img立即设为eager（MutationObserver）=== */
    var imgObserver = new MutationObserver(function(mutations) {
        mutations.forEach(function(mutation) {
            mutation.addedNodes.forEach(function(node) {
                if (node.nodeType === 1) {
                    if (node.tagName === 'IMG' && node.loading === 'lazy') {
                        node.loading = 'eager';
                    }
                    if (node.querySelectorAll) {
                        node.querySelectorAll('img[loading="lazy"]').forEach(function(img) {
                            img.loading = 'eager';
                        });
                    }
                }
            });
            // Also check changed attributes
            if (mutation.type === 'attributes' && mutation.target.tagName === 'IMG' && 
                mutation.target.loading === 'lazy') {
                mutation.target.loading = 'eager';
            }
        });
    });
    imgObserver.observe(document.documentElement, { 
        childList: true, subtree: true, attributes: true, attributeFilter: ['loading'] 
    });
    
    /* 兜底：定时扫描（处理observer建立前已存在的元素）*/
    function sweepLazy() {
        document.querySelectorAll('img[loading="lazy"]').forEach(function(img) {
            img.loading = 'eager';
        });
    }
    setTimeout(sweepLazy, 10);
    setTimeout(sweepLazy, 500);
    setTimeout(sweepLazy, 2000);
    
    /* === 链接点击拦截 === */
    document.addEventListener('click', function(e) {
        var a = e.target.closest('a');
        if (!a) return;
        var href = a.getAttribute('href');
        if (!href) return;
        if (href.indexOf('rockstargames.com/VI') !== -1 || 
            href.indexOf('/VI/') === 0 || href.indexOf('/VI') === 0) {
            if (href.indexOf('socialclub') !== -1) return;
            if (href.indexOf('store.') !== -1) return;
            if (href.indexOf('youtube') !== -1) return;
            var target = href.replace(/^https?:\/\/www\.rockstargames\.com/g, '');
            if (!target.startsWith('/')) target = '/' + target;
            e.preventDefault();
            window.location.href = target;
        }
    }, true);
    
    /* === 抑制 hydration 警告 === */
    var origError = console.error;
    console.error = function() {
        var msg = arguments[0];
        if (typeof msg === 'string') {
            if (msg.indexOf('Hydration') !== -1 || msg.indexOf('418') !== -1 || msg.indexOf('423') !== -1) return;
        }
        origError.apply(console, arguments);
    };
})();
</script>
""".replace('{locale}', LOCALE)


# ============ HTTP Handler ============
class Handler(http.server.SimpleHTTPRequestHandler):
    
    def log_message(self, format, *args):
        """简化日志：只打印路径"""
        pass  # 生产模式静默；调试时取消注释下面一行：
        # sys.stderr.write(f"  {args[0]}\n")
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)
    
    # ==================== 文件查找 ====================
    
    def find_local_file(self, path):
        """
        [Error 7 修复] 多路径变体搜索 — 优先使用 PATH_CACHE 秒查
        """
        path = path.lstrip('/')
        
        # 1. 精确缓存查找
        if path in PATH_CACHE:
            return PATH_CACHE[path]
        if path.lower() in PATH_CACHE:
            return PATH_CACHE[path.lower()]
        
        # 2. 路径变体（去掉/添加 VI/ 前缀）
        variations = [
            path.replace('VI/', '', 1) if path.startswith('VI/') else None,
            'VI/' + path if not path.startswith('VI/') else None,
        ]
        for v in variations:
            if v is None: continue
            if v in PATH_CACHE: return PATH_CACHE[v]
            if v.lower() in PATH_CACHE: return PATH_CACHE[v.lower()]
        
        # 3. 文件名模糊查找
        filename = os.path.basename(path).lower()
        if filename in IMAGE_CACHE:
            return IMAGE_CACHE[filename]
        
        return None
    
    # ==================== 文件服务 ====================
    
    def _serve_file(self, local_path):
        """服务静态文件（自动检测Content-Type）"""
        original_directory = self.directory
        for base_dir in RESOURCE_DIRS:
            try:
                rel_path = os.path.relpath(local_path, base_dir).replace('\\', '/')
                if not rel_path.startswith('..'):
                    self.directory = base_dir
                    self.path = '/' + rel_path
                    try:
                        super().do_GET()
                        return True
                    finally:
                        self.directory = original_directory
            except ValueError:
                continue
        return False
    
    def _serve_patched_html(self, local_path):
        """服务HTML文件：注入修复脚本 + 路径重写 + 剥离React Hydration"""
        # 确保使用绝对路径
        if not os.path.isabs(local_path):
            local_path = os.path.abspath(local_path)
        
        try:
            with open(local_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            print(f"ERROR reading {local_path}: {e}")
            self.send_error(500)
            return
        
        print(f"  [SERVE] {local_path} ({len(content)} bytes), __next_f present: {'self.__next_f' in content}")
        
        # === 剥离 React Hydration ===
        before = content.count('self.__next_f')
        content = content.replace('self.__next_f', 'self.__NOPE_F')
        content = content.replace('self.__next_s', 'self.__NOPE_S')
        after = content.count('self.__next_f')
        print(f"  [STRIP] __next_f: {before} → {after}")
        
        # 路径重写：绝对URL → 保留/VI/前缀的本地路径
        content = content.replace('https://www.rockstargames.com/VI/', '/VI/')
        content = content.replace('https://www.rockstargames.com/VI', '/VI')
        
        # HTML已由 preprocess_html.py 预处理（React hydration已剥离，修复已注入）
        
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(content.encode('utf-8'))))
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.end_headers()
        self.wfile.write(content.encode('utf-8'))
    
    # ==================== 远程Fallback ====================
    
    def _remote_fallback(self, path):
        """
        [Error 1/5 修复] 从CDN尝试下载缺失文件
        支持：JS, CSS, 图片, 视频, 字体, JSON
        """
        if not ('_next/' in path or 
                path.endswith(('.js', '.css', '.mp4', '.webm', '.jpg', '.jpeg',
                              '.png', '.webp', '.svg', '.json', '.woff', '.woff2'))):
            return False
        
        # 保留 VI/ 前缀（目录结构需要它）
        rel_path = path.lstrip('/')
        
        save_to = os.path.join(DIRECTORY, rel_path)
        parent = os.path.dirname(save_to)
        if parent and not os.path.exists(parent):
            os.makedirs(parent, exist_ok=True)
        
        # CDN URL 也需要 /VI/ 前缀
        cdn_path = rel_path
        if not cdn_path.startswith('VI/'):
            cdn_path = 'VI/' + cdn_path
        
        for host in CDN_HOSTS:
            url = f"{host}/{cdn_path}"
            try:
                r2 = subprocess.run(
                    ['curl', '-L', '-s', '-k', '--connect-timeout', '10', '--max-time', '120',
                     '-A', UA, url, '-o', save_to],
                    capture_output=True, text=True, timeout=130)
                if r2.returncode == 0 and os.path.exists(save_to) and os.path.getsize(save_to) > 100:
                    print(f"  [CDN] {os.path.getsize(save_to)} bytes ← {url}")
                    # 加入缓存
                    IMAGE_CACHE[os.path.basename(save_to).lower()] = save_to.replace('\\', '/')
                    if self._serve_file(save_to):
                        return True
                else:
                    # 清理失败文件
                    if os.path.exists(save_to):
                        try:
                            os.remove(save_to)
                        except:
                            pass
            except Exception:
                continue
        
        return False
    
    # ==================== 主路由 ====================
    
    def do_GET(self):
        raw_path = self.path
        path = urllib.parse.unquote(raw_path.split('?')[0])
        
        # 根路径处理
        if path in ('/', '', '/VI', '/VI/'):
            index_path = None
            for candidate in ['VI/index.html', 'index.html']:
                fp = os.path.join(DIRECTORY, candidate)
                if not os.path.isabs(fp):
                    fp = os.path.abspath(fp)
                if os.path.exists(fp):
                    index_path = fp
                    break
            if index_path:
                print(f"  [SERVE] root → {index_path}")
                self._serve_patched_html(index_path)
                return
            self.send_error(404)
            return
        if path in ('/_next/image', '/VI/_next/image'):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_path).query)
            url_val = qs.get('url', [None])[0]
            if url_val:
                img = urllib.parse.unquote(url_val)
                # 去掉 /VI/ 或 / 前缀
                for pfx in ('/VI/', '/'):
                    if img.startswith(pfx):
                        img = img[len(pfx):]
                        break
                self.path = '/' + img
                return self.do_GET()
            self.send_error(400)
            return
        
        # === [Error 2 修复] /_next/data/... → .html 路由转换 ===
        if path.startswith('/_next/data/') or path.startswith('/VI/_next/data/'):
            clean = path
            for pfx in ('/VI/_next/data/', '/_next/data/'):
                if clean.startswith(pfx):
                    clean = clean[len(pfx):]
                    break
            clean = re.sub(r'\.json$', '', clean)
            # 格式: /_next/data/{buildId}/{locale}/VI/{page}.json
            parts = clean.split('/', 2)
            if len(parts) >= 3:
                clean = parts[2]  # 去掉 buildId + locale
            elif len(parts) >= 1:
                clean = parts[-1]
            html_path = '/' + clean + '.html'
            self.path = html_path
            return self.do_GET()
        
        # === [Error 8 修复] 根路径处理 ===
        if path in ('/', '', '/VI', '/VI/'):
            index_path = None
            for candidate in ['VI/index.html', 'index.html']:
                fp = os.path.join(DIRECTORY, candidate)
                if os.path.exists(fp):
                    index_path = fp
                    break
            if index_path:
                self._serve_patched_html(index_path)
                return
            self.send_error(404)
            return
        
        # === [Error 2 修复] 无后缀路由自动补 .html ===
        local_path = self.find_local_file(path)
        if not local_path and not os.path.splitext(path)[1]:
            # 尝试加 .html
            local_path = self.find_local_file(path + '.html')
        
        if local_path:
            if local_path.endswith('.html'):
                self._serve_patched_html(local_path)
                return
            if self._serve_file(local_path):
                return
        
        # === [Error 5 修复] 远程CDN fallback ===
        if self._remote_fallback(path):
            return
        
        # favicon.ico 静默处理
        if path == '/favicon.ico':
            self.send_response(204)
            self.end_headers()
            return
        
        # 404
        self.send_error(404)


# ============ 多线程 HTTP 服务器（解决并发卡顿）============

class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    """多线程 TCP 服务器，每个请求一个线程"""
    allow_reuse_address = True
    daemon_threads = True
    
    def server_bind(self):
        import socket
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.bind(self.server_address)



# ============ 启动 ============

def main():
    if not os.path.exists(DIRECTORY):
        print(f"ERROR: '{DIRECTORY}' not found. Run download.py first.")
        sys.exit(1)
    
    print(f"\n{'='*60}")
    print(f"  GTA6 Mirror Server — {LOCALE.upper()} ({'English' if LOCALE == 'en' else 'Chinese'})")
    print(f"  http://localhost:{PORT}")
    print(f"  Multi-threaded — handles concurrent requests")
    print(f"{'='*60}")
    
    print("Building file cache...")
    build_all_caches()
    
    with ThreadedTCPServer(("0.0.0.0", PORT), Handler) as httpd:
        print(f"\n  Server ready: http://localhost:{PORT}")
        print(f"  Press Ctrl+C to stop\n")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")
            httpd.server_close()


if __name__ == '__main__':
    main()
