#!/usr/bin/env python3
"""data/와 editions/를 합쳐 site/에 지면을 만든다.

  site/index.html              최신 호
  site/<날짜>/index.html       날짜별 호 (알림은 이 주소로 보낸다)
  site/archive/index.html      지난 호 목록
  site/feed.xml, manifest.webmanifest, cover/<날짜>.png, av/*.webp

원고가 없는 날은 숫자와 원문 소개만으로 간이호를 만든다(--simple YYYY-MM-DD).
사용: python3 pipeline/render.py [--base https://아이디.github.io/ai-trends-daily] [--simple 날짜] [--inline 파일]
"""
import argparse, base64, datetime as dt, html, json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
E = lambda s: html.escape(str(s or ''), quote=True)
WEEK = '월화수목금토일'
NAME = 'AI 데일리 트렌드'
LICENSE = {'apache-2.0': 'Apache 2.0', 'mit': 'MIT', 'openmdw-1.1': 'OpenMDW 1.1', 'gpl-3.0': 'GPL 3.0', 'agpl-3.0': 'AGPL 3.0', 'lgpl-3.0': 'LGPL 3.0', 'bsd-3-clause': 'BSD 3-Clause',
           'cc-by-4.0': 'CC BY 4.0', 'cc-by-sa-4.0': 'CC BY-SA 4.0', 'cc-by-nc-4.0': 'CC BY-NC 4.0'}
BOXES = (('can', '기능'), ('how', '시작하기'), ('differ', '다른 점'), ('mind', '알아 둘 점'))   # 특집의 네 칸


def day_ko(d, week=True):
    d = dt.date.fromisoformat(d); return f'{d.month}월 {d.day}일' + (f' {WEEK[d.weekday()]}요일' if week else '')


def compact(n):
    if n >= 100000: return f'{round(n / 10000):,}만'
    if n >= 10000: return f'{n / 10000:.1f}'.rstrip('0').rstrip('.') + '만'
    return f'{n:,}'


def age(created, today):
    d = (dt.date.fromisoformat(today) - dt.date.fromisoformat(created)).days
    return f'{max(d, 1)}일' if d < 60 else f'{int(d / 30.44)}개월' if d < 365 else f'{d // 365}년'


def out(url, label, cls=''): return f'<a href="{E(url)}" target="_blank" rel="noopener"{f" class={cls}" if cls else ""}>{E(label)}</a>'
def short(n): return n.split('/')[-1]
def spec(m):
    w = m.get('weights_gb') or 0; q = m.get('q4_gb') or 0; lic = str(m.get('license') or '')
    size = f'4비트 파일 {q:g}GB' if q else (f'{w:.0f}GB 서버용' if w > 90 else f'{w:g}GB') if w else ''
    return ', '.join(x for x in (size, lic and LICENSE.get(lic.lower(), '별도 라이선스')) if x)


def simple_edition(d):
    """원고 없이도 호가 나오게 원문 소개를 그대로 쓴다."""
    names = list(dict.fromkeys(d['top'] + [n for n, _ in d['month']])); best = (d.get('papers_pick') or sorted(d['papers'], key=lambda i: -d['papers'][i]['up']))[:5]
    cut = lambda s, n: s if len(s) <= n else s[:n - 1].rsplit(' ', 1)[0] + '…'
    return {'date': d['date'], 'simple': True,
            'cover': {'github': {'headline': ['오늘', '뜬', '저장소'], 'why': '한글 원고가 늦어져 숫자와 원문 소개로 먼저 낸다.'}, 'hf': {'headline': ['오늘', '뜬', '모델'], 'why': '한글 원고가 준비되면 같은 주소에서 바뀐다.'}},
            'picks': [], 'repos': {n: {'kind': '', 'ai': True, 'text': cut(d['repos'][n]['desc'], 60 if d['repos'][n].get('write') == 'short' else 150)} for n in names}, 'skills': [{'repo': n, 'when': cut(d['repos'][n]['desc'], 110), 'commands': []} for n in d['skills'][:4]], 'talk': [],
            'models': {f['id']: {'name': short(f['id']), 'maker': f['id'].split('/')[0], 'text': ''} for f in d['families']}, 'small': [], 'others': [], 'spaces': [], 'topics': [],
            'papers': [{'id': i, 'title': d['papers'][i]['title'], 'short': '', 'text': '', 'figure': None} for i in best], 'issues': []}


