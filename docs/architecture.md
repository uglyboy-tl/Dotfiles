# 架构与设计

本文解释这套 dotfiles 的组织方式，以及各部分如何协作。

## 总览

```
conf.d/          声明「哪个文件链接到哪里」——唯一的装配清单
config/          命令行源文件（shell/vim/tmux/git/mail/...）
desktop/         桌面源文件（bspwm/polybar/rofi/...）与桌面脚本（desktop/scripts/）
data/            随仓库分发的外部数据（壁纸、RIME 词库）
rpi/             树莓派专用
scripts/         用户入口脚本（整个目录链接到 ~/.local/bin；第三方脚本亦放此，靠文件头署名区分）
```

设计遵循两点：**声明与内容分离**（`conf.d` 只声明映射，源文件各自独立）、**入口与库分离**（`scripts/` 面向用户，可复用逻辑就近成库）。

名词的准确定义与易混词对照见 [术语表](CONTEXT.md)。

## dotbot 装配层

`conf.d/*.conf.yaml` 是唯一的装配声明，格式为「**目标路径: 源文件**」，左侧是系统实际位置，右侧是本仓库文件：

```yaml
$XDG_CONFIG_HOME/git/config: config/git/config
```

关键机制：

- **glob 链接**：`~/.local/bin/` 用 `path: scripts/*` 把整个目录下的脚本批量链接过去，新增脚本无需改配置。
- **clean**：每次运行先清理旧链接，保证幂等，删除的配置不会残留。
- **按环境组合**：`default` 始终运行，`desktop`/`rpi` 每次选一个，避免笔记本、树莓派互相污染。

详见 [安装与运维](installation.md)。

## 环境变量与 XDG

`config/environment` 是**唯一源头**（shell 语法），被 dotbot 链接到三个加载点：

| 加载点 | 覆盖范围 |
|--------|----------|
| `~/.config/zsh/.zshenv` | Shell 全量 |
| `~/.xsessionrc` | X session 全量 |
| `~/.config/environment.d/60-xdg.conf` | systemd user（**子集**） |

第三处的源文件是 `config/environment.d/xdg.conf`，它是 systemd 语法的**子集**，缺少 `GNUPGHOME`、`DOCKER_CONFIG`、`NPM_*` 等变量。因此某些 systemd 服务读不到这些变量，排查环境变量问题时先区分是哪个加载点。

`XDG_CURRENT_DESKTOP=GNOME:bspwm` 是**有意固定的值**，不是从会话继承：Chromium / Electron 系（Obsidian、Edge、VSCode）靠它选密钥存储后端，识别不出桌面环境就降级成 basic（明文），现象是「系统中没有密钥存储」。所以 `config/environment` 里直接 `export` 覆写，不做 `:=` 保护，`config/environment.d/xdg.conf` 同步一份。

作用是把各软件的配置/数据/缓存从默认位置重定向进 XDG 目录，例如 `GNUPGHOME=$XDG_DATA_HOME/gnupg`、`NPM_CONFIG_CACHE=$XDG_CACHE_HOME/npm`。

## 脚本分层

```
scripts/                 用户入口（整个目录被链接到 ~/.local/bin）
desktop/scripts/         桌面脚本（剩余的个性化脚本，也被链接到 ~/.local/bin）
```

本仓库只保留个人脚本与个人配置；状态栏、通知、截图等桌面层部件不在本仓库。

分层规则：

- **界面与逻辑解耦**：组件只调用 `select_ui`，不关心底层是 rofi 还是 fzf；界面由入口导出的 `SELECTOR_UI`（gui/tui）决定。
- **消息与平台解耦**：统一走 `notify`，GUI 下桌面通知，否则回退命令行。
- **不进 PATH 的桌面助手**：只被 WM 调用的脚本按功能放子目录，由 `bspwmrc` 以绝对路径调用，不必链接到 `~/.local/bin`。
- **systemd user unit** 放 `desktop/systemd/`（如 `jellyfin-mpv-shim.service`），由 dotbot 链接到 `$XDG_CONFIG_HOME/systemd/user/`；dotbot 不改 systemd 状态，需手动 `systemctl --user enable --now <unit>`。


## 状态与本地覆盖

- **运行状态**：运行时的当前值（如屏保抑制标志）写入 `$XDG_RUNTIME_DIR` 或 `$XDG_STATE_HOME`，不进版本控制。
- **本地覆盖**：`~/.config/local/*` 与 `~/.config/git/local` 用于放机器私有内容，不纳入版本控制，详见 [安装与运维](installation.md#本地覆盖不进版本控制)。
