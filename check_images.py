"""检查HTML中图片的实际引用方式"""
import re, os

with open('archive/en/VI/index.html', 'r', encoding='utf-8') as f:
    html = f.read()

print(f"HTML size: {len(html)} bytes")

# Find all img tags
imgs = re.findall(r'<img[^>]+src=["\'][^"\']+["\'][^>]*>', html, re.IGNORECASE)
print(f'\nFound {len(imgs)} <img> tags:')
for i, img in enumerate(imgs[:15]):
    src = re.search(r'src=["\']([^"\']+)["\']', img)
    srcset = re.search(r'srcSet=["\']([^"\']+)["\']', img)
    if src:
        print(f'  [{i}] src: {src.group(1)[:120]}')
    if srcset:
        print(f'  [{i}] srcSet: {srcset.group(1)[:120]}')

# Find all image URLs in RSC payload
print(f'\n--- RSC payload image refs ---')
count = 0
for m in re.finditer(r'"src":"([^"]+\.(?:jpg|png|webp|svg|jpeg)[^"]*)"', html):
    if count < 20:
        print(f'  {m.group(1)[:120]}')
    count += 1
print(f'  Total: {count}')

# Find next/image references
print(f'\n--- _next/image references ---')
next_img = re.findall(r'["\']([^"\']*next/image[^"\']*)["\']', html)
print(f'  Found: {len(next_img)}')
for n in next_img[:5]:
    print(f'  {n[:150]}')

# Find image URLs in self.__next_f payloads
print(f'\n--- self.__next_f image URLs ---')
count = 0
for m in re.finditer(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html):
    chunk = m.group(1)
    for mm in re.finditer(r'"_next/static/media/([^"\\]+)"', chunk):
        if count < 20:
            print(f'  {mm.group(1)[:100]}')
        count += 1
print(f'  Total: {count}')
