"""관리실 DB 덤프(JSON)를 PR-harness 저장소 파일로 바꾼다.

사용: python3 export.py dump.json 저장소폴더 [--synced-at "2026-12-10 11:40"] [--account-skills 동기화폴더]
dump.json = {"harnesses":[...], "mdfiles":[...], "stages":[...], "skills":[...], "templates":[...], "docs":[...], "errors":[...], "changes":[...]}
각 항목은 db 문서의 data(+id). changes 중 synced가 false인 것만 CHANGELOG에 추가한다.
표준 라이브러리만 쓴다 (폐쇄망 PC에서도 실행 가능).
"""
import json
import os
import re
import shutil
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_phases import norm_folders, resolve, tree_lines  # noqa: E402  단계 라이브러리 해석은 make_phases와 같은 함수

STG = [
    ("S0", "목적·의도"), ("S1", "도메인 분석"), ("S2", "데이터 카탈로그"), ("S3", "데이터 품질"),
    ("S4", "평가 설계"), ("S5", "전처리·피처"), ("S6", "모델 학습"), ("S7", "결과·오류 분석"),
    ("S8", "서빙·UI·배포"), ("S9", "운영 모니터링"), ("S10", "회고"), ("S11", "보고서 작성"),
]
STN = dict(STG)
KIND = {"harnesses": "하네스", "skills": "스킬", "templates": "프롬프트 양식"}
MANAGED = ["harnesses", "md", "stages", "skills", "prompts", "docs", "templates", "account-skills", "data"]  # templates·account-skills는 옛 구조 정리용


def slug(name, used):
    s = re.sub(r"\s+", "-", str(name).strip())
    s = "".join(ch for ch in s if ch.isalnum() or ch in "-_.")
    s = s.strip(".") or "untitled"
    base = s
    n = 2
    while s.lower() in used:
        s = f"{base}-{n}"
        n += 1
    used.add(s.lower())
    return s


def arr(v):
    return v if isinstance(v, list) else []


def rule_of(r, templates):
    if r.get("ref"):
        t = templates.get(r["ref"])
        if not t:
            return {"name": "삭제된 양식", "text": "", "tpl": True}
        return {"name": t.get("name", ""), "text": t.get("text", ""), "tpl": True}
    return {"name": r.get("name") or "직접 쓴 규칙", "text": r.get("text", ""), "tpl": False}


def skill_pass(k, skills_by_name):
    if k.get("pass"):
        return k["pass"]
    s = skills_by_name.get(k.get("name"))
    return (s or {}).get("pass", "")


DOCF = [("goal", "목표"), ("features", "핵심기능"), ("exclude", "제외사항")]


def tree_of(folders):
    return "\n".join("  " * f.count("/") + "- " + f.split("/")[-1] + "/" for f in sorted(folders))


def doc_md(x, lv=1, with_folders=True):
    hd = "#" * lv
    parts = []
    for f, t in DOCF:
        parts.append(f"{hd}# {t}\n{(x.get(f) or '').strip() or '(비어 있음)'}")
        if f == "features" and with_folders:
            parts.append(f"{hd}# 폴더 구조\n{tree_of(arr(x.get('folders'))) or '(정하지 않음)'}")
    return f"{hd} PRD: {x.get('name')}\n\n" + "\n\n".join(parts)


AGENT = {"text": ""}  # 관리실 MD 탭의 Agent.md (최상위 규칙)
LIB = {}  # 단계 라이브러리 (main에서 채움). 하네스 flow는 바꾼 칸만 들고 있어 여기 값으로 채운다
PJF = [("goal", "목표"), ("criteria", "성공 기준"), ("data", "데이터"), ("exclude", "제외")]


