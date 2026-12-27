#!/usr/bin/env python3
"""원고 작성자가 쓰는 두 명령.

start   main에 시작 표시를 올려 수집을 깨우고, 오늘 자료가 준비될 때까지 기다린다.
submit  원고를 검사하고 main에 올린다. 올라가면 발행 워크플로가 시작된다.
"""
import datetime as dt, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()


def git(*a, ok=False):
    r = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True)
    if r.returncode and not ok: sys.exit(f"git {' '.join(a)} 실패\n{r.stderr.strip()[-600:]}")
    return r


def push(message):
    git('add', '-A', *[d for d in ('editions', 'run') if (ROOT / d).exists()]); git('commit', '-q', '-m', message)
    for _ in range(4):   # 수집 워크플로가 먼저 올렸으면 받아서 다시 올린다
        if git('push', '-q', 'origin', 'HEAD:main', ok=True).returncode == 0: return
        git('pull', '-q', '--rebase', 'origin', 'main', ok=True); time.sleep(float(os.environ.get('RETRY_SECONDS', 2)))
    sys.exit('main에 올리지 못했다. 저장소 쓰기 권한을 확인해야 한다.')


def ready(): return (ROOT / f'brief/{DAY}.md').exists() and (ROOT / f'data/{DAY}.json').exists()


def start():
    git('fetch', '-q', 'origin', 'main'); git('checkout', '-q', '-B', 'main', 'origin/main')
    # 매번 시작 표시를 올린다. 올릴 권한이 없으면 원고를 쓰기 전에 여기서 멈춘다.
    (ROOT / 'run').mkdir(exist_ok=True); (ROOT / 'run/start.txt').write_text(f'{DAY} {time.time_ns()}\n'); push(f'{DAY} 시작')
    if (ROOT / f'editions/{DAY}.json').exists(): return print(f'{DAY} 원고가 이미 있다. 할 일이 없으니 여기서 끝낸다.')
    if not ready():
        print('수집을 깨웠다. 자료를 기다린다.', flush=True)
        for _ in range(27):
            time.sleep(20); git('pull', '-q', '--rebase', 'origin', 'main', ok=True)
            if ready(): break
        else: sys.exit('9분 안에 자료가 오지 않았다. GitHub Actions의 collect 실행 기록을 확인해야 한다.')
    print(f'오늘은 {DAY}\n저장소 폴더: {ROOT}\n근거 자료: {ROOT}/brief/{DAY}.md\n쓸 파일: {ROOT}/editions/{DAY}.json')


def submit():
    r = subprocess.run([sys.executable, str(ROOT / 'pipeline/check.py'), DAY], cwd=ROOT)
    if r.returncode: sys.exit(1)
    push(f'{DAY} 원고'); print('올렸다. 발행은 자동으로 이어진다.')


if __name__ == '__main__':
    {'start': start, 'submit': submit}.get(sys.argv[1] if len(sys.argv) > 1 else '', lambda: sys.exit(__doc__))()
