#!/usr/bin/env python3
# shc-harness harness_guard.py — Claude Code hook. make_phases.py가 .claude/settings.json에 연결한다.
"""python3 scripts/harness_guard.py pre   (PreToolUse: 보호 파일 수정 막기)
python3 scripts/harness_guard.py stop  (Stop: 진행 중 Phase가 검증을 통과하지 않았으면 한 번 되돌려 보냄)
종료 코드 2 = 막음(이유는 stderr로 Claude에게 전달), 0 = 통과.
사람이 직접 바꿔야 할 때는 터미널에서 파일을 고치면 된다(hook은 Claude의 도구 호출에만 걸린다).
"""
import glob
import json
import os
import re
import subprocess
import sys

FIXED = ["scripts/execute.py", "scripts/harness_checks.py", "scripts/harness_guard.py", ".claude/settings.json",
         "Agent.md", "AGENT.md", "AGENTS.md", "agent.md", "Agents.md"]  # 최상위 규칙은 사람만 고친다
PHASE_FILES = ("status.json", "locks.json", "phases.json")
WRITE_OPS = re.compile(r"(>>?|\btee\b|\bsed\s+-i|\bperl\s+-i|\brm\b|\bmv\b|\bcp\b|\btruncate\b|\bdd\b|\bchmod\b|\bln\b|git\s+(checkout|restore|rm)\b)")


def root_of(data):
    return os.path.abspath(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd())


def protected(root):
    out = set(FIXED)
    for base in glob.glob(os.path.join(root, "phases", "*")):
        rel = os.path.relpath(base, root).replace(os.sep, "/")
        for n in PHASE_FILES:
            out.add(f"{rel}/{n}")
        lp = os.path.join(base, "locks.json")
        if os.path.exists(lp):
            try:
                with open(lp, encoding="utf-8") as fp:
                    out.update(json.load(fp).keys())
            except (ValueError, OSError):
                pass
    return out


def is_protected(rel, prot):
    rel = os.path.normpath(rel).replace(os.sep, "/")
    return rel in prot or rel.startswith("data/raw/")


def block(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(2)


def pre(data):
    root = root_of(data)
    prot = protected(root)
    tool, ti = data.get("tool_name", ""), data.get("tool_input") or {}
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        fp = ti.get("file_path") or ti.get("notebook_path") or ""
        rel = os.path.relpath(os.path.abspath(os.path.join(root, fp)), root)
        if not rel.startswith("..") and is_protected(rel, prot):
            block(f"하네스 보호 파일이라 고칠 수 없어요: {rel}. 상태는 execute.py만 쓰고, 원본 데이터·잠긴 분할·지표 설정은 사람 확인 뒤 사람이 바꿉니다. 이유를 사용자에게 알리세요.")
    elif tool == "Bash":
        cmd = ti.get("command") or ""
        if re.search(r"scripts/execute\.py\b", cmd) and not WRITE_OPS.search(cmd.replace("2>&1", "")):
            return
        hits = [p for p in prot if p in cmd] + (["data/raw/"] if "data/raw/" in cmd else [])
        if hits and WRITE_OPS.search(cmd.replace("2>&1", "")):
            block(f"하네스 보호 파일을 바꾸는 명령이라 막았어요: {', '.join(sorted(hits)[:3])}. 필요하면 사용자에게 이유를 알리고 직접 바꿔 달라고 하세요.")


def stop(data):
    if data.get("stop_hook_active"):
        return  # 이미 한 번 되돌려 보냈다. 무한 반복 방지
    root = root_of(data)
    for sp in glob.glob(os.path.join(root, "phases", "*", "status.json")):
        task = os.path.basename(os.path.dirname(sp))
        try:
            with open(sp, encoding="utf-8") as fp:
                st = json.load(fp)
        except (ValueError, OSError):
            continue
        running = [n for n, s in st.items() if s.get("state") == "running"]
        for n in running:
            r = subprocess.run([sys.executable, os.path.join(root, "scripts", "execute.py"), task, "check", n, "--dry"],
                               cwd=root, capture_output=True, text=True, timeout=1800)
            out = (r.stdout + r.stderr).strip()[-1500:]
            if r.returncode != 0:
                block(f"[하네스] {task} Phase {n}이 진행 중인데 검증을 통과하지 못했어요:\n{out}\n고쳐서 `python3 scripts/execute.py {task} check {n}`을 통과시키거나, 사용자 확인이 필요하면 그 이유를 말하고 멈추세요.")
            block(f"[하네스] {task} Phase {n}은 검증을 통과할 상태인데 기록되지 않았어요. `python3 scripts/execute.py {task} check {n}`으로 기록·커밋하고 마무리하세요.")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    if mode == "pre":
        pre(data)
    elif mode == "stop":
        stop(data)


if __name__ == "__main__":
    main()