def harness_text(h, templates, skills_by_name, docs=None):
    """사이트의 '주입 문구'와 같은 형식."""
    dc = (docs or {}).get(h.get("doc"))
    flow = [resolve(f, LIB) for f in arr(h.get("flow"))]
    if arr(h.get("tree")):  # md에 적은 트리 그대로 (기본 폴더 없음)
        tree = "\n".join(tree_lines(h["tree"]))
    else:
        tree = tree_of(norm_folders((arr(dc.get("folders")) if dc else []) + arr(h.get("folders"))))
    rules = [rule_of(r, templates) for r in arr(h.get("rules"))]
    rules_txt = "\n\n".join(f"### {r['name']}\n{r['text']}" for r in rules if r["text"])
    steps = []
    for i, f in enumerate(flow, 1):
        line = f"{i}. {f.get('stage')} {f.get('name') or STN.get(f.get('stage'), f.get('stage'))}"
        if f.get("out"):
            line += f" → 산출물 {f['out']}"
        if f.get("check"):
            line += f"\n   검증 명령: {f['check']}"
        for k in arr(f.get("skills")):
            line += f"\n   - 스킬 {k.get('name')}: {k.get('inject') or '기본 동작'}"
            p = skill_pass(k, skills_by_name)
            if p:
                line += "\n     통과 조건: " + " / ".join(p.split("\n"))
        steps.append(line)
    used = {f.get("stage") for f in flow}
    skip = [f"{c} {n}" for c, n in STG if c not in used] if flow else []
    out = f"# 하네스: {h.get('name')}"
    if h.get("desc"):
        out += "\n" + h["desc"]
    pj = h.get("project") or {}
    if any((pj.get(k) or "").strip() for k, _ in PJF):
        out += "\n\n## 프로젝트 (프로젝트의 phases/작업명/PRD.md로 둔다)\n" + "\n\n".join(f"### {t}\n{(pj.get(k) or '').strip() or '(비어 있음)'}" for k, t in PJF)
    if dc:
        out += "\n\n## PRD (DOCS · 프로젝트 칸이 비면 이 값)\n" + doc_md(dc, 3, False)
    out += "\n\n## 최상위 규칙 (Agent.md — 프로젝트 루트에 두고 먼저 읽는다. 아래 모든 규칙·스킬 주입보다 우선)\n" + (AGENT["text"].strip() or "프로젝트 루트의 Agent.md를 먼저 읽는다.")
    out += "\n\n## 기본 프롬프트 규칙\n" + (rules_txt or "(없음)")
    out += "\n\n## 폴더 구조 (이 구조만 쓴다. 새 폴더가 필요하면 먼저 묻는다)\n" + (tree or "(정하지 않음)")
    out += ("\n\n## 작업 플로우 (이 순서대로만 진행. 산출물이 없거나 통과 조건을 못 채우면 다음 단계로 가지 않고 이유를 알린다)\n"
            + ("\n".join(steps) or "(정하지 않음)"))
    if skip:
        out += "\n\n## 쓰지 않는 단계\n" + ", ".join(skip)
    return out + "\n"


def harness_md(h, templates):
    """하네스 → md (사이트의 'md 내려받기'와 같은 형식). 단계 칸은 라이브러리와 다른 것만 적는다."""
    pj = h.get("project") or {}
    L = ["---", f"name: {h.get('name', '')}", f"profile: {h.get('profile', '')}", f"status: {h.get('status') or '초안'}"]
    if h.get("desc"):
        L.append("desc: " + str(h["desc"]).replace("\n", " "))
    L += ["---", "", "# 프로젝트"]
    for k, t in PJF:
        L += [f"## {t}", (pj.get(k) or "").strip(), ""]
    L.append("# 규칙")
    L += [f"- 양식: {templates.get(r['ref'], {}).get('name', r['ref'])}" for r in arr(h.get("rules")) if r.get("ref")]
    for r in arr(h.get("rules")):
        if not r.get("ref"):
            L += ["", f"## {r.get('name') or '규칙'}", (r.get("text") or "").strip()]
    L += ["", "# 단계"]
    cell = lambda z: str(z or "").replace("\n", " ").replace("|", "\\|")
    for f in arr(h.get("flow")):
        st, lib = f.get("stage", ""), LIB.get(f.get("stage", ""), {})
        r = resolve(f, LIB)
        L.append(f"## {st} {r['name']}".rstrip())
        if r["out"] and r["out"] != lib.get("out"):
            L.append(f"- 산출물: {r['out']}")
        if "check" in f and f["check"] != lib.get("check"):
            L.append(f"- 검증: {f['check']}")
        if "skills" in f:
            sk = arr(f["skills"])
            L += [("- 스킬: " + " | ".join(cell(z) for z in (k.get("name"), k.get("inject"), k.get("pass")))).rstrip(" |") for k in sk] or ["- 스킬: 없음"]
        if arr(f.get("folders")):
            L.append("- 폴더: " + ", ".join(f["folders"]))
        L.append("")
    if arr(h.get("tree")):
        L += ["# 폴더"] + tree_lines(h["tree"]) + [""]
    elif arr(h.get("folders")):
        L += ["# 폴더"] + list(h["folders"]) + [""]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(L)).strip() + "\n"


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(text)


