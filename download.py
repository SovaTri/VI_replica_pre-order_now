"""
GTA6 官网完整资源下载脚本
支持英文版(en-US)和中文版(zh-CN)双版本下载
深度扫描JS/CSS中的隐藏资源引用，迭代下载直到完整
"""
import os
import re
import sys
import json
import hashlib
import subprocess
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

# ============ 配置 ============
BASE_URL = "https://www.rockstargames.com"
SITE_PATH = "/VI"
FULL_URL = f"{BASE_URL}{SITE_PATH}"

# 子页面列表（2026年6月新版 Turbopack — 仅3个页面）
SUB_PAGES = [
    "only-in-leonida",  # People & Places
    "media",             # Downloads/Media
]

# User-Agent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

# CDN hosts for fallback
CDN_HOSTS = [
    "https://www.rockstargames.com",
    "https://media-rockstargames-com.akamaized.net",
    "https://videos.rockstargames.com",
]

# ============ 工具函数 ============

def curl_fetch(url, headers=None, output_path=None):
    """使用 curl 下载文件"""
    cmd = ['curl', '-L', '-s', '-k', '--connect-timeout', '15', '--max-time', '120',
           '-A', UA]
    if headers:
        for k, v in headers.items():
            cmd += ['-H', f'{k}: {v}']
    cmd.append(url)
    
    if output_path:
        # 确保输出路径不含尾部反斜杠
        output_path = output_path.rstrip('\\/')
        parent_dir = os.path.dirname(output_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        
        cmd += ['-o', output_path]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=130)
            if result.returncode == 0 and os.path.exists(output_path):
                sz = os.path.getsize(output_path)
                if sz > 100:
                    return True, sz
                else:
                    # 文件太小，删除
                    os.remove(output_path)
                    return False, 0
        except Exception:
            pass
        
        # 清理失败/空文件（关键修复：不残留空文件或目录）
        if os.path.exists(output_path):
            try:
                if os.path.isfile(output_path):
                    os.remove(output_path)
                elif os.path.isdir(output_path):
                    import shutil
                    shutil.rmtree(output_path)
            except:
                pass
        return False, 0
    else:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=130)
            if result.returncode == 0:
                return True, result.stdout
        except Exception:
            pass
        return False, ""


def sanitize_path(path):
    """清理路径中的非法字符"""
    # 去掉尾部反斜杠（JSON转义残留）
    path = path.rstrip('\\/')
    # 去掉首尾空白
    path = path.strip()
    # 把连续的多个斜杠替换为单个
    while '//' in path:
        path = path.replace('//', '/')
    # 确保不包含 \0 等非法字符
    path = path.replace('\0', '')
    return path


def url_to_local_path(url, base_dir):
    """将资源URL转换为本地存储路径，保持目录结构
    
    /VI/_next/static/chunks/xxx.js  →  archive/xx/VI/_next/static/chunks/xxx.js
    /VI/_next/static/media/xxx.jpg  →  archive/xx/VI/_next/static/media/xxx.jpg
    """
    parsed = urllib.parse.urlparse(url)
    path = urllib.parse.unquote(parsed.path)
    
    if path.startswith('/'):
        path = path[1:]
    
    # 如果是带查询参数的URL（如 /_next/image?url=...），只用路径部分
    if not path or path == '_next/image':
        return None
    
    path = sanitize_path(path)
    return os.path.join(base_dir, path)


