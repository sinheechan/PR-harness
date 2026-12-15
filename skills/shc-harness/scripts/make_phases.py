"""하네스 → 프로젝트 실행 준비. 하네스를 적용할 때 한 번 돌린다.

사용: python3 make_phases.py bundle.json 프로젝트폴더 작업명 [--force]
bundle.json = {"harness": {...}, "agent": "관리실 Agent.md 내용", "stages": [단계 라이브러리], "doc": {...} 또는 null, "skills": [{name, pass}, ...]}
  (관리실 db의 harnesses/{id}, stages 전체, docs/{doc}, skills 문서 data)
하네스 flow 항목은 바꾼 칸만 들고 있다: 없는 out·check·skills는 단계 라이브러리 값을 쓴다.
하네스 project(목표·성공 기준·데이터·제외)가 PRD가 된다. DOCS가 연결돼 있으면 빈 칸만 DOCS로 채운다.

하는 일:
- 폴더 구조 만들기: md에 적은 폴더·파일(h.tree)만 + 단계 산출물이 들어갈 폴더. 기본 폴더는 없다
  (md에 적은 .md·.txt 파일은 설명 한 줄을 넣어 만들고, 다른 파일은 목록에만 둔다)
- phases/작업명/PRD.md 쓰기 (하네스 project 또는 DOCS + 폴더 구조)
- phases/작업명/phases.json, status.json, Phase별 md 만들기
- scripts/execute.py·harness_checks.py·harness_guard.py·make_report.py 복사
- .claude/settings.json에 hook 연결 (보호 파일 수정 막기, 진행 중 Phase 검증 전 멈춤 방지). 기존 설정은 유지
이미 있는 phases/작업명/ 은 --force 없이는 덮어쓰지 않는다.
"""
import json
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_checks  # noqa: E402  같은 폴더의 단계 검수표

STN = {"S0": "목적·의도(→S1)", "S1": "도메인 분석", "S2": "데이터 카탈로그", "S3": "데이터 품질", "S4": "평가 설계",
       "S5": "전처리·피처", "S6": "모델 학습", "S7": "결과·오류 분석", "S8": "서빙·UI·배포", "S9": "운영 모니터링", "S10": "회고", "S11": "보고서 작성"}
MARK = "<!-- shc-harness: 관리실 DOCS에서 만든 파일. 고치려면 관리실에서 고친다 -->"
DOCF = [("goal", "목표"), ("criteria", "성공 기준"), ("data", "데이터"), ("features", "핵심기능"), ("exclude", "제외사항")]
BASEF = ["docs", "data", "data/raw", "src", "tests", "pip_result", "phases"]
AGENT_NAMES = ["Agent.md", "AGENT.md", "AGENTS.md", "agent.md", "Agents.md"]
AGENT_DEFAULT = """# Agent.md — 최상위 규칙
<!-- shc-harness가 만든 기본본. 프로젝트에 맞게 사람이 고친다. 하네스의 모든 규칙·스킬 주입보다 우선한다 (사용자의 지금 지시만 이보다 앞선다). -->

- 모르는 수치·사실은 지어내지 않고 '확인 안 됨'으로 둔다.
- 정해진 폴더 구조만 쓰고, 새 폴더가 필요하면 먼저 묻는다.
- 검사를 통과시키려고 검사 스크립트·상태 파일·잠긴 설정·원본 데이터를 고치지 않는다.
- 되돌리기 어려운 일(삭제·덮어쓰기·외부 전송)은 하기 전에 묻는다.
"""
AGENT_RULE = ["## 최상위 규칙", "먼저 `{name}`를 읽는다. 이 Phase의 규칙·스킬 주입과 부딪히면 `{name}`를 따른다 (사용자의 지금 지시만 그보다 앞선다).", ""]


def resolve(f, lib):
    """flow 항목 = 단계 라이브러리 기본값 + 하네스에서 바꾼 칸"""
    st = f.get("stage", "")
    L = lib.get(st, {})
    known = bool(L) or st in harness_checks.SPEC  # 라이브러리에 없는 단계(W1 등)는 md에 적은 값만 쓴다
    return {"stage": st, "name": f.get("name") or L.get("name") or STN.get(st, ""),
            "out": f.get("out") or L.get("out") or harness_checks.DEFAULT_OUT.get(st, ""),
            "check": f["check"] if "check" in f else (L.get("check") or (f"python3 scripts/harness_checks.py {st}" if known else "")),
            "skills": arr(f["skills"]) if "skills" in f else arr(L.get("skills")),
            "folders": arr(f.get("folders"))}


def arr(v):
    return v if isinstance(v, list) else []


def tree_lines(tree):
    """[{p, d, f}] → md의 'ㄴ' 트리 줄 (같은 형식으로 다시 읽힌다)"""
    out = []
    for e in arr(tree):  # md에 적은 순서 그대로
        parts = e.get("p", "").split("/")
        lv = len(parts) - 1
        line = (("  " * (lv - 1) + "ㄴ ") if lv else "") + parts[-1]
        out.append(line + (f" # {e['d']}" if e.get("d") else ""))
    return out


