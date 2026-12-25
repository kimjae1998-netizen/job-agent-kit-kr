# -*- coding: utf-8 -*-
"""사람인·잡코리아 공고 스캔.  그날 작업 폴더(작업/_스크리닝_YYYY-MM-DD)에서 실행:
  python ../../tools/scan4.py SR     사람인
  python ../../tools/scan4.py JK     잡코리아
  python ../../tools/scan4.py        둘 다

조건은 전부 내정보/설정.json 에서 읽는다 (검색어·직무 키워드·근무지·회사 규모·제외 회사).
기업 규모: 설정의 통과_기업형태(대기업·중견 등)이거나, 중소라도 사원수·매출이 기준 이상이면 통과.
          규모 미달이어도 연봉 표기·복지가 기준 이상이면 통과 (최소_사원수 미만은 무조건 제외).
이미 본 공고는 작업/_데이터/공고장부.tsv 와 그날 폴더의 seen4_*.txt 로 건너뛴다.
"""
import re, json, time, html, os, io, sys, urllib.request, urllib.parse

TOOLS = os.path.dirname(os.path.abspath(__file__))
HERE = os.getcwd()  # 결과는 실행한 폴더(그날 _스크리닝_날짜 폴더)에 저장
sys.path.insert(0, TOOLS)
import ledger, kit
CFG = kit.config()
UA = {'User-Agent': 'Mozilla/5.0 (personal job search script)'}
ALLOWED = CFG['근무지_포함']                       # 이 말이 근무지에 있으면 통과
BIG = CFG['통과_기업형태']
QUERIES = CFG['검색어']
ROLE = re.compile(kit.alt(CFG['공채_제목_키워드']))   # 공채·수시 같은 '여러 직무 한꺼번에' 공고 제목
BODYROLE = re.compile(kit.alt(CFG['직무_키워드']))    # 내 직무 말 (제목이나 본문에 있어야 통과)
FIELD = re.compile(kit.alt(CFG['제외_직무_키워드']))  # 제목에 있으면 제외
if not QUERIES or not CFG['직무_키워드'] or not ALLOWED:
    sys.exit('[설정 필요] 내정보/설정.json 의 검색어·직무_키워드·근무지_포함 을 먼저 채우세요 (/초기세팅).')
LANG = re.compile(r'(영어|일본어|중국어|English|비즈니스 회화|외국어)[^.。]{0,20}(필수|능통|가능자|required|비즈니스)')


def get(url):
    req = urllib.request.Request(url, headers=UA)
    for a in range(3):
        try:
            return urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'replace')
        except Exception:
            time.sleep(2 * (a + 1))
    return ''


def txt(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h or ''))).strip()


def lines(h):
    t = re.sub(r'<(script|style)[\s\S]*?</\1>', '', h)
    t = html.unescape(re.sub(r'<[^>]+>', '\n', t))
    return [x.strip() for x in t.split('\n') if x.strip()]


def field(ls, key):
    for i, x in enumerate(ls):
        if x == key and i + 1 < len(ls):
            return ls[i + 1]
    return ''


def emp_num(s):
    # "51 ~ 300명 이하" 같은 범위는 아래값으로 본다 (300명으로 읽어 통과시키던 문제 방지)
    r = re.search(r'([\d,]+)\s*~\s*[\d,]+\s*명', s or '')
    if r:
        return int(r.group(1).replace(',', ''))
    m = re.search(r'([\d,]+)\s*명', s or '')
    return int(m.group(1).replace(',', '')) if m else None


def rev_eok(s):
    s = (s or '').replace(',', '')
    jo = re.search(r'(\d+)\s*조', s); ek = re.search(r'(\d+)\s*억', s)
    if not jo and not ek:
        return None
    return (int(jo.group(1)) * 10000 if jo else 0) + (int(ek.group(1)) if ek else 0)


def norm(n):
    return re.sub(r'\(주\)|㈜|주식회사|\(유\)|\s|\(.*?\)', '', n or '')


EXCL_CO = CFG['제외_회사']  # 어떤 공고든 제외할 회사
def co_excluded(name):
    return any(norm(x) and norm(x) in norm(name) for x in EXCL_CO)


def loc_ok(loc):
    return any(a in (loc or '') for a in ALLOWED)
