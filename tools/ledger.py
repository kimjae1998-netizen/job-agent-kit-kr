# -*- coding: utf-8 -*-
"""공고 장부 — 이미 본 / 추천한 / PDF 만든 / 지원한 / 제외한 공고를 한 파일(공고장부.tsv)로 관리.

사용법 (어느 폴더에서 실행해도 됨):
  python tools/ledger.py check <URL|키> ...      그 공고가 장부에 있는지, 상태가 뭔지 출력
  python tools/ledger.py set <URL|키> <상태> [회사] [제목]   상태 직접 기록 (상태: 본것·추천·PDF·지원·제외)
  python tools/ledger.py find <회사명 일부>       회사 이름으로 찾기
  python tools/ledger.py stats                   상태별 개수
  python tools/ledger.py rebuild                 작업 폴더(날짜별 스크리닝·만든 PDF)를 훑어 장부를 다시 채움
                                                 (기존 줄은 유지, 상태는 높은 쪽으로)

장부 파일: 작업/_데이터/공고장부.tsv (엑셀로 열어도 됨)
키 형식: SR+사람인 rec_idx, JK+잡코리아 공고번호, WD+원티드 번호, IC+인크루트 job 번호.
"""
import io, os, re, sys, glob, datetime

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import kit
ROOT = kit.WORK                                     # 날짜별 _스크리닝_* 폴더가 있는 곳
LEDGER = kit.data('공고장부.tsv')
APPLIED_DIR_GLOB = os.path.join(kit.OUT, '0지원완료*')
HEAD = ['키', '상태', '회사', '제목', '첫기록', '마지막변경', '출처']
RANK = {'본것': 1, '추천': 2, 'PDF': 3, '지원': 4, '제외': 5}
TODAY = datetime.date.today().isoformat()


def key_of(s):
    """URL·키·숫자에서 장부 키를 만든다. 못 만들면 None."""
    s = (s or '').strip()
    if re.fullmatch(r'(SR|JK|WD|IC)\d+', s):
        return s
    for pat, pre in [(r'rec_idx=(\d+)', 'SR'), (r'GI_Read(?:/|_Comt_Ifrm\?Gno=)(\d+)', 'JK'),
                     (r'wanted\.co\.kr/wd/(\d+)', 'WD'), (r'jobpost\.asp\?job=(\d+)', 'IC'), (r'^job=(\d+)$', 'IC')]:
        m = re.search(pat, s)
        if m:
            return pre + m.group(1)
    return None


def load():
    rows = {}
    if os.path.exists(LEDGER):
        for ln in io.open(LEDGER, encoding='utf-8-sig').read().split('\n')[1:]:
            if ln.strip():
                p = (ln.split('\t') + [''] * 7)[:7]
                rows[p[0]] = dict(zip(HEAD, p))
    return rows


def save(rows):
    tmp = LEDGER + '.tmp'
    with io.open(tmp, 'w', encoding='utf-8') as f:
        f.write('\t'.join(HEAD) + '\n')
        for k in sorted(rows):
            r = rows[k]
            f.write('\t'.join((r.get(h, '') or '').replace('\t', ' ').replace('\n', ' ') for h in HEAD) + '\n')
    os.replace(tmp, LEDGER)


def put(rows, key, status, company='', title='', source='', force=False):
    """상태는 높은 쪽으로만 올린다(force=True면 그대로 덮음). 회사·제목은 비어 있을 때만 채움."""
    if not key:
        return False
    r = rows.get(key)
    if r is None:
        rows[key] = {'키': key, '상태': status, '회사': company, '제목': title,
                     '첫기록': TODAY, '마지막변경': TODAY, '출처': source}
        return True
    changed = False
    if force or RANK.get(status, 0) > RANK.get(r['상태'], 0):
        if r['상태'] != status:
            r['상태'] = status; r['마지막변경'] = TODAY; changed = True
    if company and not r.get('회사'):
        r['회사'] = company; changed = True
    if title and not r.get('제목'):
        r['제목'] = title; changed = True
    if source and source not in (r.get('출처') or ''):
        r['출처'] = ((r.get('출처') or '') + ';' + source).strip(';')[-200:]
    return changed


def keys_by_status():
    """scan4.py 등에서 쓰는 함수: (본것 키 집합, 그 외 상태 키 집합)."""
    rows = load()
    seen = {k for k, r in rows.items() if r['상태'] == '본것'}
    other = {k for k, r in rows.items() if r['상태'] != '본것'}
    return seen, other


def _co(n):
    return re.sub(r'\(주\)|㈜|주식회사|\(유\)|\s|\(.*?\)', '', n or '')


def _ti(t):
    t = re.sub(r'^\s*\[[^\]]*\]', '', t or '')
    return re.sub(r'[\s/·\-_(),\[\]]|경력|신입|채용|모집|정규직', '', t)


def repost_index():
    """재게시 막기: PDF·지원·제외 공고의 {회사: [제목,...]}."""
    idx = {}
    for r in load().values():
        if r['상태'] in ('PDF', '지원', '제외') and r['회사'].strip():
            idx.setdefault(_co(r['회사']), []).append(_ti(r['제목']))
    return idx


def is_repost(company, title, idx, cut=0.55):
    """같은 회사 + 제목이 비슷하면(번호만 새로 붙은 같은 공고) True. 다른 직무 공고는 False."""
    import difflib
    t = _ti(title)
    for old in idx.get(_co(company), []):
        if t and old and (t in old or old in t or difflib.SequenceMatcher(None, t, old).ratio() >= cut):
            return True
    return False


def add_seen(keys, source):
    rows = load()
    n = sum(put(rows, k, '본것', source=source) for k in keys if key_of(k))
    save(rows)
    return n


