#!/usr/bin/env python3
"""L0 确定性检查：只查格式、预算与精确信号，不做语义好坏评分。

用法:
  python3 check_prompt.py <file-or-dir> [...]
退出码: 有 error 返回 1；仅 warning 或全通过返回 0。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EMPHASIS_RE = re.compile(r"\b(CRITICAL|MUST|ALWAYS|NEVER)\b")
LITERAL_RE = re.compile(r"^\s*(结论|判定|结果|状态|置信度|评分|verdict|status|result)\s*[:：]\s*\S+")
FLOW_RE = re.compile(r"(首先|然后|接着|最后|步骤|workflow|step\s*\d)", re.IGNORECASE)


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, lines
    meta: dict[str, str] = {}
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            return meta, lines[i + 1 :]
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return {}, lines


def strip_code(line: str, in_fence: bool) -> tuple[str, bool]:
    if line.strip().startswith("```"):
        return "", not in_fence
    if in_fence:
        return "", True
    return re.sub(r"`[^`]*`", "", line), False


def kind_of(path: Path) -> str:
    name = path.name
    parent = path.parent.name
    if name == "SKILL.md":
        return "skill"
    if name in {"AGENTS.md", "CLAUDE.md", "AGENTS.override.md"}:
        return "agents"
    if parent == "agents":
        return "agent"
    if parent == "prompts":
        return "prompt"
    return "doc"


def lint_path(path: Path) -> dict[str, list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"errors": [f"无法读取: {exc}"], "warnings": []}

    kind = kind_of(path)
    lines = text.splitlines()
    n_lines = sum(1 for line in lines if line.strip() and not line.strip().startswith("```"))
    meta, body = parse_frontmatter(text)

    if kind == "skill":
        name = meta.get("name", "")
        desc = meta.get("description", "")
        if not name:
            errors.append("缺少 frontmatter name")
        elif len(name) > 64 or not NAME_RE.match(name):
            errors.append(f"name 不合法: {name!r} (需小写字母/数字/连字符，≤64)")
        if not desc:
            errors.append("缺少 frontmatter description")
        elif len(desc) > 1024:
            errors.append(f"description 超过 1024 字符 ({len(desc)})")
        elif FLOW_RE.search(desc):
            warnings.append("description 疑似流程摘要: 只写能力一句话 + 何时用")
        if n_lines > 500:
            errors.append(f"SKILL.md 超过 500 行官方红线 ({n_lines})")
        elif n_lines > 120:
            warnings.append(f"SKILL.md 超过个人预算 120 行 ({n_lines})")

    if kind == "agents":
        if n_lines > 150:
            warnings.append(f"AGENTS.md 超过 150 行目标 ({n_lines})")
        if len(text.encode("utf-8")) > 32 * 1024:
            warnings.append("AGENTS.md 超过 32KiB")
    elif kind == "agent" and n_lines > 80:
        warnings.append(f"agent 定义超过 80 行预算 ({n_lines})")
    elif kind == "prompt" and n_lines > 30:
        warnings.append(f"斜杠命令模板超过 30 行预算 ({n_lines})")

    seen: dict[str, int] = {}
    in_fence = False
    for lineno, raw in enumerate(lines, 1):
        stripped, in_fence = strip_code(raw, in_fence)
        line = stripped.strip()
        if not line:
            continue

        norm = re.sub(r"\s+", " ", line)
        if len(norm) >= 25 and not line.startswith(("#", "|", "---")):
            if norm in seen:
                warnings.append(f"重复行: {lineno} 与 {seen[norm]} 相同: {norm[:40]}")
            else:
                seen[norm] = lineno

        if LITERAL_RE.match(line) and not any(ch in line for ch in "{[<$"):
            warnings.append(f"输出模板可能写死固定取值: L{lineno}: {line[:40]}")

        m = EMPHASIS_RE.search(line)
        if m:
            warnings.append(f"大写强调词 {m.group(1)}: L{lineno}，改用行为描述")

    return {"errors": errors, "warnings": warnings}


def iter_targets(args: list[str]) -> list[Path]:
    out: list[Path] = []
    for arg in args:
        p = Path(arg)
        if p.is_dir():
            out.extend(sorted(x for x in p.rglob("*.md") if x.is_file()))
        else:
            out.append(p)
    return out


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    has_error = False
    for path in iter_targets(argv):
        res = lint_path(path)
        for msg in res["errors"]:
            print(f"{path}: ERROR: {msg}")
            has_error = True
        for msg in res["warnings"]:
            print(f"{path}: WARN: {msg}")
    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
