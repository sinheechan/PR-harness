# shc-harness harness_checks.py — 단계별 기본 내용 검사 (execute.py가 부른다. 표준 라이브러리만)
"""단계 코드별로 항상 도는 검사. 각 함수는 (문제 목록, 참고 목록)을 돌려준다.

프로젝트마다 다른 부분은 아래 설정 파일이 정한다 (해당 단계에서 Claude가 만든다):
- data/schema.json      S3  {"files": ["data/raw/train.csv"], "columns": {"Age": {"type": "number", "max_null": 0.3}, ...}}
                            CSV가 아닌 데이터면 {"skip": "이유"}
- data/splits/split.json S4  {"files": {"train": "data/splits/train.csv", "test": "data/splits/test.csv"}, "key": "PassengerId", "group": "track_id"(선택)}
- configs/eval.json     S4  {"metric": "accuracy", "higher_is_better": true, "goal": 0.80}
- reports/metrics.json  S6·S7 {"metric": "accuracy", "model": 0.83, "baseline": 0.62, "produced_by": "python3 -m src.eval.evaluate"}
S4를 통과하면 분할 파일과 eval.json의 해시를 phases/작업명/locks.json에 잠그고, 이후 모든 Phase에서 바뀌지 않았는지 본다.
"""
import csv
import hashlib
import json
import math
import os
import shutil
import subprocess

SCHEMA = "data/schema.json"
SPLIT = "data/splits/split.json"
EVAL = "configs/eval.json"
METRICS = "reports/metrics.json"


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
        return [err + " (지표는 스크립트가 쓴 reports/metrics.json만 인정해요)"], notes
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
    bak = p + ".bak"
    shutil.copyfile(p, bak)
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
            shutil.copyfile(bak, p)
        os.remove(bak)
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