# 역세권 조건: '지역'(예: 강남·서초)은 '역'(예: 논현역) 근처일 때만 통과
STA_GU = tuple(CFG['근무지_역세권'].get('지역') or [])
STA = re.compile(kit.alt(CFG['근무지_역세권'].get('역') or []))
# 확인필요 지역: 자동으로 거리를 못 재는 곳 → 일단 통과시키고 추천 전에 주소로 사람이 확인
CHECK = list(CFG['근무지_확인필요'])
def gu_ok(loc):
    loc = loc or ''
    return loc_ok(loc) or any(g in loc for g in CHECK) or any(g in loc for g in STA_GU)
def sta_ok(c, page):
    if loc_ok(c.get('addr')) or loc_ok(c.get('loc')):
        return True
    if STA.search(c.get('addr') or ''):
        return True
    both = (c.get('loc') or '') + (c.get('addr') or '')
    for g in CHECK:
        if g in both:
            c['station'] = f'{g}: 출퇴근 가능한지 주소로 확인 필요'; return True
    m = STA.search(page or '')
    if m:
        c['station'] = m.group(1); return True
    return False


def signed_eok(v):
    v = (v or '').replace(',', '')
    if v.strip().startswith('-') or '손실' in v:
        return -1
    return rev_eok(v)


def profit_of(ls):
    """잡코리아 기업정보에서 최근 연도 영업이익·당기순이익·매출총이익(억)."""
    out = {}
    for i, x in enumerate(ls[:-1]):
        m = re.match(r'^(20\d\d)년 (영업이익|당기순이익)$', x)
        if m and m.group(2) not in out:
            out[m.group(2)] = (m.group(1), signed_eok(ls[i + 1]), ls[i + 1])
        if x == '매출 전체 이익' and '매출총이익' not in out:
            try:
                k = int(ls[i + 1].replace(',', ''))  # 천원 단위
                out['매출총이익'] = ('', k / 100000, ls[i + 1] + '천원')
            except ValueError:
                pass
    return out


WELF = [('성과급·인센티브', r'성과급|인센티브'), ('식대·식사', r'식대|중식 ?제공|석식 ?제공|사내 ?식당|구내 ?식당|식사 ?제공'),
        ('유연·재택근무', r'재택|자율 ?출퇴근|유연 ?근무|시차 ?출퇴근|탄력 ?근무'), ('복지포인트', r'복지 ?포인트|복지 ?카드|선택적 ?복지'),
        ('주4.5일·4일', r'주 ?4\.5 ?일|주 ?4일'), ('기숙사·사택', r'기숙사|사택|주거 ?지원'), ('자기계발비', r'자기 ?계발비|교육비 ?지원|도서 ?구입'),
        ('리프레시휴가', r'리프레시|안식 ?휴가|장기근속 ?휴가'), ('명절·상여', r'명절 ?(상여|선물|귀향)|상여금')]


def welfare_hits(t):
    return [n for n, pat in WELF if re.search(pat, t or '')]


def salary_max(t):
    best = 0
    for m in re.finditer(r'(연봉|초봉|급여|임금)[^0-9]{0,15}([\d,]{4,6})\s*만', t or ''):
        try:
            best = max(best, int(m.group(2).replace(',', '')))
        except ValueError:
            pass
    for m in re.finditer(r'([\d,]{4,6})\s*만\s*원?\s*(이상|~)', t or ''):
        try:
            v = int(m.group(1).replace(',', ''))
            if 2000 <= v <= 20000:
                best = max(best, v)
        except ValueError:
            pass
    return best


def extra_ok(text, info):
    """규모가 기준 미달·미상이어도 연봉 표기가 기준 이상이거나 복지가 기준 개수 이상이면 통과.
    단, 사원수가 최소_사원수 미만이면 복지·연봉과 관계없이 제외."""
    e = emp_num((info or {}).get('emp'))
    lo = CFG['최소_사원수']
    if lo and e is not None and e < lo:
        return False, f'사원수 {e}명 ({lo}명 미만 제외)'
    why = []
    sal = salary_max(text)
    if CFG['예외_연봉_만원'] and sal >= CFG['예외_연봉_만원']:
        why.append(f'연봉 {sal}만원 표기')
    w = welfare_hits(text)
    if CFG['예외_복지_개수'] and len(w) >= CFG['예외_복지_개수']:
        why.append('복지 ' + '·'.join(w))
    return (True, '규모 미달이나 연봉·복지 조건 충족: ' + ' / '.join(why)) if why else (False, '')