def extract_urls_from_html(html_content):
    """从HTML中提取所有资源URL"""
    urls = set()
    
    # 1. <link> href
    for m in re.finditer(r'<link[^>]+href=["\']([^"\']+)["\']', html_content):
        urls.add(m.group(1))
    
    # 2. <script> src
    for m in re.finditer(r'<script[^>]+src=["\']([^"\']+)["\']', html_content):
        urls.add(m.group(1))
    
    # 3. <img> src + srcset
    for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', html_content):
        urls.add(m.group(1))
    for m in re.finditer(r'<img[^>]+srcSet=["\']([^"\']+)["\']', html_content):
        for part in m.group(1).split(','):
            u = part.strip().split()[0] if part.strip() else ''
            if u:
                urls.add(u)
    
    # 4. <source> src + srcset
    for m in re.finditer(r'<source[^>]+src=["\']([^"\']+)["\']', html_content):
        urls.add(m.group(1))
    for m in re.finditer(r'<source[^>]+srcSet=["\']([^"\']+)["\']', html_content):
        for part in m.group(1).split(','):
            u = part.strip().split()[0] if part.strip() else ''
            if u:
                urls.add(u)
    
    # 5. <video> src + poster
    for m in re.finditer(r'<video[^>]+src=["\']([^"\']+)["\']', html_content):
        urls.add(m.group(1))
    for m in re.finditer(r'<video[^>]+poster=["\']([^"\']+)["\']', html_content):
        urls.add(m.group(1))
    
    # 6. <meta> content (og:image etc)
    for m in re.finditer(r'<meta[^>]+content=["\'](https?://[^"\']+)["\']', html_content):
        urls.add(m.group(1))
    
    # 7. <link rel="preload"> 等
    for m in re.finditer(r'<(?:link|script)[^>]+(?:href|src)=["\']([^"\']+)["\']', html_content, re.IGNORECASE):
        urls.add(m.group(1))
    
    # 8. self.__next_f.push 内嵌的JSON中的资源引用
    for m in re.finditer(r'self\.__next_f\.push\(\[.*?\]\)', html_content, re.DOTALL):
        chunk = m.group(0)
        for mm in re.finditer(r'"_next/static/(?:media|chunks)/([^"\']+)"', chunk):
            full_path = f"{SITE_PATH}/_next/static/media/{mm.group(1)}"
            urls.add(full_path)
            full_path2 = f"{SITE_PATH}/_next/static/chunks/{mm.group(1)}"
            urls.add(full_path2)
    
    # 9. 直接的 /VI/_next/static/ 路径引用（排除尾部反斜杠）
    for m in re.finditer(r'["\'](/VI/_next/static/[^"\']+?)["\']', html_content):
        path = m.group(1).rstrip('\\/')
        urls.add(path)
    
    # 10. JSON 中的 media 引用
    for m in re.finditer(r'"src"\s*:\s*"(/VI/_next/static/media/[^"]+?)"', html_content):
        path = m.group(1).rstrip('\\/')
        urls.add(path)
    
    return urls


def extract_urls_from_js(content):
    """从JS文件中提取资源引用"""
    urls = set()
    
    # _next/static/media/xxx (排除尾部反斜杠和引号转义)
    for m in re.finditer(r'_next/static/media/([a-zA-Z0-9_\-\.%]+)', content):
        name = m.group(1).rstrip('\\/')
        urls.add(f"{SITE_PATH}/_next/static/media/{name}")
    
    # _next/static/chunks/xxx
    for m in re.finditer(r'_next/static/chunks/([a-zA-Z0-9_\-\.%]+)', content):
        name = m.group(1).rstrip('\\/')
        urls.add(f"{SITE_PATH}/_next/static/chunks/{name}")
    
    # 绝对 CDN URL
    for m in re.finditer(r'https?://[^"\'\\\s]+/_next/static/(?:media|chunks)/([a-zA-Z0-9_\-\.%]+)', content):
        urls.add(m.group(0))
    
    # 相对路径 /VI/_next/... (更精确的匹配，排除尾部转义)
    for m in re.finditer(r'["\']\s*/?(/VI/_next/static/[a-zA-Z0-9_\-\./%]+?)\s*["\']', content):
        path = m.group(1).rstrip('\\/')
        urls.add(path)
    
    return urls


def extract_urls_from_css(content):
    """从CSS文件中提取资源引用"""
    urls = set()
    
    # url() 引用
    for m in re.finditer(r'url\(["\']?([^"\'\)]+)["\']?\)', content):
        u = m.group(1)
        if not u.startswith('data:'):
            if u.startswith('/'):
                urls.add(u)
            elif '_next/' in u:
                urls.add(f"{SITE_PATH}/{u}")
    
    # @font-face src
    for m in re.finditer(r'src:\s*url\(["\']?([^"\'\)]+)["\']?\)', content):
        u = m.group(1)
        if not u.startswith('data:') and u.startswith('/'):
            urls.add(u)
    
    return urls


def normalize_url(url):
    """标准化URL：补全相对路径、去重查询参数"""
    if not url:
        return None
    
    # 去掉 fragment
    url = url.split('#')[0]
    
    # 补全相对路径
    if url.startswith('//'):
        url = 'https:' + url
    elif url.startswith('/'):
        url = BASE_URL + url
    elif not url.startswith('http'):
        url = f"{FULL_URL}/{url}"
    
    # 只保留 rockstargames 域名的资源
    if 'rockstargames.com' not in url and 'akamaized.net' not in url:
        # 也允许第三方CDN（字体等）
        if not any(d in url for d in ['google', 'cookielaw', 'sentry', 'googletagmanager']):
            return None
    
    return url


