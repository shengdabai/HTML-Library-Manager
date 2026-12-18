# HTML 资料库管理器

在 macOS 上搜索本机 HTML、按主题浏览并打开原文件。使用 Python 3.10+，运行时只需标准库。扫描和搜索不修改原 HTML，也不向外发送正文。编辑器会在改写前备份原 HTML。打开原网页、预览外部资源和主动运行 Codex 有不同的网络边界，见下文。

## 首次试用

在仓库根目录运行以下命令。它只读取新建的一份示例，不扫描桌面或文稿，也不写入默认状态目录。

```sh
demo="$(mktemp -d "$HOME/html-library-demo.XXXXXX")"
mkdir "$demo/sources"
printf '%s\n' '<!doctype html><meta charset="utf-8"><title>示例资料</title><p>离线搜索样例</p>' > "$demo/sources/example.html"
python3 manager.py export --root "$demo/sources" --state-dir "$demo/state" --out "$demo/catalog.html"
```

- **静态目录**。手动打开最后一行打印的 `catalog.html`，搜索「离线搜索样例」。这个文件自包含索引，但不包含原 HTML。新增资料后要重新导出。若想覆盖自己生成的旧目录，显式加 `--force`，程序先写临时文件再原子替换。仓库里的 [index.html](index.html) 是模板，不是已生成的目录。
- **本机管理器**。用同一份示例启动服务，手动打开终端打印的 `127.0.0.1` 地址，可在其中搜索、刷新或试用编辑器。改完按 Ctrl+C 停止。它不对外监听，也不安装常驻服务。

```sh
python3 manager.py serve --root "$demo/sources" --state-dir "$demo/state" --port 0
```

正式使用时，把 `--root` 换成自己选定的资料文件夹，可重复指定。请选用户主目录或个人资料盘内真实存在的非隐藏目录，不使用符号链接。静态导出含路径与可检索正文，仅供自己设备使用。

原有的两个 macOS 启动脚本仍保留。[启动本机管理器.command](启动本机管理器.command) 使用默认扫描范围、状态目录和端口 18455，并打开浏览器。[更新静态目录.command](更新静态目录.command) 针对维护者既有归档目录，会原地替换该目录里的置顶导出。其他用户请用上面的 `export --root ... --out ...` 自选输入和输出。

## 使用

1. 输入关键词。可以匹配主题短句、标题、文件名和提取的正文；多个关键词同时匹配。
2. 点击 `打开 HTML` 查看原文。点击 ☆ 收藏。使用“我的收藏”和“最近打开”查找常用页面。
3. 通过资料目录筛选来源。使用“扫描范围”核对成功、未读取和部分扫描。
4. 本机服务模式下，点击“资料目录”，每行填写一个本机路径，再保存扫描。静态模式只查看已扫描的目录。
5. 文件移动或删除后刷新索引；静态目录需要重新生成。打开原 HTML 会运行原页面自己的脚本并按它的规则加载外部资源。

默认扫描：HTML 报告归档优先，然后文稿、下载、桌面，最后单独扫描项目开发目录。不是整盘无遗漏扫描；资料盘需在本机模式显式添加，也可以用 `--root` 指定。隐藏、敏感、符号链接、依赖、构建、缓存和管理器源码目录跳过。每次最多 60 秒、150000 项、12000 页、4000 万正文字符；每个目录最多50000项；每 HTML 最多提取4 MiB / 前10万正文字符，大文件仍可打开并标注部分索引。状态显示上限与读取失败；缓存尚未复核会标明。

主题短句按页面标题 → 小标题 → 文件名提取，最长20字符。展示主题依据与原文件名。它是可追溯的主题提取，不是联网 AI 总结。相同 SHA-256 只提示“相同内容”，不删除文件。

本机服务默认把收藏和打开记录保存在 `~/.local/share/html-manager/`。静态模式保存于当前浏览器的 localStorage，两种模式不共享记录。程序不会主动上传导出。如果输出目录由系统或其他服务同步，文件会随该目录同步。云端占位文件只索引文件名，不主动读取正文，点击打开时系统可能下载原件。

