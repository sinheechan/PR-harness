# shc-harness make_report.py — S11 보고서 작성 (표준 라이브러리만, HTML 한 파일)
"""pip_result/S*/ 파일을 읽어 S0부터 순서대로 같은 형식의 보고서를 만든다.

사용: python3 scripts/make_report.py            → pip_result/S11/report.html (파일 하나, 표준 라이브러리만)
모든 단계 절은 같은 틀이다: 한 일 / 결과 / 산출물 / 확인할 점.
숫자는 파일에 있는 값만 옮긴다. 파일이 없으면 '확인 안 됨'으로 적는다.
"""
import csv
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness_checks as hc  # noqa: E402  SPEC·경로·읽기 함수 공유

RES = hc.RES
OUT = f"{RES}/S11/report.html"
NA = "확인 안 됨"

# 단계별 '한 일' 문장. 모두 같은 말투(~했다)와 같은 어휘(산출물·결과·근거)를 쓴다.
DID = {
    "S0": "프로젝트의 목적과 결과를 쓰는 사람을 정했다.",
    "S1": "문제를 정의하고 성공 기준을 숫자로 정했다. 선행 연구로 근거를 모았다.",
    "S2": "원본 데이터의 테이블·키·행 수·결측을 목록으로 정리했다.",
    "S3": "데이터 품질을 점검하고 정제 규칙을 스크립트로 적용했다. EDA로 피처 후보를 찾았다.",
    "S4": "모델을 보기 전에 평가 지표·목표·베이스라인·분할을 정하고 잠갔다.",
    "S5": "전처리·피처를 하나의 모듈로 만들고, 통계는 train에서만 계산했다.",
    "S6": "후보 모델을 학습하고 valid 지표로만 최종 모델을 골랐다.",
    "S7": "최종 모델을 test로 한 번 평가하고, 베이스라인 대비·구간별 성능·오류 사례를 분석했다.",
    "S8": "모델을 서빙 코드로 묶고 스모크 테스트로 학습 결과와 같은 예측을 내는지 확인했다.",
    "S9": "운영 지표와 드리프트 기준을 정하고 테스트 알림을 보냈다.",
    "S10": "목표 대비 결과를 돌아보고 다음 액션을 정했다.",
}
NAME = {"S0": "목적·의도", **{k: v["name"] for k, v in hc.SPEC.items()}}


def T(rel):
    return hc._text(os.getcwd(), rel)


def J(rel):
    d, _ = hc._load(os.getcwd(), rel)
    return d


def rows(rel):
    p = os.path.join(os.getcwd(), rel)
    return hc._rows(p) if os.path.isfile(p) else ([], [])


def section(md, title):
    """마크다운에서 제목에 title이 들어간 절의 내용 줄 (다음 제목 전까지)"""
    out, on = [], False
    for line in (md or "").splitlines():
        if line.startswith("#"):
            on = title in line
            continue
        if on and line.strip():
            out.append(line.strip())
    return out


def bullets(lines, n=5):
    """글머리 기호 줄. 없으면 표가 아닌 일반 줄"""
    b = [re.sub(r"^[-*]\s*", "", x) for x in lines if x.startswith(("-", "*"))]
    return (b or [x for x in lines if not x.startswith("|")])[:n]


def files(stage):
    d = os.path.join(os.getcwd(), RES, stage)
    return sorted(f"{RES}/{stage}/{f}" for f in os.listdir(d) if not f.startswith(".") and not f.endswith(".bak")) if os.path.isdir(d) else []


def n(v, k=4):
    x = hc._num(v)
    return NA if x is None else (str(int(x)) if x == int(x) and k == 0 else f"{x:.{k}f}".rstrip("0").rstrip("."))


# ---------- 단계별 '결과' 뽑기 (줄 목록을 돌려준다. 표는 '|'로 시작하는 줄) ----------
def r_S0():
    goal = bullets(section(T(hc.SPEC["S1"]["out"]), "목표"))
    return goal or [NA]


def _short(ref):
    """참고문헌 한 줄을 '저자 (연도)'까지만"""
    x = re.sub(r"^\s*[-*]\s*", "", ref)
    m = re.match(r"(.*?\(\d{4}\))", x)
    return m.group(1) if m else x[:60]


def r_S1():
    dom = T(hc.SPEC["S1"]["out"])
    strip = lambda x, k: re.sub(rf"^{k}\s*:\s*", "", x)  # 항목 앞에 같은 말이 또 붙지 않게
    out = [f"성공 기준: {strip(x, '성공 기준')}" for x in bullets(section(dom, "성공 기준"), 3)]
    out += [f"제외: {strip(x, '제외')}" for x in bullets(section(dom, "제외"), 3)]
    refs = [x for x in (T(f"{RES}/S1/references.md") or "").splitlines() if re.match(r"\s*[-*]\s*\[\d+\]", x)]
    out.append(f"참고문헌 {len(refs)}편: " + "; ".join(_short(x) for x in refs[:6]))
    return out