def norm_title(t):
    return re.sub(r'[\s/·\-_(),]', '', t or '')


def posting_key(s):
    """원본 텍스트의 공고 메모에서 공고 키를 찾는다 (to_pdf.py 와 같은 규칙)."""
    memo = '\n'.join(l for l in s.split('\n')[:40] if l.startswith('공고') or 'http' in l or 'rec_idx' in l or 'GI_Read' in l)
    for u in re.findall(r'https?://\S+', memo):
        k = key_of(u)
        if k:
            return k
    for pat, pre in [(r'rec_idx[ =]*(\d+)', 'SR'), (r'GI_Read[ /]*(\d+)', 'JK'), (r'wd/(\d+)', 'WD'), (r'jobpost[^\d]{0,12}(\d+)', 'IC')]:
        m = re.search(pat, memo)
        if m:
            return pre + m.group(1)
    return None


def title_company(title):
    m = re.match(r'\s*\[([^\]]+)\]', title or '')
    return m.group(1).strip() if m else ''


def rebuild():
    rows = load()
    before = len(rows)
    # 1) 날짜별 스크리닝 폴더의 '본 공고' 목록
    for p in glob.glob(os.path.join(ROOT, '_스크리닝_*', '**', '*.txt'), recursive=True):
        fn = os.path.basename(p)
        src = os.path.basename(os.path.dirname(p))
        if re.match(r'seen.*\.txt$', fn):
            for ln in io.open(p, encoding='utf-8', errors='replace'):
                put(rows, key_of(ln.strip()), '본것', source=src)
        elif re.match(r'wd_(all)?seen.*\.txt$', fn):
            for ln in io.open(p, encoding='utf-8', errors='replace'):
                if ln.strip().isdigit():
                    put(rows, 'WD' + ln.strip(), '본것', source=src)
        elif re.match(r'ic_prev.*\.txt$', fn):
            for ln in io.open(p, encoding='utf-8', errors='replace'):
                put(rows, key_of(ln.strip()), '본것', source=src)
        elif fn.startswith('최종추천_'):
            s = io.open(p, encoding='utf-8', errors='replace').read()
            for u in re.findall(r'https?://\S+', s):
                put(rows, key_of(u), '추천', source=src)
    # 3) PDF를 만든 공고 (원본 텍스트의 '공고:' 줄)
    titles = {}
    for p in glob.glob(os.path.join(kit.OUT, '_원본텍스트_*', '*.txt')):
        s = io.open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'■ 이력서 제목\s*\n([^\n]+)', s)
        title = m.group(1).strip() if m else ''
        k = posting_key(s)
        if k:
            put(rows, k, 'PDF', title_company(title), title, os.path.basename(os.path.dirname(p)))
            if title:
                titles[re.sub(r'\s+', '', title)] = k
    # 4) 지원 완료 폴더의 PDF 이름 → 제목으로 연결
    unmatched = []
    for d in glob.glob(APPLIED_DIR_GLOB):
        for p in glob.glob(os.path.join(d, '*')):
            name = os.path.basename(p)
            m = re.search(r'(\[[^\]]+\][^_]*)', name)
            t = re.sub(r'\s+', '', m.group(1)) if m else ''
            t = norm_title(t)
            hit = None
            for tt, k in titles.items():
                n = norm_title(tt)
                if t and (n.startswith(t[:20]) or t.startswith(n[:20])):
                    hit = k; break
            if not hit:  # 제목이 조금 달라도 회사 이름이 PDF 공고 하나와만 맞으면 그 공고로
                co = norm_title(title_company(m.group(1) if m else ''))
                cands = {k for tt, k in titles.items() if co and norm_title(title_company(tt)) == co}
                if len(cands) == 1:
                    hit = cands.pop()
            if hit:
                put(rows, hit, '지원', source='0지원완료')
            else:
                unmatched.append(name)
    save(rows)
    return before, len(rows), unmatched


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__); return
    cmd = argv[0]
    if cmd == 'rebuild':
        b, a, un = rebuild()
        print(f'장부: {b} → {a}줄  ({LEDGER})')
        if un:
            print(f'지원완료 폴더에서 공고와 연결 못 한 파일 {len(un)}개 (URL이 원본텍스트에 없음 — 필요하면 set 으로 직접 기록):')
            for n in un:
                print('  -', n)
        main(['stats'])
    elif cmd == 'check':
        rows = load()
        for a in argv[1:]:
            k = key_of(a)
            r = rows.get(k) if k else None
            print(f"{a}\t→ {k or '키를 못 만듦'}\t{(r['상태'] + ' / ' + r['회사'] + ' / ' + r['제목'] + ' / ' + r['마지막변경']) if r else '장부에 없음(새 공고)'}")
    elif cmd == 'set':
        if len(argv) < 3 or argv[2] not in RANK:
            print('사용법: set <URL|키> <본것|추천|PDF|지원|제외> [회사] [제목]'); return
        rows = load()
        k = key_of(argv[1])
        if not k:
            print('키를 못 만듦:', argv[1]); return
        put(rows, k, argv[2], argv[3] if len(argv) > 3 else '', argv[4] if len(argv) > 4 else '', '직접', force=True)
        save(rows); print(k, '→', argv[2])
    elif cmd == 'stats':
        rows = load()
        c = {}
        for r in rows.values():
            c[r['상태']] = c.get(r['상태'], 0) + 1
        print('  '.join(f'{s}:{c.get(s, 0)}' for s in RANK), f'/ 전체 {len(rows)}')
    elif cmd == 'find':
        q = ' '.join(argv[1:])
        for r in load().values():
            if q and (q in (r['회사'] or '') or q in (r['제목'] or '')):
                print('\t'.join(r[h] for h in HEAD[:5]))
    else:
        print('알 수 없는 명령:', cmd); print(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
