# shc-harness harness_checks.py — 단계별 기본 내용 검사 (execute.py가 부른다. 표준 라이브러리만)
"""단계 코드별로 항상 도는 검사. 각 함수는 (문제 목록, 참고 목록)을 돌려준다.

프로젝트마다 다른 부분은 아래 설정 파일이 정한다 (해당 단계에서 Claude가 만든다):
결과는 모두 pip_result/S번호/ 에 모은다 (RES). 코드(src/·serve/·monitoring/)와 데이터(data/)는 제자리.
- pip_result/S3/schema.json   S3  {"files": ["data/raw/train.csv"], "columns": {"Age": {"type": "number", "max_null": 0.3}, ...}}
                            CSV가 아닌 데이터면 {"skip": "이유"}
- pip_result/S4/split.json    S4  {"files": {"train": "data/splits/train.csv", "test": "data/splits/test.csv"}, "key": "PassengerId", "group": "track_id"(선택)}
- pip_result/S4/eval.json     S4  {"metric": "accuracy", "higher_is_better": true, "goal": 0.80}
- pip_result/S6/metrics.json  S6·S7 {"metric": "accuracy", "model": 0.83, "baseline": 0.62, "produced_by": "python3 -m src.eval.evaluate"}
단계별 산출물·증빙·검사는 아래 SPEC(pro_review 단계별 검수 요약표)이 정한다. 증빙 형식도 SPEC에 있다.
S4를 통과하면 분할 파일과 eval.json의 해시를 phases/작업명/locks.json에 잠그고, 이후 모든 Phase에서 바뀌지 않았는지 본다.
"""
import csv
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys

RES = "pip_result"  # 단계별 결과 폴더: pip_result/S1, pip_result/S2, ...


def R(stage, name):
    return f"{RES}/{stage}/{name}"


SCHEMA = R("S3", "schema.json")
SPLIT = R("S4", "split.json")
EVAL = R("S4", "eval.json")
METRICS = R("S6", "metrics.json")
CODE = {"S5": "src/features/", "S8": "serve/", "S9": "monitoring/"}  # 코드는 import 때문에 제자리


def _load(root, rel):
    p = os.path.join(root, rel)
    if not os.path.exists(p):
        return None, f"{rel} 없음"
    try:
        with open(p, encoding="utf-8") as fp:
            return json.load(fp), None
    except (ValueError, OSError) as e:
        return None, f"{rel} 읽기 실패: {e}"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _num(v):
    try:
        f = float(v)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _rows(path):
    with open(path, newline="", encoding="utf-8-sig") as fp:
        r = csv.DictReader(fp)
        return r.fieldnames or [], list(r)


# ---------- S3 데이터 품질: 스키마 ----------
def check_schema(root):
    sc, err = _load(root, SCHEMA)
    if err:
        return [err + " (S3에서 컬럼 규칙을 적어야 해요)"], []
    if sc.get("skip"):
        raw = os.path.join(root, "data", "raw")
        csvs = [n for _, _, fs in os.walk(raw) for n in fs if n.lower().endswith(".csv")] if os.path.isdir(raw) else []
        if csvs:
            return [f"data/raw에 CSV가 {len(csvs)}개 있어 스키마 검사를 건너뛸 수 없어요"], []
        return [], [f"스키마 검사 건너뜀: {sc['skip']}"]
    probs, notes = [], []
    files = sc.get("files") or []
    cols = sc.get("columns") or {}
    if not files or not cols:
        return [f"{SCHEMA}에 files와 columns가 필요해요"], []
    for rel in files:
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            probs.append(f"데이터 없음: {rel}")
            continue
        head, rows = _rows(p)
        if not rows:
            probs.append(f"데이터가 비어 있음: {rel}")
            continue
        for c, rule in cols.items():
            if c not in head:
                if not rule.get("optional"):
                    probs.append(f"{rel}: 컬럼 없음 {c}")
                continue
            vals = [r.get(c, "") for r in rows]
            nul = sum(1 for v in vals if v is None or str(v).strip() == "") / len(vals)
            if nul > float(rule.get("max_null", 0)):
                probs.append(f"{rel}: {c} 결측 {nul:.1%} > 허용 {float(rule.get('max_null', 0)):.1%}")
            filled = [v for v in vals if v is not None and str(v).strip() != ""]
            if rule.get("type") == "number":
                bad = sum(1 for v in filled if _num(v) is None)
                if bad:
                    probs.append(f"{rel}: {c} 숫자가 아닌 값 {bad}개")
            if "allowed" in rule:
                allowed = {str(a) for a in rule["allowed"]}
                bad = {v for v in filled if str(v) not in allowed}
                if bad:
                    probs.append(f"{rel}: {c} 허용 밖 값 {sorted(bad)[:5]}")
        notes.append(f"{rel}: {len(rows)}행 스키마 확인")
    return probs, notes