class Page:
    def __init__(self, d, ed, base, prev=None, next_=None, inline=False):
        self.d, self.e, self.base, self.prev, self.next, self.inline = d, ed, base.rstrip('/'), prev, next_, inline
        self.root = '' if inline else '../'
        self.feats = sorted(ed.get('features') or [], key=lambda f: d['features'].index(f['ref'])); self.spot = {f['ref']: f'f{k}' for k, f in enumerate(self.feats, 1)}   # 특집과 그 자리

    def av(self, key):
        f = ROOT / 'assets/av' / f'{key}.webp'
        if not f.exists(): return '<span class="noav"></span>'
        src = 'data:image/webp;base64,' + base64.b64encode(f.read_bytes()).decode() if self.inline else f'{self.root}av/{f.name}'
        return f'<img src="{src}" alt="" width="36" height="36">'

    def ref(self, ref):
        kind, _, key = ref.partition(':')
        if kind == 'repo': return 'https://github.com/' + key
        if kind == 'post': return 'https://huggingface.co' + key
        if kind == 'thread': return 'https://huggingface.co/{}/discussions/{}'.format(*key.split('#'))
        if kind == 'hn': return 'https://news.ycombinator.com/item?id=' + key
        return 'https://huggingface.co/' + key

    def extras(self, item, facts):
        """왜 지금(증거 링크 포함)과 써 본 사람들의 말. 어제도 있던 항목에서는 달라진 점이라 새 소식이라고 부른다."""
        h = ''
        if item.get('why_now'):
            src = facts.get('release'); hn = self.d['hn'].get(facts.get('hn') or '')
            tail = f' {out(src["url"], "새 버전 보기")}' if src and src['url'].startswith('https://github.com/') and 'Hacker News' not in item['why_now'] else f' {out(self.ref("hn:" + facts["hn"]), "토론 보기")}' if hn else ''
            h += f'<p class="now"><b>{"새 소식" if facts.get("write") == "short" else "왜 지금"}</b> {E(item["why_now"])}{tail}</p>'
        if item.get('talk') and facts.get('thread') and facts.get('hn') not in self.d['hn']:
            s = self.d['threads'][facts['thread']]; h += f'<p class="say">{E(item["talk"])} {out(self.ref("thread:" + facts["thread"]), "Hugging Face 댓글 {:,}개".format(s["comments"]))}</p>'
        elif item.get('talk') and facts.get('hn') in self.d['hn']:
            s = self.d['hn'][facts['hn']]; h += f'<p class="say">{E(item["talk"])} {out(self.ref("hn:" + facts["hn"]), "Hacker News 댓글 {:,}개".format(s["comments"]))}</p>'
        return h

    def move(self, kind, key):
        t = self.d['trail'][kind].get(key); x = self.d[kind].get(key) or {}
        if x.get('write') and x['last'] != self.d['last_issue']: return f'<span class="mv new">{"다시" if x["last"] else "첫"} 진입</span>'
        if not t or self.d.get('first_issue'): return ''
        if t['prev'] is None: return '<span class="mv new">새로 진입</span>'
        up = t['prev'] - t['rank']; arrow = f'▲{up}' if up > 0 else f'▼{-up}' if up < 0 else '그대로'
        return f'<span class="mv">{arrow}{", {}일째".format(t["days"]) if t["days"] > 1 else ""}</span>'

    # ---- 코너
    def place(self, n):
        top = self.d['top']; g = self.d['repos'][n]['gain']; return 1 + sum(self.d['repos'][o]['gain'] > g for o in top)

    def go(self, ref): return f' <a class="go" href="#{self.spot[ref]}">특집 보기</a>' if ref in self.spot else ''

    def words(self, ref, item, facts):
        """순위표의 글. 특집이 있으면 그리로 보내고, 왜 지금과 댓글은 특집에 싣는다."""
        if ref in self.spot: return f'<p>{E(item["text"])}{self.go(ref)}</p>'
        return (f'<p>{E(item["text"])}</p>' if item['text'] else '') + self.extras(item, facts)

    def mixed(self, kind, ids):
        """줄마다 글 길이가 다른 까닭을 알려 준다."""
        d = self.d; a = sum(d[kind][i].get('write') == 'short' and d[kind][i]['last'] == d['last_issue'] for i in ids); b = sum(f'{kind[:-1]}:{i}' in self.spot for i in ids)
        day = '어제' if a and dt.date.fromisoformat(d['date']) - dt.date.fromisoformat(d['last_issue']) == dt.timedelta(1) else '지난 호에'
        said = f'{day}도 있던 {a}개는 한 줄로 적고, 처음 오른 {b}개는 특집에서 다뤘다.' if a and b else f'{day}도 있던 {a}개는 한 줄로 적었다.' if a else f'처음 오른 {b}개는 특집에서 다뤘다.' if b else ''
        return f'<p class="key">{said}</p>' if said else ''

    def repo_row(self, n):
        r, w, g = self.d['repos'][n], self.e['repos'][n], self.d['repos'][n]['gain']; lite = r.get('write') in ('short', 'feature')
        avg = r['week'] / 7 if r['week'] else None; speed = ''; peak = self.peak
        if avg: x = g / avg; speed = f' <b class="hot">이번 주 평균의 {x:.1f}배</b>' if x >= 1.5 else f' 이번 주 평균의 {x:.1f}배'
        kind = w.get('kind') if w.get('ai', True) else 'AI 아님'; tag = f'<span class="tag">{E(kind)}</span>' if kind else ''  # 빗금 막대의 뜻이라 원고와 상관없이 정해 둔다
        small = '' if lite else f"누적 {compact(r['total'])}{', 생긴 지 ' + age(r['created'], self.d['date']) if r['created'] else ''}{'.' if speed else ''}{speed}"
        return f'''<li class="{' '.join(c for c, on in (('none', not w.get('ai', True)), ('lite', lite)) if on)}"><span class="no">{self.place(n)}</span>{self.av('gh-' + n.split('/')[0])}
<h3>{out('https://github.com/' + n, short(n))} {tag}{self.move('repos', n)}</h3><b class="v">+{g:,}</b>
<div class="bar" role="img" aria-label="오늘 {g:,}개{f', 이번 주 하루 평균 {avg:,.0f}개' if avg else ''}"><i style="width:{g / peak * 100:.1f}%"></i>{f'<u style="left:{avg / peak * 100:.1f}%"></u>' if avg else ''}</div>
{self.words('repo:' + n, w, r)}{f'<small>{small}</small>' if small else ''}</li>'''

    def skill(self, s):
        r = self.d['repos'][s['repo']]; cmd = '\n'.join(r['install'][i] for i in s['commands'])
        name = s['repo'] if short(s['repo']) == 'skills' else short(s['repo'])
        box = f'<div class="cmd"><pre>{E(cmd)}</pre><button type="button" data-copy>복사</button></div>' if cmd else ''
        more = f'<p>{E(s["text"])}</p>' if s.get('text') else ''
        return f'<li><h3>{out("https://github.com/" + s["repo"], name)} <b>+{r["gain"]:,}</b></h3><p{" class=when" if more else ""}>{E(s["when"])}</p>{more}{box}</li>'

    def month(self):
        rows = self.d['month']; top = rows[0][1] or 1; h = ''
        for n, v in rows:
            born = self.d['newborn'].get(n); note = '' if n in self.d['top'] else self.words('repo:' + n, self.e['repos'][n], self.d['repos'][n]) if self.d['repos'][n].get('write') else f'<p>{E(self.e["repos"][n]["text"])}</p>'
            h += f'<li><h3>{out("https://github.com/" + n, short(n))}{f" <span class=chip>새로 나온 지 {max(born, 1)}일</span>" if born is not None else ""}</h3><div class="line"><i style="--p:{v / top:.3f}"></i><b>{v:,}</b></div>{note}</li>'
        k = len([n for n, _ in rows if n in self.d['newborn']]); return (f'상위 {len(rows)}개 중 {k}개는 갓 나온 저장소' if k > 1 else '한 달 동안 별을 가장 많이 모은 저장소'), h

    def talk(self):
        h = ''
        for n in self.e['talk']:
            r, w = self.d['repos'][n], self.e['repos'][n]; s = self.d['hn'].get(r['hn'] or '')
            if s: h += f'<li>{self.av("gh-" + n.split("/")[0])}<div><h3>{out("https://github.com/" + n, short(n))} <b>{out(self.ref("hn:" + r["hn"]), "댓글 {:,}".format(s["comments"]))}</b></h3><p>{E(w["text"])}</p><p class="say">{E(w["talk"])}</p></div></li>'
        return h

    def model_row(self, k, f):
        i = f['id']; m, w = self.d['models'][i], self.e['models'][i]; peak = self.d['families'][0]['total'] or 1; rest = f['total'] - f['own']; lite = m.get('write') in ('short', 'feature')
        return f'''<li{' class="lite"' if lite else ''}><span class="no">{k}</span>{self.av('hf-' + i.split('/')[0])}
<h3>{out(self.ref('model:' + i), w['name'])} <span class="tag">{E(w['maker'])}</span>{self.move('models', i)}</h3><b class="v">{f['total']:,}</b>
<div class="bar" role="img" aria-label="원본 {f['own']:,}점, 압축·변형판 {f['variants']}개 {rest:,}점"><i style="width:{f['own'] / peak * 100:.1f}%"></i>{f'<i class="var" style="width:{rest / peak * 100:.1f}%"></i>' if f['variants'] else ''}</div>
{self.words('model:' + i, w, m)}{'' if lite else f'<small>{spec(m)}' + (f'. 변형판 {f["variants"]}개 포함' if f['variants'] else '') + '</small>'}</li>'''

    def feature(self, f):
        """순위에 처음 오른 것을 한 편으로 다룬다."""
        kind, _, key = f['ref'].partition(':'); d = self.d; x, w = d[kind + 's'][key], self.e[kind + 's'][key]; since = age(x['created'], d['date']) if x.get('created') else ''
        if kind == 'repo':
            top = key in d['top']; name = short(key); spot = f'GitHub 급상승 {self.place(key)}위' if top else f'GitHub 이번 달 누적 {1 + [n for n, _ in d["month"]].index(key)}위'
            nums = [f'오늘 별 <b>+{x["gain"]:,}</b>' if top else f'한 달 별 <b>{x["month"]:,}</b>', '누적 ' + compact(x['total']), since and '생긴 지 ' + since, E(LICENSE.get((x.get('license') or '').lower(), x.get('license')))]
        else:
            k = [r['id'] for r in d['families']].index(key); name = w['name']; spot = f'Hugging Face 모델 {k + 1}위'; nums = [f'인기 점수 <b>{d["families"][k]["total"]:,}</b>', since and '공개한 지 ' + since, spec(x)]
        boxes = ''.join(f'<div><dt>{label}</dt><dd>{E(f[k])}</dd></div>' for k, label in BOXES if f.get(k))
        return f'''<li class="{'gh' if kind == 'repo' else 'hf'}" id="{self.spot[f['ref']]}"><div class="head"><p class="who">{self.av(('gh-' if kind == 'repo' else 'hf-') + key.split('/')[0])}<span><b>{out(self.ref(f['ref']), name)}</b>{spot}</span></p>
<h3>{E(f['title'])}</h3><p class="nums">{', '.join(n for n in nums if n)}</p></div>
<div class="story"><p>{E(f['text'])}</p><dl>{boxes}</dl>{self.extras(w, x)}</div></li>'''

    def features(self):
        if not self.feats: return ''
        n = {k: sum(f['ref'].startswith(k) for f in self.feats) for k in ('repo:', 'model:')}; what = '와 '.join(x for x in (n['repo:'] and f'저장소 {n["repo:"]}개', n['model:'] and f'모델 {n["model:"]}개') if x)
        name = lambda f: short(f['ref']) if f['ref'].startswith('repo:') else self.e['models'][f['ref'][6:]]['name']
        jump = ''.join(f'<a class="chip {"gh" if f["ref"].startswith("repo:") else "hf"}" href="#{self.spot[f["ref"]]}">{E(name(f))}</a>' for f in self.feats)
        return f'''<section class="feats" id="features"><p class="lab">특집</p><h2>오늘 순위에 처음 오른 {len(self.feats)}개</h2>
<p class="note">{day_ko(self.d['since'], False)} 첫 호부터 지금까지 이 순위에 한 번도 없던 {what}다.</p>
<p class="jump">{jump}</p>
<ul>{''.join(map(self.feature, self.feats))}</ul></section>'''

    def small(self):
        h = ''; big = max([self.d['models'][i].get('orig_gb') or 0 for i in self.e['small']] or [0])
        for i in self.e['small']:
            m, w = self.d['models'][i], self.e['models'][i]; bars = ''
            if m.get('orig_gb') and big: bars = f'<div class="line was"><i style="--p:{m["orig_gb"] / big:.3f}"></i><b>{m["orig_gb"]:.0f}GB</b></div><div class="line"><i style="--p:{m["weights_gb"] / big:.3f}"></i><b>{m["weights_gb"]:g}GB</b></div>'
            h += f'<li><h3>{out(self.ref("model:" + i), w["name"])}</h3>{bars}<p>{E(w["text"])}</p>{self.extras(w, m)}</li>'
        return h

    def others(self):
        return ''.join(f'<li>{self.av("hf-" + i.split("/")[0])}<div><h3>{out(self.ref("model:" + i), self.e["models"][i]["name"])} <b>{self.d["models"][i]["score"]:,}</b></h3><p>{E(self.e["models"][i]["text"])}</p></div></li>' for i in sorted(self.e['others'], key=lambda i: -(self.d['models'][i]['score'] or 0)))

    def figure(self, f):
        if not f: return ''
        if f['type'] == 'dots':
            return f'<div class="fig"><p>{E(f["caption"])}</p><div class="dots" role="img" aria-label="{int(f["total"])}개 중 {int(f["filled"])}개">{"".join("<i class=x></i>" if k < f["filled"] else "<i></i>" for k in range(int(f["total"])))}</div></div>'
        top = max(abs(r[1]) for r in f['rows']) or 1
        return f'<div class="fig"><p>{E(f["caption"])}</p><div class="two">' + ''.join(f'<span>{E(a)}</span><div><i style="width:calc((100% - 62px)*{abs(v) / top:.3f})"></i><b>{E(t)}</b></div>' for a, v, t in f['rows']) + '</div></div>'

    def paper(self, p, up):
        body = f'<p><strong>{E(p["short"])}</strong> {E(p["text"])}</p>' if p['text'] else ''
        return f'<li><div class="up"><b>{up}</b><small>추천</small></div><div><h3>{out("https://huggingface.co/papers/" + p["id"], p["title"])}</h3>{body}{self.figure(p.get("figure"))}</div></li>'

    def papers(self):
        up = lambda i: self.d['papers'][i]['up']; e = self.e; rows = sorted(({'n': t['name'], 'c': len(t['ids']), 'u': sum(map(up, t['ids']))} for t in e['topics']), key=lambda t: (t['n'] == '그 밖', -t['u'])); top = max([r['u'] for r in rows] or [1]) or 1
        whole = sum(r['u'] for r in rows) or 1; first = next((r for r in rows if r['n'] != '그 밖'), None); part = round(100 * first['u'] / whole) if first else 0
        title = f'추천의 {part}%가 ‘{first["n"]}’에 몰렸다' if part >= 25 else f'가장 많이 추천받은 주제는 ‘{first["n"]}’' if first else '추천을 많이 받은 논문'
        days = [day_ko(x, False) for x in self.d['papers_days'] if x]; span = f'{days[0]}~{days[-1]}' if len(days) > 1 else (days or [''])[0]
        week = lambda x: dt.date.fromisoformat(x).isocalendar()[:2]; when = '이번 주' if self.d['papers_days'] and week(self.d['papers_days'][-1]) == week(self.d['date']) else '지난주'
        note = f'주말에는 새 논문이 올라오지 않아 {when}({span}) 인기 {len(self.d["papers"])}편을 모았다.' if self.d['papers_mode'] == 'weekly' else f'{span}에 소개된 {len(self.d["papers"])}편을 주제로 나눠 추천 수를 더했다.'
        cand = self.d.get('papers_pick') or []
        if cand and any(i not in cand for i in sorted(self.d['papers'], key=lambda i: -up(i))[:5]): note += ' 지난 호에 실은 논문은 아래 목록에서 뺐다.'
        topics = ''.join(f'<li{" class=lead" if k == 0 else ""}><span>{E(r["n"])} <small>{r["c"]}편</small></span><div class="line"><i style="--p:{r["u"] / top:.3f}"></i><b>{r["u"]}</b></div></li>' for k, r in enumerate(rows))
        lst = ''.join(self.paper(p, up(p['id'])) for p in sorted(e['papers'], key=lambda p: -up(p['id'])))
        return f'<div class="topic"><p class="lab">Hugging Face 논문</p><h2>{E(title)}</h2><p class="note">{note}</p><ol class="topics">{topics}</ol></div><ol class="plist">{lst}</ol>'

    def issue(self, i):
        kind, _, key = i['ref'].partition(':'); f = self.d[{'post': 'posts', 'thread': 'threads', 'hn': 'hn'}[kind]][key]
        meta = f'{day_ko(f["date"], False)} 글, ' + (f'{f["points"]:,}점, 댓글 {f["comments"]:,}개' if kind == 'hn' else f'반응 {f["react"]:,}개, 댓글 {f["comments"]:,}개')
        return f'<li><span class="chip {"warn" if i["label"] == "주의" else ""}">{E(i["label"])}</span><h3>{out(self.ref(i["ref"]), i["title"])}</h3><p>{E(i["text"])}</p><small>{"Hacker News, " if kind == "hn" else ""}{meta}</small></li>'

    def mini(self, rows, plus=''):
        top = rows[0][1] or 1
        return ''.join(f'<li><span>{E(n)}</span><div><i style="--p:{v / top:.3f}"></i><b>{plus}{v:,}</b></div></li>' for n, v in rows)

    def html(self):
        d, e = self.d, self.e; top = d['top']; self.peak = max(max(d['repos'][n]['gain'], (d['repos'][n]['week'] or 0) / 7) for n in top) or 1
        ai = [n for n in top if e['repos'][n].get('ai', True)]; month_title, month = self.month(); fam = d['families']; lead = e['models'][fam[0]['id']]['name']
        chips = {'try': ('gh', '써볼 것'), 'get': ('hf', '받아볼 것'), 'care': ('warn', '조심할 것'), 'know': ('know', '알아둘 것')}
        picks = ''.join(f'<li><span class="chip {chips[p["kind"]][0]}">{chips[p["kind"]][1]}</span><h3>{out(self.ref(p["ref"]), p["name"])}</h3><p>{E(p["text"])}{self.go(p["ref"])}</p></li>' for p in e['picks'])
        talk, small, others = self.talk(), self.small(), self.others(); n_in = fam[0]['variants'] + 1
        spaces = ''.join(f'<li><h3>{out("https://huggingface.co/spaces/" + s["id"], s["name"])}</h3><p>{E(s["text"])}</p></li>' for s in e['spaces']); issues = ''.join(map(self.issue, e['issues']))
        sec = lambda id_, lab, title, body, note='', cls='plain': f'<section id="{id_}"><p class="lab">{lab}</p><h2>{E(title)}</h2>{f"<p class=note>{note}</p>" if note else ""}<ul class="{cls}">{body}</ul></section>' if body else ''
        ranks = ''.join(map(self.repo_row, top)); talks = sec('talk', '토론이 뜨거운 저장소', 'Hacker News가 붙잡은 저장소', talk, '', 'logos')
        skills = sec('skills', 'AI 스킬', '설치해서 바로 쓰는 스킬', ''.join(map(self.skill, sorted(e['skills'], key=lambda s: -d['repos'][s['repo']]['gain']))), '숫자는 오늘 받은 별. 스킬은 내 권한으로 실행되니 저장소를 확인하고 설치하는 편이 좋다.', 'skills')
        monthly = sec('month', '이번 달 누적', month_title, month, '최근 한 달 동안 받은 별. 월간 트렌딩에 한 달 안에 생긴 저장소를 더해 순위를 매겼다.', 'news')
        # 넓은 화면에서 두 단의 높이가 비슷해지게, 토론이나 이번 달 누적을 순위표 아래로 옮길지 어림으로 정한다
        tall = lambda h: 110 + 50 * h.count('<li') + .8 * len(re.sub('<[^>]+>', '', h)) if h else 0
        under = min(('', monthly, talks), key=lambda u: abs(tall(ranks) + 2 * tall(u) - tall(skills) - tall(talks) - tall(monthly)))
        nav = ''.join(f'<a href="#{i}">{t}</a>' for i, t, ok in (('features', f'특집 {len(self.feats)}', self.feats), ('repos', '급상승', 1), ('skills', 'AI 스킬', e['skills']), ('month', '이번 달', month), ('models', '모델', 1), ('papers', '논문', 1), ('issues', '이슈', issues)) if ok)
        url = f'{self.base}/{d["date"]}/'; heads = [' '.join(e['cover'][s]['headline']) for s in ('github', 'hf')]; desc = f'GitHub: {heads[0]}. Hugging Face: {heads[1]}.'
        css = (ROOT / 'pipeline/style.css').read_text(encoding='utf-8'); when = dt.datetime.fromisoformat(d['collected_at'])
        links = '' if self.inline else f'<link rel="manifest" href="{self.root}manifest.webmanifest"><link rel="icon" href="{self.root}icon.png"><link rel="apple-touch-icon" href="{self.root}icon.png"><link rel="alternate" type="application/rss+xml" title="{NAME}" href="{self.root}feed.xml"><meta property="og:title" content="{NAME} {day_ko(d["date"], False)}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="{self.base}/cover/{d["date"]}.png"><meta property="og:url" content="{url}"><meta name="twitter:card" content="summary_large_image"><meta name="robots" content="noindex">'
        around = '' if self.inline else '<p class="turn">' + (f'<a href="../{self.prev}/">지난 호 {day_ko(self.prev, False)}</a>' if self.prev else '') + (f'<a href="../{self.next}/">다음 호 {day_ko(self.next, False)}</a>' if self.next else '') + '<a href="../archive/">모든 호</a></p>'
        search = f'<meta name="claude:search" content="GitHub와 Hugging Face에서 뜬 저장소, AI 스킬, 모델, 논문, 커뮤니티 이슈를 매일 아침 한 장으로 정리한 한국어 매거진의 한 호. 초록은 GitHub, 노랑은 Hugging Face로 나뉜 반반 표지에 순위 막대가 놓이고, 아래로 순위표와 짧은 해설, 왜 지금 떴는지 보여 주는 근거가 이어진다. 뉴스레터, 트렌드 브리핑, 인기 차트라고도 부를 수 있다.">' if self.inline else ''
        return f'''<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{NAME} {day_ko(d['date'], False)}</title>
{search}<meta name="description" content="{E(desc)}">
{links}
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hahmlet:wght@900&display=swap">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>
{css}</style>
</head>
<body>
<header class="mast"><h1>{NAME}</h1><p><time datetime="{d['date']}">{day_ko(d['date'])}</time>{' <span>간이호</span>' if e.get('simple') else ''}</p></header>
<main>
<section class="cover" aria-label="오늘의 표지">
<div class="half gh"><p class="src">GitHub</p><h2>{'<br>'.join(map(E, e['cover']['github']['headline']))}</h2>
<p class="why">{E(e['cover']['github']['why'])}</p>
<div class="mini"><p>오늘 받은 별, AI 저장소</p><ol>{self.mini([(short(n), d['repos'][n]['gain']) for n in ai[:3]], '+')}</ol></div></div>
<div class="half hf"><p class="src">Hugging Face</p><h2>{'<br>'.join(map(E, e['cover']['hf']['headline']))}</h2>
<p class="why">{E(e['cover']['hf']['why'])}</p>
<div class="mini"><p>인기 점수, 모델 계열</p><ol>{self.mini([(re.sub(r' [0-9.]+B$', '', e['models'][f['id']]['name']), f['total']) for f in fam[:3]])}</ol></div></div>
</section>
{f'<section class="picks" aria-labelledby="picks-t"><h2 id="picks-t">오늘 하나씩만 본다면</h2><ul>{picks}</ul></section>' if picks else ''}
<nav class="scroll" aria-label="이번 호 차례">{nav}</nav>
{self.features()}
<div class="chap gh{' low' if under else ''}">
<section class="board" id="repos"><p class="lab">GitHub 급상승 저장소</p><h2>{f'10개 중 {len(ai)}개가 AI' if not e.get('simple') else '오늘 별을 가장 많이 받은 저장소'}</h2>
<p class="key"><span class="k-bar"></span>오늘 받은 별 <span class="k-tick"></span>이번 주 하루 평균, 집계된 저장소만</p>{self.mixed('repos', top)}
<ol class="rank">{ranks}</ol></section>
<div class="side">
{chr(10).join(x for x in (skills, talks, monthly) if x != under)}
</div>{f'<div class="side under">{under}</div>' if under else ''}</div>
<div class="chap hf">
<section class="board" id="models"><p class="lab">Hugging Face 인기 모델</p><h2>{E(f'상위 100개 중 {n_in}개가 ' + re.sub(r' [0-9.]+B$', '', lead)) if n_in >= 5 else '지금 가장 뜨거운 모델 계열'}</h2>
<p class="key"><span class="k-bar"></span>원본 <span class="k-bar var"></span>압축·변형판. 인기 상위 100개 모델의 점수를 계열별로 더했다.</p>{self.mixed('models', [f['id'] for f in fam])}
<ol class="rank">{''.join(self.model_row(k, f) for k, f in enumerate(fam, 1))}</ol></section>
<div class="side">
{sec('small', '작은 모델', '노트북에 들어가는 모델', small, '위 막대는 16비트 원본의 계산 크기, 아래 막대는 압축판 크기.', 'news')}
{sec('others', '영상, 3D, 음성', '글 말고도 뜬 모델', others, '', 'logos')}
{sec('spaces', '바로 써보기', '설치 없이 눌러 볼 곳', spaces)}
</div></div>
<section class="papers" id="papers">{self.papers()}</section>
{f'<section class="issues" id="issues"><p class="lab">이슈</p><h2>지금 시끄러운 이야기</h2><ul>{issues}</ul></section>' if issues else ''}
</main>
<footer>{around}<p>{when.month}월 {when.day}일 {when:%H:%M}에 GitHub 트렌딩 {d['pages']}개 페이지, Hugging Face, Hacker News에서 모은 값이다. 숫자와 순위는 프로그램이, 문장과 주제 분류는 Claude가 README, 모델 카드, 논문 초록, 댓글을 읽고 썼다. 성능 수치는 제작사와 저자가 발표한 값이다.</p><p>수집과 편집 기준 일부는 {out('https://github.com/Thysrael/Horizon', 'Horizon')}(MIT)을 바탕으로 했다.</p></footer>
<script>
document.addEventListener('click', async e => {{
  const b = e.target.closest('button[data-copy]');
  if (!b) return;
  const pre = b.previousElementSibling;
  try {{ await navigator.clipboard.writeText(pre.textContent); b.textContent = '복사됨'; }}
  catch {{ getSelection().selectAllChildren(pre); b.textContent = '선택됨'; }}
  setTimeout(() => b.textContent = '복사', 1600);
}});
</script>
</body>
</html>
'''


