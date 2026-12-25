# -*- coding: utf-8 -*-
"""회사 규모 교차조회: 잡코리아에서 사원수·매출을 못 찾으면 사람인 → 네이버 순으로 찾는다.
usage: python cross_size.py 회사1 회사2 ...
cross(name) → {'type','emp','rev','src','n'} 또는 None   (n: 사람인 동명 회사 수)
결과는 회사규모.json 에 저장해 30일간 다시 찾지 않는다.
"""
import io, os, re, sys, json, time, html, datetime, urllib.request, urllib.parse
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import kit
CACHE = kit.data('회사규모.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
try: _C = json.load(io.open(CACHE, encoding='utf-8'))
except Exception: _C = {}
ERR = {'SR': 0, 'NV': 0}


def _get(u, tag):
    for a in range(2):
        try:
            s = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read().decode('utf-8', 'replace')
            time.sleep(1.2); return s
        except Exception:
            time.sleep(3)
    ERR[tag] += 1
    print(f'  ! {tag} 조회 실패 {u[:80]}', flush=True)
    return None


def _txt(h): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style)[\s\S]*?</\1>', '', h)))).strip()
def norm(n): return re.sub(r'\(주\)|㈜|주식회사|\(유\)|유한회사|\([^)]*\)|\s', '', html.unescape(n or ''))


def saramin_page(csn):
    h = _get('https://www.saramin.co.kr/zf_user/company-info/view?csn=' + csn, 'SR')
    if not h: return None
    t = html.unescape(re.sub(r'<[^>]+>', '\n', re.sub(r'<(script|style)[\s\S]*?</\1>', '', h)))
    ls = [re.sub(r'\s+', ' ', x).strip() for x in t.split('\n') if x.strip()]
    r = {'type': '', 'emp': '', 'rev': ''}
    for i, x in enumerate(ls):
        if x == '사원수' and not r['emp']:
            for y in (ls[i-1], ls[i-2], ls[i-3] if i > 2 else ''):
                if re.fullmatch(r'[\d,]+\s*명', y) : r['emp'] = y; break
            else:
                if i > 2 and re.fullmatch(r'[\d,]+', ls[i-2]): r['emp'] = ls[i-2] + '명'
        if x == '매출액' and not r['rev'] and i and re.search(r'\d.*원$', ls[i-1]): r['rev'] = ls[i-1]
        if x.startswith('기업형태:') and not r['type']: r['type'] = x[5:].strip()
    return r


def saramin(name):
    """같은 이름 회사 전부 (최대 3곳)"""
    h = _get('https://www.saramin.co.kr/zf_user/search/company?' + urllib.parse.urlencode({'searchword': re.sub(r'\(주\)|㈜|주식회사', '', name).strip()}), 'SR')
    if h is None: return None
    out, seen = [], set()
    for ch in h.split('class="item_corp"')[1:]:
        m = re.search(r'company-info/view\?csn=([^"\'&]+)', ch)
        tt = re.match(r'[^>]*>\s*(.*?)\s*관심기업', _txt('<a ' + ch[:6000]))
        nm = re.sub(r'^[>\s]+', '', (tt.group(1) if tt else _txt(ch[:3000]).split(' 관심기업')[0]))
        if not m or m.group(1) in seen or norm(nm) != norm(name): continue
        seen.add(m.group(1))
        r = saramin_page(m.group(1))
        if r: r['src'] = '사람인'; r['addr'] = (re.search(r'기업주소\s*(.{2,40})', _txt(ch)) or [0, ''])[1]; out.append(r)
        if len(out) >= 3: break
    return out


def naver(name):
    nm = norm(name)
    h = _get('https://search.naver.com/search.naver?' + urllib.parse.urlencode({'query': nm + ' 기업정보 사원수 매출액'}), 'NV')
    if h is None: return None
    if '검색' not in h[:200000]:
        ERR['NV'] += 1; return None
    r = {'type': '', 'emp': '', 'rev': '', 'src': '네이버'}
    t = _txt(h); nms = r'\s*'.join(map(re.escape, nm))
    # "회사명 (채용) 2026년 기업정보 … 기업 규모/구분/형태 : X, 사원수 : N명 …, 매출액 : M억"
    for m in re.finditer(r'(?<![가-힣A-Za-z0-9])(?:\(주\)\s*|㈜\s*|주식회사\s*)?' + nms + r'\s*(?:\(주\)|㈜)?\s*(?:채용\s*)?(?:20\d\d년\s*)?기업\s*정보(.{0,330})', t):
        seg = re.split(r'대표자 개업일|4대보험|관련 뉴스', m.group(1))[0]
        e = re.search(r'사원수\s*:\s*([\d,]+)\s*명', seg); v = re.search(r'매출액\s*:\s*([\d,조억천백만\s]+)', seg); k = re.search(r'기업\s*(?:규모|구분|형태)\s*:\s*([^,;]{2,20})', seg)
        if k and not r['type']: r['type'] = re.sub(r'\s', '', k.group(1))
        if e and not r['emp']: r['emp'] = e.group(1) + '명'
        if v and not r['rev']: r['rev'] = v.group(1).strip()
    return r if (r['type'] or r['emp'] or r['rev']) else {}


def cross(name):
    k = norm(name); today = datetime.date.today()
    if not k: return None
    c = _C.get(k)
    if c and (today - datetime.date.fromisoformat(c['date'])).days < 30: return c['r']
    b = dict(ERR); cand = saramin(name); n = len(cand or [])
    r = {'type': '', 'emp': '', 'rev': '', 'src': [], 'n': n, 'all': cand or []}
    if n == 1:
        for f in ('type', 'emp', 'rev'): r[f] = cand[0][f]
        r['src'].append('사람인')
    elif n > 1:  # 같은 이름 여러 곳: 가장 큰 쪽으로 보고 '동명' 표시(추천 전 사람이 확인)
        r['type'] = ' / '.join(x['type'].split(',')[0] for x in cand)
        big = max(cand, key=lambda x: int(re.sub(r'\D', '', x['emp']) or 0)); r['emp'] = big['emp']; r['rev'] = big['rev']; r['src'].append(f'사람인 동명 {n}곳')
    if not (r['emp'] and r['rev']):
        v = naver(name)
        if v:
            if not r['emp']: r['emp'] = v['emp']
            if not r['rev']: r['rev'] = v['rev']
            if v['type'] and v['type'][:2] not in r['type']: r['type'] = (r['type'] + ' ' + v['type']).strip()
            r['src'].append('네이버')
    ok = r['type'] or r['emp'] or r['rev']
    r = r if ok else None
    if ERR == b:  # 접속 실패가 있었으면 저장하지 않음
        _C[k] = {'date': today.isoformat(), 'r': r}
        io.open(CACHE, 'w', encoding='utf-8').write(json.dumps(_C, ensure_ascii=False, indent=0))
    return r


if __name__ == '__main__':
    for n in sys.argv[1:]: print(n, '→', cross(n), flush=True)
    print('접속 실패', ERR)