def r_S2():
    t = (J(f"{RES}/S2/data_profile.json") or {}).get("tables") or {}
    if not t:
        return [NA]
    out = ["| 테이블 | 행 수 | 키 | 키 중복 | 결측 컬럼 |", "|---|---|---|---|---|"]
    for k, v in t.items():
        nul = ", ".join(f"{c} {r:.3f}" for c, r in (v.get("null_rate") or {}).items()) or "없음"
        out.append(f"| {k} | {v.get('rows', NA)} | {v.get('key', NA)} | {v.get('key_dup', NA)} | {nul} |")
    return out


def r_S3():
    c = J(f"{RES}/S3/cleaning.json") or {}
    out = [f"정제 전 {', '.join(f'{k} {v}행' for k, v in (c.get('before') or {}).items()) or NA} → 정제 후 {', '.join(f'{k} {v}행' for k, v in (c.get('rows') or {}).items()) or NA}"]
    out += [f"정제 규칙: {x}" for x in (c.get("rules") or [])[:5]]
    out += [f"EDA 발견: {x}" for x in bullets(section(T(f"{RES}/S3/eda.md"), "발견"), 6)]
    return out


def r_S4():
    ev, sp = J(hc.EVAL) or {}, J(hc.SPLIT) or {}
    out = [f"지표 {ev.get('metric', NA)} · 목표 {n(ev.get('goal'))} · seed {ev.get('seed', NA)}"]
    out += [f"분할 방식: 키 {sp.get('key', NA)}" + (f", 그룹 {sp['group']}" if sp.get("group") else "")]
    out += ["| 분할 | 건수 |", "|---|---|"]
    out += [f"| {k} | {hc._count(os.getcwd(), v) if hc._count(os.getcwd(), v) is not None else NA} |" for k, v in (sp.get("files") or {}).items()]
    human = [x for x in (T(hc.SPEC["S4"]["out"]) or "").splitlines() if "사람 확인" in x]
    out.append(human[-1].strip() if human else f"사람 확인: {NA}")
    return out


def r_S5():
    md = T(hc.SPEC["S5"]["out"])
    names = [c.split("|")[1].strip() for c in (md or "").splitlines() if c.startswith("|") and not set(c) <= set("|-: ")][1:]
    out = [f"피처 {len(names)}개: {', '.join(names)}" if names else f"피처: {NA}"]
    leak = [x for x in bullets(section(T(f"{RES}/S5/feature_dist.md"), "누수"), 3)]
    return out + [f"누수 점검: {x}" for x in leak]


def r_S6():
    head, rs = rows(hc.SPEC["S6"]["out"])
    if not rs:
        return [NA]
    low = [h.lower() for h in head]
    val = next((h for h in head if "val" in h.lower()), None)
    sel = [r for r in rs if "selected" in low and hc._truthy(r[head[low.index("selected")]])]
    models = sorted({r.get("model", "") for r in rs})
    out = [f"실험 {len(rs)}건, 후보 모델 {len(models)}종 ({', '.join(models)})"]
    if sel:
        s = sel[0]
        out.append(f"최종 run: {s.get('run_id', NA)} {s.get('model', '')} {s.get('params', '')} · {val} {s.get(val, NA)} · seed {s.get('seed', NA)}")
    for k, v in (J(f"{RES}/S6/search.json") or {}).items():
        out.append(f"탐색 {k}: 범위 {v.get('range')} 중 최적 {v.get('best')}")
    return out


def r_S7():
    m = J(hc.METRICS) or {}
    if not m:
        return [NA]
    out = ["| 기준 | 값 |", "|---|---|", f"| 모델 | {n(m.get('model'))} |", f"| 베이스라인 ({m.get('baseline_name', '')}) | {n(m.get('baseline'))} |"]
    if "majority" in m:
        out.append(f"| 다수 클래스 | {n(m.get('majority'))} |")
    seg = m.get("segments") or {}
    if seg:
        out += ["", "| 구간 | 값 | 건수 |", "|---|---|---|"]
        out += [f"| {k} | {n(v.get('accuracy') if isinstance(v, dict) else v)} | {v.get('n', '') if isinstance(v, dict) else ''} |" for k, v in seg.items()]
    head, rs = rows(f"{RES}/S7/errors.csv")
    col = next((h for h in head if "원인" in h), None)
    if col:
        cnt = {}
        for r in rs:
            cnt[r[col]] = cnt.get(r[col], 0) + 1
        out.append("")
        out.append(f"오류 사례 {len(rs)}건 원인: " + ", ".join(f"{k} {v}건" for k, v in sorted(cnt.items(), key=lambda x: -x[1])))
    out += [f"한계: {x}" for x in bullets(section(T(hc.SPEC["S7"]["out"]), "한계"), 3)]
    return out


def r_S8():
    s = J(f"{RES}/S8/smoke.json") or {}
    return [f"예측 일치율 {s.get('match_rate', NA)} · 지연 {s.get('latency_ms', NA)}ms · run {s.get('run_id', NA)}"] if s else [NA]


