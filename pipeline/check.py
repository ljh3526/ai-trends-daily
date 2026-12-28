#!/usr/bin/env python3
"""원고를 검사한다. 형식, 길이, 빠진 항목, 그리고 글 속 숫자가 근거 자료에 있는지 본다.
어제와 겹치는 항목은 짧은지, 새 항목은 자세한지, 순위에 처음 오른 항목은 특집이 있는지도 본다.

사용: python3 pipeline/check.py YYYY-MM-DD   (문제가 있으면 목록을 보여 주고 1로 끝난다)
"""
import json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANNED = re.compile(r'혁신적|획기적|게임 ?체인저|각광|돌풍|열풍|를 통해|을 통해|에 대한|!|https?:|www\.|[<>]|[\U0001F000-\U0001FAFF\u2600-\u27BF]')
UNIT = {'만': 1e4, '억': 1e8, '조': 1e12, 'k': 1e3, 'm': 1e6, 'b': 1e9, 't': 1e12, 'million': 1e6, 'billion': 1e9, 'trillion': 1e12, 'thousand': 1e3}
NUM = re.compile(r'(\d[\d,]*(?:\.\d+)?)[\s-]*(만|억|조|million|billion|trillion|thousand|[kKmMbBtT](?![a-zA-Z]))?')
SIZE = {'short': (45, 48, 80, 0), 'feature': (45, 60, 100, 0), 'long': (170, 60, 100, 80)}   # 쓰는 법마다 text, why_now, talk의 최대 글자 수와 text의 최소 글자 수
BOXES = ('can', 'how', 'differ', 'mind')
ONLY_DATE = re.compile(r'[\d년월일 ]+(?:에 |자로 )?(?:새로 |처음 )?(?:공개|출시|발표)(?:됐다|되었다|했다|된 모델이다)\.?')   # 공개일은 지면에 따로 나온다
WORDS = {w: float(k) for k, w in enumerate('one two three four five six seven eight nine ten eleven twelve'.split(), 1)}
CHAIN = re.compile(r'(?<![\d.,])\d[\d,]*\s*[조억](?:\s*\d[\d,]*\s*[억만])+')


def numbers(text):
    """글 속 숫자를 (단위까지 곱한 값, 적힌 모양)으로 준다. 1억 4500만처럼 이어 쓴 수는 하나로 본다."""
    one = lambda s: [(float(n.replace(',', '')) * UNIT.get(u.lower(), 1), n + u) for n, u in NUM.findall(s)]
    return [(sum(v for v, _ in one(c)), c) for c in CHAIN.findall(text)] + one(CHAIN.sub(' ', text))


def values(text):
    return {v for v, _ in numbers(text)} | {float(n.replace(',', '')) for n, _ in NUM.findall(text)} | {WORDS[w] for w in re.findall('[a-z]+', text.lower()) if w in WORDS}


def unsupported(text, known):
    """근거에 없는 숫자를 돌려준다. 10 이하의 정수는 개수나 달로 흔히 쓰여 넘어간다."""
    bad = []
    for v, shown in numbers(text):
        if v == int(v) and v <= 10: continue
        if not any(abs(v - k) <= max(abs(k) * .015, 1e-9) for k in known): bad.append(shown)
    return bad


def same_word(a, b):
    """조사만 다르면 같은 낱말로 본다(노트북, 노트북에서). AI는 매일 쓰일 말이라 뺀다."""
    n = len(os.path.commonprefix([a, b])); return n >= max(2, min(len(a), len(b)) - 1) and not a.startswith('AI')


def sections(brief):
    parts = re.split(r'^### (\S+).*$', brief, flags=re.M); out = {}
    for key, body in zip(parts[1::2], parts[2::2]): out[key] = out.get(key, '') + body.split('\n## ')[0]
    return out