# ---------- S4 평가 설계: 분할·지표 고정 ----------
def check_split(root):
    probs, notes = [], []
    sp, err = _load(root, SPLIT)
    if err:
        probs.append(err + " (S4에서 분할 파일과 key를 적어야 해요)")
    ev, err2 = _load(root, EVAL)
    if err2:
        probs.append(err2 + " (S4에서 평가 지표·목표를 적어야 해요)")
    elif not ev.get("metric") or "higher_is_better" not in ev:
        probs.append(f"{EVAL}에 metric과 higher_is_better가 필요해요")
    if sp is None:
        return probs, notes
    files, key, group = sp.get("files") or {}, sp.get("key"), sp.get("group")
    if len(files) < 2 or not key:
        return probs + [f"{SPLIT}에 분할 파일 2개 이상과 key가 필요해요"], notes
    seen = {}
    for name, rel in files.items():
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            probs.append(f"분할 파일 없음: {rel}")
            continue
        head, rows = _rows(p)
        col = group or key
        if col not in head:
            probs.append(f"{rel}: {col} 컬럼 없음")
            continue
        if not rows:
            probs.append(f"{rel}: 비어 있음")
            continue
        ids = [r[key] for r in rows] if key in head else []
        if ids and len(set(ids)) != len(ids):
            probs.append(f"{rel}: {key} 중복 {len(ids) - len(set(ids))}개")
        seen[name] = {r[col] for r in rows}
        notes.append(f"{name}: {len(rows)}행")
    names = list(seen)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            both = seen[names[i]] & seen[names[j]]
            if both:
                probs.append(f"누수: {names[i]}·{names[j]}에 같은 {group or key} {len(both)}개 (예: {sorted(both)[:3]})")
    return probs, notes


def lock_targets(root):
    sp, _ = _load(root, SPLIT)
    t = [SPLIT, EVAL]
    if sp:
        t += list((sp.get("files") or {}).values())
    return [x for x in t if os.path.exists(os.path.join(root, x))]


def make_locks(root):
    return {rel: sha(os.path.join(root, rel)) for rel in lock_targets(root)}


def check_locks(root, locks):
    probs = []
    for rel, h in (locks or {}).items():
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            probs.append(f"잠긴 파일이 사라짐: {rel}")
        elif sha(p) != h:
            probs.append(f"잠긴 파일이 바뀜: {rel} (S4 이후 분할·지표는 사람 확인 없이 못 바꿔요)")
    return probs


# ---------- S6·S7 지표 ----------
def check_metrics(root, recompute, timeout=900):
    probs, notes = [], []
    m, err = _load(root, METRICS)
    if err:
        return [err + " (지표는 스크립트가 쓴 metrics.json만 인정해요)"], notes
    ev, _ = _load(root, EVAL)
    metric = (ev or {}).get("metric") or m.get("metric")
    if not metric or m.get("metric") != metric:
        probs.append(f"metrics.json의 metric({m.get('metric')})이 eval.json({metric})과 달라요")
    model, base = _num(m.get("model")), _num(m.get("baseline"))
    if model is None:
        probs.append("metrics.json에 model 값이 없어요")
    if not m.get("produced_by"):
        probs.append("metrics.json에 produced_by(지표를 만든 명령)가 없어요")
    if probs or not recompute:
        return probs, notes
    # 다시 계산해서 같은지 본다
    p = os.path.join(root, METRICS)
    with open(p, "rb") as fp:  # 백업은 메모리에 (삭제가 막힌 폴더에서도 동작)
        bak = fp.read()
    try:
        r = subprocess.run(m["produced_by"], shell=True, cwd=root, capture_output=True, text=True, timeout=timeout)
        if r.returncode != 0:
            probs.append(f"지표 재계산 실패({r.returncode}): {m['produced_by']}")
        else:
            m2, err = _load(root, METRICS)
            v2 = _num((m2 or {}).get("model"))
            if err or v2 is None:
                probs.append("재계산 뒤 metrics.json을 읽지 못했어요")
            elif abs(v2 - model) > 1e-6 * max(1.0, abs(model)):
                probs.append(f"기록된 지표 {model}와 재계산 값 {v2}가 달라요")
            else:
                notes.append(f"{metric} 재계산 일치: {v2}")
    finally:
        if probs:
            with open(p, "wb") as fp:
                fp.write(bak)
    if probs:
        return probs, notes
    hib = bool((ev or {}).get("higher_is_better", True))
    if base is None:
        probs.append("metrics.json에 baseline 값이 없어요 (베이스라인 대비가 필요해요)")
    elif (model <= base) if hib else (model >= base):
        probs.append(f"모델 {model}이 베이스라인 {base}보다 낫지 않아요")
    goal = _num((ev or {}).get("goal"))
    if goal is not None:
        ok = model >= goal if hib else model <= goal
        notes.append(f"목표 {'달성' if ok else '미달'}: {metric} {model} (목표 {goal})")
    return probs, notes


