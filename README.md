# 🎮 GTA6 官网完整本地镜像

> 从 [rockstargames.com/VI](https://www.rockstargames.com/VI) 完整镜像，支持英文/中文双版本离线浏览。  
> 所有动画效果完美保留——拼贴画碎片飞入、徽标渐显、视差滚动均与原版一致。

---

## 🚀 快速开始

### 1. 下载项目

```bash
git clone <你的仓库地址>
cd VI助手_预购开始
```

### 2. 安装依赖

本项目**仅需 Python 3.9+**，无需安装任何第三方库。

### 3. 下载网站资源

> ⚠️ `archive/` 文件夹约 1GB，没有包含在 Git 仓库中。需要手动下载。

```bash
# 下载英文版
python download.py en

# 下载中文版
python download.py zh

# 同时下载两个版本
python download.py all
```

下载过程约 5-15 分钟（取决于网络速度）。脚本会自动：
- 下载 HTML 页面和所有 CSS/JS/图片/视频/字体
- 深度扫描 JS 代码中的隐藏资源引用
- 从 CDN 补全缺失文件

### 4. 启动本地服务器

**方式一：双击 bat 文件（推荐）**
- `start_en.bat` → 英文版
- `start_zh.bat` → 中文版

**方式二：命令行**
```bash
python serve.py en    # 英文版 → http://localhost:7000
python serve.py zh    # 中文版 → http://localhost:7001
```

### 5. 打开浏览器访问

```
英文版：http://localhost:7000
中文版：http://localhost:7001
```

---

## 📂 项目结构

```
VI助手_预购开始/
├── serve.py               # 本地HTTP服务器（核心文件）
├── download.py            # 资源下载工具
├── hosts_setup.py         # 离线加固工具（可选）
├── start_en.bat           # 英文版一键启动
├── start_zh.bat           # 中文版一键启动
├── TECH_ANALYSIS.md       # 网站技术架构分析
├── POSTMORTEM.md          # 项目复盘与调试日志
├── SKILL.md               # AI学习技能文档
└── archive/               # 网站资源（需手动下载，约1GB）
    ├── en/                #   英文版（586个文件）
    │   └── VI/
    │       ├── index.html
    │       ├── only-in-leonida.html
    │       ├── media.html
    │       └── _next/static/
    └── zh/                #   中文版（586个文件）
```

---

## 🔌 完全离线浏览

默认情况下，页面会从 R 星 CDN 加载少量第三方资源（Google Analytics 等），这些加载失败**不影响页面正常使用**。

如需**完全离线**（断网也能打开，复制到无网电脑也能用）：

```powershell
# 以管理员身份运行
python hosts_setup.py
```

这会修改 `C:\Windows\System32\drivers\etc\hosts` 文件，将 R 星域名指向本地。

---

## 📋 功能清单

| 功能 | 状态 |
|------|------|
| 首页拼贴画碎片动画 | ✅ 完美 |
| GTA6 徽标渐显 + 高光 | ✅ 完美 |
| 视差滚动效果 | ✅ 完美 |
| 人物与地区页面 | ✅ |
| 下载与媒体页面 | ✅ |
| 预购按钮图片 | ✅ |
| 视频播放 | ✅ |
| 中英文切换 | ✅ 独立端口 |
| 完全离线浏览 | ✅ 可选 |

---

## ❓ 常见问题

**Q: 打开后一片空白？**  
A: 检查 `archive/` 文件夹是否存在。如果没有，先运行 `python download.py`。

**Q: 动画卡住？**  
A: 按 `Ctrl+Shift+R` 强制刷新（清除浏览器缓存）。

**Q: 只能看到英文版，中文版在哪？**  
A: 先运行 `python serve.py zh`，然后访问 `http://localhost:7001`。

**Q: 复制到另一台电脑能直接用吗？**  
A: 能。把整个文件夹复制过去，运行 `start_en.bat` 即可。那台电脑也需要安装 Python 3.9+。

**Q: 怎么关闭服务器？**  
A: 在命令行窗口按 `Ctrl+C`，或直接关闭窗口。

---

## ⚠️ 免责声明

本项目仅供个人学习、研究和欣赏使用。请勿将下载的资源用于商业用途或公开传播。所有版权归 Rockstar Games 及 Take-Two Interactive 所有。

---

*项目版本: 2.0*  
*最后更新: 2026-06-27*
