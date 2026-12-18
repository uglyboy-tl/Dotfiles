# 软件与配置路径

下表列出各软件的配置在本仓库中的位置。系统里的实际路径由 `conf.d/*.conf.yaml` 的映射决定，详见[架构与设计](../architecture.md)。

## Shell 环境

| 软件 | 配置路径 |
|------|----------|
| 环境变量（XDG 重定向源头） | `config/environment`（systemd 子集在 `config/environment.d/`） |
| ZSH + Zinit + Starship | `config/zsh/` |
| Bash（`~/.bashrc` 软链） | `config/bashrc` |
| Starship（zsh / bash 共用） | `config/starship.toml` |
| Atuin | `config/atuin/config.toml` |
| FZF / Zoxide | ZSH 插件（`config/zsh/zshrc.zsh`） |
| fd / rg | 外部命令，被 ZSH/FZF 调用 |

## 编辑器 & 终端

| 软件 | 配置路径 |
|------|----------|
| Vim + vim-plug | `config/vim/` |
| TMUX + TPM + nord-tmux | `config/tmux/tmux.conf` |

## 文件管理 & 系统信息

| 软件 | 配置路径 |
|------|----------|
| yazi | `config/yazi/` |
| FastFetch / bat | `config/fastfetch/` / `config/bat/` |

## 邮件系统

| 软件 | 配置路径 |
|------|----------|
| NeoMutt / offlineimap / notmuch / himalaya / pass | `config/mail/`（offlineimap 的 systemd 定时器也在其中） |

## 桌面环境

| 软件 | 配置路径 |
|------|----------|
| BSPWM + sxhkd | `desktop/bspwm/` |
| Polybar | `desktop/polybar/`（布局 `config.ini`、字体、其余模块与两个数据采集脚本）。launcher / 电源 / 日历三个入口由外部层提供，经 `include-modules.ini` 的 `include-file` 引入——**该文件与 `colors.ini` 缺失时 polybar 直接启动失败** |
| Rofi | `desktop/rofi/`（`config.rasi` + `custom.rasi`）；`omakase-*.rasi` 是外部渲染的菜单主题产物，已在 `.gitignore` 忽略 |
| Alacritty / Ghostty / URxvt | `desktop/alacritty/`、`desktop/ghostty/`、`desktop/X11/`；默认终端由 `x-terminal-emulator` 选择（`sudo update-alternatives --config x-terminal-emulator`） |
| Dunst / Zathura / MPV | `desktop/dunst/dunstrc`、`desktop/zathura/`、`desktop/mpv/` |
| Jellyfin MPV Shim | 由 omakase 插件 `desktop/omakase/plugins/jellyfin-mpv-shim/` 控制启停；`conf.json` 有意不纳管（原因与关键设置见 [维护笔记](../maintenance.md#已知问题)），`cred.json`/`users.json` 属凭据留本地 |
| btop（终端系统监控） | 配置在 `~/.config/btop/`（非软链，由外部主题流程生成，模板不在本仓库；btop 退出时会回写自身配置，见 [维护笔记](../maintenance.md)）。模板里的 `disks_filter`、`net_iface` 是**本机专属值**（挂载点 + eno1），换机器要改模板 |
| Picom / Redshift / 字体 | `desktop/picom/picom.conf`、`desktop/redshift/redshift.conf`（AppArmor 本地规则在 `desktop/redshift/usr.bin.redshift`）、`desktop/fontconfig/fonts.conf` |
| 桌面入口文件（.desktop） | `desktop/applications/` |
| Udiskie | `desktop/udiskie/config.yml`（udiskie 的开关由 omakase 插件控制） |
| FCITX5 / RIME | `desktop/fcitx5/`（`config`、`classicui.conf`、`rime/` 补丁）+ `data/rime-ice/` |

## 开发 & AI 工具

| 软件 | 配置路径 |
|------|----------|
| Git | `config/git/config` |
| UV / Bun / Python（包管理器镜像源） | `config/sources/` |
| Pi | `config/pi/` |

## 其他随仓库分发

| 内容 | 路径 |
|------|------|
| RIME 词库（雾凇拼音） | `data/rime-ice/` |
| binup 配置 | `desktop/binup.toml`（桌面）、`rpi/binup.toml`（树莓派） |
| 第三方脚本 | 与自研脚本同在 `scripts/`，靠文件头署名区分（见 [脚本参考](scripts.md)） |
