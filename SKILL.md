---
name: "local-web-archive-debugger"
description: "Debug and fix locally served archived websites (Next.js/React SPA). Invoke when a static copy of a modern JS-heavy website is missing images, has broken navigation, infinite reload loops, or lazy-load failures when served over localhost."
---

# Local Web Archive Debugger

A systematic methodology for debugging, fixing, and optimizing locally-served archived copies of modern web applications (SPA/SSR/Next.js). Covers the full lifecycle: server setup, resource mapping, image loading, SPA routing hijack, lazy-load unlocks, and visual defect diagnosis.

---

## Module 1: Reusable Workflow Template

### Phase 1 — Server Scaffolding
```
1. Determine resource base directories (mirror of original site structure)
2. Write HTTP server that:
   a. Listens on localhost (default: 8000)
   b. Serves HTML with runtime path-patching
   c. Handles /_next/image URL schema
   d. Handles /_next/data → HTML fallback
   e. Auto-suffixes extension-less routes with .html
   f. Falls back to remote CDN for missing assets
3. Pre-build an image filename cache (os.walk → dict) to O(1)-lookup
```

### Phase 2 — Baseline Test
```
1. Start server: python serve.py
2. curl all critical paths: /, /page-name, /_next/image?url=..., /_next/data/...
3. Verify all return 200
```

### Phase 3 — Visual Defect Diagnosis
```
1. Open browser at http://localhost:PORT
2. Open DevTools Console (F12)
3. Scroll entire page, note all placeholders / missing images
4. Check Console for 404 errors
5. Note behavioral oddities (refresh loops, frozen scroll, sticky loaders)
```

### Phase 4 — Targeted Fixes
```
For each defect category, apply the corresponding fix from Module 3.
After each fix: restart server → hard refresh → re-evaluate
```

### Phase 5 — Git Versioning
```
Commit every meaningful fix atomically so you can bisect regressions.
```

---

## Module 2: Universal Debugging Checklist

### Server-side
- [ ] Can the server find `index.html` for `/` ?
- [ ] Does `/_next/image?url=...` correctly parse and redirect ?
- [ ] Does `/_next/data/{buildId}/{locale}/VI/{page}.json` strip buildId/locale and redirect to `{page}.html` ?
- [ ] Do extension-less routes like `/VI/vice-city` auto-add `.html` ?
- [ ] Are all image formats covered in the remote fallback list (`.jpg/.jpeg/.png/.webp/.svg/.gif`)?
- [ ] Is there a pre-built image cache to avoid repeated `os.walk`?

### HTML Patching
- [ ] Does the server replace `https://www.origin.com/base/` → `/` in served HTML?
- [ ] Does it replace `"/base/` → `"/` in HTML attributes?
- [ ] Are injected JS fixes placed before `</body>` to avoid hydration mismatch?

### Image Loading
- [ ] Have you scanned JS chunks (not just HTML) for `_next/static/media/*` references?
- [ ] Have you scanned CSS files for `url()` references to fonts and images?
- [ ] Do all referenced filenames exist in at least one resource directory?
- [ ] Are image files valid (check file headers: `FF D8` for JPEG, `89 50 4E 47` for PNG)?

### Browser-side
- [ ] Is the loading mask div removed from DOM (not just hidden with opacity)?
- [ ] Are lazy-loading images being woken up (remove `loading="lazy"`, dispatch `resize`)?
- [ ] Does the SPA router hijack exist? If so, does it cause infinite reload?
- [ ] Are hydration errors suppressed to prevent React crash?
- [ ] Are `pointer-events: none` and `data-scroll-locked` being cleaned?

---

## Module 3: Error Solution Catalog

### Error 1: All Images 404

**Symptoms**: Browser shows blank spaces or broken-image icons for all images. Server log shows 404.

**Root Cause**: Modern frameworks use `/_next/image?url=...` for optimized images. The local server doesn't understand this URL format.

