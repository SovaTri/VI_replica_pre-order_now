"""分析当前网站HTML中的所有路由和链接"""
import re
import os

base = 'archive/en/VI'
html_path = os.path.join(base, 'index.html')

if not os.path.exists(html_path):
    print("HTML not found!")
    exit(1)

with open(html_path, 'r', encoding='utf-8') as f:
    html = f.read()

print(f"HTML size: {len(html)} bytes\n")

# 1. 所有 /VI/* 路径
print("=" * 60)
print("所有 /VI/* 引用路径:")
print("=" * 60)
paths = set()
for m in re.finditer(r'["\'](/VI/[^"\'\s?#]+)', html):
    p = m.group(1)
    # 过滤掉资源路径
    if '/_next/' not in p and '/image' not in p:
        paths.add(p)
for p in sorted(paths):
    print(f"  {p}")

# 2. 所有 <a> 标签
print(f"\n{'='*60}")
print("所有 <a> 标签链接:")
print("=" * 60)
links = set()
for m in re.finditer(r'<a[^>]*href=["\']([^"\']+)["\']', html, re.IGNORECASE):
    h = m.group(1)
    if h.startswith('/VI/') or 'rockstargames.com/VI' in h:
        links.add(h)
for l in sorted(links):
    print(f"  {l}")

# 3. RSC payload 中的路由
print(f"\n{'='*60}")
print("RSC payload 中的路由信息:")
print("=" * 60)
# 查找 Template/Page 引用
for m in re.finditer(r'["\'](?:template|page|href|path)["\']\s*:\s*["\']([^"\']+)["\']', html):
    v = m.group(1)
    if '/VI' in v or v.startswith('/'):
        print(f"  {v}")

# 4. 查找 __NEXT_DATA__ 或 buildId
print(f"\n{'='*60}")
print("构建信息:")
print("=" * 60)
for m in re.finditer(r'buildId["\']?\s*[:=]\s*["\']([^"\']+)["\']', html):
    print(f"  buildId: {m.group(1)}")

# 5. 查找 turbopack chunk
for m in re.finditer(r'turbopack[^"\']+', html):
    print(f"  turbopack: {m.group(0)}")

# 6. self.__next_f 的第一个chunk（包含路由配置）
print(f"\n{'='*60}")
print("self.__next_f 路由chunks (截取前200字符):")
print("=" * 60)
count = 0
for m in re.finditer(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html):
    chunk = m.group(1)
    if '/VI' in chunk or 'page' in chunk.lower() or 'route' in chunk.lower():
        count += 1
        if count <= 10:
            # 提取JSON字符串中的路由相关内容
            for mm in re.finditer(r'["\']([^"\']*/VI[^"\']*)["\']', chunk):
                print(f"  {mm.group(1)}")