def cover_png(e, path):
    """메신저 미리보기에 뜨는 표지 그림."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGB', (1200, 630), '#7ee787'); g = ImageDraw.Draw(im); g.rectangle((600, 0, 1200, 630), fill='#ffd21e'); ttf = str(ROOT / 'assets/Hahmlet.ttf')
    def font(size): f = ImageFont.truetype(ttf, size); f.set_variation_by_axes([900]); return f
    g.text((48, 40), 'GitHub', font=font(34), fill='#1f2328'); g.text((648, 40), 'Hugging Face', font=font(34), fill='#1f2328')
    for x, side in ((44, 'github'), (644, 'hf')):
        for k, line in enumerate(e['cover'][side]['headline']): g.text((x, 118 + k * 128), line, font=font(112), fill='#1f2328')
    g.text((48, 548), f"{NAME}  {day_ko(e['date'])}", font=font(32), fill='#1f2328'); path.parent.mkdir(parents=True, exist_ok=True); im.save(path, optimize=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--base', default='https://example.github.io/ai-trends-daily'); ap.add_argument('--simple'); ap.add_argument('--inline'); a = ap.parse_args()
    read = lambda p: json.loads(p.read_text(encoding='utf-8')); issues = {}; today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date().isoformat()
    for p in sorted((ROOT / 'data').glob('20*.json')):
        ed = ROOT / 'editions' / p.name
        if ed.exists(): issues[p.stem] = (read(p), read(ed))
        elif a.simple == p.stem or p.stem < today:   # 원고 없이 지나간 날은 간이호로 남긴다
            d = read(p); issues[p.stem] = (d, simple_edition(d))
    if not issues: raise SystemExit('낼 호가 없다. editions/에 원고가 있어야 한다.')
    days = sorted(issues); last = days[-1]
    if a.inline: Path(a.inline).write_text(Page(*issues[last], a.base, inline=True).html(), encoding='utf-8'); print('한 파일로 저장', a.inline); return
    site = ROOT / 'site'; shutil.rmtree(site, ignore_errors=True); site.mkdir()
    if (ROOT / 'assets/av').exists(): shutil.copytree(ROOT / 'assets/av', site / 'av')
    for k, day in enumerate(days):
        page = Page(*issues[day], a.base, days[k - 1] if k else None, days[k + 1] if k + 1 < len(days) else None).html()
        (site / day).mkdir(); (site / day / 'index.html').write_text(page, encoding='utf-8')
        if day == last: (site / 'index.html').write_text(page.replace('="../', '="./'), encoding='utf-8')
        cover_png(issues[day][1], site / 'cover' / f'{day}.png')
    heads = {day: [' '.join(issues[day][1]['cover'][s]['headline']) for s in ('github', 'hf')] for day in days}
    rows = ''.join(f'<li><a href="../{day}/"><time datetime="{day}">{day_ko(day)}</time><span class="chip gh">{E(heads[day][0])}</span><span class="chip hf">{E(heads[day][1])}</span></a></li>' for day in reversed(days))
    css = (ROOT / 'pipeline/style.css').read_text(encoding='utf-8'); (site / 'archive').mkdir()
    (site / 'archive/index.html').write_text(f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>지난 호 {NAME}</title><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hahmlet:wght@900&display=swap"><link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"><style>{css}</style></head><body><header class="mast"><h1><a href="../">{NAME}</a></h1><p>지난 호 {len(days)}개</p></header><main class="archive"><ol>{rows}</ol></main></body></html>', encoding='utf-8')
    items = ''.join(f'<item><title>{day_ko(day, False)} {E(heads[day][0])} / {E(heads[day][1])}</title><link>{a.base}/{day}/</link><guid>{a.base}/{day}/</guid><pubDate>{dt.datetime.fromisoformat(day + "T08:00:00+09:00"):%a, %d %b %Y %H:%M:%S %z}</pubDate></item>' for day in reversed(days[-30:]))
    (site / 'feed.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{NAME}</title><link>{a.base}/</link><description>GitHub와 Hugging Face의 하루</description><language>ko</language>{items}</channel></rss>', encoding='utf-8')
    (site / 'manifest.webmanifest').write_text(json.dumps({'name': NAME, 'short_name': 'AI 트렌드', 'start_url': './', 'scope': './', 'display': 'standalone', 'background_color': '#ffffff', 'theme_color': '#ffffff', 'icons': [{'src': 'icon.png', 'sizes': '512x512', 'type': 'image/png'}]}, ensure_ascii=False), encoding='utf-8')
    from PIL import Image, ImageDraw
    icon = Image.new('RGB', (512, 512), '#7ee787'); g = ImageDraw.Draw(icon); g.rectangle((256, 0, 512, 512), fill='#ffd21e')
    for x, hs in ((70, (150, 250, 200)), (296, (230, 130, 270))):
        for k, h in enumerate(hs): g.rectangle((x + k * 50, 390 - h, x + k * 50 + 34, 390), fill='#1f2328')
    icon.save(site / 'icon.png', optimize=True); print(f'{len(days)}개 호를 만들었다. 최신 호 {last}')


if __name__ == '__main__':
    main()