**Fix** — Add `/_next/image` handler:
```python
if path in ('/_next/image', '/VI/_next/image'):
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_path).query)
    url_val = qs.get('url', [None])[0]
    if url_val:
        img = urllib.parse.unquote(url_val)
        for prefix in ('/VI/', '/'):
            if img.startswith(prefix):
                img = img[len(prefix):]
                break
        self.path = '/' + img
        return self.do_GET()
```

---

### Error 2: Sub-page Navigation Causes Browser Hang

**Symptoms**: Clicking a link like "Vice City" freezes the page. No error in console, just eternal loading spinner.

**Root Cause**: Next.js tries SPA client-side navigation via `history.pushState`, then fetches `/_next/data/{buildId}/{locale}/VI/{page}.json`. In a static copy, this JSON doesn't exist → JS crashes silently.

**Fix** — Two-pronged:
1. Server-side: redirect `/_next/data/...` requests to `.html` files
2. Browser-side: intercept link clicks and force full-page reload

**Server code**:
```python
if path.startswith('/_next/data/') or path.startswith('/VI/_next/data/'):
    clean = path
    for pfx in ('/VI/_next/data/', '/_next/data/'):
        if clean.startswith(pfx):
            clean = clean[len(pfx):]
            break
    clean = re.sub(r'\.json$', '', clean)
    parts = clean.split('/', 2)
    if len(parts) >= 3:
        clean = parts[2]        # strip buildId + locale
    html_path = '/' + clean + '.html'
    self.path = html_path
    return self.do_GET()
```

**Browser code** (injected JS):
```javascript
document.addEventListener('click', function(e) {
    var a = e.target.closest('a');
    if (!a) return;
    var h = a.getAttribute('href');
    if (!h) return;
    if (h.indexOf('rockstargames.com') !== -1 || h.indexOf('/VI') === 0 || h.indexOf('/') === 0) {
        if (h.indexOf('socialclub') !== -1) return;
        e.preventDefault();
        var t = h.replace(/https?:\/\/www\.rockstargames\.com/g, '');
        location.href = t;
    }
}, true);
```

---

### Error 3: Infinite Page Refresh Loop

**Symptoms**: Server log shows endless `/` `/favicon.ico` `/` `/favicon.ico` pattern. Browser appears to flash/refresh continuously.

**Root Cause**: `history.pushState` / `history.replaceState` was hijacked to redirect to `location.href`. But Next.js React Router internally calls `replaceState` during initialization → `location.href` triggers full reload → re-initialize → calls `replaceState` again → infinite loop.

**Fix**: Never hijack `history.pushState` or `history.replaceState`. Only intercept actual user click events on links.

---

### Error 4: Images Only Load When DevTools Is Open

**Symptoms**: Images (especially lazily-loaded ones) appear only when F12 DevTools is open. Closing DevTools makes them disappear. Image at page bottom shows as yellow placeholder but becomes visible when F12 is toggled.

**Root Cause**: The loading mask element `._2qmne33` is a `position: fixed` full-screen `<div>`. Previous fixes used `opacity: 0` to hide it, but the element **still occupies DOM space**. Next.js `<Image>` components use `IntersectionObserver` to trigger lazy loading when images scroll into the viewport. The invisible-but-present mask div blocks the Observer from detecting that images are visible → images never load.

Opening F12 shrinks the viewport → triggers React `resize` → IntersectionObserver recalculates → images briefly appear. Closing F12 restores viewport → Observer again blocked.

**Fix** — Delete the mask from DOM, wake up lazy images, dispatch resize:
```javascript
function removeLoader() {
    var l = document.querySelector('._2qmne33');
    if (l) { l.remove(); }  // CRITICAL: .remove(), not .style.opacity='0'

    document.body.style.opacity = '1';
    document.body.style.visibility = 'visible';

    // Convert lazy images to eager
    document.querySelectorAll('img[loading="lazy"]').forEach(function(img) {
        img.loading = 'eager';
    });

    // Trigger re-load for any stalled images
    document.querySelectorAll('img').forEach(function(img) {
        if (img.complete && img.naturalWidth === 0) {
            img.src = img.src;
        }
    });

    // Wake up IntersectionObserver
    window.dispatchEvent(new Event('resize'));
    setTimeout(function() { window.dispatchEvent(new Event('resize')); }, 500);
}
setTimeout(removeLoader, 2500);
```

