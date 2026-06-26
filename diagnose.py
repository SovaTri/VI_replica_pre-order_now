"""诊断脚本：检查404、注入是否破坏页面"""
import re, os, subprocess

with open('archive/en/VI/index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# 1. 检查JS chunk缺失
print("=== JS Chunks 状态 ===")
js_refs = set()
for m in re.finditer(r'src=["\']([^"\']+\.js)["\']', html):
    js_refs.add(m.group(1))
for m in re.finditer(r'href=["\']([^"\']+\.js)["\']', html):
    js_refs.add(m.group(1))
for m in re.finditer(r'/_next/static/chunks/([^"\'\s]+\.js)', html):
    js_refs.add('/VI/_next/static/chunks/' + m.group(1))

print(f'HTML中引用的JS: {len(js_refs)}')
missing = []
for ref in sorted(js_refs):
    # 转本地路径
    local = 'archive/en/' + ref.replace('/VI/', 'VI/', 1) if ref.startswith('/VI/') else 'archive/en/VI/' + ref.lstrip('/')
    # 试多个变体
    candidates = [
        local,
        'archive/en/VI/_next/static/chunks/' + os.path.basename(ref),
        'archive/en/_next/static/chunks/' + os.path.basename(ref),
    ]
    found = any(os.path.exists(c) and os.path.isfile(c) for c in candidates)
    if not found:
        missing.append(ref)

if missing:
    print(f'MISSING: {len(missing)}')
    for m in missing[:10]:
        print(f'  {m}')
else:
    print('全部JS存在 ✅')

# 2. 检查CSS缺失
print("\n=== CSS 状态 ===")
css_refs = set()
for m in re.finditer(r'href=["\']([^"\']+\.css)["\']', html):
    css_refs.add(m.group(1))
print(f'HTML中引用的CSS: {len(css_refs)}')
missing_css = []
for ref in sorted(css_refs):
    local = 'archive/en/' + ref.replace('/VI/', 'VI/', 1) if ref.startswith('/VI/') else 'archive/en/VI/' + ref.lstrip('/')
    candidates = [
        local,
        'archive/en/VI/_next/static/chunks/' + os.path.basename(ref),
        'archive/en/VI/_next/static/css/' + os.path.basename(ref),
    ]
    found = any(os.path.exists(c) and os.path.isfile(c) for c in candidates)
    if not found:
        missing_css.append(ref)

if missing_css:
    print(f'MISSING: {len(missing_css)}')
    for m in missing_css[:10]:
        print(f'  {m}')
else:
    print('全部CSS存在 ✅')

# 3. 检查注入脚本是否破坏HTML
print("\n=== HTML 完整性 ===")
print(f'HTML大小: {len(html)} bytes')
print(f'含 __next_f: {"self.__next_f" in html}')
print(f'含 turbopack: {"turbopack" in html}')
print(f'含 </body>: {"</body>" in html}')
print(f'含 </html>: {"</html>" in html}')

# 4. 测试无注入版本
print("\n=== 模拟原始HTML请求（无注入）===")
r = subprocess.run(['curl', '-s', '-D', '-', '--max-time', '10',
                   'http://localhost:8000/'],
                   capture_output=True, text=True, timeout=15)
# 只看响应头
for line in r.stdout.split('\n')[:20]:
    if line.strip():
        print(f'  {line}')
# 检查是否包含注入代码
if 'removeLoader' in r.stdout:
    print('  含注入JS ✅')
else:
    print('  无注入JS ❌')
if '._2qmne33' in r.stdout:
    print('  含遮罩引用 ✅')

# 5. 检查是否有404响应
print("\n=== 关键资源请求测试 ===")
test_paths = [
    '/VI/_next/static/chunks/turbopack-1680mu6ijd547.js',
    '/VI/_next/static/chunks/17smzm5t2~2li.js',
    '/VI/_next/static/chunks/0mn2p-5wa3wh-.js',
]
for p in test_paths:
    r = subprocess.run(['curl', '-s', '-o', 'nul', '-w', '%{http_code}',
                       '--max-time', '10', f'http://localhost:8000{p}'],
                       capture_output=True, text=True, timeout=15)
    print(f'  [{r.stdout}] {os.path.basename(p)}')
