# -*- coding: utf-8 -*-
"""이미 만든 PDF를 사람인 링크·제목으로 바꿔 다시 만든다 (본문·점수는 그대로).
  python to_saramin.py <PDF번호> <사람인번호> "<[회사] 사람인 제목>" <회사>
지금 PDF와 본문이 같은 원본텍스트를 찾아 링크와 제목만 바꾼다. 옛 PDF는 _이전버전_날짜 폴더로 옮긴다."""
import io, os, re, sys, glob, shutil, subprocess, datetime
import pymupdf
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS); import ledger, kit
W = kit.OUT
num, sr, title, co = sys.argv[1:5]
url = 'https://www.saramin.co.kr/zf_user/jobs/view?rec_idx=' + sr
old = [p for p in glob.glob(os.path.join(W, f'{num} (*.pdf'))]
assert len(old) == 1, old
old = old[0]; N = lambda s: re.sub(r'\s', '', s)
pt = N(''.join(p.get_text() for p in pymupdf.open(old)))
hit = []
for p in glob.glob(os.path.join(W, '_원본텍스트_*', num + '.txt')):
    s = io.open(p, encoding='utf-8').read()
    m = re.search(r'지원동기 및 입사 후 포부 =+\s*(.*?)\n=+ ■', s, re.S)
    if m and all(N(x) in pt for x in m[1].split('\n') if x.strip()): hit.append((os.path.getmtime(p), p, s))
assert hit, '본문이 같은 원본텍스트 없음'
_, p, s = max(hit)
s = re.sub(r'(■ 이력서 제목\n).*', lambda m: m[1] + title, s, count=1)
s, n = re.subn(r'(\n공고: ).*', lambda m: m[1] + url, s, count=1); assert n == 1
shutil.copy(p, p.replace('.txt', '_사람인전환전.txt')); io.open(p, 'w', encoding='utf-8').write(s)
tail = re.search(r'_지원동기_.*$', os.path.basename(old))[0]
out = os.path.join(W, f"{num} (사람인) {re.sub(chr(91) + r'/:*?<>|' + chr(34) + chr(93), '·', title)}{tail}")
od = os.path.join(W, '_이전버전_' + datetime.date.today().isoformat()); os.makedirs(od, exist_ok=True)
shutil.move(old, os.path.join(od, os.path.basename(old)))
subprocess.run([sys.executable, os.path.join(TOOLS, 'to_pdf.py'), p, out], check=True, capture_output=True)
rows = ledger.load(); ledger.put(rows, ledger.key_of(url), 'PDF', co, title, os.path.basename(os.path.dirname(p))); ledger.save(rows)
t = ''.join(x.get_text() for x in pymupdf.open(out)); print(os.path.basename(out), '|', t[:160].replace('\n', ' / '))