---

### Error 5: Missing Images from JS/CSS (Not in HTML)

**Symptoms**: Some images never load even though HTML references are all 200. Console shows no errors because the URLs come from deep inside webpack chunks, not from `<img>` tags.

**Root Cause**: Modern frameworks inline image paths inside JS bundles (webpack chunks). These paths are stored as JSON strings like `{"src":"/VI/_next/static/media/heroKeyArt.acb9b343.jpg"}`. The initial HTML-only scan misses them.

**Fix** — Scan ALL files:
```python
for root, dirs, files in os.walk("_next/static"):
    for f in files:
        if not f.endswith((".js", ".css")): continue
        with open(os.path.join(root, f), "r") as fh:
            content = fh.read()
        for m in re.finditer(r"_next/static/media/([^\"'\s\(\)]+)", content):
            media_refs.add(m.group(1).rstrip(")"))
```

Then batch-download missing files from the origin CDN.

---

### Error 6: File Exists on Disk but Server Returns 404

**Symptoms**: `curl` confirms file exists at expected path, but browser shows 404 in Network tab.

**Root Cause**: An old/stale server process is still bound to the port. New code changes are not taking effect because requests go to the old process.

**Fix**:
```bash
# Kill all Python processes
python -c "import os; os.system('taskkill /F /IM python.exe 2>nul')"
# Restart server
python serve.py
```

---

### Error 7: basePath Prefix Mismatch

**Symptoms**: URLs in HTML have `/VI/` prefix but local files are at different depths. Server returns 404 even though the file exists somewhere.

**Root Cause**: The original site uses `basePath: '/VI'` in Next.js config. Local files may be at `gta6_archive/_next/...` or `gta6_archive/VI/_next/...` depending on the download tool used.

**Fix** — Multi-variant path search:
```python
def find_local_file(self, path):
    path = path.lstrip('/')
    variations = [
        path,
        path.replace('VI/', '', 1) if path.startswith('VI/') else None,
        os.path.join('VI', path) if not path.startswith('VI/') else None,
    ]
    variations = [v for v in variations if v is not None]

    for base_dir in RESOURCE_DIRS:
        for v in variations:
            full_path = os.path.join(base_dir, v)
            if os.path.exists(full_path) and os.path.isfile(full_path):
                return full_path
```

Plus filename-only fallback for images:
```python
if path.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif')):
    filename = os.path.basename(path).lower()
    if filename in IMAGE_CACHE:
        return IMAGE_CACHE[filename]
```

---

### Error 8: Mode Switch Redirects to Broken URL

**Symptoms**: User clicks a UI toggle (static/dynamic mode) and gets sent to `/VI/` which returns 404.

**Fix** — Treat `/VI/` and `/VI` as root:
```python
if path in ('/', '', '/favicon.ico', '/VI', '/VI/'):
```

---

### Error 9: Large Number of Slow os.walk Calls Freeze Server

**Symptoms**: Server CPU spikes, response times exceed 5 seconds, browser shows "pending" for image requests.

**Root Cause**: Every image request triggers a fresh `os.walk()` across all resource directories.

**Fix** — Build a filename→path cache at server startup:
```python
IMAGE_CACHE = {}
def build_image_cache():
    for base_dir in RESOURCE_DIRS:
        for root, dirs, files in os.walk(base_dir):
            for f in files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif')):
                    IMAGE_CACHE[f.lower()] = os.path.join(root, f)
```

---

## Module 4: Reference Architecture — `serve.py` Template