def should_download(url):
    """判断是否应该下载此URL"""
    if not url:
        return False
    
    parsed = urllib.parse.urlparse(url)
    path = parsed.path.lower()
    
    # 排除的扩展名
    skip_ext = ['.php', '.asp', '.xml', '.ico']
    if any(path.endswith(ext) for ext in skip_ext):
        # 但 favicon.ico 等小图标也跳过
        if path.endswith('.ico'):
            return False
    
    # 排除的URL模式
    skip_patterns = ['google', 'googletagmanager', 'sentry.io', 'cookielaw']
    if any(p in url.lower() for p in skip_patterns):
        return False
    
    return True


def download_file(url, base_dir, headers=None):
    """下载单个文件到本地"""
    local_path = url_to_local_path(url, base_dir)
    if not local_path:
        return None
    
    # 确保路径不含非法字符
    local_path = sanitize_path(local_path)
    
    # 跳过已存在的文件
    if os.path.exists(local_path) and os.path.getsize(local_path) > 100:
        return local_path
    
    success, size = curl_fetch(url, headers=headers, output_path=local_path)
    if success:
        return local_path
    # 清理可能产生的空文件
    if os.path.exists(local_path):
        try:
            if os.path.getsize(local_path) < 100:
                os.remove(local_path)
        except:
            pass
    return None


# ============ 主流程 ============

