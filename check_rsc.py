"""检查路径替换是否破坏RSC payload"""
import re

with open('archive/en/VI/index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# 1. 原始HTML中的绝对URL
rsc_abs = set()
for m in re.finditer(r'self\.__next_f\.push\(\[.*?\]\)', html, re.DOTALL):
    chunk = m.group(0)
    for mm in re.finditer(r'https://www\.rockstargames\.com/VI/[^\s\"\\\)]{5,}', chunk):
        rsc_abs.add(mm.group(0))

print(f'Absolute rockstargames URLs in RSC: {len(rsc_abs)}')
for u in sorted(rsc_abs)[:8]:
    print(f'  {u[:130]}')

# 2. 模拟替换后的HTML
replaced = html.replace('https://www.rockstargames.com/VI/', '/')
replaced = replaced.replace('https://www.rockstargames.com/VI', '/')

# 3. 替换后检查是否有 /_next/... 路径丢失了 /VI/ 前缀
lost_vi = 0
for m in re.finditer(r'self\.__next_f\.push\(\[.*?\]\)', replaced, re.DOTALL):
    chunk = m.group(0)
    # 找 /_next/... 但前面没有 /VI 的
    for mm in re.finditer(r'(?<!/VI)(/_next/static/[a-zA-Z0-9_\-\./~]+)', chunk):
        lost_vi += 1
        if lost_vi <= 5:
            print(f'  BROKEN: {mm.group(1)[:120]}')

print(f'Paths that lost /VI/ prefix: {lost_vi}')

# 4. 检查CSS link标签 - 应该不受影响
css_links = re.findall(r'<link[^>]+href="([^"]+\.css)"[^>]*>', html)
print(f'\nCSS links in HTML: {len(css_links)}')
for c in css_links[:3]:
    print(f'  {c}')
# 验证替换后不变
css_after = re.findall(r'<link[^>]+href="([^"]+\.css)"[^>]*>', replaced)
print(f'CSS links after replacement: {len(css_after)}')

# 5. 检查JS script标签
js_links = re.findall(r'<script[^>]+src="([^"]+\.js)"[^>]*>', html)
print(f'\nJS scripts in HTML: {len(js_links)}')
for j in js_links[:3]:
    print(f'  {j}')