def norm_folders(lst):
    out = set()
    for f in lst:
        f = str(f).strip().replace("\\", "/").strip("/")
        if not f or ".." in f.split("/"):
            continue
        parts = f.split("/")
        for i in range(1, len(parts) + 1):
            out.add("/".join(parts[:i]))
    return sorted(out)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(text)


def install_hooks(root):
    path = os.path.join(root, ".claude", "settings.json")
    cfg = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fp:
            cfg = json.load(fp)
    hooks = cfg.setdefault("hooks", {})
    want = {
        "PreToolUse": {"matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash",
                       "hooks": [{"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR/scripts/harness_guard.py" pre'}]},
        "Stop": {"hooks": [{"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR/scripts/harness_guard.py" stop', "timeout": 1800}]},
    }
    for ev, entry in want.items():
        lst = hooks.setdefault(ev, [])
        if not any("harness_guard.py" in h.get("command", "") for e in lst for h in e.get("hooks", [])):
            lst.append(entry)
    write(path, json.dumps(cfg, ensure_ascii=False, indent=2) + "\n")
    return ".claude/settings.json (hook)"


def main():
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    bundle_path, root, task = sys.argv[1], os.path.abspath(sys.argv[2]), sys.argv[3]
    force = "--force" in sys.argv
    if not re.fullmatch(r"[\w가-힣.-]+", task):
        sys.exit("작업명은 글자·숫자·-·_ 만 써요")
    with open(bundle_path, encoding="utf-8") as fp:
        b = json.load(fp)
    h, doc = b.get("harness") or {}, b.get("doc")
    passes = {s.get("name"): s.get("pass", "") for s in arr(b.get("skills"))}
    lib = {s.get("stage"): s for s in arr(b.get("stages"))}
    flow = [resolve(f, lib) for f in arr(h.get("flow"))]
    pj = {k: (v or "").strip() for k, v in (h.get("project") or {}).items()}
    if any(pj.values()):
        doc = dict(doc or {}, name=h.get("name") or (doc or {}).get("name"))
        doc.update({k: v for k, v in pj.items() if v})

    # 폴더 = md에 적은 것(tree·folders) + 단계 md의 '- 폴더:' + 단계 산출물이 들어갈 폴더. 기본 폴더는 만들지 않는다
    tree = arr(h.get("tree"))
    mine = [e["p"] for e in tree if not e.get("f")] + [os.path.dirname(e["p"]) for e in tree if e.get("f")] + arr(h.get("folders"))
    if not mine and doc:  # 옛 하네스: DOCS 폴더 구조
        mine = arr(doc.get("folders"))
    outs = [os.path.dirname(f["out"].rstrip("/")) if not f["out"].endswith("/") else f["out"] for f in flow if f.get("out")]
    folders = norm_folders(mine + [x for f in flow for x in f["folders"]] + outs)
    for f in folders:
        os.makedirs(os.path.join(root, f), exist_ok=True)

    made = []
    for e in tree:  # md에 적은 파일: .md·.txt만 설명을 넣어 만든다 (있으면 그대로)
        fp_ = os.path.join(root, e["p"])
        if e.get("f") and not os.path.exists(fp_) and os.path.splitext(fp_)[1].lower() in (".md", ".txt"):
            write(fp_, f"# {os.path.basename(fp_)}\n\n> {e.get('d') or '설명 없음'}\n")
            made.append(e["p"])

    base = os.path.join(root, "phases", task)
    if os.path.exists(os.path.join(base, "phases.json")) and not force:
        sys.exit(f"phases/{task}/ 가 이미 있어요. 다시 만들려면 --force")
    os.makedirs(base, exist_ok=True)
    if doc or tree:  # PRD는 하네스 폴더(phases/작업명/) 안에 둔다 → 프로젝트에 docs/ 같은 기본 폴더가 생기지 않는다
        body = [MARK, f"# PRD: {(doc or {}).get('name') or h.get('name')}", ""]
        for f, t in DOCF:
            v = ((doc or {}).get(f) or "").strip()
            if v or f in ("goal", "exclude"):
                body += [f"## {t}", v or "(비어 있음)", ""]
        body += ["## 폴더 구조 (이 구조만 쓴다. 새 폴더가 필요하면 먼저 묻는다)", "```", *(tree_lines(tree) or folders), "```", ""]
        write(os.path.join(base, "PRD.md"), "\n".join(body))
        made.insert(0, f"phases/{task}/PRD.md")
    # 최상위 규칙: 관리실 MD 탭의 Agent.md(bundle["agent"])를 프로젝트 루트 Agent.md로 둔다
    mark = "<!-- shc-harness: 관리실 MD 탭의 Agent.md에서 만든 파일. 고치려면 관리실에서 고친다 -->"
    site_agent = (b.get("agent") or "").strip()
    ap = os.path.join(root, "Agent.md")
    old = open(ap, encoding="utf-8", errors="replace").read() if os.path.isfile(ap) else None
    if site_agent:
        if old is not None and mark not in old and not os.path.exists(os.path.join(root, "Agent.project.md")):
            with open(os.path.join(root, "Agent.project.md"), "w", encoding="utf-8") as fp:
                fp.write(old)  # 프로젝트에 원래 있던 규칙은 보존 (관리실 Agent.md 다음으로 읽음)
            made.append("Agent.project.md (원래 있던 Agent.md 보존)")
        with open(ap, "w", encoding="utf-8") as fp:
            fp.write(mark + "\n" + site_agent + "\n")
        made.append("Agent.md (관리실 최상위 규칙)")
    elif old is None and not any(os.path.isfile(os.path.join(root, n)) for n in AGENT_NAMES):
        with open(ap, "w", encoding="utf-8") as fp:
            fp.write(AGENT_DEFAULT)
        made.append("Agent.md (기본본, 관리실 MD 탭의 Agent.md를 채우면 그걸로 바뀜)")
    agent = next((n for n in AGENT_NAMES if os.path.isfile(os.path.join(root, n))), "Agent.md")
    extra = [n for n in AGENT_NAMES + ["Agent.project.md"] if n != agent and os.path.isfile(os.path.join(root, n))]

    phases = []
    for i, f in enumerate(flow, 1):
        stage = f.get("stage", "")
        skills = [{"name": k.get("name"), "inject": k.get("inject", ""), "pass": k.get("pass") or passes.get(k.get("name"), "")}
                  for k in arr(f.get("skills"))]
        phases.append({"n": i, "stage": stage, "name": f"{stage} {f.get('name') or STN.get(stage, '')}".strip(),
                       "out": f.get("out", ""), "check": f.get("check", ""), "skills": skills})
    if not phases:
        sys.exit("하네스에 작업 플로우가 없어요")
    for p in phases:  # 단계별 결과 폴더 pip_result/S번호 (검증 명령이 같이 보는 단계도)
        for st in {p["stage"], *re.findall(r"harness_checks\.py (S\d+)", p["check"] or "")}:
            os.makedirs(os.path.join(root, harness_checks.RES, st), exist_ok=True)
    plan = {"task": task, "harness": h.get("name"), "harness_version": b.get("version"), "agent_md": agent, "agent_extra": extra, "prd": doc.get("name") if doc else None,
            "created": time.strftime("%Y-%m-%d %H:%M:%S"), "folders": folders, "phases": phases}
    if os.path.isdir(base) and force:
        for n in os.listdir(base):
            if n.endswith(".md") or n in ("phases.json", "status.json"):
                os.remove(os.path.join(base, n))
    write(os.path.join(base, "phases.json"), json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    write(os.path.join(base, "status.json"), json.dumps({str(p["n"]): {"state": "pending"} for p in phases}, ensure_ascii=False, indent=2) + "\n")
    for p in phases:
        lines = [f"# Phase {p['n']}: {p['name']}", "", f"- 산출물: {p['out'] or '없음'}", f"- 검증 명령: `{p['check']}`" if p["check"] else "- 검증 명령: 없음 (산출물·폴더만 확인)", ""]
        lines += [x.format(name=agent) for x in AGENT_RULE]
        if extra:
            lines[-1:-1] = [f"프로젝트 추가 규칙: {', '.join(extra)} (Agent.md 다음 순서로 읽는다)"]
        if p["skills"]:
            lines.append("## 스킬")
            for k in p["skills"]:
                lines.append(f"- {k['name']}: {k['inject'] or '기본 동작'}" + (f"\n  - 통과 조건: {' / '.join(k['pass'].splitlines())}" if k["pass"] else ""))
            lines.append("")
        if p["stage"] in ("S1", "S4") and pj.get("criteria"):
            lines += [f"- 프로젝트 성공 기준 (하네스): {pj['criteria']}", ""]
        lines += harness_checks.phase_spec_md(p["stage"])
        lines += ["## 계획", "(Phase를 시작하기 전에 Claude가 채운다)", "", "## 결과", "(execute.py check 결과를 붙인다)", ""]
        write(os.path.join(base, f"phase-{p['n']:02d}-{p['stage']}.md"), "\n".join(lines))
    made.append(f"phases/{task}/ (Phase {len(phases)}개)")

    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("execute.py", "harness_checks.py", "harness_guard.py", "make_report.py"):
        dst = os.path.join(root, "scripts", name)
        if os.path.exists(dst) and "shc-harness" not in open(dst, encoding="utf-8", errors="replace").read(400):
            sys.exit(f"scripts/{name} 가 다른 파일이에요. 덮어쓰지 않았어요")
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(here, name), dst)
        made.append(f"scripts/{name}")
    made.append(install_hooks(root))
    print(json.dumps({"task": task, "phases": len(phases), "folders": len(folders), "made": made}, ensure_ascii=False))


if __name__ == "__main__":
    main()
