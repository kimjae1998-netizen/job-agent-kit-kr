# 인크루트 스캔. 그날 작업 폴더에서 python ../../tools/ic_scan.py → ic_result.txt. scan4.py의 필터·규모 판정 함수를 그대로 사용
import io, re, html, time, urllib.request, urllib.parse
src = io.open(__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'scan4.py'), encoding='utf-8').read().split('# ---------- 제외 목록')[0]
import sys
sys.argv=[sys.argv[0],'IC']
exec(src)

def get_kr(url):
    req = urllib.request.Request(url, headers=UA)
    for a in range(3):
        try:
            b = urllib.request.urlopen(req, timeout=20).read()
            for enc in ('utf-8', 'cp949'):
                try:
                    return b.decode(enc)
                except UnicodeDecodeError:
                    pass
            return b.decode('cp949', 'replace')
        except Exception:
            time.sleep(2 * (a + 1))
    return ''

cards = {}
for q in QUERIES:
    for start in (0, 30, 60):
        s = get_kr('https://search.incruit.com/list/search.asp?' + urllib.parse.urlencode({'col': 'job', 'kw': q, 'startno': start}, encoding='cp949')); time.sleep(1)
        for chunk in s.split('<ul class="c_row"')[1:]:
            m = re.search(r'jobno="(\d+)"', chunk)
            if not m or m.group(1) in cards:
                continue
            co = re.search(r'class="cpname"[^>]*>([\s\S]*?)</a>', chunk)
            t = re.search(r'jobpost\.asp\?job=\d+[^"]*"[^>]*>([\s\S]*?)</a>', chunk)
            md = re.findall(r'<span>([\s\S]*?)</span>', (re.search(r'class="cl_md">([\s\S]*?)</div>', chunk) or [None, ''])[1] if re.search(r'class="cl_md">([\s\S]*?)</div>', chunk) else '')
            dl = re.search(r'class="cell_last"><div class="cl_btm"><span>([\s\S]*?)</span>', chunk)
            cards[m.group(1)] = {'site': '인크루트', 'id': m.group(1), 'company': txt(co.group(1)) if co else '',
                                 'title': txt(t.group(1)) if t else '', 'loc': txt(md[0]) if md else '',
                                 'exp': txt(md[1]) if len(md) > 1 else '', 'edu': txt(md[2]) if len(md) > 2 else '',
                                 'deadline': txt(dl.group(1)) if dl else ''}
print('incruit cards', len(cards), flush=True)
found, rejected = [], []
out = io.open('ic_result.txt', 'w', encoding='utf-8')
for jid, c in cards.items():
    if co_excluded(c['company']) or not gu_ok(c['loc']) or not (ROLE.search(c['title']) or BODYROLE.search(c['title'])) or FIELD.search(c['title']):
        continue
    info = jk_lookup(re.sub(r'\(주\)|㈜|주식회사', '', c['company']).strip())
    ok, why = (size_ok(info['type'], info['emp'], info['rev']) if info else (None, '규모 확인불가'))
    if not ok:
        ok, why, info = size_full(c['company'], '', info)
    c['url'] = 'https://job.incruit.com/jobdb_info/jobpost.asp?job=' + jid
    raw = get_kr(c['url']); time.sleep(1)
    if not ok:
        ok2, why2 = extra_ok(txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', raw)), info)
        if ok2:
            ok, why = True, why2 + ' / 원판정: ' + str(why)
    c['size'] = why
    if not ok:
        rejected.append(c); continue
    nimg = len(re.findall(r'<img[^>]+src="(?!data:)[^"]*(?:jobpost|upload|image|img)[^"]*"', raw))
    body = txt(re.sub(r'<(script|style)[\s\S]*?</\1>', '', raw))
    if not loc_ok(c['loc']):
        m_ = re.search(r'(용산)', c['loc']) or STA.search(raw)  # 용산구는 4호선 도보 10분인지 추천 전에 확인
        if not m_:
            continue
        c['loc'] += ' (역: ' + m_.group(1) + ')'
    c['lang'] = bool(LANG.search(body))
    tag = ''
    if not BODYROLE.search(body[:20000] + ' ' + c['title']):
        if ROLE.search(c['title']):
            tag = f'[OCR 필요: 이미지 공고 {nimg}장] '
        else:
            continue
    if re.search(r'계약직|(고용|근무)\s*형태\s*[:：]?\s*계약', c['title'] + ' ' + body[:3000]):
        continue
    found.append(c)
    out.write(f"=== [{c['company']}] {c['title']}\n사이트: 인크루트 / 링크: {c['url']}\n근무지: {c['loc']} / 규모판정: {why} / 경력: {c['exp']} / 학력: {c['edu']} / 마감: {c['deadline']}\n"
              f"외국어필수: {'예 (본문 확인)' if c['lang'] else '아니오'}\n{tag}\n\n"); out.flush()
    print('IC ok', c['company'], flush=True)
with io.open('ic_rejected_size.txt', 'w', encoding='utf-8') as f:
    for c in rejected:
        f.write(f"[{c['company']}] {c['title']} | {c['loc']} | {c.get('size')} | https://job.incruit.com/jobdb_info/jobpost.asp?job={c['id']}\n")
print('완료:', len(found), '통과 /', len(rejected), '규모 탈락')