def r_S9():
    d = J(f"{RES}/S9/drift.json") or {}
    log = hc._lines(T(f"{RES}/S9/alert_test.log"))
    return [f"드리프트 기준: {d.get('reference', NA)}", f"테스트 알림: {log[-1] if log else NA}"]


def r_S10():
    t = T(hc.SPEC["S10"]["out"])
    return bullets([x for x in (t or "").splitlines()], 6) or [NA]


def build():
    stages = ["S0"] + [s for s in hc.SPEC if s != "S11" and files(s)]
    ev, m = J(hc.EVAL) or {}, J(hc.METRICS) or {}
    goal, model = hc._num(ev.get("goal")), hc._num(m.get("model"))
    hib = ev.get("higher_is_better", True)
    hit = NA if goal is None or model is None else ("달성" if (model >= goal if hib else model <= goal) else "미달")
    L = ["# 프로젝트 보고서", "", f"작성: {time.strftime('%Y-%m-%d %H:%M')} · 생성: python3 scripts/make_report.py · 근거: {RES}/ 단계별 산출물", "",
         "## 요약", "",
         f"- **목표**: {ev.get('metric', NA)} {n(goal)} 이상" if hib else f"- **목표**: {ev.get('metric', NA)} {n(goal)} 이하",
         f"- **결과**: {ev.get('metric', NA)} {n(model)} (베이스라인 {n(m.get('baseline'))}) → {hit}",
         f"- **진행 단계**: {', '.join(f'{s} {NAME.get(s, s)}' for s in stages)}",
         "- **" + hc.SPOT.split(':')[0] + "**: " + " / ".join(hc.spot(os.getcwd())), ""]
    for s in stages:
        res = globals()[f"r_{s}"]()
        src = files("S1") if s == "S0" else files(s)
        judge = ["S1 문제정의서의 목표가 실제 요구와 맞는지"] if s == "S0" else hc.SPEC[s]["judge"]
        L += [f"## {s} {NAME.get(s, s)}", "", f"- **한 일**: {DID.get(s, NA)}", "- **결과**:"]
        L += [("  " + x) if x.startswith("|") or not x else f"  - {x}" for x in res]
        L += [f"- **산출물**: {', '.join(f'`{f}`' for f in src) or NA}", f"- **확인할 점**: {' · '.join(judge)}", ""]
    return "\n".join(L) + "\n"


CSS = ("body{font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;max-width:880px;margin:32px auto;padding:0 16px;line-height:1.6;color:#222}"
       "h1{border-bottom:2px solid #333}h2{margin-top:32px;border-left:4px solid #2a6;padding-left:8px}"
       "table{border-collapse:collapse;margin:6px 0}td,th{border:1px solid #bbb;padding:3px 8px}th{background:#f2f2f2}"
       "code{background:#f4f4f4;padding:0 3px}.meta{color:#777;font-size:13px}")


def inline(x):
    x = html.escape(x)
    x = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", x)
    return re.sub(r"`(.+?)`", r"<code>\1</code>", x)


def to_html(md):
    """build()가 만든 마크다운(제목·목록 2단·표)만 HTML로 옮긴다"""
    out, depth, tbl = [], 0, []

    def close(to=0):
        nonlocal depth
        while depth > to:
            out.append("</ul>")
            depth -= 1

    def flush():
        if tbl:
            rows = [r for r in tbl if not set("".join(r)) <= set("-: ")]
            out.append("<table>" + "".join(
                "<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{inline(c)}</{'th' if i == 0 else 'td'}>" for c in r) + "</tr>"
                for i, r in enumerate(rows)) + "</table>")
            tbl.clear()

    for line in md.splitlines():
        s = line.strip()
        if s.startswith("|"):
            tbl.append([c.strip() for c in s.strip("|").split("|")])
            continue
        flush()
        if s.startswith("# "):
            close(); out.append(f"<h1>{inline(s[2:])}</h1>")
        elif s.startswith("## "):
            close(); out.append(f'<h2 id="{s[3:].split()[0]}">{inline(s[3:])}</h2>')
        elif s.startswith("- "):
            lv = 2 if line.startswith("  ") else 1
            while depth < lv:
                out.append("<ul>"); depth += 1
            close(lv)
            out.append(f"<li>{inline(s[2:])}</li>")
        elif s.startswith("작성:"):
            close(); out.append(f'<p class="meta">{inline(s)}</p>')
        elif s:
            close(); out.append(f"<p>{inline(s)}</p>")
    flush(); close()
    return ('<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><title>프로젝트 보고서</title>'
            f"<style>{CSS}</style></head><body>\n" + "\n".join(out) + "\n</body></html>\n")


if __name__ == "__main__":
    os.makedirs(os.path.join(RES, "S11"), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fp:
        fp.write(to_html(build()))
    print(f"{OUT} 작성")
