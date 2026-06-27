# Skill: Modern Next.js Website Mirroring

> **目标读者**：AI Agent  
> **适用场景**：将 Next.js (App Router + Turbopack/Webpack) 网站镜像为本地离线存档  
> **技能等级**：Advanced  
> **沉淀来源**：rockstargames.com/VI 镜像项目完整调试经验

---

## 触发条件

当用户请求以下任务时激活此技能：
- "镜像/下载/克隆/存档 某个 Next.js/React 网站"
- "创建 xxx 网站的离线版本"
- "下载 xxx 网站到本地浏览"
- 涉及 Next.js App Router、RSC、Turbopack 等关键字的网站抓取

---

## 核心原则

### 原则 0：零修改 HTML（最高优先级）

**永远不要修改从官网下载的 HTML 文件。**

原因：
- `self.__next_f.push([...])` 是 React Server Components 的序列化数据
- 任何字符串替换（包括URL改写）都会破坏 JSON 数据完整性
- 破坏 RSC payload → React Hydration 异常 → 动画/交互全部异常

```
✅ 正确做法：HTML 原样保存，所有改编放在 HTTP 服务器层
❌ 错误做法：修改 HTML 中的任何 URL、属性、或脚本内容
```

### 原则 1：服务器层处理资源路由

所有资源本地化的逻辑放在 HTTP 服务器中：
- 文件路径查找 → O(1) 预建缓存
- `/VI/_next/static/` → `archive/VI/_next/static/` 映射
- `/_next/data/{buildId}/{locale}/...json` → `.html` 重定向
- 无后缀路由 → 自动补 `.html`

### 原则 2：递归扫描资源引用

仅解析 HTML 标签不够。必须：
1. 下载所有 `.js` 和 `.css` 文件
2. 扫描文件内容，正则提取 `_next/static/media/*` 和 `_next/static/chunks/*` 引用
3. 迭代下载直到无新引用

### 原则 3：下载失败必须清理残留

```python
def download_file(url, local_path):
    os.makedirs(os.path.dirname(local_path), exist_ok=True)
    success = curl_download(url, local_path)
    if not success:
        # 关键：清理残留
        if os.path.exists(local_path):
            if os.path.isfile(local_path):
                os.remove(local_path)
            elif os.path.isdir(local_path):
                shutil.rmtree(local_path)
        return False
    return True
```

---

## 标准工作流程

### Phase 1：嗅探

```
1. 请求目标URL，保存原始HTML
2. 检测框架类型：
   - self.__next_f.push() → Next.js App Router (RSC)
   - __NEXT_DATA__ → Next.js Pages Router
   - turbopack-*.js → Turbopack打包器
3. 检测basePath（/VI、/zh 等前缀）
4. 枚举所有子页面链接
```

### Phase 2：下载

```python
# 1. 解析HTML提取所有资源URL
urls = set()
for pattern in ['<link href=', '<script src=', '<img src=', '<source src=',
                '<video src=', '<video poster=', 'srcSet=', 'self.__next_f.push']:
    urls.update(extract_urls(pattern, html))

# 2. 根据basePath确定本地存储路径
def url_to_local(url, base_dir):
    path = urllib.parse.urlparse(url).path
    # 保留完整路径结构
    return os.path.join(base_dir, path.lstrip('/'))

# 3. 多线程下载所有资源
with ThreadPoolExecutor(max_workers=8) as pool:
    for url in urls:
        pool.submit(download_file, url, local_path)

# 4. 扫描JS/CSS，正则提取隐藏引用
# 关键：正则必须包含 ~ 字符
MEDIA_RE = r'_next/static/media/([a-zA-Z0-9_\-\.~]+)'
CHUNK_RE = r'_next/static/chunks/([a-zA-Z0-9_\-\.~]+)'

new_refs = set()
for file in downloaded_js_css:
    content = read_file(file)
    new_refs.update(re.findall(MEDIA_RE, content))
    new_refs.update(re.findall(CHUNK_RE, content))

# 5. 迭代下载新引用，直到无新发现
while new_refs:
    download_all(new_refs)
    new_refs = scan_again()
```

### Phase 3：服务器

