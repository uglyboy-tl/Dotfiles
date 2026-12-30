---
name: local-tools
description: 本机环境与工具限制:Node 用 bun、playwright 浏览器选择与登录态、pi-web-access 抓取与 YouTube 限制、MCP context7/minimax 调用、dotfiles/NAS 更新与 CC Safety Net 拦截。需要跑 bun/npm、浏览器自动化、检索抓取、查库文档、TTS 或更新 dotfiles 时用。
---

# 本机工具（会随本机配置变）

## 语言运行时
- 本机没有真正的 Node.js：`npm` / `npx` / `pnpm` / `yarn` 都不存在，`node` 只是转发到 bun 的 shim（`scripts/node`）。Node 生态命令一律用 bun：`bunx` 替代 `npx`，含其他文件里写死的 npx 用法。

## dotfiles 与 NAS
- 更新 dotfiles 只运行 `./install`；NAS 上运行 `./install rpi`。不要手动 `git submodule update` 或逐个同步子模块：install 会自动同步所需子模块并重建软链，手动更新会拉不需要的模块并污染工作区。
- `$PI_CODING_AGENT_DIR`（本机即 `~/.config/pi`）下的配置大多是 dotfiles 仓库的软链；用 pi 的 `write` / `edit` 改软链路径会修改目标文件并保留软链。不要用 `sed -i`、`mv` 等可能替换软链本身的方式。
- 非交互 `ssh nas '<cmd>'` 的 `PATH` 不含 `/sbin`、`/usr/sbin`：`swapon`、`ethtool`、`parted`、`wipefs`、`/sbin/mount` 等用 `sudo` 或绝对路径；遇到 `command not found` 先查 `PATH`。
- NAS 上不要执行 `ethtool -s` 或修改网络配置；远端执行可能失联的命令前先确认回程与回滚。

## 安全拦截（CC Safety Net）
- bash 返回 `BLOCKED by CC Safety Net` 时看 `Rule:` 与 `Segment:` 调整命令后再试，不要原样重试或绕路。
- 常见触发：直接用 bash 读 `~/.ssh`、`.env`、`$PI_CODING_AGENT_DIR/auth.json`（本机即 `~/.config/pi/auth.json`）、git credentials；动态 source/eval 构造命令；在 cwd 外 `rm -rf`；`git checkout -- <path>` 等危险形式。需要 SSH 配置时用 `ssh -G <host>`，不要读 `~/.ssh/*`。

## 浏览器自动化（playwright）
- 用 `playwright-cli <命令>`，具体命令按 `playwright-cli` 技能文档原样执行。
- 浏览器只从系统已装里取（不跑 `playwright install` / `install-browser`），新开无头实例（不加 `--headed`），按序取第一个存在的（都没有就不用 playwright，说明不支持）：
  1. `--browser=msedge`：`/opt/microsoft/msedge/msedge` 存在
  2. `--browser=chrome`：只认 `/opt/google/chrome/chrome`
  3. `obscura`：`~/.local/bin/obscura` 存在（nas 无桌面机器只有它，自带渲染引擎）。`obscura serve --port 9222 --font-dir /usr/share/fonts` 后 `playwright-cli attach --cdp=http://localhost:9222`；不带 `--font-dir` 中文截图是豆腐块，`--storage-dir=<dir>` 才落盘（默认只在内存）。单页 `obscura fetch <url> --dump text|html|links`，截图 `--screenshot out.png`。已知缺 `tab-select` / `state-save`（缺对应 CDP 方法）
- `chromium` / `firefox` / `webkit` 只认 playwright 自装构建，发行版 `/usr/bin/chromium`、系统 firefox 都认不到，不用。
- 不需要登录态：`playwright-cli open --browser=<名字>`，不碰用户 profile。
- 产物（快照 / trace）落 cwd 的 `.playwright-cli/`（本仓库已忽略；在别处跑先补 `.gitignore` 或把 cwd 设为 `$TMPDIR`）。收尾 `close`；残留会话用 `list` 查、`close-all` / `kill-all` 清，别留 daemon。
- 需要登录态：没在跑就用 `--profile=` 指向其用户数据目录（Edge / Chrome 在 `$XDG_CONFIG_HOME/{microsoft-edge,google-chrome}`），先 `pgrep -a <进程名>` 确认没启动（否则被 singleton 锁挡住）；已在跑就先问用户——重开带 `--remote-debugging-port=9222` 的实例后 `attach --cdp=http://localhost:9222`，还是退出浏览器再读目录。拿不到登录态就退回无头新实例并在回话里说明。

## 检索与抓取（pi-web-access 扩展，配置在 `$PI_CODING_AGENT_DIR/web-search.json`，本机即 `~/.config/pi/web-search.json`）
- 本机限制：视频分析与 YouTube 转录关着（`youtube.enabled` / `video.enabled` 为 false），这两种需求直接说明不支持；要字幕或视频元数据用 `dig` 技能。
- `fetch_content` 的 `mode: "answer"` 可用（未配 answer provider 时回退到当前模型），但它会把页面正文交给模型作答，只在「只要答案、不要原文」时用。

## MCP（在 codemode 脚本里调用，不出现在工具列表）
- **context7**：查某个库 / 框架 / SDK / API / CLI 的**当前**官方文档与代码示例。问「这库现在怎么写 / 有没有某个 API / 版本迁移 / 这个配置项什么作用」时优先用它，调用细节按 `mcp__context7__*` 自己的说明。
- **minimax**：`mcp__minimax__text_to_audio` 文本转语音。`voice_id` 固定传 `uglyboy_voice`，不要用默认音色、也不要自行挑音色；落盘目录由 `MINIMAX_MCP_BASE_PATH` 决定（`~/Music/tts`），不用传 `output_directory`。
