#!/usr/bin/env python3
# shc-harness execute.py — 하네스 Phase 실행·검증 엔진 (프로젝트마다 같은 파일, 내용은 phases.json이 정한다)
"""사용 (프로젝트 루트에서):
  python3 scripts/execute.py 작업명 start N    Phase N 시작 시각 기록
  python3 scripts/execute.py 작업명 check N    Phase N 검증 → done/failed 기록, 통과하면 git 커밋
  python3 scripts/execute.py 작업명 check all  모든 Phase 다시 검증
  python3 scripts/execute.py 작업명 report     결과 보고 출력 (--json: 관리실 실행 기록용 요약)
옵션: --no-commit (커밋 안 함), --dry (기록·커밋 없이 검사만, Stop hook용), --timeout 초 (검증 명령 제한 시간, 기본 900)
검증 = ① 폴더 구조 ② 산출물 ③ 단계 기본 내용 검사(harness_checks.py: S3 스키마, S4 분할 누수·잠금, S6·S7 지표 재계산·베이스라인) ④ 검증 명령 종료 코드 0(기본은 harness_checks.py S번호 = 단계 검수표).
report 끝에 직접 확인할 3곳(S3 정제 후 행 수·S6 최종 run·S8 일치율)을 숫자로 뽑는다.
S4 통과 시 분할·지표 설정을 locks.json에 잠그고 이후 Phase마다 바뀌지 않았는지 본다.
종료 코드: 통과 0, 실패 1, 사용법 오류 2.
"""
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import harness_checks
except ImportError:  # 검사 묶음이 없으면 형식 검사만
    harness_checks = None

LINE = "=" * 50


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ts(s):
    try:
        return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
    except (TypeError, ValueError):
        return None


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fp:
        return json.load(fp)


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fp:
        json.dump(data, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    os.replace(tmp, path)


def tests_passed(text):
    """pytest·unittest 출력에서 통과 수를 읽는다. 못 읽으면 None."""
    m = re.findall(r"(\d+) passed", text)
    if m:
        return int(m[-1])
    m = re.search(r"Ran (\d+) tests?.*?\n\s*OK", text, re.S)
    if m:
        return int(m.group(1))
    return None


def check_phase(root, plan, ph, timeout, locks):
    problems, notes = [], []
    for f in plan.get("folders", []):
        if not os.path.isdir(os.path.join(root, f)):
            problems.append(f"폴더 없음: {f}/")
    out = (ph.get("out") or "").strip()
    if out:
        p = os.path.join(root, out)
        if out.endswith("/"):
            if not os.path.isdir(p) or not any(n for n in os.listdir(p) if not n.startswith(".")):
                problems.append(f"산출물 비어 있음: {out}")
        elif not os.path.exists(p):
            problems.append(f"산출물 없음: {out}")
    if harness_checks:
        p, n = harness_checks.run_stage(root, ph.get("stage", ""), locks, timeout)
        problems += p
        notes += n
    tests, log = None, ""
    cmd = (ph.get("check") or "").strip()
    if cmd:
        try:
            if re.match(r"python3?\s", cmd):  # 어느 PC든 지금 파이썬으로
                cmd = f'"{sys.executable}" ' + cmd.split(None, 1)[1]
            env = dict(os.environ, HARNESS_STAGE=ph.get("stage", ""), HARNESS_OUT=out)
            r = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=timeout, env=env)
            log = (r.stdout or "") + (r.stderr or "")
            tests = tests_passed(log)
            if r.returncode != 0:
                problems.append(f"검증 명령 실패({r.returncode}): {cmd}")
        except subprocess.TimeoutExpired:
            problems.append(f"검증 명령 시간 초과({timeout}s): {cmd}")
    return problems, notes, tests, log[-3000:]


def git_commit(root, n, name):
    if not os.path.isdir(os.path.join(root, ".git")):
        return "git 저장소 아님"
    subprocess.run(["git", "add", "-A"], cwd=root, capture_output=True)
    r = subprocess.run(["git", "commit", "-m", f"phase {n}: {name}"], cwd=root, capture_output=True, text=True)
    return "커밋함" if r.returncode == 0 else "바뀐 파일 없음"


