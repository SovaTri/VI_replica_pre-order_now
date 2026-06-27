# GTA6 官网完整镜像项目 — 全面复盘与技术文档

> 项目：rockstargames.com/VI → 本地离线镜像（英文+中文双版本）  
> 周期：2026-06-26 ~ 2026-06-27  
> 最终状态：生产就绪，动画完美，子页面正常

---

## 一、项目背景与目标

### 1.1 目标定义
从 `https://www.rockstargames.com/VI` 下载充足资源，创建 1:1 完整本地镜像，要求：
- 所有动画效果完美运行（HiFi）
- 支持英文版和中文版，以及两者之间切换
- 可作为离线存档，在网络断开时正常浏览
- 不依赖浏览器缓存，资源全部本地化

### 1.2 初始约束
- 网站为 Next.js + Turbopack 构建的现代 SPA
- 使用 React Server Components (RSC) 流式渲染
- 图片由 Akamai Image Manager 动态处理
- 多语言通过 HTTP Accept-Language 头判断
- 已有项目 `VI助手/` 中存有部分旧版资源（Webpack构建，与新版不兼容）

---

## 二、阶段一：资源下载（download.py）

### 2.1 下载策略设计

```
┌──────────────────────────────────────────────┐
│             download.py 工作流程               │
├──────────────────────────────────────────────┤
│ ① fetch HTML (Accept-Language: xx-XX)        │
│ ② parse: <link> <script> <img> <source>     │
│          <video> <meta> self.__next_f.push() │
│ ③ normalize URLs → 过滤 → 多线程下载          │
│ ④ scan downloaded .js/.css for media refs    │
│ ⑤ iterate until no new refs found            │
│ ⑥ fetch sub-pages (only-in-leonida, media)   │
│ ⑦ CDN fallback for missing files             │
└──────────────────────────────────────────────┘
```

### 2.2 遇到的下载问题及解决

| # | 问题 | 根因 | 解决方案 |
|---|------|------|----------|
| 1 | 子页面全部404 | 网站从14个角色页简化为3个主页面（Turbopack重构） | 先嗅探页面列表，更新 `SUB_PAGES = ['only-in-leonida', 'media']` |
| 2 | 92个"文件"是空目录壳 | `curl_fetch()` 在下载前创建父目录，curl失败后残留空目录 | 添加下载失败清理逻辑：失败后删除残留文件/目录 |
| 3 | 23个JS/CSS chunk是空目录 | 同#2 | `chunks/` 目录也需清理 |
| 4 | 15个JS/CSS chunk缺失 | 同#2，清理后需重新下载 | 从CDN批量下载15个chunk |
| 5 | 39个含`~`文件名遗漏 | 正则 `[a-zA-Z0-9_\-\.%]` 不包含 `~`，文件名被截断 | 扩展正则字符集为 `[a-zA-Z0-9_\-\.~]` |
| 6 | 13个Edition封面图缺失 | 图片在RSC payload引用，未出现在HTML标签中 | 扫描HTML所有图片引用 + CDN批量下载 |

### 2.3 下载统计

| 指标 | 英文版 | 中文版 |
|------|--------|--------|
| 总文件数 | 586 | 586 |
| 总大小 | ~550 MB | ~550 MB |
| 媒体文件 | 453 | 453 |
| JS chunks | 24 | 24 |
| CSS chunks | 34 | 34 |
| HTML页面 | 3 | 3 |

---

## 三、阶段二：服务器架构演进

### 3.1 第一代服务器（serve.py v0）

直接使用 Python `SimpleHTTPRequestHandler`，不做任何修改。

**结果**：页面加载但图片全404、无动画。因为Next.js所有图片走 `/_next/image?url=...` 路由，普通文件服务器不识别。

### 3.2 第二代服务器（serve.py v1）

基于 SKILL.md 的9种错误修复模板，融合了：
- `/_next/image?url=...` URL解析
- `/_next/data/...json` → `.html` 路由转换
- 多路径变体搜索（basePath `/VI/` 处理）
- IMAGE_CACHE 预缓存
- CDN 远程 fallback
- HTML注入：遮罩 `opacity:0`、懒图转eager、点击拦截

**结果**：页面可用，但动画在React Hydration完成时卡顿中断。

### 3.3 第三代服务器（serve.py v2 最终版）

**核心原则：零修改HTML**

发现任何对HTML的修改——包括路径替换（`https://www.rockstargames.com/VI/` → `/VI/`）或CSS/JS注入——都会破坏动画。原因是：

1. 路径替换改变了RSC payload（`self.__next_f.push()`）中的JSON数据
2. CSS/JS注入改变了页面行为时序
3. 任何改动都可能导致React Hydration行为异常

**最终架构**：

```
┌─────────────────────────────────────────────────────────┐
│                    serve.py v2                           │
├─────────────────────────────────────────────────────────┤
│ 启动时：遍历archive/ → 构建全路径缓存（FILE_CACHE）      │
│ 请求时：                                                 │
│   ① 解析路径                                             │
│   ② 直接文件查找（O(1)缓存命中）                          │
│   ③ 二级查找：扩展名变体 + VI/前缀变体 + .html后缀        │
│   ④ /_next/data/...json → .html 路由重定向               │
│   ⑤ 设置Content-Type + 缓存头 → 发送文件                 │
│                                                          │
│ 不修改HTML任何内容——完全保留原始下载文件                   │
└─────────────────────────────────────────────────────────┘
```

### 3.4 服务器端口绑定问题

