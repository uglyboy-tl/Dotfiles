# 扩展指南

想给这套配置**加东西**时的操作手册。每个场景给最小步骤；深入细节看链接。

改完记得**重跑 `./install`**才能生效（见文末[生效与验证](#生效与验证)）。

> 术语不确定先看 [术语表](CONTEXT.md)。

---

## 1. 新增一个软件的配置

**目标**：某个软件的配置文件纳入仓库管理。

1. 源文件放进 `config/<软件>/`（命令行）或 `desktop/<软件>/`（桌面）
   - 单文件应用也用目录：`desktop/picom/picom.conf`（而非平铺在 `desktop/` 下）
   - 例外：XDG 要求隐藏文件位置的（如 `~/.bunfig.toml`）源文件仍放对应目录（如 `config/sources/bunfig.toml`），只是目标路径特殊
2. 在对应 `conf.d/*.yaml` 加一行 `目标路径: 源文件`：

```yaml
$XDG_CONFIG_HOME/<软件>/<文件名>: <config|desktop>/<软件>/<文件名>
```

3. 重跑 `./install`。

**整个目录一起链接**（适合目录里多个文件都要管）：

```yaml
$XDG_CONFIG_HOME/<软件>: desktop/<软件>
```

> 目录整体链接 = 外部生成的产物会落回仓库。`desktop/` 下的产物已由 `.gitignore` 的 `desktop/*/colors.*` 覆盖，无需额外操作。

---

## 2. 新增一个脚本

放进 `scripts/`（命令行）、`desktop/scripts/`（桌面）或 `rpi/scripts/`（树莓派）。`glob: scripts/*` 会自动链入 `~/.local/bin`，**无需改配置**。

**约定**：

- 可执行（`chmod +x`）、`shebang` 明确
- 第三方脚本也直接放 `scripts/`，但**必须在文件头注明来源**（见 [ADR-0003](adr/0003-scripts-layout.md)）

**只被 WM 调用、不进 PATH 的助手**：按功能放 `desktop/<功能>/` 子目录，由 `bspwmrc` 用绝对路径调用，不加链接声明。

**systemd user unit**：放 `desktop/systemd/`，并在 `conf.d/desktop.conf.yaml` 里加链接到 `$XDG_CONFIG_HOME/systemd/user/`；unit 要 `systemctl --user enable --now` 才随会话启动。需要开关的常驻服务直接做成 omakase 插件（见 `desktop/omakase/plugins/jellyfin-mpv-shim/`），不再使用 systemd unit。

---

## 3. 新增一个环境变量

`config/environment` 是**唯一源头**。若该变量 systemd user 也要读，同步加到 `config/environment.d/xdg.conf`（它是子集）。

> 各加载点与差异见 [架构与设计 → 环境变量与 XDG](architecture.md#环境变量与-xdg)。

---

## 4. 新增系统级配置（/etc）

需要写入 `/etc` 的文件（如 Edge 策略、AppArmor local 覆盖）用 `*.targets` 声明，交给 `scripts/install-system-files` 安装：

1. 源文件按功能放对应目录（如 `desktop/redshift/usr.bin.redshift`）；
2. 在对应环境的 targets 文件加一行（目前只有 `desktop/system.targets` 接入了安装流程；若 default/rpi 需要，新建 `config/system.targets` / `rpi/system.targets` 并在对应 `conf.d` 加一条 `scripts/install-system-files` 的 shell 声明）：
   ```text
   /etc/目标路径: 源文件路径
   ```
3. 重跑 `./install`；内容或权限（644）有变化时才执行 `sudo install`，`/etc/apparmor.d/local/*` 的目标变化后会自动重载对应 profile。

## 5. 生效与验证

```bash
cd ~/.local/share/dotfiles
./install            # default
./install desktop    # default + desktop
./install rpi        # default + rpi
```

`./install` 会先 `clean` 掉指向本仓库的旧链接再重建，**幂等**，重复跑即更新。

**改完自检**：

```bash
# 所有 conf.d 声明的源文件都存在（改完路径后跑一次）
python3 - <<'EOF'
import yaml, glob, os
from pathlib import Path
bad=[]
for cf in Path('conf.d').glob('*.yaml'):
    for b in yaml.safe_load(cf.read_text()):
        if not isinstance(b,dict) or 'link' not in b: continue
        for t,s in b['link'].items():
            if isinstance(s,str): srcs=[s]
            elif isinstance(s,dict) and 'path' in s:
                p=s['path']; srcs=[p] if isinstance(p,str) else p
                if s.get('glob'): srcs=[x for q in srcs for x in glob.glob(q)]
            else: continue
            bad += [f"{cf.name}: {x}" for x in srcs if not os.path.exists(x)]
print("\n".join(bad) if bad else "全部源路径存在 ✓")
EOF
```

---

## 维护相关（非扩展）

Git 索引技巧、预览缓存、已知问题等维护者笔记见 [维护笔记](maintenance.md)。