def check(ed, data, brief):
    err = []; bad = err.append; sec = sections(brief); everything = values(brief) | values(json.dumps(data))
    ups = {i: p['up'] for i, p in data['papers'].items()}; past = data.get('past') or {}; deep = 'features' in data   # 쓰는 법이 없는 옛 자료는 예전 길이로 본다

    def line(where, text, limit, known=None, need=True, least=0):
        if not isinstance(text, str): return bad(f'{where}: 글이 아니다')
        if need and not text.strip(): return bad(f'{where}: 비어 있다')
        if len(text) > limit: bad(f'{where}: {len(text)}자. {limit}자까지')
        if text.strip() and len(text) < least: bad(f'{where}: {len(text)}자. 자세히 쓸 자리라 {least}자 이상')
        m = BANNED.search(text)
        if m: bad(f'{where}: 쓰지 않는 표현 「{m.group(0)}」')
        if known is not None:
            miss = unsupported(text, known)
            if miss: bad(f'{where}: 근거 자료에 없는 숫자 {", ".join(miss)}')

    def facts(key, extra=()):
        d = data['repos'].get(key) or data['models'].get(key) or data['posts'].get(key) or data['threads'].get(key) or data['hn'].get(key) or {}
        k = values(sec.get(key, '') + json.dumps(d) + data['date'] + key) | set(extra)
        if d.get('week') and d.get('gain'): k.add(round(d['gain'] / (d['week'] / 7), 1))
        if d.get('orig_gb') and d.get('weights_gb'): k.add(round(d['orig_gb'] / d['weights_gb']))
        if d.get('thread'): k |= values(sec.get('thread:' + d['thread'], ''))
        if d.get('hn'): k |= values(sec.get('hn:' + d['hn'], '') + json.dumps(data['hn'].get(d['hn'], {})))
        return k

    def body(key, item, about, known, old):
        """쓰는 법에 맞는 길이인지 본다. 근거가 얼마 없으면 길게 쓰라고 하지 않는다."""
        write = about.get('write'); text, now, talk, least = SIZE.get(write, (old, 48, 80, 0))
        line(f'{key}.text', item['text'], text, known, least=least if len(sec.get(key, '')) > 900 else 0)
        line(f'{key}.why_now', item.get('why_now', ''), now, known, False); line(f'{key}.talk', item.get('talk', ''), talk, known, False)
        if write and ONLY_DATE.fullmatch(item.get('why_now', '')): bad(f'{key}.why_now: 날짜뿐이다. 무엇이 달라졌는지 쓰거나 비운다')
        for part in ('why_now', 'talk'):
            if write == 'short' and item.get(part) and part not in about['news']: bad(f'{key}.{part}: 짧게 쓸 항목이고 새 소식이 없다. 비운다')
        if item.get('talk') and not (about.get('hn') or about.get('thread')): bad(f'{key}.talk: 댓글 자료가 없는데 썼다')

    refs = {'repo': data['repos'], 'model': data['models'], 'post': data['posts'], 'thread': data['threads'], 'hn': data['hn']}
    def ref_ok(where, ref, kinds):
        kind, _, key = str(ref).partition(':')
        if kind not in kinds or key not in refs[kind]: bad(f'{where}: 자료에 없는 ref 「{ref}」'); return None
        return key

    try:
        if ed['date'] != data['date']: bad('date가 자료의 날짜와 다르다')
        # 주제 분류를 먼저 본다. 표지 문장이 이 합계를 인용할 수 있다.
        ids = [i for t in ed['topics'] for i in t['ids']]
        lost, extra, twice = set(ups) - set(ids), set(ids) - set(ups), {i for i in ids if ids.count(i) > 1}
        if lost or extra or twice: bad(f'topics: 빠진 논문 {sorted(lost)}, 목록에 없는 논문 {sorted(extra)}, 겹친 논문 {sorted(twice)}')
        if not 4 <= len(ed['topics']) <= 6: bad('topics: 4~6개')
        sums = {t['name']: sum(ups.get(i, 0) for i in t['ids']) for t in ed['topics']}; total = sum(ups.values())
        share = {round(100 * s / total) for s in sums.values()} if total else set()
        for t in ed['topics']: line('topics.name', t['name'], 16)
        for side in ('github', 'hf'):
            c = ed['cover'][side]; h = c['headline']
            if len(h) != 3 or any(not 1 <= len(x) <= 5 for x in h): bad(f'cover.{side}.headline: 세 줄, 한 줄에 5자 이하')
            again = [w for w in ' '.join(h).split() if any(same_word(w, o) for o in (past.get('cover') or {}).get(side, []))]
            if again: bad(f'cover.{side}.headline: 지난 호 표지에 쓴 낱말 {", ".join(again)}. 다른 흐름이나 다른 말로 쓴다')
            line(f'cover.{side}.headline', ' '.join(h), 20); line(f'cover.{side}.why', c['why'], 60, everything | set(sums.values()) | share | {total, len(ups)})
        kinds = [p['kind'] for p in ed['picks']]
        if kinds[:2] != ['try', 'get'] or len(kinds) != 3 or kinds[2] not in ('care', 'know'): bad('picks: try, get, care(또는 know) 순서로 셋')
        for p in ed['picks']:
            key = ref_ok(f"picks.{p['kind']}", p['ref'], refs)
            if p['ref'] in past.get('picks', []): bad(f"picks.{p['kind']}: 최근 다섯 호에서 이미 고른 {p['ref']}")
            line(f"picks.{p['kind']}.name", p['name'], 24); line(f"picks.{p['kind']}.text", p['text'], 70, everything | facts(key) if key else None)
        need = data['top'] + [n for n, _ in data['month']] + ed['talk']
        for n in need:
            if n not in ed['repos']: bad(f'repos: {n} 이 없다')
        for n, r in ed['repos'].items():
            if n not in data['repos']: bad(f'repos: 자료에 없는 {n}'); continue
            line(f'{n}.kind', r['kind'], 6); body(n, r, data['repos'][n], facts(n), 75)
            if not isinstance(r.get('ai'), bool): bad(f'{n}.ai: true 또는 false')
        if len(ed['skills']) != min(4, len(data['skills'])): bad('skills: 넷')
        for s in ed['skills']:
            have = (data['repos'].get(s['repo']) or {}).get('install') or []
            if s['repo'] not in data['skills']: bad(f"skills: 후보에 없는 {s['repo']}")
            if not s['commands'] or any(not isinstance(i, int) or not 0 <= i < len(have) for i in s['commands']): bad(f"skills {s['repo']}: 없는 명령 번호")
            line(f"skills {s['repo']}.when", s['when'], 40, facts(s['repo']))
            if deep: line(f"skills {s['repo']}.text", s.get('text', ''), 110, facts(s['repo']), s['repo'] not in ed['repos'], 40)
        if len(ed['talk']) > 3 or any(n not in data['talk'] for n in ed['talk']): bad('talk: 후보에서 셋까지')
        for n in ed['talk']:
            if not (ed['repos'].get(n) or {}).get('talk'): bad(f'talk: {n} 의 talk 문장이 없다')
        if len(ed['small']) > 2 or any(i not in data['small'] for i in ed['small']): bad('small: 후보에서 2개까지')
        if len(ed['others']) != min(3, len(data['others'])) or any(i not in data['others'] for i in ed['others']): bad('others: 후보에서 셋')
        for i in [f['id'] for f in data['families']] + ed['small'] + ed['others']:
            if i not in ed['models']: bad(f'models: {i} 가 없다')
        for i, m in ed['models'].items():
            if i not in data['models']: bad(f'models: 자료에 없는 {i}'); continue
            line(f'{i}.name', m['name'], 26); line(f'{i}.maker', m['maker'], 20); body(i, m, data['models'][i], facts(i), 80)
        # 순위에 처음 오른 것은 하나도 빠짐없이 특집으로 쓴다
        want, got = data.get('features', []), [f['ref'] for f in ed.get('features', [])]
        if sorted(want) != sorted(got): bad(f'features: 빠진 특집 {sorted(set(want) - set(got))}, 특집이 아닌 것 {sorted(set(got) - set(want))}, 겹친 것 {sorted({x for x in got if got.count(x) > 1})}')
        for f in ed.get('features', []):
            key = f['ref'].partition(':')[2]; w = f'features {key}'; k = facts(key); rich = len(sec.get(key, '')) > 1500
            line(w + '.title', f['title'], 28, k); line(w + '.text', f['text'], 320, k, least=190 if rich else 60)
            for b in BOXES: line(f'{w}.{b}', f.get(b, ''), 90, k, False)
            if sum(bool(f.get(b)) for b in BOXES) < (3 if rich else 1): bad(f"{w}: can, how, differ, mind 가운데 {'셋' if rich else '하나'} 이상 채운다")
        if len(ed['spaces']) != min(2, len(data['spaces'])): bad('spaces: 둘')
        for s in ed['spaces']:
            if s['id'] not in data['spaces']: bad(f"spaces: 자료에 없는 {s['id']}"); continue
            line('spaces.name', s['name'], 18); line('spaces.text', s['text'], 60, values(json.dumps(data['spaces'][s['id']])))
        best = data.get('papers_pick') or sorted(ups, key=lambda i: -ups[i])[:6]
        if len(ed['papers']) != min(5, len(best)) or any(p['id'] not in best for p in ed['papers']): bad(f'papers: 해설 후보 {best} 가운데 다섯')
        figs = 0
        for p in ed['papers']:
            k = values(sec.get(p['id'], '')); w = f"papers {p['id']}"
            line(w + '.title', p['title'], 34, k); line(w + '.short', p['short'], 24); line(w + '.text', p['text'], 170 if deep else 110, k, least=80 if deep else 0); f = p.get('figure')
            if f:
                figs += 1; line(w + '.figure', f['caption'], 44, k)
                nums = [r[1] for r in f['rows']] if f['type'] == 'bars' else [f['total'], f['filled']]
                if f['type'] == 'bars' and not 2 <= len(f['rows']) <= 4: bad(w + '.figure: 막대는 2~4개')
                if f['type'] == 'dots' and not 0 < f['filled'] <= f['total'] <= 120: bad(w + '.figure: 점은 120개까지')
                miss = [n for n in nums if not any(abs(abs(n) - v) <= abs(v) * .001 for v in k)]
                if miss: bad(f'{w}.figure: 초록에 없는 숫자 {miss}')
        if figs > 2: bad('papers: 그림은 두 편까지')
        if len(ed['issues']) != 3: bad('issues: 셋')
        for n, i in enumerate(ed['issues'], 1):
            if i['label'] not in ('주의', '논쟁', '검증 필요', '소식'): bad(f'issues {n}: label은 주의, 논쟁, 검증 필요, 소식')
            key = ref_ok(f'issues {n}', i['ref'], ('post', 'thread', 'hn')); k = everything | facts(key) if key else None
            if i['ref'] in past.get('issues', []): bad(f"issues {n}: 지난 호에 이미 실은 {i['ref']}")
            line(f'issues {n}.title', i['title'], 30, k); line(f'issues {n}.text', i['text'], 190 if deep else 140, k, least=80 if deep else 0)
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as e:
        bad(f'형식이 맞지 않는다: {type(e).__name__} {e}'); return err, {}
    return err, {'주제별 추천': sums, '전체 추천': total}


def main():
    day = sys.argv[1]; read = lambda f: (ROOT / f).read_text(encoding='utf-8')
    try: ed = json.loads(read(f'editions/{day}.json'))
    except FileNotFoundError: sys.exit(f'editions/{day}.json 이 없다')
    except json.JSONDecodeError as e: sys.exit(f'JSON 문법 오류: {e}')
    err, note = check(ed, json.loads(read(f'data/{day}.json')), read(f'brief/{day}.md'))
    if note: print(json.dumps(note, ensure_ascii=False))
    if err: print(f'고칠 것 {len(err)}건'); print('\n'.join('- ' + e for e in err)); sys.exit(1)
    print('검사 통과')


if __name__ == '__main__':
    main()
