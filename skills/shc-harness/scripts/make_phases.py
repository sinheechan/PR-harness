"""하네스 → 프로젝트 실행 준비. 하네스를 적용할 때 한 번 돌린다.

사용: python3 make_phases.py bundle.json 프로젝트폴더 작업명 [--force]
bundle.json = {"harness": {...}, "doc": {...} 또는 null, "skills": [{name, pass}, ...]}
  (관리실 db의 harnesses/{id}, docs/{doc}, skills 문서 data)

하는 일:
- 폴더 구조 만들기 (DOCS 문서 folders 기준, 없으면 하네스 folders)
- docs/PRD.md 쓰기 (DOCS 문서가 있을 때)
- phases/작업명/phases.json, status.json, Phase별 md 만들기
- scripts/execute.py·harness_checks.py·harness_guard.py 복사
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
       "S5": "전처리·피처", "S6": "모델 학습", "S7": "결과·오류 분석", "S8": "서빙·UI·배포", "S9": "운영 모니터링", "S10": "회고"}
MARK = "<!-- shc-harness: 관리실 DOCS에서 만든 파일. 고치려면 관리실에서 고친다 -->"
DOCF = [("goal", "목표"), ("features", "핵심기능"), ("exclude", "제외사항")]


def arr(v):
    return v if isinstance(v, list) else []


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

    folders = norm_folders(arr(doc.get("folders")) if doc else arr(h.get("folders")))
    for f in folders:
        os.makedirs(os.path.join(root, f), exist_ok=True)

    made = []
    if doc:
        prd = os.path.join(root, "docs", "PRD.md")
        if not os.path.exists(prd) or MARK in open(prd, encoding="utf-8").read():
            body = [MARK, f"# PRD: {doc.get('name')}", ""]
            for f, t in DOCF:
                body += [f"## {t}", (doc.get(f) or "").strip() or "(비어 있음)", ""]
            write(prd, "\n".join(body))
            made.append("docs/PRD.md")

    base = os.path.join(root, "phases", task)
    if os.path.exists(os.path.join(base, "phases.json")) and not force:
        sys.exit(f"phases/{task}/ 가 이미 있어요. 다시 만들려면 --force")
    phases = []
    for i, f in enumerate(arr(h.get("flow")), 1):
        stage = f.get("stage", "")
        skills = [{"name": k.get("name"), "inject": k.get("inject", ""), "pass": k.get("pass") or passes.get(k.get("name"), "")}
                  for k in arr(f.get("skills"))]
        phases.append({"n": i, "stage": stage, "name": f"{stage} {STN.get(stage, '')}".strip(),
                       "out": f.get("out", ""), "check": f.get("check", ""), "skills": skills})
    if not phases:
        sys.exit("하네스에 작업 플로우가 없어요")
    for p in phases:  # 단계별 결과 폴더 pip_result/S번호 (검증 명령이 같이 보는 단계도)
        for st in {p["stage"], *re.findall(r"harness_checks\.py (S\d+)", p["check"] or "")}:
            os.makedirs(os.path.join(root, harness_checks.RES, st), exist_ok=True)
    plan = {"task": task, "harness": h.get("name"), "harness_version": b.get("version"), "prd": doc.get("name") if doc else None,
            "created": time.strftime("%Y-%m-%d %H:%M:%S"), "folders": folders, "phases": phases}
    if os.path.isdir(base) and force:
        for n in os.listdir(base):
            if n.endswith(".md") or n in ("phases.json", "status.json"):
                os.remove(os.path.join(base, n))
    write(os.path.join(base, "phases.json"), json.dumps(plan, ensure_ascii=False, indent=2) + "\n")
    write(os.path.join(base, "status.json"), json.dumps({str(p["n"]): {"state": "pending"} for p in phases}, ensure_ascii=False, indent=2) + "\n")
    for p in phases:
        lines = [f"# Phase {p['n']}: {p['name']}", "", f"- 산출물: {p['out'] or '없음'}", f"- 검증 명령: `{p['check']}`" if p["check"] else "- 검증 명령: 없음 (산출물·폴더만 확인)", ""]
        if p["skills"]:
            lines.append("## 스킬")
            for k in p["skills"]:
                lines.append(f"- {k['name']}: {k['inject'] or '기본 동작'}" + (f"\n  - 통과 조건: {' / '.join(k['pass'].splitlines())}" if k["pass"] else ""))
            lines.append("")
        lines += harness_checks.phase_spec_md(p["stage"])
        lines += ["## 계획", "(Phase를 시작하기 전에 Claude가 채운다)", "", "## 결과", "(execute.py check 결과를 붙인다)", ""]
        write(os.path.join(base, f"phase-{p['n']:02d}-{p['stage']}.md"), "\n".join(lines))
    made.append(f"phases/{task}/ (Phase {len(phases)}개)")

    here = os.path.dirname(os.path.abspath(__file__))
    for name in ("execute.py", "harness_checks.py", "harness_guard.py"):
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