STAGE_CHECKS = {"S3": "schema", "S4": "split", "S6": "metrics", "S7": "metrics_recompute"}


def run_stage(root, stage, locks, timeout=900):
    """단계 기본 검사 + 잠금 확인. (문제, 참고)"""
    probs, notes = [], []
    kind = STAGE_CHECKS.get(stage)
    if kind == "schema":
        p, n = check_schema(root)
    elif kind == "split":
        p, n = check_split(root)
    elif kind == "metrics":
        p, n = check_metrics(root, recompute=False, timeout=timeout)
    elif kind == "metrics_recompute":
        p, n = check_metrics(root, recompute=True, timeout=timeout)
    else:
        p, n = [], []
    probs += p
    notes += n
    if stage != "S4":
        probs += check_locks(root, locks)
    return probs, notes


# ---------- 단계 검수표 (pro_review 단계별 검수 요약표) ----------
# 하네스 검증 칸 기본값: python3 scripts/harness_checks.py S1
# out = 주 산출물(하네스 산출물 칸이 바꾸면 그 경로). need = 같이 내야 하는 증빙(자동 검사가 읽음). opt = 있으면 좋은 증빙.
# auto = 스크립트가 막는 것. judge = 사람이 리포트에서 판단할 것 (검사는 안 하고 Phase md에만 적는다).
SPEC = {
    "S1": {"name": "도메인 분석", "out": "pip_result/S1/01_domain.md",
           "need": [("pip_result/S1/references.md", "참고문헌 (선행 논문 2편 이상, 번호 [1] [2] …)")],
           "opt": [],
           "auto": ["문제정의서에 목표·성공 기준·제외·용어(엔티티) 정의", "성공 기준에 숫자", "참고문헌 2편 이상"],
           "judge": ["선행 논문이 이 문제와 맞는지"]},
    "S2": {"name": "데이터 카탈로그", "out": "pip_result/S2/catalog.yaml",
           "need": [("pip_result/S2/data_profile.json", '테이블별 프로파일 {"tables": {"data/raw/a.csv": {"rows": 891, "key": "id", "period": "…", "join_match": 0.98}}}')],
           "opt": [],
           "auto": ["data/raw 파일이 모두 카탈로그·프로파일에 있음", "프로파일 행 수 = 실제 행 수", "키 중복 0"],
           "judge": ["기간·조인 매칭률이 분석에 충분한지"]},
    "S3": {"name": "데이터 품질", "out": "pip_result/S3/quality_report.md",
           "need": [("pip_result/S3/schema.json", '컬럼 규칙 {"files": ["data/interim/clean.csv"], "columns": {"Age": {"type": "number", "max_null": 0.3}}}'),
                    ("pip_result/S3/cleaning.json", '정제 결과 {"produced_by": "python3 -m src.data.clean", "before": {"data/raw/a.csv": 891}, "rows": {"data/interim/clean.csv": 880}}')],
           "opt": [("pip_result/S3/eda.md", "EDA (발견 → 피처 후보)")],
           "auto": ["품질 리포트에 결측·정제 규칙", "정제 결과 행 수 = 실제 행 수", "produced_by 재실행 시 같은 행 수"],
           "judge": ["EDA 발견이 S5 피처로 이어졌는지"]},
    "S4": {"name": "평가 설계", "out": "pip_result/S4/04_eval.md",
           "need": [],
           "opt": [],
           "auto": ["평가 명세에 지표·베이스라인·분할", "분할 결과표의 건수 = 실제 분할 파일 행 수", "지표가 S1 문제정의서에도 있음",
                    "모델 결과(metrics.json·실험 로그)가 아직 없음", "분할 누수 없음 → 통과 시 잠금"],
           "judge": ["지표가 S1 성공 기준을 제대로 대변하는지"]},
    "S5": {"name": "전처리·피처", "out": "pip_result/S5/features.md",
           "need": [("src/features/", "피처 코드 (학습·서빙이 같이 씀). 주 산출물 = 피처 명세표 | 피처 | 만드는 법 | 근거 | (근거는 [논문 번호] 또는 S3 발견)")],
           "opt": [("pip_result/S5/feature_dist.md", "train/test 분포 비교·누수 점검")],
           "auto": ["src/features 문법 오류 없음", "tests/*feature* 통과", "피처 명세 모든 행에 근거"],
           "judge": ["근거가 타당한지"]},
    "S6": {"name": "모델 학습", "out": "pip_result/S6/log.csv",
           "need": [],
           "opt": [("pip_result/S6/search.json", '탐색 기록 {"max_depth": {"range": [2, 10], "best": 6}}'),
                   ("pip_result/S6/model_compare.md", "모델별 클래스·구간 비교, 선택 근거")],
           "auto": ["실험 로그에 val 지표·seed·selected 열", "selected는 한 건, seed 있음", "최적값이 탐색 범위 끝이 아님 (search.json 있을 때)"],
           "judge": ["선택 근거가 val 기준인지"]},
    "S7": {"name": "결과·오류 분석", "out": "pip_result/S7/model_report.md",
           "need": [("pip_result/S7/errors.csv", "오분류 상위 N건 + 원인 열")],
           "opt": [],
           "auto": ["리포트 숫자 = metrics.json", "베이스라인·한계·논문 비교가 있음", "오분류 사례마다 원인 태그"],
           "judge": ["논문과 조건이 달라 직접 비교가 어려운 부분"]},
    "S8": {"name": "서빙·UI·배포", "out": "pip_result/S8/API.md",
           "need": [("serve/", "서빙 코드"), ("pip_result/S8/smoke.json", '스모크 테스트 {"match_rate": 1.0, "latency_ms": 35, "run_id": "S6 selected run"}')],
           "opt": [("pip_result/S8/ui.png", "UI 스크린샷")],
           "auto": ["serve 문법 오류 없음", "tests/*serve* 통과", "서빙 코드가 src.features를 씀", "예측 클래스 일치율 100%", "run_id가 실험 로그에 있음"],
           "judge": ["지연 시간이 쓸 만한지"]},
    "S9": {"name": "운영 모니터링", "out": "pip_result/S9/metrics.md",
           "need": [("monitoring/", "모니터링 코드"), ("pip_result/S9/drift.json", '드리프트 기준 {"reference": "pip_result/S5/feature_dist.md", …}'),
                    ("pip_result/S9/alert_test.log", "테스트 알림 발송 로그")],
           "opt": [("pip_result/S9/dashboard.png", "대시보드 스냅샷")],
           "auto": ["monitoring 문법 오류 없음", "드리프트 기준 파일이 있음", "테스트 알림 로그가 비어 있지 않음"],
           "judge": ["알림 기준이 너무 예민하거나 둔하지 않은지"]},
    "S10": {"name": "회고", "out": "pip_result/S10/10_retro.md",
            "need": [],
            "opt": [("pip_result/S10/decisions.md", "결정 로그 (언제·무엇을·왜)")],
            "auto": ["S1 목표 대비 실제 지표가 숫자로", "다음 액션에 기한(날짜)"],
            "judge": ["다음 액션 담당이 정해졌는지"]},
    "S11": {"name": "보고서 작성", "out": "pip_result/S11/report.html",
            "need": [],
            "opt": [],
            "auto": ["python3 scripts/make_report.py로 생성", "S0과 결과가 있는 단계마다 절이 있음", "절마다 한 일·결과·산출물·확인할 점", "요약 숫자 = metrics.json"],
            "judge": ["요약과 결론이 S1 목표에 답하는지"]},
}
DEFAULT_OUT = {k: v["out"] for k, v in SPEC.items()}
SPOT = "직접 확인할 3곳: S3 정제 후 행 수 · S6 최종 run 재현 · S8 예측 일치율"


