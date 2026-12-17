# 脚本参考

`~/.local/bin` 下各命令的用途与源文件位置，均由 `scripts/*` 与 `desktop/scripts/*` 批量链接。第三方脚本与自研脚本同在 `scripts/`，靠文件头署名区分，见 [ADR-0003](../adr/0003-scripts-layout.md)。

## 用户命令

| 命令 | 源文件 | 用途 |
|------|--------|------|
| `binup` | `scripts/binup` | 自研二进制文件管理器（安装/更新 CLI 工具），配置见 `desktop/binup.toml` |
| `peon` / `update-peon` | `scripts/peon` / `scripts/update-peon` | peon-ping 提示音（配合 Claude Code hooks，第三方）及升级 |
| `update-pi` | `scripts/update-pi` | 更新 Pi agent |
| `sync_imap_mail` | `scripts/sync_imap_mail` | offlineimap 同步 + notmuch 索引与自动打标签 |
| `24-bit-color.sh` | `scripts/24-bit-color.sh` | 终端真彩色（24-bit）测试（第三方，源自 tmux） |
| `node` | `scripts/node` | `bun` 兼容垫片，把 `node` 调用转发给 `bun` |
| `playwright-cli` | `scripts/playwright-cli` | 把 uv 装的 playwright 暴露成 `playwright-cli`（即 `playwright cli`），供 playwright-cli 技能原样使用 |
| `install-system-files` | `scripts/install-system-files` | 按 `*.targets` 安装 `/etc` 系统级配置，变化时重载对应 AppArmor profile |

## 桌面命令

| 命令 | 源文件 | 用途 |
|------|--------|------|
| `reboot2bios` | `desktop/scripts/reboot2bios` | 重启进入 BIOS/UEFI（power menu 调用） |
| `reboot2win` | `desktop/scripts/reboot2win` | 重启进入 Windows（grub 条目） |


## polybar 菜单脚本

只有 polybar 调用的 rofi 菜单脚本放在 `desktop/polybar/scripts/`，**不**链入 `~/.local/bin`，由 polybar 以绝对路径调用。

> polybar 的开始菜单 / 电源 / 日期三个模块的脚本已迁到 omakase：
> `~/.local/share/omakase/scripts/rofi-{launcher,powermenu,calendar}.*`，
> 对应主题由 `omakase theme` 渲染到 `~/.config/rofi/`。
> 这里只剩状态栏自身的数据采集脚本。

## 树莓派命令（`rpi` 配置）

| 命令 | 源文件 | 用途 |
|------|--------|------|
| `pg-back` | `rpi/scripts/pg-back` | 备份 PostgreSQL（docker）转储，保留最近 7 份；每天 0 点由 crontab 执行 |
| `rpi-backup` | `rpi/scripts/rpi-backup` | SD 卡镜像备份并压缩（`dd` + `pishrink`）；备份前清理可再生缓存/日志（约 400M），`--no-clean` 跳过，`--dry-run` 只看流程 |

## 树莓派外部工具（不在 dotfiles 里）

| 工具 | 位置 | 来源 | 当前版本 |
|------|------|------|----------|
| `pishrink.sh` | `/usr/local/bin/pishrink.sh` | [Drewsif/PiShrink](https://github.com/Drewsif/PiShrink)，手动安装（无 apt 归属，release 不带附件所以 `binup` 管不了） | v26.03.16，与最新 release 及 master 逐字节一致 |

检查与更新：

```bash
# 本地版本
sed -n 's/^version="\(.*\)"/\1/p' /usr/local/bin/pishrink.sh
# 与上游 master 比对（两个哈希一致即无需更新）
gh api repos/Drewsif/PiShrink/contents/pishrink.sh --jq .content | base64 -d | sha256sum
sha256sum /usr/local/bin/pishrink.sh
# 更新
gh api repos/Drewsif/PiShrink/contents/pishrink.sh --jq .content | base64 -d | sudo tee /usr/local/bin/pishrink.sh >/dev/null
sudo chmod 755 /usr/local/bin/pishrink.sh
```

`/usr/local/bin/` 下的脚本保持 `root:root 755`（它们由 `sudo` 执行，属主不能是普通用户）。