Windows环境下 `TCPServer(("0.0.0.0", PORT))` 绑定失败（连接被拒绝），改为 `TCPServer(("127.0.0.1", PORT))` 解决。

### 3.5 文件缓存路径Bug

`os.walk(DIR)` 返回相对路径（如 `archive/en/VI/...`），但缓存key模式使用绝对路径做字符串替换，导致key永远是原始相对路径而非期望的相对路径。修复为 `os.walk(os.path.abspath(DIR))`。

---

## 四、阶段三：动画调试（核心难点）

### 4.1 问题现象
- 首页：拼贴画碎片动画播放到一半卡住，徽标出现时动画直接跳到终点
- 对比官网：动画流畅从头播到尾，加载遮罩平滑消失

### 4.2 调试过程

**对照实验设置**：
| 端口 | 版本 | 修改 | 动画 |
|------|------|------|------|
| 9000 | 原版对照 | 零修改 | 完美 ✅ |
| 9090 | 最小修改 | 仅路径替换 | 完全崩溃 ❌ |
| 8080 | 完整修复 | 路径+注入 | 卡顿 ❌ |

**结论**：路径替换是罪魁祸首。`https://www.rockstargames.com/VI/` → `/VI/` 的字符串替换破坏了RSC payload中的JSON数据。

### 4.3 透明遮罩方案（已废弃）
曾尝试在CSS中设置 `._2qmne33 { opacity: 0 !important; }` 让加载遮罩透明，使背后动画可见。结果动画仍然卡顿——因为React Hydration在约10秒时重置DOM。

### 4.4 React Hydration剥离方案（已废弃）
曾尝试用 `content.replace('self.__next_f', 'self.__NOPE_F')` 使RSC payload失效，阻止React接管页面。结果页面完全冻结——React不仅负责Hydration，还负责Scrollmation、IntersectionObserver、事件系统。

### 4.5 最终方案：零修改原则
完全不修改HTML。所有原始URL保留，RSC payload完整。React正常Hydrate，动画自然流畅。

---

## 五、子页面路由

### 5.1 问题
`/VI/only-in-leonida` 和 `/VI/media` 返回404。因为：
1. React SPA导航触发 `/_next/data/{buildId}/{locale}/VI/xxx.json` 请求
2. 初代服务器不支持此路由格式

### 5.2 解决方案
在 `Handler.do_GET()` 中添加：
```python
if '/_next/data/' in path:
    # 剥离 /_next/data/{buildId}/{locale}/ 前缀
    # 补全 .html 后缀
    # 重定向到本地文件
```

同时处理无后缀路由（`/VI/only-in-leonida` → `VI/only-in-leonida.html`）和无VI前缀路由（`/only-in-leonida` → 自动补`VI/`前缀）。

---

## 六、离线能力分析

### 6.1 资源自检

| 资源类型 | 路径格式 | 来源 |
|----------|----------|------|
| CSS样式 | `/VI/_next/static/chunks/*.css` | archive/ ✅ |
| JS脚本 | `/VI/_next/static/chunks/*.js` | archive/ ✅ |
| 图片/视频 | `/VI/_next/static/media/*` | archive/ ✅ |
| React数据 | `self.__next_f.push(...)` | HTML内联 ✅ |
| 第三方（GTM等） | 外部域名 | 加载失败不影响页面 |

### 6.2 离线加固（可选）
运行 `python hosts_setup.py`（需管理员权限）将 R星域名映射到127.0.0.1，实现完全离线。

---

## 七、项目文件清单

```
VI助手_预购开始/
├── serve.py              # 主服务器（零修改，多线程，全路由）
├── download.py           # 资源下载器（HTML解析+JS/CSS扫描+CDN补全）
├── start_en.bat          # 英文版一键启动
├── start_zh.bat          # 中文版一键启动
├── hosts_setup.py        # 离线加固工具
├── preprocess_html.py    # HTML预处理工具（剥离React Hydration实验用）
├── batch_download_media.py  # 批量媒体下载工具
├── TECH_ANALYSIS.md      # 网站技术栈分析
├── POSTMORTEM.md         # 本文件：项目复盘
├── SKILL.md              # AI学习技能文档
└── archive/
    ├── en/               # 英文版资源（586文件/~550MB）
    │   └── VI/
    │       ├── index.html
    │       ├── only-in-leonida.html
    │       ├── media.html
    │       └── _next/static/
    │           ├── chunks/ (24 JS + 34 CSS)
    │           └── media/  (453 图片/视频/字体)
    └── zh/               # 中文版资源（586文件/~550MB）
```

---

## 八、关键教训

1. **永远不要修改从官网下载的HTML文件。** 任何字符串替换都可能破坏RSC payload。
2. **现代网站在静态HTML层面已包含所有CSS动画类。** 不需要JavaScript干预。
3. **`os.walk` 在Windows返回相对路径，`os.path.abspath` 返回绝对路径。** 两者混用会导致缓存key不一致。
4. **Python `TCPServer("0.0.0.0")` 在部分Windows上不可用。** 使用 `"127.0.0.1"` 替代。
5. **React Hydration不能被简单禁用。** 它承载着Scrollmation、IntersectionObserver等核心交互。
6. **下载脚本必须在失败后清理残留。** `os.makedirs` + `curl` 的组合可能留下空目录壳。
7. **正则表达式字符集必须覆盖所有可能字符。** 遗漏 `~` 导致39个文件未被下载。

---

*文档版本: 1.0*  
*生成日期: 2026-06-27*  
*Git Commit: 736bd8f*