def _text(root, rel):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="replace") as fp:
        return fp.read()


def _lines(t):
    return [x for x in (t or "").splitlines() if x.strip()]


def _need_doc(root, rel, words, min_lines=3):
    t = _text(root, rel)
    if t is None:
        return [f"{rel} 없음"], t
    probs = []
    if len(_lines(t)) < min_lines:
        probs.append(f"{rel} 내용이 {len(_lines(t))}줄뿐이에요 (최소 {min_lines}줄)")
    for group in words:
        if not any(w in t for w in group):
            probs.append(f"{rel}에 '{group[0]}' 내용이 없어요")
    return probs, t


def _py_files(root, rel):
    out = []
    for d, _, fs in os.walk(os.path.join(root, rel)):
        out += [os.path.join(d, f) for f in fs if f.endswith(".py")]
    return out


def _compile(files):
    probs = []
    for f in files:
        try:
            with open(f, encoding="utf-8", errors="replace") as fp:
                compile(fp.read(), f, "exec")
        except SyntaxError as e:
            probs.append(f"문법 오류: {os.path.basename(f)} {e.lineno}행 {e.msg}")
    return probs


def _run_tests(root, pattern):
    """tests/ 안에서 pattern이 들어간 테스트 파일만 돌린다. (문제, 참고)"""
    tdir = os.path.join(root, "tests")
    files = sorted(f for f in os.listdir(tdir) if f.startswith("test") and f.endswith(".py") and pattern in f) if os.path.isdir(tdir) else []
    if not files:
        return [], [f"tests/에 '{pattern}' 테스트 없음 (있으면 같이 돌려요)"]
    try:
        import pytest  # noqa: F401
        cmd = [sys.executable, "-m", "pytest", "-q"] + [os.path.join("tests", f) for f in files]
    except ImportError:
        cmd = [sys.executable, "-m", "unittest"] + ["tests." + f[:-3] for f in files]
    r = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=900)
    sys.stdout.write((r.stdout or "")[-2000:] + (r.stderr or "")[-1000:])
    return ([f"테스트 실패: {' '.join(files)}"] if r.returncode != 0 else []), []


