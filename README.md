# 轻笺 · Lumo｜Windows 备忘录、四象限待办与桌面便签

随手记下灵感，把要紧的事放在眼前。轻笺是一款基于 Python + PySide6 的 Windows 桌面备忘录软件，支持四象限待办、图文笔记、全局快捷记录、分类搜索、截止提醒、桌面待办挂件，以及可选的坚果云 WebDAV 加密同步。

**Lumo is a Windows memo and to-do app with an Eisenhower (urgent × important) matrix, image notes, desktop sticky notes, reminders, global quick capture, and optional encrypted WebDAV sync.**

[下载 Windows 版](https://github.com/pillowAIQ/lumo-notes/releases/latest) · [安装与更新](docs/installation-and-updates.md) · [同步使用指南](docs/jianguoyun-sync-user-guide.md) · [开发与打包](docs/packaging.md)

![轻笺四象限页：按重要和紧急把待办分成四格，右侧详情栏编辑截止、提醒、优先级与象限](docs/images/quadrants.png)

## 能做什么

| 场景 | 功能 |
| --- | --- |
| 先做重要的事 | 默认打开**四象限**：按「重要 × 紧急」把未完成事项分成 Q1 立即处理、Q2 计划安排、Q3 委托他人、Q4 择机处理；拖动卡片换象限，新记录默认在 Q4，象限随同步 |
| 灵感来了，马上记下 | 默认 **Ctrl+O** 全局呼出快捷输入框，Enter 保存；输入 `/分类名` 并按 Tab 补全即可归类。快捷键和 `/` 用法会提示在输入框下方和桌面挂件底部 |
| 日常笔记与备忘 | 「所有笔记」按日期分组，支持分类、置顶、内容搜索、双击编辑；删除后可从回收站恢复；侧栏按住拖动调整分类顺序 |
| 图文一起记 | 输入框里 **Ctrl+V** 粘贴截图、拖入图片或点图片按钮选择文件，和文字一起保存；详情栏查看缩略图，单击用系统看图打开，可复制或删除 |
| 管理待办事项 | 右侧详情栏即时修改截止、提醒、重复、优先级、象限和分类；支持“明天9点”等自然语言时间输入；到期置顶弹窗和声音提醒，可完成或延后 5 分钟 |
| 桌面随时查看 | 半透明置顶待办挂件，按分类展开；点击“还有 N 条”查看全部，过长时滚动浏览；支持勾选完成、拖动（可藏一半到屏幕边缘外）和收起为标题条 |
| 按喜好调整外观 | 「设置 → 外观」可切换云母三栏布局或纸笺手帐布局，并在松绿、墨夜、薰衣草、云母蓝、宣纸五套配色中选择 |
| 多台 Windows 电脑接着写 | 可选坚果云 WebDAV 双向同步（含图片和象限），每 30 分钟定时同步，编辑后约 20 秒同步，也可手动同步；AES-256-GCM 加密，支持冲突副本 |
| 本地使用 | SQLite 本地存储，无需配置云端即可记录；关闭主窗口后可驻留托盘 |
| 安装与升级 | 当前用户安装、卸载；「设置 → 关于」检查、下载、校验和安装新版，也可一键打开发布页手动下载 |

## 应用截图

以下均为实际应用界面，使用隔离临时数据库与演示内容生成，不包含个人笔记或账号凭据。

### 图文笔记与详情栏

选中一条记录，右侧详情栏即可修改各项属性；截图和图片与文字保存在同一条记录里。

![所有笔记页：按日期分组的列表，详情栏显示两张图片缩略图](docs/images/image-notes.png)

### 两种风格，多套配色

| 纸笺 · 手帐风格 | 云母 · 墨夜深色 |
| --- | --- |
| ![轻笺纸笺风格：日历页侧栏与横线列表](docs/images/style-paper.png) | ![轻笺云母风格墨夜深色配色](docs/images/main-ink.png) |

### 快捷记录与桌面待办

在其他应用中呼出输入框，记完继续手头的事；主窗口最小化或隐藏到托盘后，桌面挂件可自动展示未完成事项，底部提示当前快捷键。

![全局快捷记录输入框](docs/images/quick-capture.png)

![桌面待办挂件：按分类展开、勾选完成，底部提示快捷键与 / 选分类](docs/images/desktop-todo.png)

点击“还有 N 条”可展开该分类的全部记录；条目较多时滚动查看，底部“收起”恢复前 6 条。

![桌面待办挂件：展开全部记录并滚动浏览](docs/images/desktop-todo-expanded.png)

### 醒目的到期提醒

到期事项会集中出现在独立置顶窗口，并播放系统提示音；提醒持续显示，支持完整内容、完成、5 分钟后提醒和打开主界面。提前提醒不会抑制实际到期时的提醒。需要应用保持运行、电脑处于唤醒状态。

![轻笺到期提醒：完整内容、完成、稍后提醒和打开主界面](docs/images/reminder.png)

### 在应用内管理同步

设置页集中管理常规、外观、快捷键、多端同步和关于；同步需要自行配置 WebDAV 账号与同步库密码。

![多端同步设置：账号、远程目录、同步库与状态](docs/images/settings-sync.png)

## 下载与开始使用

在 [GitHub Releases](https://github.com/pillowAIQ/lumo-notes/releases/latest) 下载：

- **安装版（推荐）** `Lumo-<版本>-windows-x64-setup.exe`：退出旧版后运行，完成安装后从开始菜单打开轻笺。安装版继续使用现有数据库、设置和同步凭据。
- **便携版** `Lumo-<版本>-windows-x64.zip`：**完整解压**后运行 `Lumo/Lumo.exe`。不要只复制 `Lumo.exe`，它需要同目录的 `_internal` 依赖。

两种版本都自带运行环境，无需另装 Python。`SHA256SUMS.txt` 提供校验值；安装包未做数字签名，Windows 可能提示未知发布者。

以后可在「设置 → 关于 → 软件更新」检查新版，下载并校验后确认安装；同一面板的「打开发布页」可在浏览器里手动下载。若所在网络（公司网、代理、VPN）的 GitHub 查询次数用完，出现 HTTP 403 rate limit，0.6.1 起检查更新会自动改从发布页获取版本和校验值。

安装、升级和卸载均保留独立数据目录。详见 [安装与更新说明](docs/installation-and-updates.md)。

### 常用操作

| 操作 | 方式 |
| --- | --- |
| 全局快捷记录 | 默认 Ctrl+O，可在「设置 → 快捷键」录制或修改 |
| 搜索笔记 | Ctrl+F；Esc 清空搜索（在四象限页搜索会自动切到「所有笔记」） |
| 保存记录 | Enter（在「所有笔记」或分类页的输入框；四象限页不显示输入框） |
| 添加图片 | 在输入框或详情栏正文里 Ctrl+V 粘贴截图，或把图片文件拖进去 |
| 更改象限 | 四象限页拖动卡片到目标象限；或在详情栏「象限」选择、列表右键「移到象限」 |
| 调整分类顺序 | 侧栏按住分类拖到目标位置；或选中后 Alt+↑ / Alt+↓ |
| 编辑记录 | 双击记录，Enter 保存，Esc 取消；或在详情栏直接修改 |
| 快捷记录选择分类 | 输入 `/` 后键入分类名，Tab 补全 |
| 打开设置 | 侧栏左下角「设置」，选择分区 |
| 检查更新 | 「设置 → 关于 → 检查更新」；或「打开发布页」手动下载 |
| 完全退出 | 系统托盘菜单 → 退出 |

默认 Ctrl+O 可能与其他软件的“打开文件”快捷键冲突，建议按自己的习惯修改。系统托盘可用时，关闭主窗口会隐藏到托盘；再次运行应用会唤出已有实例。

## 数据与多设备同步

- 默认数据库：`~/.memo_app/memo.db`，图片保存在同目录的 `images/` 下；可通过环境变量 `MEMO_APP_DATA_DIR` 指定独立数据目录。
- 备份前先从托盘退出应用，再复制整个数据目录。
- 同步为可选功能，当前主要面向**多台 Windows 电脑**，不提供手机端应用。
- 多台电脑需使用相同远程目录和同步库密码；账号与密码通过 Windows 凭据管理器保存。
- 同步库密码用于解密远端数据，忘记后无法找回。同步会传播编辑和删除，不能代替独立备份。
- 图片（0.5.0 起）和象限（0.6.0 起）随备忘录一起加密同步；多台电脑都升级后才能互相看到。分类的拖动顺序只保存在本机。

完整步骤与故障排查见 [坚果云同步用户指南](docs/jianguoyun-sync-user-guide.md)。协议与实现说明见 [同步协议](docs/jianguoyun-sync-protocol.md)。

> 应用曾使用 memo 名称。当前显示名为「轻笺 · Lumo」、可执行文件为 `Lumo.exe`；内部包名 `memo_app`、数据目录、QSettings 与凭据标识沿用原值。

## 从源码运行

用 [uv](https://docs.astral.sh/uv/) 管理 Python 3.11 虚拟环境（版本由 `.python-version` 固定，依赖由 `uv.lock` 锁定）。在 Windows PowerShell 中执行：

```powershell
git clone https://github.com/pillowAIQ/lumo-notes.git
cd lumo-notes
uv sync
.venv/Scripts/python.exe -m memo_app
```

之后可以直接运行 `run.bat`。依赖与包配置见 [pyproject.toml](pyproject.toml)，全部依赖（含打包用的 PyInstaller）的固定版本见 [uv.lock](uv.lock)。

### 验证与打包

```powershell
# 单元测试（同步测试使用本地模拟 WebDAV 服务）
.venv/Scripts/python.exe -m unittest discover -s tests

# 隔离数据库、无托盘和全局热键的 UI 检查与截图
.venv/Scripts/python.exe ui_smoke.py

# Windows 原生样式与系统命令级最小化 / 还原检查
.venv/Scripts/python.exe taskbar_smoke.py

# 构建并验证 Windows 分发包（需要 uv）
.\build_exe.bat
```

UI 截图输出到 `audit_shots/redesign/`；README 中选用的截图保存在 [docs/images](docs/images)。原生窗口检查验证样式位和系统命令路径，不等同于物理点击任务栏。打包产物为 `dist/Lumo/` 和 `build/Lumo-release.zip`，详见 [打包说明](docs/packaging.md)。

### 项目结构

```text
src/memo_app/
├── app.py                 # 主窗口与备忘录卡片
├── capture.py             # 全局快捷记录
├── widget.py              # 桌面待办挂件
├── controller.py          # 托盘、热键、提醒与窗口协调
├── settings_dialog.py     # 主窗口内设置页
├── theme.py / icons.py    # 主题与图标
├── effects.py             # 界面动效
├── db.py                  # SQLite 数据层
├── quadrant_view.py       # 四象限视图（重要 × 紧急）
├── images.py              # 图片附件：保存、缩略图、剪贴板
├── detail_pane.py         # 右侧详情栏（任务属性与图片）
├── single_instance.py     # 单实例与再次启动激活
└── sync/                  # WebDAV、加密与同步引擎
```

界面设计过程见 [界面升级说明](docs/research/ui-redesign.md)。欢迎通过 [Issues](https://github.com/pillowAIQ/lumo-notes/issues) 反馈问题；请附 Windows 版本、应用版本和复现步骤，截图时遮挡个人笔记与同步账号。

关键词：备忘录、四象限、艾森豪威尔矩阵、便签、桌面便签、桌面备忘录、随手记、笔记软件、待办清单、待办事项、提醒、坚果云同步；memo, notes, Eisenhower matrix, sticky notes, to-do list, reminders, Windows, PySide6, SQLite, WebDAV。