def report(plan, st, root=None):
    phases = plan["phases"]
    rows, total, done, tests, known, firsts, tries = [], 0.0, 0, 0, False, 0, 0
    for ph in phases:
        s = st.get(str(ph["n"]), {})
        a, b = ts(s.get("start")), ts(s.get("end"))
        sec = int(b - a) if a and b and b >= a else None
        if sec is not None:
            total += sec
        if s.get("tests") is not None:
            tests += s["tests"]
            known = True
        state = s.get("state", "pending")
        tries += s.get("attempts", 0)
        firsts += 1 if s.get("first_pass") else 0
        label = f"Phase {ph['n']}: {ph['name']}"
        if state == "done":
            done += 1
            rows.append(f" ✓ {label} [{sec if sec is not None else '?'}s]")
        elif state == "failed":
            rows.append(f" ✗ {label} [{sec if sec is not None else '?'}s] {'; '.join(s.get('problems', []))[:120]}")
        elif state == "running":
            rows.append(f" … {label} [진행 중]")
        else:
            rows.append(f" · {label} [대기]")
    pending = sum(1 for ph in phases if st.get(str(ph["n"]), {}).get("state", "pending") != "done")
    failed = next((ph["n"] for ph in phases if st.get(str(ph["n"]), {}).get("state") == "failed"), None)
    task = plan["task"]
    end = f" Task '{task}' completed!" if done == len(phases) else (f" Task '{task}' stopped at Phase {failed}" if failed else f" Task '{task}' in progress")
    out = [LINE, " Harness Executor", f" Task: {task} | Phases: {len(phases)} | Pending: {pending}", LINE, *rows, LINE, end, LINE,
           f"총 소요 시간 {round(total / 60)}분 · Phase 완료 {done}/{len(phases)} · 테스트 통과 {tests if known else '확인 안 됨'}{'개' if known else ''}",
           f"1차 통과 {firsts}/{len(phases)} · 검증 시도 {tries}회"]
    goals = [n for ph in phases for n in st.get(str(ph["n"]), {}).get("notes", []) if n.startswith("목표")]
    if goals:
        out.append(goals[-1])
    if root and harness_checks:
        out += [harness_checks.SPOT] + [f" · {x}" for x in harness_checks.spot(root)]
    summary = {"task": task, "phases": len(phases), "done": done, "first": firsts, "tries": tries,
               "minutes": round(total / 60), "tests": tests if known else None, "note": goals[-1] if goals else ""}
    return "\n".join(out), done == len(phases), summary


def main():
    args, no_commit, dry, timeout, it = [], False, False, 900, iter(sys.argv[1:])
    for a in it:
        if a == "--no-commit":
            no_commit = True
        elif a == "--dry":
            dry = True
        elif a == "--timeout":
            timeout = int(next(it, "900"))
        else:
            args.append(a)
    if len(args) < 2 or args[1] not in ("start", "check", "report"):
        print(__doc__)
        sys.exit(2)
    task, cmd = args[0], args[1]
    root = os.getcwd()
    base = os.path.join(root, "phases", task)
    plan = load(os.path.join(base, "phases.json"))
    if not plan:
        print(f"phases/{task}/phases.json 이 없어요. 하네스를 먼저 적용하세요.")
        sys.exit(2)
    st_path = os.path.join(base, "status.json")
    lock_path = os.path.join(base, "locks.json")
    st = load(st_path, {})
    by_n = {str(ph["n"]): ph for ph in plan["phases"]}

    if cmd == "report":
        text, ok, summary = report(plan, st, root)
        print(json.dumps(summary, ensure_ascii=False) if "--json" in sys.argv else text)
        sys.exit(0 if ok else 1)

    if len(args) < 3:
        print(__doc__)
        sys.exit(2)
    target = args[2]
    if cmd == "start":
        if target not in by_n:
            print(f"Phase {target} 가 없어요 (1~{len(by_n)})")
            sys.exit(2)
        prev = [ph for ph in plan["phases"] if ph["n"] < int(target) and st.get(str(ph["n"]), {}).get("state") != "done"]
        if prev:
            print(f"앞 Phase가 아직 통과하지 않았어요: {', '.join(str(p['n']) for p in prev)}")
            sys.exit(1)
        st[target] = {"state": "running", "start": now()}
        save(st_path, st)
        print(f"Phase {target}: {by_n[target]['name']} 시작")
        ag = os.path.join(root, plan.get("agent_md") or "Agent.md")
        if os.path.isfile(ag):  # 최상위 규칙: Phase마다 다시 읽힌다
            with open(ag, encoding="utf-8", errors="replace") as fp:
                txt = fp.read()
            print(f"\n[최상위 규칙 {os.path.basename(ag)} — 하네스 규칙보다 우선]\n" + txt[:3000] + ("\n…(잘림)" if len(txt) > 3000 else ""))
        return

    targets = list(by_n) if target == "all" else [target]
    if any(t not in by_n for t in targets):
        print(f"Phase {target} 가 없어요 (1~{len(by_n)})")
        sys.exit(2)
    all_ok = True
    for t in targets:
        ph = by_n[t]
        s = dict(st.get(t) or {"start": now()})
        s.setdefault("start", now())
        locks = load(lock_path, {})
        problems, notes, tests, log = check_phase(root, plan, ph, timeout, locks)
        s["attempts"] = s.get("attempts", 0) + 1
        if s["attempts"] == 1:
            s["first_pass"] = not problems
        s.update({"state": "failed" if problems else "done", "end": now(), "problems": problems, "notes": notes, "tests": tests})
        if not problems and not dry and ph.get("stage") == "S4" and not locks and harness_checks:
            save(lock_path, harness_checks.make_locks(root))
            notes.append("분할·지표 설정을 locks.json에 잠금")
        if not dry:
            st[t] = s
            save(st_path, st)
        if problems:
            all_ok = False
            print(f"✗ Phase {t}: {ph['name']}")
            for p in problems:
                print(f"   - {p}")
            if log.strip():
                print("   --- 검증 출력 끝부분 ---\n" + "\n".join("   " + x for x in log.strip().splitlines()[-15:]))
            if target != "all":
                break
        else:
            msg = "" if no_commit or dry or target == "all" else f" ({git_commit(root, t, ph['name'])})"
            print(f"✓ Phase {t}: {ph['name']}{msg}")
            for n in notes:
                print(f"   · {n}")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