```python
# 服务器核心结构
class Handler(http.server.SimpleHTTPRequestHandler):
    
    def __init__(self):
        # 启动时预建全路径缓存
        self.cache = build_file_cache(archive_dir)
    
    def do_GET(self):
        path = clean_path(self.path)
        
        # ① 根路径 → index.html
        if is_root(path):
            return serve_file('VI/index.html')
        
        # ② _next/data → .html 重定向
        if '/_next/data/' in path:
            clean = strip_prefixes(path, ['/VI/_next/data/', '/_next/data/'])
            clean = clean.replace('.json', '')
            parts = clean.split('/', 2)
            page = parts[2] if len(parts) >= 3 else 'index'
            return serve_file(f'VI/{page}.html')
        
        # ③ 精确文件查找（O(1)缓存）
        file = find_in_cache(path)
        if file:
            return serve_raw(file)
        
        # ④ 无后缀 → .html
        if not has_extension(path):
            file = find_in_cache(path + '.html')
            if file:
                return serve_raw(file)
        
        # ⑤ VI/前缀变体
        for variant in generate_variants(path):
            file = find_in_cache(variant)
            if file:
                return serve_raw(file)
        
        return send_404()
```

### Phase 4：验证

```python
# 必须验证的路由
critical_routes = [
    '/',                          # 主页
    '/VI/',                       # basePath根
    '/VI/sub-page',               # 每个子页面（无后缀）
    '/VI/sub-page.html',          # 每个子页面（.html）
    '/_next/data/X/xx/VI/sub-page.json',  # RSC数据路由
    '/VI/_next/static/chunks/turbopack-*.js',  # 运行时
    '/VI/_next/static/media/poster.jpg',       # 关键图片
]

for route in critical_routes:
    assert http_get(route).status == 200, f"FAIL: {route}"
```

---

## 常见问题速查表

| 症状 | 根因 | 修复 |
|------|------|------|
| 所有图片404 | Next.js `/_next/image?url=...` 路由未被处理 | 服务器解析 `url` 查询参数，重定向到本地文件 |
| 子页面导航卡死 | `/_next/data/...json` 请求返回404 | 服务器重定向 `.json` → `.html` |
| 页面无限刷新 | `history.pushState` 被劫持导致循环 | **绝不劫持 pushState**，只拦截 click 事件 |
| 图片在DevTools打开时才加载 | `._2qmne33` 遮罩占据DOM空间，阻塞 IntersectionObserver | 设置遮罩 `pointer-events: none` + 触发 `resize` 事件 |
| 图片缺失但HTML中有引用 | JS/CSS中的 `_next/static/media/*` 引用未被扫描 | 扫描所有 `.js` `.css` 文件，正则提取资源路径 |
| 文件存在但服务器返回404 | 旧进程占端口，新代码未生效 | `taskkill /F /IM python.exe` 后重启 |
| Windows `0.0.0.0` 绑定失败 | IPv6/IPv4双栈冲突 | 显式绑定 `127.0.0.1` |
| 缓存key错误导致文件找不到 | `os.walk` 返回相对路径，与绝对路径模式不匹配 | 统一使用绝对路径 |
| 含 `~` 文件名被漏掉 | 正则字符集不完整 | 确保 `[a-zA-Z0-9_\-\.~]` 包含所有特殊字符 |

---

## 关键调试技术

### 对照实验
同时启动多个服务器，仅改变一个变量：
```
端口9000：零修改（基准组）
端口9090：仅路径替换（测试变量A）
端口8080：路径替换+注入（测试变量B）
```
浏览器打开三个标签页对比，立即确定哪个修改导致了问题。

### 请求日志
在每个 `do_GET` 入口打印请求路径，捕获真实的浏览器请求：
```python
print(f"[{self.command}] {path}")
```

### 诊断面板注入
在HTML `</body>` 前注入可视化诊断面板，显示：
- React Hydration 状态（`data-loading` 属性变化）
- 关键DOM元素存在性（shard碎片、poster容器）
- 图片加载进度（total/lazy/eager）
- 多时间点快照（1s/3s/6s/10s）

---

## 禁止事项

1. ❌ **绝不修改下载的HTML文件**（包括字符串替换URL）
2. ❌ **绝不劫持 `history.pushState` 或 `replaceState`**（导致无限刷新）
3. ❌ **绝不对 `._2qmne33` 或其他遮罩元素使用 `display: none`**（这可能就是React根容器）
4. ❌ **绝不在HTML中替换 `self.__next_f` 变量名**（破坏RSC Hydration）
5. ❌ **绝不依赖浏览器缓存作为离线方案**（缓存不受控，会过期）

---

*技能版本: 1.0*  
*基于: rockstargames.com/VI 镜像项目（2026-06-27）*  
*适用范围: Next.js 13+ App Router, Turbopack, React Server Components*
