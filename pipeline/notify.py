#!/usr/bin/env python3
"""08:00에 알림을 보낸다. Discord 푸시와, GitHub 이슈 멘션으로 가는 메일.

주소가 실제로 열리는지 확인한 뒤 보내고, 하루에 한 번만 보낸다(오늘 날짜의 이슈가 있으면 이미 보낸 것).
환경 변수: SITE(주소), GITHUB_REPOSITORY, GITHUB_REPOSITORY_OWNER, GH_TOKEN, PUSH_URL(Discord 웹훅, 없으면 메일만)
사용: python3 pipeline/notify.py [--at 08:00] [--dry-run]
"""
import argparse, datetime as dt, json, os, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'pipeline'))
from render import NAME, day_ko, short, simple_edition  # noqa: E402

KST = dt.timezone(dt.timedelta(hours=9))


def load(day):
    d = json.loads((ROOT / f'data/{day}.json').read_text(encoding='utf-8')); p = ROOT / f'editions/{day}.json'
    return d, json.loads(p.read_text(encoding='utf-8')) if p.exists() else simple_edition(d)


def lines(d, e):
    top = next((n for n in d['top'] if e['repos'][n].get('ai', True)), d['top'][0]); fam = d['families'][0]
    got = [f"**GitHub** {' '.join(e['cover']['github']['headline'])} ({short(top)} +{d['repos'][top]['gain']:,})",
           f"**Hugging Face** {' '.join(e['cover']['hf']['headline'])} ({e['models'][fam['id']]['name']} {fam['total']:,}점)"]
    label = {'try': '써볼 것', 'get': '받아볼 것', 'care': '조심할 것', 'know': '알아둘 것'}
    return got + [f"**{label[p['kind']]}** {p['name']}" for p in e['picks']]


def opened(url, day):
    for _ in range(20):   # Pages에 반영될 때까지 최대 5분
        try:
            if day in urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'ai-trends-daily'}), timeout=15).read().decode('utf-8', 'replace'): return True
        except Exception: pass
        time.sleep(float(os.environ.get('RETRY_SECONDS', 15)))
    return False


def discord(hook, text):
    body = json.dumps({'username': NAME, 'content': text, 'allowed_mentions': {'parse': []}}).encode()
    urllib.request.urlopen(urllib.request.Request(hook, body, {'Content-Type': 'application/json', 'User-Agent': 'ai-trends-daily'}), timeout=20)


def gh(*a): return subprocess.run(['gh', *a], capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--at'); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    now = dt.datetime.now(KST); day = os.environ.get('ISSUE_DATE') or now.date().isoformat(); site = os.environ.get('SITE', '').rstrip('/'); url = f'{site}/{day}/'
    if not (ROOT / f'data/{day}.json').exists(): return print(f'{day} 자료가 없어 보낼 것이 없다.')
    d, e = load(day); title = f"{NAME} {day_ko(day)}"; body = lines(d, e)
    if a.dry_run: return print(title, *body, url, sep='\n')
    if a.at:              # 일찍 준비됐으면 정해 둔 시각까지 기다린다
        h, m = map(int, a.at.split(':')); wait = (now.replace(hour=h, minute=m, second=0, microsecond=0) - now).total_seconds()
        if 0 < wait < 3 * 3600: print(f'{a.at}까지 {wait / 60:.0f}분 기다린다.', flush=True); time.sleep(wait)
    if not opened(url, day): sys.exit(f'페이지가 열리지 않는다: {url}')
    repo = os.environ['GITHUB_REPOSITORY']; seen = gh('issue', 'list', '-R', repo, '--state', 'all', '--label', 'daily', '--limit', '10', '--json', 'title')
    if seen.returncode == 0 and any(day_ko(day) in i['title'] for i in json.loads(seen.stdout or '[]')): return print('오늘 알림은 이미 보냈다.')
    gh('label', 'create', 'daily', '-R', repo, '--color', '7ee787', '--description', '매일 아침 알림')
    mail = f"[![표지]({site}/cover/{day}.png)]({url})\n\n" + '\n'.join('- ' + x for x in body) + f"\n\n### [오늘 호 열기]({url})\n\n@{os.environ['GITHUB_REPOSITORY_OWNER']}"
    made = gh('issue', 'create', '-R', repo, '--label', 'daily', '--title', f"{day_ko(day)}: {' '.join(e['cover']['github']['headline'])}, {' '.join(e['cover']['hf']['headline'])}", '--body', mail)
    print('메일용 이슈', '만들었다' if made.returncode == 0 else '실패: ' + made.stderr.strip()[:200])
    hook = os.environ.get('PUSH_URL', '')
    if hook:
        try: discord(hook, f'**{title}**\n' + '\n'.join(body) + f'\n{url}'); print('Discord로 보냈다')
        except Exception as x: print('Discord 실패:', type(x).__name__); made.returncode or sys.exit(0); sys.exit(1)
    elif made.returncode: sys.exit(1)


if __name__ == '__main__':
    main()
