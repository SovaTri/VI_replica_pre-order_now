"""审计媒体文件：HTML引用 vs 本地存在"""
import re, os, urllib.parse

with open('archive/en/VI/index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Extract all image filenames from HTML
media_refs = set()

# Direct img src
for m in re.finditer(r'src=["\']/VI/_next/static/media/([^"\'?]+)', html):
    media_refs.add(m.group(1))

# srcSet  
for m in re.finditer(r'srcSet=["\'][^"\']*?/VI/_next/static/media/([^"\'?\s,]+)', html):
    media_refs.add(m.group(1))

# In self.__next_f payloads
for m in re.finditer(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html):
    chunk = m.group(1)
    for mm in re.finditer(r'"_next/static/media/([^"\\]+)"', chunk):
        name = mm.group(1).split('?')[0]
        media_refs.add(name)

print(f'Referenced media files in HTML: {len(media_refs)}')

# Check existence
media_dir = 'archive/en/VI/_next/static/media'
existing = set(os.listdir(media_dir)) if os.path.exists(media_dir) else set()
existing_lower = {f.lower() for f in existing}

missing = []
for ref in sorted(media_refs):
    if ref.lower() not in existing_lower:
        missing.append(ref)
        print(f'  MISSING: {ref}')

print(f'\nSummary: {len(missing)} missing / {len(media_refs)} total')

# Missing categories
shards = [r for r in missing if 'shard' in r.lower()]
logos = [r for r in missing if 'logo' in r.lower() or 'hero' in r.lower()]
posters = [r for r in missing if 'poster' in r.lower()]
print(f'\nCategories: shards={len(shards)}, logos={len(logos)}, posters={len(posters)}')
