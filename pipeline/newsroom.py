#!/usr/bin/env python3
"""원고 작성자가 쓰는 두 명령. 07:10 예약과 07:30 예비 예약이 같은 명령을 쓴다.

start   main에 시작 표시를 올려 수집을 깨우고, 오늘 자료가 준비될 때까지 기다린다. 원고가 있으면 아무것도 올리지 않고 끝낸다.
submit  원고를 검사하고 main에 올린다. 올라가면 발행 워크플로가 시작된다. 다른 실행이 먼저 올렸으면 덮어쓰지 않는다.
"""
import datetime as dt, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def git(*a, ok=False):
    r = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
    if r.returncode and not ok: sys.exit(f"git {' '.join(a)} 실패\n{r.stderr.strip()[-600:]}")
    return r


def push(message):
    """main에 올린다. 같은 파일을 다른 실행이 먼저 올렸으면 그쪽을 남기고 False를 준다."""
    git('add', '-A', *[d for d in ('editions', 'run') if (ROOT / d).exists()]); git('commit', '-q', '-m', message)
    for _ in range(4):   # 수집 워크플로가 먼저 올렸으면 받아서 다시 올린다
        if git('push', '-q', 'origin', 'HEAD:main', ok=True).returncode == 0: return True
        if git('pull', '-q', '--rebase', 'origin', 'main', ok=True).returncode and git('ls-files', '-u').stdout:
            git('rebase', '--abort'); git('checkout', '-q', '-B', 'main', 'origin/main'); return False
        time.sleep(float(os.environ.get('RETRY_SECONDS', 2)))
    sys.exit('main에 올리지 못했다. 저장소 쓰기 권한을 확인해야 한다.')


def written(): return (ROOT / f'editions/{DAY}.json').exists()
def ready(): return (ROOT / f'brief/{DAY}.md').exists() and (ROOT / f'data/{DAY}.json').exists()


def portions(path, size=48000):
    """근거 자료를 한 번에 읽을 만큼씩 나눈 줄 범위. 항목 중간에서는 끊지 않는다."""
    lines = path.read_text(encoding='utf-8').splitlines(); out, start, n = [], 1, 0
    for k, line in enumerate(lines, 1):
        if n > size and line.startswith('#'): out.append((start, k - 1)); start, n = k, 0
        n += len(line)
    return out + [(start, len(lines))]


def used():
    """클라우드에서 이 실행이 여기까지 쓴 토큰. Claude Code가 남긴 기록에서 숫자만 더한다. 못 읽어도 원고 일은 이어 간다."""
    if os.environ.get('CLAUDE_CODE_REMOTE') != 'true': return ''
    try:
        logs = (Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude') / 'projects').glob('*/*.jsonl'); seen = {}
        for line in max(logs, key=lambda p: p.stat().st_mtime).read_text(encoding='utf-8').splitlines():
            m = json.loads(line).get('message') if '"usage"' in line else None
            if isinstance(m, dict) and m.get('usage'): seen[m['id']] = m['usage']   # 한 응답이 여러 줄로 남아 한 번만 센다
        n = lambda *k: sum(u.get(x) or 0 for u in seen.values() for x in k)
        return f"\n여기까지 쓴 토큰: 새로 읽음 {n('input_tokens', 'cache_creation_input_tokens'):,}, 다시 읽음 {n('cache_read_input_tokens'):,}, 씀 {n('output_tokens'):,} (응답 {len(seen)}번)"
    except Exception as x: return f'\n토큰 기록을 읽지 못했다: {type(x).__name__}'


def start():
    git('fetch', '-q', 'origin', 'main'); git('checkout', '-q', '-B', 'main', 'origin/main'); done = f'{DAY} 원고가 이미 있다. 할 일이 없으니 여기서 끝낸다.'
    if written(): return print(done + used())
    # 쓸 원고가 있으면 늘 시작 표시를 올린다. 올릴 권한이 없으면 원고를 쓰기 전에 여기서 멈춘다.
    (ROOT / 'run').mkdir(exist_ok=True); (ROOT / 'run/start.txt').write_text(f'{DAY} {time.time_ns()}\n'); push(f'{DAY} 시작')
    if written(): return print(done)
    if not ready():
        print('수집을 깨웠다. 자료를 기다린다.', flush=True)
        for _ in range(27):
            time.sleep(20); git('pull', '-q', '--rebase', 'origin', 'main', ok=True)
            if ready(): break
        else: sys.exit('9분 안에 자료가 오지 않았다. GitHub Actions의 collect 실행 기록을 확인해야 한다.')
    brief = ROOT / f'brief/{DAY}.md'; cut = portions(brief)
    how = f" ({len(cut)}번으로 나눠 동시에 읽는다: {', '.join(f'offset {a} limit {b - a + 1}' for a, b in cut)})" if len(cut) > 1 else ''
    print(f'오늘은 {DAY}\n저장소 폴더: {ROOT}\n근거 자료: {brief}{how}\n쓸 파일: {ROOT}/editions/{DAY}.json')


def submit():
    r = subprocess.run([sys.executable, str(ROOT / 'pipeline/check.py'), DAY], cwd=ROOT)
    if r.returncode: sys.exit(1)
    print(('올렸다. 발행은 자동으로 이어진다.' if push(f'{DAY} 원고') else f'{DAY} 원고를 다른 실행이 먼저 올렸다. 덮어쓰지 않고 여기서 끝낸다.') + used())


if __name__ == '__main__':
    {'start': start, 'submit': submit}.get(sys.argv[1] if len(sys.argv) > 1 else '', lambda: sys.exit(__doc__))()
