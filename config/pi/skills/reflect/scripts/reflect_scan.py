#!/usr/bin/env python3
"""扫描本机与 NAS 的 pi 用户消息，供 /skill:reflect 复盘使用。

跳过 /tasks/ 子代理会话、eval 缓存会话、prompt 模板展开（用户指令:）与 <skill 注入；
按本地时区筛选日期，结果写成 JSONL，并打印按主机/项目/日期的摘要。
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path


def pi_agent_dir() -> Path:
    return Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".pi" / "agent").expanduser()


def sessions_dir() -> Path:
    override = os.environ.get("PI_CODING_AGENT_SESSION_DIR")
    return Path(override).expanduser() if override else pi_agent_dir() / "sessions"


def is_eval_cwd(cwd: str) -> bool:
    if not cwd:
        return False
    path = Path(cwd)
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "pi"
    try:
        rel = path.resolve().relative_to(cache.resolve())
    except (OSError, ValueError):
        rel = None
    if rel is not None and rel.parts and "eval" in rel.parts[0].lower() and "work" in rel.parts:
        return True
    parts = path.parts
    return "prompts" in parts and "work" in parts


def write_jsonl(records: list[dict], out_arg: str | None) -> Path:
    data = "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + ("\n" if records else "")
    if out_arg is None:
        fd, name = tempfile.mkstemp(prefix="reflect-messages-", suffix=".jsonl")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        return Path(name)
    target = Path(out_arg).expanduser()
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(tmp_name, target)
    except OSError:
        with contextlib.suppress(OSError):
            os.unlink(tmp_name)
        raise
    return target


def msg_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text", "")))
        return "\n".join(parts)
    return ""


def parse_ts(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def scan_sessions(since: date | None, host: str) -> list[dict]:
    records: list[dict] = []
    sessions = sessions_dir()
    if not sessions.exists():
        return records
    for path in sorted(sessions.rglob("*.jsonl")):
        if "/tasks/" in path.as_posix():
            continue
        cwd = ""
        session_id = path.stem
        try:
            lines = path.open(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        with lines:
            for line in lines:
                if '"type":"session"' in line and not cwd:
                    try:
                        header = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    cwd = str(header.get("cwd", ""))
                    session_id = str(header.get("id") or session_id)
                    if is_eval_cwd(cwd):
                        break
                    continue
                if '"role":"user"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if entry.get("type") != "message":
                    continue
                message = entry.get("message", {})
                if message.get("role") != "user":
                    continue
                text = msg_text(message.get("content")).strip()
                if not text or text.startswith(("用户指令:", "<skill")):
                    continue
                dt = parse_ts(str(entry.get("timestamp", "")))
                if dt is None:
                    continue
                local_dt = dt.astimezone()
                if since is not None and local_dt.date() < since:
                    continue
                project = cwd.rstrip("/").split("/")[-1] if cwd else path.parent.name
                records.append({
                    "host": host,
                    "ts": entry.get("timestamp", ""),
                    "date": local_dt.date().isoformat(),
                    "project": project,
                    "session": session_id,
                    "text": text,
                    "chars": len(text),
                })
    return records


def probe_nas(since: date | None, host: str) -> tuple[list[dict] | None, str | None]:
    source = Path(__file__).read_text(encoding="utf-8")
    args = ["--remote-json", "--host-label", host]
    args += ["--all"] if since is None else ["--since", since.isoformat()]
    remote_cmd = "python3 - " + " ".join(shlex.quote(x) for x in args)
    try:
        proc = subprocess.run(
            ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host, remote_cmd],
            input=source,
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if proc.returncode != 0:
        err = proc.stderr.strip().splitlines()
        return None, err[-1] if err else f"ssh exit {proc.returncode}"
    try:
        return json.loads(proc.stdout), None
    except json.JSONDecodeError as exc:
        return None, f"invalid remote JSON: {exc}"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="扫描 /skill:reflect 需要的本机+NAS 用户消息")
    ap.add_argument("--since", help="起始日期 YYYY-MM-DD（按本地时区，含当天）")
    ap.add_argument("--days", type=int, help="最近 N 天（含今天）")
    ap.add_argument("--all", action="store_true", help="扫描全部历史")
    ap.add_argument("--no-nas", action="store_true", help="不检查 NAS")
    ap.add_argument("--nas-host", default="nas", help="NAS 的 ssh 主机名（默认 nas）")
    ap.add_argument("--out", default=None, help="输出 JSONL 路径（默认在临时目录生成 0600 文件并打印路径）")
    ap.add_argument("--host-label", default="local", help=argparse.SUPPRESS)
    ap.add_argument("--remote-json", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)

    provided = sum((bool(a.since), a.days is not None, a.all))
    if provided > 1:
        ap.error("--since / --days / --all 只能给一个")
    since = None
    if a.all:
        pass
    elif a.days is not None:
        if a.days < 1:
            ap.error("--days 需要正整数")
        since = datetime.now(UTC).astimezone().date() - timedelta(days=a.days - 1)
    elif a.since:
        try:
            since = date.fromisoformat(a.since)
        except ValueError:
            ap.error(f"--since 需要 YYYY-MM-DD: {a.since}")
    elif not a.remote_json:
        ap.error("必须给 --since/--days/--all")

    records = scan_sessions(since, a.host_label)
    if a.remote_json:
        print(json.dumps(records, ensure_ascii=False))
        return 0

    hosts = ["local"]
    nas_error = None
    if not a.no_nas:
        remote, nas_error = probe_nas(since, a.nas_host)
        if remote is not None:
            records.extend(remote)
            hosts.append(a.nas_host)
        else:
            nas_error = nas_error or "unavailable"
            print(f"[reflect_scan] nas skipped: {nas_error}", file=sys.stderr)

    records.sort(key=lambda r: r["ts"])
    try:
        out = write_jsonl(records, a.out)
    except OSError as exc:
        print(f"[reflect_scan] 写输出失败: {exc}", file=sys.stderr)
        return 1

    by_host = Counter(r["host"] for r in records)
    by_project = Counter(r["project"] for r in records)
    by_date = Counter(r["date"] for r in records)
    sessions = {(r["host"], r["session"]) for r in records}
    start = "all" if since is None else since.isoformat()
    print(f"范围: {start} .. {datetime.now(UTC).astimezone().date().isoformat()}（本地时区）")
    print(f"主机: {', '.join(hosts)}")
    if nas_error:
        print(f"nas: skipped ({nas_error})")
    print(f"会话: {len(sessions)}; 用户消息: {len(records)}")
    print(f"按主机: {dict(sorted(by_host.items()))}")
    print(f"按项目: {dict(by_project.most_common(20))}")
    print(f"按日期: {dict(sorted(by_date.items()))}")
    print(f"输出: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