## 在管理器里编辑（本机管理器模式）

资料卡片上点「编辑」，打开编辑工作台（`/edit?id=…`）。

- **改文字**：默认模式。直接在页面上点进去改错字；工具栏可以加粗、斜体、下划线、删除线、标题 H1–H3、列表、对齐、字色/底色、链接、清除格式。粘贴只保留纯文字。⌘Z / ⇧⌘Z 撤销重做，⌘S 保存。
- **选元素**：点页面上的任意块，右侧「元素」页可改字号、颜色、间距、宽度、对齐等样式，上移/下移/复制/删除/隐藏，或直接改这一块的 HTML。选中图片可改 alt、换成本机图片（png/jpeg/gif/webp，存进 `<页面名>_assets/`）。
- **标注**：点「＋ 标注」或在元素页「加标注」，在页面旁写下要改什么（文字/排版/图片/其他）。标注存在管理器状态目录，不写进页面。
- **交给 Codex**：在「Codex」页勾选标注、写整体要求，点「开始修改」。管理器把页面复制到隔离目录，后台运行本机 `codex exec`（workspace-write 沙箱），改文字、调排版、生成或修改图片都可以；完成后核对原文件没被别人改过，先备份再写回，并把新图片放进 `<页面名>_assets/`。运行期间编辑器锁定；可随时停止；不满意点「撤销这次修改」。
- **版本**：每次保存、恢复、Codex 写回或撤销前都备份原文件（每页保留最近 60 份），「版本」页可一键恢复。
- **冲突保护**：编辑期间原文件被其他程序改过时，保存会被拒绝，提示复制你的版本或重新载入，不会覆盖。

已知限制：编辑视图不运行页面脚本，脚本生成的内容看不到（脚本代码本身原样保留）；保存时浏览器会规范化 DOM（例如补上 `tbody`、统一属性引号），可能和手写源码有格式差异；换图时图片在上传那一刻就写进 `_assets/`，没点保存也会留下文件；非 UTF-8 或超过 20 MB 的页面只读；Codex 命令找不到时可设 `HTML_MANAGER_CODEX=/绝对路径/codex`。编辑视图会照常加载页面自己引用的远程图片、样式和字体（脚本、fetch/XHR 和表单提交被禁止）；交给 Codex 时，页面片段和标注会随提示词发给你 Codex 账号对应的模型服务。Codex 改完后如果你又保存过，就不能直接「撤销这次修改」，请到「版本」页选具体备份恢复。

编辑相关的状态在 `~/.local/share/html-manager/editor/`（版本备份、标注、Codex 任务目录与日志）。

## 命令与测试

```sh
python3 manager.py --help
python3 manager.py scan --root "$demo/sources" --state-dir "$demo/state"
python3 -m unittest -v test_library.py test_manager.py test_editor.py test_portable.py
```

Python 测试使用临时资料、临时状态和模拟 Codex，不调用真实模型。浏览器回归另需 Node.js、Playwright 及可用的浏览器二进制，请把变量设置成本机实际安装位置。

```sh
export PLAYWRIGHT_MODULE=/path/to/playwright/index.mjs
export CHROME_HEADLESS_SHELL=/path/to/chrome-headless-shell
node test_browser.mjs
node test_mobile.mjs
node test_editor_browser.mjs
```

Chromium 测试默认使用 `~/.local/bin/chrome-headless-shell`，不启动 Chrome.app。`test_mobile.mjs` 还需与 Playwright 版本匹配的 WebKit，缺失时显示 `WEBKIT UNVERIFIED`，不能算 WebKit 通过。用 `REQUIRE_WEBKIT=1 node test_mobile.mjs` 可要求 WebKit 必跑。浏览器测试默认使用合成资料和独立服务，不调用真实 Codex、不打开桌面浏览器、不写入真实废纸篓。

## 目录结构