```python
import http.server
import socketserver
import os
import urllib.parse
import subprocess
import re

PORT = 8000
DIRECTORY = "archive"
RESOURCE_DIRS = ["archive", "mirror/www.example.com"]
IMAGE_CACHE = {}

def build_image_cache():
    for base_dir in RESOURCE_DIRS:
        for root, dirs, files in os.walk(base_dir):
            for f in files:
                if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif')):
                    IMAGE_CACHE[f.lower()] = os.path.join(root, f).replace('\\', '/')

class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args): pass

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def find_local_file(self, path):
        path = path.lstrip('/')
        variations = [
            path,
            path.replace('BASE/', '', 1) if path.startswith('BASE/') else None,
            os.path.join('BASE', path) if not path.startswith('BASE/') else None,
        ]
        variations = [v for v in variations if v is not None]
        for base_dir in RESOURCE_DIRS:
            for v in variations:
                fp = os.path.join(base_dir, v)
                if os.path.exists(fp) and os.path.isfile(fp):
                    return fp.replace('\\', '/')
        if path.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.svg', '.gif')):
            fn = os.path.basename(path).lower()
            if fn in IMAGE_CACHE:
                return IMAGE_CACHE[fn]
        return None

    def do_GET(self):
        raw_path = self.path
        path = urllib.parse.unquote(raw_path.split('?')[0])
        print(f"  {raw_path}")

        # [1] Handle /_next/image
        if path in ('/_next/image', '/BASE/_next/image'):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(raw_path).query)
            url_val = qs.get('url', [None])[0]
            if url_val:
                img = urllib.parse.unquote(url_val)
                for pfx in ('/BASE/', '/'):
                    if img.startswith(pfx): img = img[len(pfx):]; break
                self.path = '/' + img
                return self.do_GET()

        # [2] Handle /_next/data → .html
        if path.startswith('/_next/data/') or path.startswith('/BASE/_next/data/'):
            clean = path
            for pfx in ('/BASE/_next/data/', '/_next/data/'):
                if clean.startswith(pfx): clean = clean[len(pfx):]; break
            clean = re.sub(r'\.json$', '', clean)
            parts = clean.split('/', 2)
            if len(parts) >= 3: clean = parts[2]
            self.path = '/' + clean + '.html'
            return self.do_GET()

        # [3] Root / base-path redirect
        if path in ('/', '', '/BASE', '/BASE/'):
            self._serve_index()
            return

        # [4] File lookup + .html auto-suffix
        local_path = self.find_local_file(path)
        if not local_path and not os.path.splitext(path)[1]:
            local_path = self.find_local_file(path + '.html')

        if local_path:
            if local_path.endswith('.html'):
                self._serve_patched_html(local_path)
                return
            self._serve_static(local_path)
            return

        # [5] Remote fallback
        if ('_next/' in path or path.endswith(('.js','.css','.mp4','.webm',
            '.jpg','.jpeg','.png','.webp','.svg','.json','.woff','.woff2'))):
            # Try origin CDN URLs...
            pass

        self.send_response(404); self.end_headers()
```

---

## Module 5: Quick-Reference Decision Tree

```
Browser shows: blank/white page
  → Check: server running? correct port? index.html exists?
  → Fix: start server, verify with curl

Browser shows: page loads but no images
  → Check: server terminal for 404 on /_next/image?url=...
  → Fix: implement /_next/image handler

Browser shows: page loads, some images work, some don't
  → Check: are missing images in JS chunks but not in HTML?
  → Fix: scan JS/CSS for media refs, download from CDN

Browser shows: page reloads endlessly
  → Check: did you hijack history.pushState?
  → Fix: remove pushState hijack, use click-interception only

Browser shows: images only load when F12 is open
  → Check: is loading mask still in DOM?
  → Fix: .remove() the mask, dispatch 'resize' event

Browser shows: click → hang forever
  → Check: is Next.js trying /_next/data/... API call?
  → Fix: redirect /_next/data → .html, intercept link clicks

Browser shows: broken image icon, server shows 404
  → Check: does file exist on disk? is port occupied by old process?
  → Fix: kill old process, verify path variations, check IMAGE_CACHE
```
