#!/usr/bin/env python3
"""从本机及 NAS 的 pi 会话日志提取某个 slash command 或 skill 的历史使用与用户反馈。

默认同时检查本机和 `nas`（ssh）；只做取数与结构化汇总，不判断语义好坏；结论由调用者读输出后做。
用法:
  python3 history_probe.py <prompt.md|SKILL.md> [--days 90] [--all] [--limit 40] [--feedback 3] [--json] [--no-nas]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

# 测试可覆盖；正常运行时按 pi 的环境变量解析。
SESSIONS: Path | None = None


def pi_agent_dir() -> Path:
    return Path(os.environ.get("PI_CODING_AGENT_DIR") or Path.home() / ".pi" / "agent").expanduser()


def sessions_dir() -> Path:
    if SESSIONS is not None:
        return SESSIONS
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


def msg_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            x.get("text", "") for x in content if isinstance(x, dict) and x.get("type") == "text"
        )
    return ""


def detect_signature(prompt_path: Path) -> str:
    text = prompt_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                lines = lines[i + 1 :]
                break
    others = []
    for sib in prompt_path.parent.glob("*.md"):
        if sib.resolve() != prompt_path.resolve():
            others.append(sib.read_text(encoding="utf-8"))
    for raw in lines:
        s = raw.strip()
        if len(s) < 8 or "$" in s or s.startswith(("```", "#", "|", "-")):
            continue
        if s.startswith("用户指令"):
            continue
        if any(s in o for o in others):
            continue
        return s
    raise SystemExit("无法自动识别模板特征句；请确认模板正文包含不与其他模板重复的句子")


def detect_subagent_type(prompt_path: Path) -> str | None:
    text = prompt_path.read_text(encoding="utf-8")
    m = re.search(r'subagent_type\s*[:=]\s*["\']([A-Za-z0-9_-]+)["\']', text)
    return m.group(1) if m else None


def detect_skill_name(skill_path: Path) -> str:
    text = skill_path.read_text(encoding="utf-8")
    if text.startswith("---\n"):
        for line in text.splitlines()[1:]:
            if line.strip() == "---":
                break
            m = re.match(r"name:\s*(\S+)", line)
            if m:
                return m.group(1).strip('"\'')
    return skill_path.parent.name


def parse_arg(txt: str) -> str:
    m = re.search(r"用户指令:(.*?)(?:\n\n|\n用户指令优先)", txt, re.S)
    return (m.group(1).strip() if m else "")[:200]


def parse_ts(raw: str) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def build_summary(invocations: list[dict]) -> dict:
    calls_dist = Counter(len(x["calls"]) for x in invocations)
    statuses = Counter(s for x in invocations for s in x["statuses"])
    by_project = Counter(x["project"] for x in invocations)
    by_month = Counter(x["ts"][:7] for x in invocations)
    by_host = Counter(x.get("host", "local") for x in invocations)
    return {
        "invocations": len(invocations),
        "calls_dist": dict(sorted(calls_dist.items())),
        "statuses": dict(statuses),
        "by_project": dict(by_project.most_common(12)),
        "by_month": dict(sorted(by_month.items())),
        "by_host": dict(sorted(by_host.items())),
    }


def select_cases(
    invocations: list[dict],
    all_cases: bool,
    limit: int,
    subagent_type: str | None = None,
) -> list[dict]:
    def bad_calls(x: dict) -> bool:
        if subagent_type:
            return len(x["calls"]) != 1
        return len(x["calls"]) > 1

    anomalies = [
        x for x in invocations
        if bad_calls(x)
        or x["feedback"]
        or any(s != "completed" for s in x["statuses"])
    ]
    if all_cases:
        return invocations
    return anomalies[-limit:] if limit > 0 else []


def scan_prompt(
    prompt_path: Path,
    days: int,
    all_cases: bool,
    limit: int,
    feedback_n: int,
    host: str = "local",
    meta: dict | None = None,
) -> dict:
    if meta is not None:
        kind = meta["kind"]
        skill_name = meta.get("name", "")
        signature = meta.get("signature", "")
        subagent_type = meta.get("subagent_type")
    else:
        kind = "skill" if prompt_path.name == "SKILL.md" else "prompt"
        skill_name = detect_skill_name(prompt_path) if kind == "skill" else ""
        signature = detect_signature(prompt_path) if kind == "prompt" else ""
        subagent_type = detect_subagent_type(prompt_path)
    cutoff_date = None if days <= 0 else datetime.now().astimezone().date() - timedelta(days=days - 1)

    invocations = []
    base = sessions_dir()
    files = [f for f in base.rglob("*.jsonl") if kind == "skill" or "/tasks/" not in f.as_posix()]
    for f in files:
        entries = []
        cwd = ""
        for line in f.open(encoding="utf-8", errors="ignore"):
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            if o.get("type") == "session" and not cwd:
                cwd = o.get("cwd", "")
            entries.append(o)
        if is_eval_cwd(cwd):
            continue
        if kind == "skill":
            inv_idx = []
            for i, o in enumerate(entries):
                if o.get("type") != "message":
                    continue
                m = o.get("message", {})
                role = m.get("role")
                c = m.get("content")
                if role == "user":
                    txt = msg_text(c)
                    if f'<skill name="{skill_name}"' in txt or f"/skill:{skill_name}" in txt:
                        inv_idx.append(i)
                elif role == "assistant" and isinstance(c, list):
                    for x in c:
                        if not isinstance(x, dict) or x.get("type") != "toolCall" or x.get("name") != "read":
                            continue
                        args = x.get("arguments", {})
                        if isinstance(args, str):
                            try:
                                args = json.loads(args)
                            except json.JSONDecodeError:
                                args = {}
                        path = str(args.get("path", "")) if isinstance(args, dict) else ""
                        if re.search(rf"(?:^|/)skills/{re.escape(skill_name)}/SKILL\.md$", path):
                            inv_idx.append(i)
                            break
            inv_idx = sorted(set(inv_idx))
        else:
            inv_idx = [
                i for i, o in enumerate(entries)
                if o.get("type") == "message"
                and o.get("message", {}).get("role") == "user"
                and signature in msg_text(o["message"].get("content"))
            ]
        for k, idx in enumerate(inv_idx):
            o = entries[idx]
            ts = o.get("timestamp", "")
            dt = parse_ts(ts)
            if cutoff_date and dt and dt.astimezone().date() < cutoff_date:
                continue
            end = inv_idx[k + 1] if k + 1 < len(inv_idx) else len(entries)
            args = parse_arg(msg_text(o["message"].get("content"))) if kind == "prompt" else ""
            calls = []
            statuses = []
            record_statuses = []
            last_status_idx = None
            assistant_notes = []
            final_assistant = ""
            for j in range(idx + 1, end):
                eo = entries[j]
                if eo.get("type") == "custom" and eo.get("customType") == "subagents:record":
                    d = eo.get("data", {})
                    if subagent_type and d.get("type") == subagent_type:
                        st = d.get("status", "")
                        tb = d.get("turnBudget") or {}
                        if tb.get("phase") and tb.get("phase") != "within":
                            st = f"{st} ({tb['phase']})"
                        record_statuses.append(st)
                        last_status_idx = j
                    continue
                if eo.get("type") != "message":
                    continue
                m = eo.get("message", {})
                role = m.get("role")
                c = m.get("content")
                txt = msg_text(c)
                if role == "assistant":
                    if txt.strip():
                        final_assistant = txt.strip()
                        if re.search(r"wrapped up|aborted|续跑|重新委派|未完成|失败|异常", txt, re.I):
                            assistant_notes.append({"ts": eo.get("timestamp", ""), "text": txt.strip()[:240]})
                    if isinstance(c, list):
                        for x in c:
                            if not isinstance(x, dict) or x.get("type") != "toolCall" or x.get("name") != "subagent":
                                continue
                            args_raw = x.get("arguments", "")
                            if isinstance(args_raw, str):
                                try:
                                    ad = json.loads(args_raw)
                                except json.JSONDecodeError:
                                    ad = {}
                            elif isinstance(args_raw, dict):
                                ad = args_raw
                            else:
                                ad = {}
                            if subagent_type and ad.get("subagent_type") != subagent_type:
                                continue
                            calls.append({"subagent_type": ad.get("subagent_type"), "max_turns": ad.get("max_turns"), "resume": bool(ad.get("resume"))})
                elif role == "toolResult":
                    if subagent_type:
                        mm = re.search(rf"Type: {re.escape(subagent_type)} \| Status: ([^|\n]+)", txt)
                    else:
                        mm = re.search(r"Type: \S+ \| Status: ([^|\n]+)", txt)
                    if mm:
                        statuses.append(mm.group(1).strip())
                        last_status_idx = j
                else:
                    continue
            if record_statuses:
                statuses = record_statuses
            start = (last_status_idx + 1) if last_status_idx is not None else idx + 1
            feedback = []
            for j in range(start, end):
                eo = entries[j]
                if eo.get("type") != "message" or eo.get("message", {}).get("role") != "user":
                    continue
                tt = msg_text(eo["message"].get("content")).strip()
                if not tt or tt.startswith(("用户指令:", "<skill")):
                    continue
                feedback.append({"ts": eo.get("timestamp", ""), "text": tt[:1200]})
                if len(feedback) >= feedback_n:
                    break
            project = cwd.rstrip("/").split("/")[-1] if cwd else f.parent.name
            invocations.append({
                "ts": ts,
                "host": host,
                "project": project,
                "args": args,
                "calls": calls,
                "statuses": statuses,
                "assistant_notes": assistant_notes,
                "final_assistant": final_assistant[:600],
                "feedback": feedback,
                "file": str(f),
            })

    invocations.sort(key=lambda x: x["ts"])
    return {
        "target_kind": kind,
        "target_name": skill_name,
        "prompt": str(prompt_path),
        "signature": signature,
        "subagent_type": subagent_type,
        "days": days,
        "invocations": invocations,
        "summary": build_summary(invocations),
        "cases": select_cases(invocations, all_cases, limit, subagent_type),
    }


def merge_reports(local: dict, remote: dict, host: str, all_cases: bool, limit: int) -> dict:
    invocations = sorted(local["invocations"] + remote["invocations"], key=lambda x: x["ts"])
    merged = dict(local)
    merged["invocations"] = invocations
    merged["summary"] = build_summary(invocations)
    merged["cases"] = select_cases(invocations, all_cases, limit, local.get("subagent_type"))
    merged["hosts"] = ["local", host]
    return merged


def probe_nas(local_report: dict, argv: list[str], host: str) -> tuple[dict | None, str | None]:
    meta = {
        "kind": local_report["target_kind"],
        "name": local_report["target_name"],
        "signature": local_report["signature"],
        "subagent_type": local_report["subagent_type"],
    }
    source = Path(__file__).read_text(encoding="utf-8")
    args = [
        "--json", "--no-nas", "--host-label", host,
        "--meta-json", json.dumps(meta, ensure_ascii=False),
        *argv,
        local_report["prompt"],
    ]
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


def render_markdown(report: dict) -> str:
    s = report["summary"]
    window = "all" if report["days"] <= 0 else f"last {report['days']} days"
    ident = f"skill `{report['target_name']}`" if report["target_kind"] == "skill" else f"signature `{report['signature']}`"
    out = [
        f"# History report: {report['prompt']}",
        f"- target: {ident}",
        f"- subagent_type: `{report['subagent_type']}`",
        f"- hosts: {', '.join(report.get('hosts', ['local']))}",
    ]
    if report.get("nas_error"):
        out.append(f"- nas: skipped ({report['nas_error']})")
    out += [
        f"- window: {window}",
        f"- invocations: {s['invocations']}",
        f"- subagent calls per invocation: {s['calls_dist']}",
        f"- statuses: {s['statuses'] or '{} (无该 subagent 结果)'}",
        f"- by project: {s['by_project']}",
        f"- by month: {s['by_month']}",
        f"- by host: {s.get('by_host', {})}",
        "",
        "## Cases (newest last; 含反馈/异常/多调用)",
    ]
    for x in report["cases"]:
        calls = ", ".join(
            f"{c['subagent_type']}" + (f" max_turns={c['max_turns']}" if c.get("max_turns") else "") + (" resume" if c.get("resume") else "")
            for c in x["calls"]
        ) or "direct/no-subagent-call"
        statuses = ",".join(x["statuses"]) or "none"
        out.append(f"\n### {x['ts']} | {x.get('host', 'local')} | {x['project']} | args={x['args']!r} | calls=[{calls}] | statuses=[{statuses}]")
        if x["assistant_notes"]:
            for n in x["assistant_notes"][:2]:
                out.append(f"- note({n['ts']}): {n['text']}")
        for fb in x["feedback"]:
            out.append(f"- user({fb['ts']}): {fb['text'].replace(chr(10), ' ')}")
        if not x["feedback"] and not x["assistant_notes"]:
            out.append("- (no follow-up feedback)")
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("prompt", help="prompt template or SKILL.md path")
    ap.add_argument("--days", type=int, default=90, help="window in days; 0 = all")
    ap.add_argument("--all", action="store_true", help="include all invocations")
    ap.add_argument("--limit", type=int, default=40, help="max cases when not --all")
    ap.add_argument("--feedback", type=int, default=3, help="max user feedback messages after each invocation")
    ap.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    ap.add_argument("--no-nas", action="store_true", help="只查本机会话，不通过 ssh 检查 NAS（默认会查 nas）")
    ap.add_argument("--nas-host", default="nas", help="NAS 的 ssh 主机名（默认 nas）")
    ap.add_argument("--host-label", default="local", help=argparse.SUPPRESS)
    ap.add_argument("--meta-json", help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    meta = None
    if a.meta_json:
        try:
            meta = json.loads(a.meta_json)
        except json.JSONDecodeError as exc:
            print(f"[history_probe] invalid --meta-json: {exc}", file=sys.stderr)
            return 2
    report = scan_prompt(Path(a.prompt).expanduser(), a.days, a.all, a.limit, a.feedback, host=a.host_label, meta=meta)
    report["hosts"] = [a.host_label]
    if not a.no_nas:
        scan_argv = [
            "--days", str(a.days),
            "--limit", str(a.limit),
            "--feedback", str(a.feedback),
        ]
        if a.all:
            scan_argv.append("--all")
        remote, err = probe_nas(report, scan_argv, a.nas_host)
        if remote is not None:
            report = merge_reports(report, remote, a.nas_host, a.all, a.limit)
        else:
            report["nas_error"] = err or "unavailable"
            print(f"[history_probe] nas skipped: {report['nas_error']}", file=sys.stderr)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        sys.stdout.write(render_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