| 路径 | 用途 |
| --- | --- |
| [`library.py`](library.py) | 只读目录扫描、HTML 正文与主题短句提取 |
| [`manager.py`](manager.py) | 索引状态管理、静态目录导出（`export`）、扫描（`scan`）与本机服务（`serve`） |
| [`editor.py`](editor.py)、[`editor.html`](editor.html) | 本机编辑工作台后端与界面（版本备份、标注与 Codex 任务调度） |
| [`index.html`](index.html) | 静态目录与本机服务共用前端模板 |
| [`启动本机管理器.command`](启动本机管理器.command)、[`更新静态目录.command`](更新静态目录.command) | macOS 双击启动脚本 |
| [`mobile-shortcuts/`](mobile-shortcuts/) | 手机端快捷试用构建脚本（`build.py`）与说明（`手机试用指导.md`） |
| [`docs/`](docs/) | 需求与架构文档（[`PRD.md`](docs/PRD.md)、[`REQUEST.md`](docs/REQUEST.md)、[`TECH.md`](docs/TECH.md)） |
| [`test_library.py`](test_library.py)、[`test_manager.py`](test_manager.py)、[`test_editor.py`](test_editor.py)、[`test_portable.py`](test_portable.py) | Python 标准库单元测试 |
| [`test_browser.mjs`](test_browser.mjs)、[`test_mobile.mjs`](test_mobile.mjs)、[`test_editor_browser.mjs`](test_editor_browser.mjs) | Playwright 桌面/手机/编辑器浏览器回归测试 |

## 维护与恢复

- [library.py](library.py) 负责只读扫描和主题提取。
- [manager.py](manager.py) 管理索引、状态、静态导出和本机服务。[index.html](index.html) 是目录界面。
- [editor.py](editor.py) 和 [editor.html](editor.html) 实现预览、编辑、版本备份、标注和 Codex 任务。
- [架构与数据边界](docs/TECH.md) 和 [需求与验收](docs/PRD.md) 说明各模块职责和检查范围。编辑后可在「版本」页查找之前的备份。没有源文件删除功能。

启动时会按当前扫描排除规则过滤旧缓存，避免依赖目录、隐藏路径或符号链接记录重新出现在搜索中。显式选择的资料根目录仍可单独扫描。资料目录配置格式错误时使用默认目录；任务记录格式错误时跳过该任务并保留记录文件；版本索引格式错误或版本名称含路径时忽略对应条目，保存仍须先备份当前页面。正文提取会处理文件末尾尚未闭合的文本和字符实体。

不含登录、支付、云端 AI 总结、运行原页面脚本的编辑预览、源文件删除或无人值守服务。

## 2026-10-08 手机离线搜索修复

导出文件自包含搜索所需的已提取正文索引。在执行 JavaScript 的浏览器 / 本地 HTML 阅读器中，电脑和手机均可离线搜索；不需要电脑服务。iPhone“文件”和飞书内的预览可能不执行 JavaScript，无法由 HTML 强制启用。在这种预览中使用附带的完整文字目录和查看器的“查找”，范围仅主题、标题、文件名和摘要；没有原生查找功能的查看器只能手动浏览。全文筛选需要换成支持脚本的打开方式。实际 iPhone 预览尚未实机验收。

新增“仅标题与文件名”和清空搜索。全文多关键词按 AND 匹配；离线模式支持 NFKC 全角归一化。预先归一化文本、排序和重复计数，后台 Worker 搜索；Worker 被禁时用分片异步搜索，浏览器存储被禁时仍可搜索。中文输入法组词结束后才检索，旧请求不会覆盖新结果。结果缓存上限 8 个查询。页内显示本次索引查询时间，包含过滤，不包含输入等待和页面绘制。

单独下载目录不包含原 HTML 文件。手机不能访问电脑的 file:// 路径；在手机“文件”里按原文件名寻找另外下载的原件。收藏和最近打开按浏览器保留，不能跨设备同步。文件含本人路径与正文索引，不分享给他人。扫描上限、缺失文件和索引截断仍以“扫描范围”标记为准。

手机回归见上文的 `test_mobile.mjs`。它用合成样例检查离线导出、全角文字、正文和标题搜索、占位符、输入法、Worker 失败回退、禁用存储和无脚本降级。浏览器模拟不能替代真机验收。

## 许可

本项目采用 [MIT License](LICENSE) 开源许可。