def _count(root, rel):
    """CSV 행 수(헤더 제외). CSV가 아니면 None"""
    p = os.path.join(root, rel)
    if not rel.lower().endswith(".csv") or not os.path.isfile(p):
        return None
    return len(_rows(p)[1])


def _raw_files(root):
    raw = os.path.join(root, "data", "raw")
    out = []
    for d, _, fs in os.walk(raw):
        out += [os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/") for f in fs if not f.startswith(".")]
    return sorted(out)


def _has_number(t, rel):
    """metrics.json model 값이 글에 있는지"""
    m, _ = _load(rel, METRICS)
    v = _num((m or {}).get("model"))
    if v is None:
        return None
    forms = {str(v), f"{v:.2f}", f"{v:.3f}", f"{v:.4f}", f"{v * 100:.1f}"}
    return any(f in t for f in forms)


def _truthy(v):
    return str(v).strip().lower() in ("1", "true", "y", "yes", "o", "✓", "v")


def _table_rows(t, col_word):
    """마크다운 표에서 col_word 열 값 목록. 표가 없으면 None"""
    rows, idx = [], None
    for line in (t or "").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if idx is None:
            idx = next((i for i, c in enumerate(cells) if col_word in c), None)
            if idx is None:
                continue
        elif set("".join(cells)) <= set("-: "):
            continue
        else:
            rows.append(cells[idx] if idx < len(cells) else "")
    return rows if idx is not None else None


def stage_cli(stage, root, out):
    probs, notes = [], []
    spec = SPEC.get(stage)
    if not spec:
        return [f"모르는 단계: {stage}"], []
    for rel, what in spec["opt"]:
        if not os.path.exists(os.path.join(root, rel)):
            notes.append(f"선택 증빙 없음: {rel} ({what.split(' {')[0]})")

    if stage == "S1":
        probs, t = _need_doc(root, out, [["목표", "목적"], ["성공 기준"], ["제외", "하지 않"], ["용어", "엔티티"]])
        if t is not None and not any(re.search(r"\d", x) for x in t.splitlines() if "성공 기준" in x or "목표" in x):
            probs.append(f"{out}의 성공 기준·목표 줄에 숫자가 없어요 (예: 정확도 0.80 이상)")
        refs = _text(root, "pip_result/S1/references.md")
        if refs is None:
            probs.append("pip_result/S1/references.md 없음")
        else:
            n = sum(1 for x in refs.splitlines() if re.match(r"\s*(\[\d+\]|\d+\.|[-*])\s+\S", x))
            if n < 2:
                probs.append(f"pip_result/S1/references.md에 참고문헌이 {n}편이에요 (2편 이상)")
            notes.append(f"참고문헌 {n}편")

    elif stage == "S2":
        t = _text(root, out)
        raw = _raw_files(root)
        prof, err = _load(root, "pip_result/S2/data_profile.json")
        tables = (prof or {}).get("tables") or {}
        if t is None:
            probs.append(f"{out} 없음")
        else:
            miss = [f for f in raw if os.path.basename(f) not in t]
            if miss:
                probs.append(f"카탈로그에 없는 데이터 {len(miss)}개: {', '.join(miss[:5])}")
        if err:
            probs.append(err + " (테이블별 행 수·키를 적어요)")
        else:
            miss = [f for f in raw if f not in tables]
            if miss:
                probs.append(f"프로파일에 없는 데이터 {len(miss)}개: {', '.join(miss[:5])}")
        for rel, info in tables.items():
            real = _count(root, rel)
            if real is None:
                continue
            if _num(info.get("rows")) != real:
                probs.append(f"{rel}: 프로파일 행 수 {info.get('rows')} ≠ 실제 {real}")
            key = info.get("key")
            if not key:
                probs.append(f"{rel}: 프로파일에 key가 없어요")
                continue
            head, rows = _rows(os.path.join(root, rel))
            cols = [c.strip() for c in key.split(",")] if isinstance(key, str) else list(key)
            if any(c not in head for c in cols):
                probs.append(f"{rel}: key {key} 컬럼 없음")
                continue
            ids = [tuple(r[c] for c in cols) for r in rows]
            if len(set(ids)) != len(ids):
                probs.append(f"{rel}: key {key} 중복 {len(ids) - len(set(ids))}개")
        notes.append(f"data/raw 파일 {len(raw)}개 대조")

    elif stage == "S3":
        probs, _ = _need_doc(root, out, [["결측", "누락", "missing"], ["정제", "규칙", "clean"]], 3)
        cl, err = _load(root, "pip_result/S3/cleaning.json")
        if err:
            probs.append(err + " (정제 전후 행 수와 produced_by를 적어요)")
        else:
            rows = cl.get("rows") or {}
            if not rows or not cl.get("produced_by"):
                probs.append("cleaning.json에 rows와 produced_by가 필요해요")
            else:
                for rel, n in rows.items():
                    real = _count(root, rel)
                    if real is not None and real != _num(n):
                        probs.append(f"{rel}: 기록 {n}행 ≠ 실제 {real}행")
                if not probs:
                    r = subprocess.run(cl["produced_by"], shell=True, cwd=root, capture_output=True, text=True, timeout=900)
                    if r.returncode != 0:
                        probs.append(f"정제 재실행 실패({r.returncode}): {cl['produced_by']}")
                    else:
                        for rel, n in rows.items():
                            real = _count(root, rel)
                            if real is not None and real != _num(n):
                                probs.append(f"재실행하니 {rel}이 {real}행 (기록 {n}행) — 정제가 재현되지 않아요")
                        if not probs:
                            notes.append("정제 재실행: 행 수 같음 " + ", ".join(f"{k} {v}행" for k, v in rows.items()))

    elif stage == "S4":
        probs, t = _need_doc(root, out, [["베이스라인", "baseline"], ["분할", "split"]])
        ev, _ = _load(root, EVAL)
        metric = (ev or {}).get("metric")
        if t is not None and metric and metric not in t:
            probs.append(f"{out}에 평가 지표 {metric}이 안 적혀 있어요")
        dom = _text(root, SPEC["S1"]["out"])
        if dom is not None and metric and metric not in dom:
            probs.append(f"평가 지표 {metric}이 S1 문제정의서에 없어요 (성공 기준과 같은 지표여야 해요)")
        sp, _ = _load(root, SPLIT)
        for name, rel in ((sp or {}).get("files") or {}).items():
            n = _count(root, rel)
            if t is not None and n is not None and str(n) not in t:
                probs.append(f"{out} 분할 결과표에 {name} 건수 {n}이 없어요")
        log = _text(root, SPEC["S6"]["out"])
        if os.path.exists(os.path.join(root, METRICS)) or len(_lines(log)) > 1:
            probs.append("모델 결과가 이미 있어요 (평가 설계는 모델을 보기 전에 고정해요)")

    elif stage == "S5":
        files = _py_files(root, CODE["S5"])
        if not files:
            probs.append(f"{CODE['S5']}에 .py 파일이 없어요")
        probs += _compile(files)
        p, n = _run_tests(root, "feature")
        probs += p
        notes += n
        spec_md = _text(root, out)
        cells = _table_rows(spec_md, "근거")
        if spec_md is None:
            probs.append(f"{out} 없음 (피처 명세표)")
        elif cells is None:
            probs.append("피처 명세표에 '근거' 열이 없어요")
        elif not cells:
            probs.append("피처 명세표에 행이 없어요")
        else:
            empty = sum(1 for c in cells if not c)
            if empty:
                probs.append(f"피처 명세 {empty}행에 근거가 비어 있어요")
            notes.append(f"피처 {len(cells)}개 명세")

    elif stage == "S6":
        p = os.path.join(root, out)
        if not os.path.isfile(p):
            probs.append(f"{out} 없음 (실험마다 한 줄 기록)")
        else:
            head, rows = _rows(p)
            low = [h.lower() for h in head]
            if not any("val" in h for h in low):
                probs.append(f"{out}에 val 지표 열이 없어요 (선택은 val로만)")
            if "seed" not in low:
                probs.append(f"{out}에 seed 열이 없어요")
            if "selected" not in low:
                probs.append(f"{out}에 selected 열이 없어요 (최종 run 표시)")
            else:
                sel = [r for r in rows if _truthy(r[head[low.index("selected")]])]
                if len(sel) != 1:
                    probs.append(f"selected가 {len(sel)}건이에요 (최종 run 1건)")
                elif "seed" in low and not str(sel[0][head[low.index("seed")]]).strip():
                    probs.append("최종 run에 seed가 비어 있어요")
            if any("test" in h for h in low):
                notes.append("실험 로그에 test 열이 있어요 — 선택에 쓰지 않았는지 리포트에 적어요")
            notes.append(f"실험 {len(rows)}건 기록")
        sr, err = _load(root, "pip_result/S6/search.json")
        for k, v in (sr or {}).items():
            rng, best = (v or {}).get("range") or [], _num((v or {}).get("best"))
            if len(rng) == 2 and best is not None and best in (_num(rng[0]), _num(rng[1])):
                probs.append(f"{k} 최적값 {best}이 탐색 범위 끝이에요 {rng} (범위를 넓혀요)")

    elif stage == "S7":
        probs, t = _need_doc(root, out, [["베이스라인", "baseline"], ["한계", "limitation"], ["논문", "선행", "paper"]])
        if t is not None and _has_number(t, root) is False:
            probs.append("리포트 숫자가 metrics.json의 model 값과 맞지 않아요")
        ep = os.path.join(root, "pip_result/S7/errors.csv")
        if not os.path.isfile(ep):
            probs.append("pip_result/S7/errors.csv 없음 (오분류 상위 N건 + 원인)")
        else:
            head, rows = _rows(ep)
            col = next((h for h in head if "원인" in h or "cause" in h.lower()), None)
            if not rows:
                probs.append("errors.csv가 비어 있어요")
            elif not col:
                probs.append("errors.csv에 원인 열이 없어요")
            else:
                empty = sum(1 for r in rows if not str(r[col]).strip())
                if empty:
                    probs.append(f"오분류 {empty}건에 원인 태그가 없어요")
                notes.append(f"오분류 사례 {len(rows)}건")

    elif stage == "S8":
        files = _py_files(root, CODE["S8"])
        if not files:
            probs.append(f"{CODE['S8']}에 .py 파일이 없어요")
        if _text(root, out) is None:
            probs.append(f"{out} 없음 (API 명세)")
        probs += _compile(files)
        p, n = _run_tests(root, "serve")
        probs += p
        notes += n
        if files and not any("features" in (open(f, encoding="utf-8", errors="replace").read()) for f in files):
            probs.append("서빙 코드가 src/features를 쓰지 않아요 (학습·서빙 같은 코드)")
        sm, err = _load(root, "pip_result/S8/smoke.json")
        if err:
            probs.append(err + " (스모크 테스트 결과)")
        else:
            rate = _num(sm.get("match_rate"))
            if rate is None or rate < 1.0:
                probs.append(f"예측 클래스 일치율 {sm.get('match_rate')} (100%여야 해요)")
            log = _text(root, SPEC["S6"]["out"]) or ""
            if not sm.get("run_id") or str(sm["run_id"]) not in log:
                probs.append(f"smoke.json run_id({sm.get('run_id')})가 실험 로그에 없어요")
            notes.append(f"지연 {sm.get('latency_ms', '확인 안 됨')}ms")

    elif stage == "S9":
        code = CODE["S9"]
        p = os.path.join(root, code)
        if not os.path.isdir(p) or not [f for f in os.listdir(p) if not f.startswith(".")]:
            probs.append(f"{code}이 비어 있어요")
        probs += _compile(_py_files(root, code))
        if _text(root, out) is None:
            probs.append(f"{out} 없음 (지표 정의서)")
        dr, err = _load(root, "pip_result/S9/drift.json")
        if err:
            probs.append(err + " (드리프트 기준)")
        elif not dr.get("reference") or not os.path.exists(os.path.join(root, dr["reference"])):
            probs.append(f"드리프트 기준 파일이 없어요: {dr.get('reference')} (S5 분포를 기준으로)")
        if not _lines(_text(root, "pip_result/S9/alert_test.log")):
            probs.append("pip_result/S9/alert_test.log가 없거나 비어 있어요 (테스트 알림을 실제로 보내요)")

    elif stage == "S11":
        t = _text(root, out)
        if t is None:
            probs.append(f"{out} 없음 (python3 scripts/make_report.py로 만들어요)")
        else:
            if "make_report.py" not in t:
                probs.append("보고서가 make_report.py로 만든 것이 아니에요 (형식이 단계마다 같아야 해요)")
            want = ["S0"] + [s for s in SPEC if s != "S11" and os.path.isdir(os.path.join(root, RES, s))
                             and [f for f in os.listdir(os.path.join(root, RES, s)) if not f.startswith(".")]]
            parts = re.split(r"<h2 id=", t)
            heads = {p.split('"')[1]: p for p in parts[1:]}
            for s in want:
                if s not in heads:
                    probs.append(f"보고서에 {s} 절이 없어요")
                else:
                    miss = [k for k in ("한 일", "결과", "산출물", "확인할 점") if f"<b>{k}</b>" not in heads[s]]
                    if miss:
                        probs.append(f"{s} 절에 {', '.join(miss)} 항목이 없어요")
            if _has_number(t, root) is False:
                probs.append("보고서 요약 숫자가 metrics.json의 model 값과 맞지 않아요")
            notes.append(f"보고서 절 {len(want)}개 · '확인 안 됨' {t.count('확인 안 됨')}곳")

    elif stage == "S10":
        probs, t = _need_doc(root, out, [["목표"], ["다음", "개선", "액션"]])
        if t is not None:
            if _has_number(t, root) is False:
                probs.append("회고에 실제 지표(metrics.json model 값)가 없어요")
            if not re.search(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}|\d{1,2}월", t):
                probs.append("다음 액션에 기한(날짜)이 없어요")
    return probs, notes


def spot(root):
    """직접 확인할 3곳. 숫자만 모아 보여준다 (모르면 확인 안 됨)"""
    cl, _ = _load(root, "pip_result/S3/cleaning.json")
    rows = (cl or {}).get("rows") or {}
    a = ", ".join(f"{k} {v}행" for k, v in rows.items()) or "확인 안 됨"
    b = "확인 안 됨"
    p = os.path.join(root, SPEC["S6"]["out"])
    if os.path.isfile(p):
        head, rs = _rows(p)
        low = [h.lower() for h in head]
        if "selected" in low:
            sel = [r for r in rs if _truthy(r[head[low.index("selected")]])]
            if sel:
                b = ", ".join(f"{h}={sel[0][h]}" for h in head if h.lower() != "selected")[:200]
    sm, _ = _load(root, "pip_result/S8/smoke.json")
    c = f"{sm.get('match_rate')} (run {sm.get('run_id')})" if sm else "확인 안 됨"
    return [f"S3 정제 후 행 수: {a}", f"S6 최종 run: {b}", f"S8 예측 일치율: {c}"]


def phase_spec_md(stage):
    """make_phases.py가 Phase md에 넣는 검수표"""
    s = SPEC.get(stage)
    if not s:
        return []
    out = ["## 검수표", f"- 주 산출물: {s['out']}"]
    out += [f"- 같이 낼 것: {r} — {w}" for r, w in s["need"]]
    out += [f"- 있으면 좋은 것: {r} — {w}" for r, w in s["opt"]]
    out += ["- 자동 검사: " + " · ".join(s["auto"]), "- 사람이 판단: " + " · ".join(s["judge"]), ""]
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("사용: python3 scripts/harness_checks.py S1  |  python3 scripts/harness_checks.py spot")
    st = sys.argv[1].upper()
    if st == "SPOT":
        print(SPOT)
        for x in spot(os.getcwd()):
            print(f"· {x}")
        sys.exit(0)
    if st == "S0":
        print("· S0은 S1 문제정의서에 합쳐졌어요. S1 검사로 봐요")
        st = "S1"
    # 경로 우선순위: 명령에 적은 경로 > execute.py가 넘긴 단계 산출물 > 기본값
    rel = (sys.argv[2] if len(sys.argv) > 2 else "") or os.environ.get("HARNESS_OUT") or DEFAULT_OUT.get(st, "")
    p, n = stage_cli(st, os.getcwd(), rel)
    for x in n:
        print(f"· {x}")
    for x in p:
        print(f"✗ {x}")
    print(f"{st} 기본 검증 {'통과' if not p else '실패'}")
    sys.exit(1 if p else 0)