def download_site(locale, base_dir):
    """下载指定语言的完整站点
    
    Args:
        locale: 'en-US' 或 'zh-CN'
        base_dir: 'archive/en' 或 'archive/zh'
    """
    headers = {
        'Accept-Language': f'{locale},{locale.split("-")[0]};q=0.9',
    }
    
    print(f"\n{'='*60}")
    print(f"  下载 {locale} 版本 → {base_dir}")
    print(f"{'='*60}")
    
    # === Step 1: 下载主页面 HTML ===
    print("\n[1/6] 下载主页面 HTML...")
    os.makedirs(os.path.join(base_dir, 'VI'), exist_ok=True)
    index_path = os.path.join(base_dir, 'VI', 'index.html')
    
    success, html = curl_fetch(FULL_URL, headers=headers)
    if not success:
        print(f"  ERROR: 无法获取主页面!")
        return False
    
    # 保存原始HTML
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f"  主页面已保存 ({len(html)} 字节)")
    
    # === Step 2: 提取并下载初始资源 ===
    print("\n[2/6] 提取并下载初始资源...")
    initial_urls = extract_urls_from_html(html)
    
    # 过滤和标准化
    download_list = set()
    for url in initial_urls:
        url = normalize_url(url)
        if url and should_download(url):
            download_list.add(url)
    
    print(f"  从HTML中提取到 {len(initial_urls)} 个URL，过滤后 {len(download_list)} 个")
    
    # 多线程下载
    downloaded = set()
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {executor.submit(download_file, url, base_dir, headers): url for url in download_list}
        for i, future in enumerate(as_completed(futures)):
            url = futures[future]
            try:
                result = future.result()
                if result:
                    downloaded.add(result)
            except Exception as e:
                pass
            if (i + 1) % 20 == 0:
                print(f"  下载进度: {i+1}/{len(download_list)}")
    
    print(f"  成功下载 {len(downloaded)} 个文件")
    
    # === Step 3: 深度扫描已下载的JS和CSS文件 ===
    print("\n[3/6] 深度扫描 JS/CSS 中的隐藏资源引用...")
    all_discovered = set(download_list)
    iteration = 0
    
    while True:
        iteration += 1
        new_urls = set()
        
        # 扫描所有已下载的 JS 和 CSS 文件
        scan_dirs = [
            os.path.join(base_dir, 'VI', '_next', 'static', 'chunks'),
            os.path.join(base_dir, 'VI', '_next', 'static', 'css'),
            os.path.join(base_dir, 'VI', '_next', 'static', 'media'),
        ]
        
        scanned_count = 0
        for scan_dir in scan_dirs:
            if not os.path.exists(scan_dir):
                continue
            for root, dirs, files in os.walk(scan_dir):
                for fname in files:
                    fpath = os.path.join(root, fname)
                    ext = fname.lower()
                    
                    try:
                        with open(fpath, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                    except:
                        continue
                    
                    scanned_count += 1
                    
                    if ext.endswith('.js'):
                        urls = extract_urls_from_js(content)
                    elif ext.endswith('.css'):
                        urls = extract_urls_from_css(content)
                    else:
                        continue
                    
                    for url in urls:
                        url = normalize_url(url)
                        if url and should_download(url) and url not in all_discovered:
                            new_urls.add(url)
        
        print(f"  第{iteration}轮扫描: 检查了 {scanned_count} 个文件, 发现 {len(new_urls)} 个新资源")
        
        if not new_urls:
            print(f"  → 扫描完成，无新资源")
            break
        
        # 下载新发现的资源
        new_downloaded = 0
        with ThreadPoolExecutor(max_workers=8) as executor:
            futures = {executor.submit(download_file, url, base_dir, headers): url for url in new_urls}
            for future in as_completed(futures):
                try:
                    result = future.result()
                    if result:
                        new_downloaded += 1
                except:
                    pass
        
        print(f"  → 下载了 {new_downloaded} 个新文件")
        all_discovered.update(new_urls)
        
        if iteration >= 5:
            print(f"  → 达到最大迭代次数，停止扫描")
            break
    
    # === Step 4: 下载子页面 ===
    print(f"\n[4/6] 下载 {len(SUB_PAGES)} 个子页面...")
    for sub in SUB_PAGES:
        sub_url = f"{FULL_URL}/{sub}"
        sub_path = os.path.join(base_dir, 'VI', f'{sub}.html')
        
        if os.path.exists(sub_path) and os.path.getsize(sub_path) > 500:
            print(f"  {sub}.html ✓ (已存在)")
            continue
        
        success, content = curl_fetch(sub_url, headers=headers)
        if success and len(content) > 500:
            with open(sub_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            # 从子页面HTML中提取额外资源
            sub_urls = extract_urls_from_html(content)
            for url in sub_urls:
                url = normalize_url(url)
                if url and should_download(url) and url not in all_discovered:
                    all_discovered.add(url)
                    download_file(url, base_dir, headers)
            
            print(f"  {sub}.html ✓ ({len(content)} 字节)")
        else:
            print(f"  {sub}.html ✗ (获取失败)")
    
    # === Step 5: 尝试从CDN补全媒体文件 ===
    print(f"\n[5/6] 从CDN补全媒体文件...")
    
    # 扫描所有已下载文件中的媒体引用，尝试从CDN下载
    media_dir = os.path.join(base_dir, 'VI', '_next', 'static', 'media')
    os.makedirs(media_dir, exist_ok=True)
    
    # 收集所有JS中引用的媒体文件名
    all_media_refs = set()
    for pattern_dir in [os.path.join(base_dir, 'VI', '_next', 'static', 'chunks'),
                        os.path.join(base_dir, 'VI', '_next', 'static', 'css')]:
        if not os.path.exists(pattern_dir):
            continue
        for root, dirs, files in os.walk(pattern_dir):
            for fname in files:
                fpath = os.path.join(root, fname)
                try:
                    with open(fpath, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                except:
                    continue
                for m in re.finditer(r'_next/static/media/([a-zA-Z0-9_\-\.]+)', content):
                    all_media_refs.add(m.group(1))
    
    missing_media = []
    for ref in all_media_refs:
        local = os.path.join(media_dir, ref)
        if not os.path.exists(local) or os.path.getsize(local) < 100:
            missing_media.append(ref)
    
    if missing_media:
        print(f"  发现 {len(missing_media)} 个缺失的媒体文件，尝试从CDN下载...")
        downloaded_media = 0
        for ref in missing_media:
            for cdn_host in CDN_HOSTS:
                cdn_url = f"{cdn_host}{SITE_PATH}/_next/static/media/{ref}"
                local_path = os.path.join(media_dir, ref)
                if download_file(cdn_url, base_dir, headers):
                    downloaded_media += 1
                    break
        print(f"  从CDN补全了 {downloaded_media} 个媒体文件")
    else:
        print(f"  所有媒体文件均已就位")
    
    # === Step 6: 统计 ===
    print(f"\n[6/6] 下载统计")
    total_files = 0
    total_size = 0
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            fpath = os.path.join(root, f)
            try:
                total_size += os.path.getsize(fpath)
                total_files += 1
            except:
                pass
    
    print(f"  总文件数: {total_files}")
    print(f"  总大小: {total_size / 1024 / 1024:.1f} MB")
    print(f"  保存位置: {os.path.abspath(base_dir)}")
    
    return True


def main():
    if len(sys.argv) > 1:
        locale = sys.argv[1]
    else:
        locale = 'all'
    
    if locale in ('en', 'en-US', 'all'):
        download_site('en-US', 'archive/en')
    
    if locale in ('zh', 'zh-CN', 'all'):
        download_site('zh-CN', 'archive/zh')
    
    print(f"\n{'='*60}")
    print(f"  全部下载任务完成!")
    print(f"{'='*60}")


if __name__ == '__main__':
    main()