SIZE_CACHE = {}


def co_read(url):
    if url in SIZE_CACHE:
        return SIZE_CACHE[url]
    ls = lines(get(url)); time.sleep(1)
    r = {'emp': field(ls, '사원수'), 'type': field(ls, '기업구분'), 'rev': field(ls, '매출액'), 'profit': profit_of(ls)}
    SIZE_CACHE[url] = r
    return r


def jk_lookup(name):
    """회사명으로 잡코리아 기업정보 찾기 -> 사원수/기업구분/매출액"""
    key = 'NAME:' + norm(name)
    if key in SIZE_CACHE:
        return SIZE_CACHE[key]
    s = get('https://www.jobkorea.co.kr/Search/?' + urllib.parse.urlencode({'stext': name, 'tabType': 'corp'})); time.sleep(1)
    r = None
    for cid in dict.fromkeys(re.findall(r'Co_Read/C/(\d+)', s)):
        url = 'https://www.jobkorea.co.kr/Recruit/Co_Read/C/' + cid
        page = get(url); time.sleep(1)
        ls = lines(page)
        title = re.search(r'<title>([^<]*)', page)
        if title and norm(name) and norm(name) in norm(title.group(1)):
            r = {'emp': field(ls, '사원수'), 'type': field(ls, '기업구분'), 'rev': field(ls, '매출액'), 'src': url, 'profit': profit_of(ls)}
            break
    SIZE_CACHE[key] = r
    return r


def size_ok(ctype, emp, rev):
    """returns (ok, reason)"""
    if any(k in (ctype or '') for k in BIG) and '중소' not in (ctype or ''):
        return True, ctype
    e, v = emp_num(emp), rev_eok(rev)
    if e is not None and e >= CFG['중소_통과_사원수']:
        return True, f'중소지만 사원수 {emp}'
    if v is not None and v >= CFG['중소_통과_매출_억']:
        return True, f'중소지만 매출 {rev}'
    if e is None and v is None:
        return None, '규모 확인불가'
    return False, f'사원수 {emp or "?"} / 매출 {rev or "?"}'


def size_full(name, ctype, info, csn=None):
    """사원수·매출이 하나라도 확인 안 되면 사람인(공고에 연결된 회사 → 이름 검색) → 네이버로 교차조회.
    returns (ok, why, info). info 는 교차조회 값을 합친 것."""
    import cross_size
    info = dict(info or {})
    ct = (ctype or '') + ' ' + (info.get('type') or '')
    ok, why = size_ok(ct, info.get('emp'), info.get('rev'))
    if ok or (emp_num(info.get('emp')) is not None and rev_eok(info.get('rev')) is not None):
        return ok, why, info
    src = []
    for step in ('csn', 'name'):
        r = cross_size.saramin_page(csn) if (step == 'csn' and csn) else (cross_size.cross(name) if step == 'name' else None)
        if not r:
            continue
        for k in ('emp', 'rev'):
            bad = emp_num(info.get(k)) is None if k == 'emp' else rev_eok(info.get(k)) is None
            if bad and r.get(k):
                info[k] = r[k]
        src.append('사람인' if step == 'csn' else '·'.join(r['src']))
        ok, why = size_ok(ctype, info.get('emp'), info.get('rev'))
        if not ok:
            t = (r.get('type') or '')
            if any(b in t for b in BIG) and '중소' not in t:
                ok, why = True, t[:30]
        if ok or (emp_num(info.get('emp')) is not None and rev_eok(info.get('rev')) is not None):
            break
    return ok, (f'{why} (교차조회: {"·".join(src)})' if src else why), info


# ---------- 제외 목록 ----------
EXCL = set()
seen_path = os.path.join(HERE, 'seen4_' + '_'.join(sys.argv[1:] or ['ALL']) + '.txt')
import shutil
if not os.path.exists(seen_path) and os.path.exists(os.path.join(HERE, 'seen4.txt')):
    shutil.copy(os.path.join(HERE, 'seen4.txt'), seen_path)
