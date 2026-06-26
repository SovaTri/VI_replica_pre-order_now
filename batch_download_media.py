"""批量下载缺失的媒体文件"""
import os, re, subprocess

DIRECTORY = 'archive/en'
CDN_HOST = 'https://www.rockstargames.com'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'

# 1. 收集所有JS中引用的媒体文件名
media_refs = set()
for scan_dir in ['archive/en/VI/_next/static/chunks', 'archive/en/VI/_next/static/css']:
    if not os.path.exists(scan_dir):
        continue
    for fname in os.listdir(scan_dir):
        fpath = os.path.join(scan_dir, fname)
        if not fname.lower().endswith(('.js', '.css')):
            continue
        try:
            with open(fpath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
        except:
            continue
        for m in re.finditer(r'_next/static/media/([a-zA-Z0-9_\-\.]+)', content):
            media_refs.add(m.group(1))

print(f'Media refs from JS/CSS: {len(media_refs)}')

# 2. 检查本地缺失
media_dir = os.path.join(DIRECTORY, 'VI', '_next', 'static', 'media')
existing = set(f.lower() for f in os.listdir(media_dir)) if os.path.exists(media_dir) else set()

missing = []
for ref in media_refs:
    if ref.lower() not in existing:
        missing.append(ref)

print(f'Missing: {len(missing)}')

# 3. 批量下载
downloaded = 0
for i, ref in enumerate(missing):
    local_path = os.path.join(media_dir, ref)
    url = f'{CDN_HOST}/VI/_next/static/media/{ref}'
    
    r = subprocess.run(
        ['curl', '-L', '-s', '-k', '--connect-timeout', '8', '--max-time', '60',
         '-A', UA, url, '-o', local_path],
        capture_output=True, text=True, timeout=65)
    
    if r.returncode == 0 and os.path.exists(local_path):
        sz = os.path.getsize(local_path)
        if sz > 100:
            downloaded += 1
            if downloaded <= 20 or downloaded % 20 == 0:
                print(f'  [{downloaded}] {ref} ({sz} bytes)')
        else:
            os.remove(local_path)
    else:
        if os.path.exists(local_path):
            os.remove(local_path)
    
    if (i + 1) % 50 == 0:
        print(f'  Progress: {i+1}/{len(missing)} downloaded={downloaded}')

print(f'\nDownloaded: {downloaded}/{len(missing)}')
