# 全局约束

---

## 🚫 文件删除禁令（最高优先级）

**适用范围：** 所有 Shell 环境（Bash / Git Bash / PowerShell / Cmd）、所有编程语言通过 Bash 执行的代码。

---

### 一、Bash / Git Bash 禁止项

以下命令**永远禁止执行**：

| 命令 | 风险 |
|------|------|
| `rm`、`rm -rf`、`rm -r`、`rm -f` | 永久删除文件/目录 |
| `rmdir` | 删除空目录 |
| `unlink` | 删除文件 |
| `find ... -delete` | 批量删除 |
| `echo "" > file`、`> file`、`: > file` | 清空文件内容 |
| `truncate -s 0 file`、`cat /dev/null > file` | 清空文件内容 |
| `git rm` | 从 Git 和工作区同时删除 |
| `git clean -fd` | 删除未跟踪文件 |

---

### 二、PowerShell 禁止项（⚠️ 高风险）

以下命令**永远禁止执行**：

| 命令 | 风险 |
|------|------|
| `Remove-Item -Path ... -Recurse -Force` | 递归强制删除 |
| `ri`、`rm`、`del`、`rd`、`rmdir`、`erase` | 全是 `Remove-Item` 别名 |
| `Clear-Content` / `clc` | 清空文件内容 |
| `[System.IO.File]::Delete()` | .NET 直接删除，不走回收站 |
| `[System.IO.Directory]::Delete($_, $true)` | .NET 递归删目录 |
| `Set-Content` / `Out-File` 覆盖已有文件 | 除非用户明确授权写入 |

---

### 三、PowerShell 路径安全（⚠️ 防转义事故）

PowerShell 命令中的路径**必须遵循以下规则**：

- ✅ **必须用单引号**括起来（不是双引号，防止变量展开和转义问题）
  ```powershell
  # 正确：
  Move-Item 'C:\path with spaces\file.txt' 'C:\Users\syncuni\.zcode_trash\2026-06-26_12-00-00\'
  
  # 错误：
  Remove-Item C:\path with spaces\file.txt           # 空格会被拆分
  Remove-Item "C:\path\$var\file.txt"                 # 双引号内 $var 会展开
  ```
- ❌ 禁止使用双引号路径中嵌入 `$env` / `$( )` / `${ }` 展开

---

### 四、改为移动操作

所有"删除"操作**必须改为移动到回收目录**：

**回收目录：** `C:\Users\Administrator\.zcode_trash\{YYYY-MM-DD_HH-mm-ss}\`

执行步骤：
1. 先创建带时间戳的子目录
2. 用 `mv`（Bash）或 `Move-Item`（PowerShell）将文件移入
3. 回收目录**永不自动清空**，由用户手动管理

```bash
# Bash 示例
TRASH_DIR="C:/Users/Administrator/.zcode_trash/$(date +%Y-%m-%d_%H-%M-%S)"
mkdir -p "$TRASH_DIR"
mv /path/to/file "$TRASH_DIR/"

# PowerShell 示例
$trash = 'C:\Users\syncuni\.zcode_trash\' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss')
New-Item -ItemType Directory -Path $trash -Force | Out-Null
Move-Item 'C:\path\to\file' $trash
```

---

### 五、PowerShell 高风险操作需先 Dry-Run

任何涉及文件/目录变更的 PowerShell 命令，**先加 `-WhatIf` 参数运行并展示输出**，等我确认后再去掉 `-WhatIf` 执行。

```powershell
# 第一步：dry-run
Move-Item 'C:\data\*' 'C:\backup\' -WhatIf
# 输出：What if: 正在对目标执行"移动文件"操作...

# 第二步：用户确认路径无误后，去掉 -WhatIf
Move-Item 'C:\data\*' 'C:\backup\'
```

---

### 六、例外

**无例外。** 任何删除操作都必须转为移动操作。即使用户口头说"直接删就行"，也须坚持移动到 `.zcode_trash`。

---

## 🔧 操作习惯

- 做大范围修改前，先 `git status` 查看当前状态
- 优先使用 `Write` / `Edit` 工具修改文件，少用 Bash `echo` / `sed` 等做文件内容修改
- 不要自动执行 `git push`
- 不要在不知情时修改 `.git/config`、`.gitignore` 之外的 Git 配置文件

---

## 📁 禁止触碰的目录

| 目录 | 说明 |
|------|------|
| `C:\Users\syncuni\Documents\` | 个人文档 |
| `C:\Users\syncuni\Pictures\` | 个人图片 |
| `C:\Users\syncuni\Desktop\` | 桌面 |
| `C:\Users\syncuni\Downloads\` | 下载目录 |
| `C:\Users\syncuni\AppData\` | 应用数据 |
| `C:\Program Files\`、`C:\Program Files (x86)\` | 系统程序 |
| `C:\Windows\` | 系统目录 |
| `D:\` | **D 盘全部**——存放大量重要文档 |

除非用户**在当前对话中明确要求**操作其中某个具体文件。

---

*最后更新：2026-06-26*