SEEN = set(open(seen_path, encoding='utf-8').read().split()) if os.path.exists(seen_path) else set()
_l_seen, _l_other = ledger.keys_by_status()  # 공고장부: 본것은 SEEN, 추천·PDF·지원·제외는 아예 제외
SEEN |= _l_seen
EXCL |= _l_other
REPOST = ledger.repost_index()  # 번호만 바뀐 같은 공고(재게시)도 다시 안 보여줌
found, rejected = [], []

PART = os.path.join(HERE, 'scan4_partial_' + '_'.join(sys.argv[1:] or ['ALL']) + '.txt')
CONTRACT = re.compile(r'계약직|(고용|근무)\s*형태\s*[:：]?\s*계약')
def save_found(c):
    if CFG['계약직_제외'] and CONTRACT.search(c.get('title', '') + ' ' + (c.get('body', '') or '')[:1500]):
        rejected.append(dict(c, size='계약직 제외')); return
    found.append(c)
    with open(PART, 'a', encoding='utf-8') as f:
        f.write(f"=== [{c['company']}] {c['title']}\n사이트: {c['site']} / 링크: {c['url']}\n"
                f"근무지: {c.get('addr')}{(' (역: '+c['station']+')') if c.get('station') else ''} / 기업형태: {c.get('ctype')} / 규모판정: {c.get('size')} / 경력: {c.get('exp')} / 학력: {c.get('edu')} / 마감: {c.get('deadline')}\n"
                f"외국어필수: {'예 (본문 확인)' if c.get('lang') else '아니오'}\n본문 일부: {c.get('body', '')}\n\n")
    open(seen_path, 'w', encoding='utf-8').write('\n'.join(sorted(SEEN)))

import sys
SITES = sys.argv[1:] or ['SR', 'JK']
# ---------- 사람인 ----------
cards = {}
for q in (QUERIES if 'SR' in SITES else []):
    for page in (1, 2, 3):
        url = 'https://www.saramin.co.kr/zf_user/search/recruit?' + urllib.parse.urlencode(
            {'searchword': q, 'loc_mcd': CFG['사람인_지역코드'], 'recruitPageCount': '40', 'recruitPage': page})
        s = get(url); time.sleep(1)
        for chunk in s.split('class="item_recruit"')[1:]:
            m = re.match(r'\s*value="(\d+)"', chunk)
            if not m or ('SR' + m.group(1)) in cards:
                continue
            t = re.search(r'class="job_tit"[\s\S]*?<a[^>]*\btitle="([^"]*)"', chunk)
            c = re.search(r'class="corp_name"[^>]*>([\s\S]*?)</strong>', chunk)
            loc = re.search(r'class="job_condition"[^>]*>\s*<span[^>]*>([\s\S]*?)</span>', chunk)
            dl = re.search(r'class="job_date"[\s\S]*?class="date"[^>]*>([\s\S]*?)</span>', chunk)
            cards['SR' + m.group(1)] = {'site': '사람인', 'id': m.group(1), 'title': html.unescape(t.group(1)) if t else '',
                                        'company': txt(c.group(1)) if c else '', 'loc': txt(loc.group(1)) if loc else '',
                                        'deadline': txt(dl.group(1)) if dl else ''}