def main():
    if len(sys.argv) < 3:
        sys.exit("사용: python3 export.py dump.json 저장소폴더 [--synced-at 시각]")
    dump_path, repo = sys.argv[1], sys.argv[2]
    synced_at = ""
    if "--synced-at" in sys.argv:
        synced_at = sys.argv[sys.argv.index("--synced-at") + 1]
    acc_dir = ""
    if "--account-skills" in sys.argv:
        acc_dir = sys.argv[sys.argv.index("--account-skills") + 1]
    with open(dump_path, encoding="utf-8") as fp:
        d = json.load(fp)
    hs = sorted(arr(d.get("harnesses")), key=lambda x: x.get("name", ""))
    sks = sorted(arr(d.get("skills")), key=lambda x: x.get("name", ""))
    tps = sorted(arr(d.get("templates")), key=lambda x: x.get("name", ""))
    ers = arr(d.get("errors"))
    chs = arr(d.get("changes"))
    dcs = sorted(arr(d.get("docs")), key=lambda x: x.get("name", ""))
    docs = {x["id"]: x for x in dcs}
    sts = sorted(arr(d.get("stages")), key=lambda x: int(str(x.get("stage", "S0"))[1:] or 0))
    LIB.update({x.get("stage"): x for x in sts})
    AGENT["text"] = next((x.get("text") or "" for x in arr(d.get("mdfiles")) if x.get("id") == "agent"), "")
    templates = {t["id"]: t for t in tps}
    skills_by_name = {s.get("name"): s for s in sks}

    for m in MANAGED:  # 매번 새로 만들어 삭제가 그대로 반영되게 한다
        shutil.rmtree(os.path.join(repo, m), ignore_errors=True)

    cell = lambda v: str(v or "").replace("|", "\\|").replace("\n", " ")
    link = lambda name, path: f"[{cell(name)}]({quote(path)})"
    h_sl, s_sl, p_sl, d_sl = {}, {}, {}, {}
    for coll, out in ((hs, h_sl), (sks, s_sl), (tps, p_sl), (dcs, d_sl)):
        used = set()
        for x in coll:
            out[x.get("id")] = slug(x.get("name"), used)
    skill_id = {s.get("name"): s.get("id") for s in sks}

    # 계정 스킬 원본 위치 (이름 → 폴더)
    acc_src = {}
    man = os.path.join(acc_dir, "manifest.json") if acc_dir else ""
    if man and os.path.isfile(man):
        with open(man, encoding="utf-8") as fp:
            for x in json.load(fp).get("skills", []):
                if x.get("source") != "plugin":
                    continue
                src = os.path.join(acc_dir, x.get("name", ""))
                if not os.path.isdir(src):
                    src = os.path.join(acc_dir, x.get("skillId", ""))
                if os.path.isdir(src) and not os.path.islink(src):
                    acc_src[x.get("name")] = src

    # 하네스
    h_rows = []
    for h in hs:
        sl = h_sl[h.get("id")]
        base = os.path.join(repo, "harnesses", sl)
        flow = [resolve(f, LIB) for f in arr(h.get("flow"))]
        my_err = sorted([e for e in ers if e.get("hid") == h.get("id")], key=lambda e: e.get("at", ""), reverse=True)
        open_err = sum(1 for e in my_err if e.get("status") != "해결")
        used_sk = sorted({k.get("name") for f in flow for k in arr(f.get("skills"))})
        used_tp = [r["ref"] for r in arr(h.get("rules")) if r.get("ref") in templates]
        body = harness_text(h, templates, skills_by_name, docs)
        body += "\n## 연결\n"
        body += "- PRD: " + (link(docs[h["doc"]].get("name"), f"../../docs/{d_sl[h['doc']]}/") if h.get("doc") in docs else "없음") + "\n"
        body += "- 스킬: " + (", ".join(link(n, f"../../skills/{s_sl[skill_id[n]]}/") if n in skill_id else n for n in used_sk) or "없음") + "\n"
        body += "- 프롬프트: " + (", ".join(link(templates[t].get("name"), f"../../prompts/{p_sl[t]}/") for t in used_tp) or "없음") + "\n"
        body += f"- 상태: {h.get('status', '')} · 수정 {h.get('updated', '') or '—'}\n"
        body += "\n## 오류 기록\n\n"
        if my_err:
            body += "| 날짜 | 상태 | 범주 | 단계 | 내용 | 승격 |\n|---|---|---|---|---|---|\n"
            body += "".join(f"| {cell(e.get('at'))} | {cell(e.get('status'))} | {cell(e.get('cat'))} | {cell(e.get('stage'))}{' · ' + cell(e.get('skill')) if e.get('skill') else ''} | {cell(e.get('text'))} | {cell(e.get('promo'))}{': ' + cell(e.get('fix')) if e.get('fix') else ''} |\n" for e in my_err)
        else:
            body += "(없음)\n"
        write(os.path.join(base, "README.md"), body)
        write(os.path.join(base, "harness.json"), json.dumps(h, ensure_ascii=False, indent=2) + "\n")
        write(os.path.join(base, "harness.md"), harness_md(h, templates))
        h_rows.append((h.get('name'), sl, f" | {cell(h.get('status'))} | {' → '.join(f.get('stage') for f in flow) or '—'} | {len(used_sk)} | {open_err} |"))

    # 스킬
    s_rows = []
    for s in sks:
        sl = s_sl[s.get("id")]
        base = os.path.join(repo, "skills", sl)
        if s.get("name") in acc_src:  # 계정 스킬 원본(SKILL.md·부속 파일)을 같은 폴더에
            shutil.copytree(acc_src[s.get("name")], base, symlinks=False,
                            ignore=shutil.ignore_patterns(".*", "__pycache__", "README.md"))
        using = []
        for h in hs:
            st = [f.get("stage") for f in (resolve(z, LIB) for z in arr(h.get("flow"))) if any(k.get("name") == s.get("name") for k in arr(f.get("skills")))]
            if st:
                using.append(link(h.get("name"), f"../../harnesses/{h_sl[h.get('id')]}/") + f" ({', '.join(st)})")
        orig = "[SKILL.md](SKILL.md)" if s.get("name") in acc_src else "계정 원본 없음"
        body = (f"# {s.get('name')}\n\n- 상태: {s.get('status', '')}\n- 위치: {s.get('origin', '') or '—'}\n- 원본: {orig}\n\n"
                f"## 설명\n{s.get('desc', '') or '(없음)'}\n\n## 통과 조건\n{s.get('pass', '') or '(없음)'}\n\n## 쓰는 하네스\n"
                + ("\n".join(f"- {u}" for u in using) or "(없음)") + "\n")
        write(os.path.join(base, "README.md"), body)
        s_rows.append((s.get('name'), sl, f" | {cell(s.get('status'))} | {'있음' if s.get('pass') else '없음'} | {len(using)} |"))

    # 프롬프트
    p_rows = []
    for t in tps:
        sl = p_sl[t.get("id")]
        using = [link(h.get("name"), f"../../harnesses/{h_sl[h.get('id')]}/") for h in hs if any(r.get("ref") == t.get("id") for r in arr(h.get("rules")))]
        body = (f"# {t.get('name')}\n\n- 분류: {t.get('category', '') or '기타'}\n" + (f"- 메모: {t['memo']}\n" if t.get("memo") else "")
                + f"- 쓰는 하네스: {', '.join(using) or '없음'}\n\n## 규칙 내용\n\n{t.get('text', '')}\n")
        write(os.path.join(repo, "prompts", sl, "README.md"), body)
        p_rows.append((t.get('name'), sl, f" | {cell(t.get('category') or '기타')} | {len(using)} |"))

    # DOCS
    d_rows = []
    for x in dcs:
        sl = d_sl[x.get("id")]
        using = [link(h.get("name"), f"../../harnesses/{h_sl[h.get('id')]}/") for h in hs if h.get("doc") == x.get("id")]
        write(os.path.join(repo, "docs", sl, "README.md"), doc_md(x) + f"\n\n---\n- 수정: {x.get('updated', '') or '—'}\n- 불러온 하네스: {', '.join(using) or '없음'}\n")
        d_rows.append((x.get("name"), sl, f" | {cell((x.get('goal') or '').strip().split(chr(10))[0])} | {len(using)} |"))

    tables = {
        "harnesses": ("하네스", "| 이름 | 상태 | 작업 플로우 | 스킬 | 열린 오류 |", "|---|---|---|---|---|", h_rows),
        "skills": ("스킬", "| 이름 | 상태 | 통과 조건 | 쓰는 하네스 |", "|---|---|---|---|", s_rows),
        "prompts": ("프롬프트", "| 이름 | 분류 | 쓰는 하네스 |", "|---|---|---|", p_rows),
        "docs": ("DOCS", "| 이름 | 목표 | 불러온 하네스 |", "|---|---|---|", d_rows),
    }
    empty = lambda head: "| (없음) " + "| " * (head.count("|") - 2) + "|"
    for folder, (title, head, sep, rows) in tables.items():  # 폴더별 목록
        r = [f"| {link(n, sl + '/')}{tail}" for n, sl, tail in rows] or [empty(head)]
        write(os.path.join(repo, folder, "README.md"), "\n".join([f"# {title}", "", f"[← 처음으로](../)", "", head, sep] + r) + "\n")

    # MD 파일 (관리실 MD 탭 = 하네스 원본 md를 모아두는 폴더). 내용을 그대로 쓴다
    for x in arr(d.get("mdfiles")):
        nm = re.sub(r'[\\/:*?"<>|]', "_", x.get("name") or (x.get("id", "md") + ".md"))
        write(os.path.join(repo, "md", nm), x.get("text") or "")

    # 단계 라이브러리
    st_rows = [f"| {cell(x.get('stage'))} | {cell(x.get('name'))} | `{cell(x.get('out'))}` | `{cell(x.get('check'))}` | {cell(', '.join(k.get('name', '') for k in arr(x.get('skills'))))} |" for x in sts]
    write(os.path.join(repo, "stages", "README.md"), "# 단계 라이브러리\n\n하네스의 각 단계는 여기 값을 기본으로 쓰고, 하네스에서 바꾼 칸만 따로 저장한다.\n\n| 단계 | 이름 | 산출물 | 검증 명령 | 스킬 |\n|---|---|---|---|---|\n" + "\n".join(st_rows) + "\n")
    write(os.path.join(repo, "data", "export.json"), json.dumps({k: d.get(k, []) for k in ["harnesses", "stages", "skills", "templates", "docs", "errors"]}, ensure_ascii=False, indent=2) + "\n")

    readme = ["# PR-harness", "", "pro_review 관리실의 하네스·스킬·프롬프트를 `/shc-harness 저장해줘`로 내보낸 저장소.", "직접 고치지 말고 관리실에서 고친 뒤 다시 저장한다.", ""]
    if synced_at:
        readme += [f"마지막 동기화: {synced_at}", ""]
    for folder, (title, head, sep, rows) in tables.items():
        r = [f"| {link(n, folder + '/' + sl + '/')}{tail}" for n, sl, tail in rows] or [empty(head)]
        readme += [f"## [{title}]({folder}/)", "", head, sep] + r + [""]
    readme += ["## 폴더", "", "- `harnesses/이름/` README.md 주입 문구·오류 기록, harness.md(가져오기용 원본), harness.json", "- `skills/이름/` README.md 설명·통과 조건, SKILL.md 계정 원본",
               "- `prompts/이름/` README.md 규칙 내용", "- `docs/이름/` README.md PRD(목표·핵심기능·제외사항)", "- `data/export.json` 관리실 전체 백업, `CHANGELOG.md` 동기화 이력", ""]
    write(os.path.join(repo, "README.md"), "\n".join(readme))
    acc = [n for n in acc_src if n in skill_id]

    new = sorted([c for c in chs if not c.get("synced")], key=lambda c: c.get("at", ""))
    log_path = os.path.join(repo, "CHANGELOG.md")
    old = ""
    if os.path.exists(log_path):
        with open(log_path, encoding="utf-8") as fp:
            old = fp.read()
        if old.startswith("# CHANGELOG"):
            old = old.split("\n", 1)[1].lstrip("\n") if "\n" in old else ""
    if new:
        entry = [f"## {synced_at or new[-1].get('at', '')}"]
        for c in new:
            parts = arr(c.get("parts"))
            extra = f" ({', '.join(parts)})" if parts and c.get("action") == "수정" else ""
            prev = f" ← {c['prev']}" if c.get("prev") else ""
            entry.append(f"- {c.get('at', '')} · {KIND.get(c.get('kind'), c.get('kind'))} {c.get('action')} · {c.get('name')}{prev}{extra}")
        old = "\n".join(entry) + "\n\n" + old
    write(log_path, "# CHANGELOG\n\n" + old)

    print(json.dumps({"harnesses": len(hs), "skills": len(sks), "prompts": len(tps), "docs": len(dcs), "skill_originals": len(acc), "changes_logged": len(new)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