print('saramin cards', len(cards), flush=True)
for key, c in cards.items():
    if ledger.is_repost(c['company'], c['title'], REPOST):
        SEEN.add(key); rejected.append(dict(c, size='재게시(이미 본 같은 공고)')); continue
    if co_excluded(c['company']) or key in SEEN or key in EXCL or not (ROLE.search(c['title']) or BODYROLE.search(c['title'])) or FIELD.search(c['title']):
        continue
    if not (gu_ok(c['loc']) or c['loc'] in ('서울전체', '경기전체', '서울', '경기')):
        continue
    s = get('https://www.saramin.co.kr/zf_user/jobs/view?rec_idx=' + c['id']); time.sleep(1)
    SEEN.add(key)
    m = re.search(r'기업형태</dt>\s*<dd[^>]*?title="([^"]*)"', s) or re.search(r'기업형태</dt>\s*<dd[^>]*>([\s\S]*?)</dd>', s)
    c['ctype'] = txt(m.group(1)) if m else ''
    addr = re.search(r'기업주소</dt>\s*<dd[^>]*>([\s\S]*?)</dd>', s) or re.search(r'address="([^"]*)"', s)
    c['addr'] = txt(addr.group(1)) if addr else c['loc']
    meta = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', s)
    metas = html.unescape(meta.group(1)) if meta else ''
    e1 = re.search(r'경력:([^,]*)', metas); e2 = re.search(r'학력:([^,]*)', metas)
    c['exp'] = e1.group(1).strip() if e1 else ''; c['edu'] = e2.group(1).strip() if e2 else ''
    c['url'] = 'https://www.saramin.co.kr/zf_user/jobs/view?rec_idx=' + c['id']
    if not sta_ok(c, s):
        continue
    ok, why = size_ok(c['ctype'], '', '')
    info = None
    if not ok:
        info = jk_lookup(c['company'])
        if info:
            c['emp'], c['rev'] = info['emp'], info['rev']
            ok, why = size_ok(c['ctype'] + ' ' + (info['type'] or ''), info['emp'], info['rev'])
        if not ok:
            _csn = re.search(r'company-info/view\?csn=([^"\'&]+)', s)
            ok, why, info = size_full(c['company'], c['ctype'], info, _csn and _csn.group(1))
            c['emp'], c['rev'] = info.get('emp'), info.get('rev')
    raw = get('https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx=' + c['id']); time.sleep(1)
    if not ok:
        ok2, why2 = extra_ok(txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', s + raw)), info)
        if ok2:
            ok, why = True, why2 + ' / 원판정: ' + str(why)
    c['size'] = why
    if not ok:
        rejected.append(c); continue
    nimg = len(re.findall(r'<img[^>]+src="(?!data:)', raw))
    body = txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', raw))
    c['lang'] = bool(LANG.search(body)); c['body'] = body[:4000]
    if not BODYROLE.search(body + ' ' + c['title']):
        if ROLE.search(c['title']) and nimg:
            c['body'] = f'[OCR 필요: 이미지 공고 {nimg}장] ' + c['body']
        else:
            continue
    save_found(c)
    print('SR ok', c['company'], flush=True)

# ---------- 잡코리아 (전체 기업형태) ----------
cards = {}
for q in (QUERIES if 'JK' in SITES else []):
    for page in (1, 2, 3):
        url = 'https://www.jobkorea.co.kr/Search/?' + urllib.parse.urlencode(
            {'stext': q, 'tabType': 'recruit', 'Page_No': page})
        s = get(url); time.sleep(1)
        for chunk in s.split('data-sentry-component="CardJob"')[1:]:
            m = re.search(r'GI_Read/(\d+)', chunk)
            if not m or ('JK' + m.group(1)) in cards:
                continue
            t = re.search(r'data-sentry-component="Title"[^>]*>\s*<span[^>]*>([\s\S]*?)</span>', chunk)
            c = re.search(r'text-typo-b2-16">([\s\S]*?)</span>', chunk)
            loc = re.search(r'basicemoji-place[\s\S]*?<span[^>]*>([\s\S]*?)</span>', chunk)
            grp = re.search(r'text-typo-b2-16">[^<]*</span>\s*<span class="[^"]*text-typo-c3-11">([^<]*)</span>', chunk)
            cards['JK' + m.group(1)] = {'site': '잡코리아', 'id': m.group(1), 'title': txt(t.group(1)) if t else '',
                                        'company': txt(c.group(1)) if c else '', 'loc': txt(loc.group(1)) if loc else '',
                                        'group': txt(grp.group(1)) if grp else ''}
print('jobkorea cards', len(cards), flush=True)
for key, c in cards.items():
    if ledger.is_repost(c['company'], c['title'], REPOST):
        SEEN.add(key); rejected.append(dict(c, size='재게시(이미 본 같은 공고)')); continue
    if co_excluded(c['company']) or (key in SEEN and not c.get('group')) or key in EXCL or not gu_ok(c['loc']) or not (ROLE.search(c['title']) or BODYROLE.search(c['title'])) or FIELD.search(c['title']):
        continue
    s = get('https://www.jobkorea.co.kr/Recruit/GI_Read/' + c['id']); time.sleep(1)
    SEEN.add(key)
    ls = lines(s)
    c['ctype'] = field(ls, '기업구분'); c['emp'] = field(ls, '사원수')
    m = re.search(r'<script type="application/ld\+json"[^>]*>([\s\S]*?)</script>', s)
    c.update({'exp': '', 'edu': '', 'addr': c['loc'], 'deadline': ''})
    if m:
        try:
            j = json.loads(m.group(1))
            c['exp'] = str(j.get('experienceRequirements') or ''); c['edu'] = str(j.get('educationRequirements') or '')
            c['addr'] = ((j.get('jobLocation') or {}).get('address') or {}).get('streetAddress') or c['loc']
            c['deadline'] = str(j.get('validThrough') or '')[:10]
        except Exception:
            pass
    c['url'] = 'https://www.jobkorea.co.kr/Recruit/GI_Read/' + c['id']
    if not sta_ok(c, s):
        continue
    ok, why = size_ok(c['ctype'], c['emp'], '')
    info = None
    if not ok:
        cu = re.search(r'/Recruit/Co_Read/C/(\d+)', s)
        if cu:
            info = co_read('https://www.jobkorea.co.kr/Recruit/Co_Read/C/' + cu.group(1))
            c['rev'] = info['rev']
            ok, why = size_ok(c['ctype'], c['emp'] or info['emp'], info['rev'])
    if not ok and not c.get('group'):
        _i = dict(info or {}); _i['emp'] = c['emp'] or _i.get('emp')
        ok, why, info = size_full(c['company'], c['ctype'], _i)
    if not ok and c.get('group'):
        ok, why = True, c['group'] + ' 계열사(목록에 그룹명 표기) / 원판정: ' + str(why)
    d = get('https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno=' + c['id']); time.sleep(1)
    if not ok:
        ok2, why2 = extra_ok(txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', s + d)), info)
        if ok2:
            ok, why = True, why2 + ' / 원판정: ' + str(why)
    c['size'] = why
    if not ok:
        rejected.append(c); continue
    body = txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', d))
    c['lang'] = bool(LANG.search(body)); c['body'] = body[:4000]
    if not BODYROLE.search(body + ' ' + c['title']):
        c['body'] = '[OCR 필요: 이미지 공고] ' + c['body']
    save_found(c)
    print('JK ok', c['company'], flush=True)

with open(os.path.join(HERE, 'scan4_result_' + '_'.join(SITES) + '.txt'), 'w', encoding='utf-8') as f:
    f.write(f'스캔 결과 {len(found)}건 ({time.strftime("%Y-%m-%d %H:%M")})\n\n')
    for c in found:
        f.write(f"=== [{c['company']}] {c['title']}\n사이트: {c['site']} / 링크: {c['url']}\n"
                f"근무지: {c.get('addr')}{(' (역: '+c['station']+')') if c.get('station') else ''} / 기업형태: {c.get('ctype')} / 규모판정: {c.get('size')} / 경력: {c.get('exp')} / 학력: {c.get('edu')} / 마감: {c.get('deadline')}\n"
                f"외국어필수: {'예 (본문 확인)' if c.get('lang') else '아니오'}\n본문 일부: {c.get('body', '')}\n\n")
with open(os.path.join(HERE, 'scan4_rejected_size_' + '_'.join(SITES) + '.txt'), 'w', encoding='utf-8') as f:
    for c in rejected:
        f.write(f"[{c['company']}] {c['title']} | {c['site']} | {c.get('ctype')} | {c.get('size')} | {c.get('url') or ('https://www.jobkorea.co.kr/Recruit/GI_Read/' if c['site']=='잡코리아' else 'https://www.saramin.co.kr/zf_user/jobs/view?rec_idx=') + str(c.get('id',''))}\n")
open(seen_path, 'w', encoding='utf-8').write('\n'.join(sorted(SEEN)))
print('완료:', len(found), '통과 /', len(rejected), '규모 탈락')
print('공고장부에 본것 추가:', ledger.add_seen(SEEN, os.path.basename(HERE)))
# 요약 파일 자동 생성 (결과는 요약부터 읽기)
import subprocess
_res = os.path.join(HERE, 'scan4_result_' + '_'.join(SITES) + '.txt')
subprocess.run([sys.executable, os.path.join(TOOLS, 'tri.py'), _res, os.path.join(HERE, 'tri_' + '_'.join(SITES) + '.txt')])
print('요약:', 'tri_' + '_'.join(SITES) + '.txt')
