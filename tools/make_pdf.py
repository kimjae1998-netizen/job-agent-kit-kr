# -*- coding: utf-8 -*-
"""지원동기 PDF 한 개 만들기. 그날 motives 폴더에서 실행.
usage: python ../../../tools/make_pdf.py <company_key> <ver> <avg> "<scores line>" "<감점 텍스트 파일 또는 ->"
그날 폴더에 필요한 데이터 파일: v1.py(URL), jp.py(JP), addr.py(ADDR), size.py(SIZE, 사원수·매출액), <key>/m_<ver>.txt
선택: suffix.py (SUF = {'키': ' - 자사양식'})
"""
import io, sys, os, re, subprocess, datetime
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd()); sys.path.insert(1, TOOLS)
from v1 import URL
from jp import JP
from addr import ADDR
import ledger, kit
try:
    from size import SIZE  # PDF 맨 아래 사원수·매출액 {'키': '사원수 38명 / 매출액 54억원 (출처)'}
except ImportError:
    SIZE = {}
try:
    from suffix import SUF
except ImportError:
    SUF = {}
key, ver, avg, scoreline = sys.argv[1:5]
ded = io.open(sys.argv[5], encoding='utf-8').read() if len(sys.argv) > 5 and sys.argv[5] != '-' else ''
num, co = key.split('_', 1)
site, url, title = URL[key]
m = io.open(f'{key}/m_{ver}.txt', encoding='utf-8').read().strip()
W = kit.OUT  # 작업/지원할것들 (환경변수 JOB_OUT 이 있으면 그 폴더)
d = re.search(r'_스크리닝_(\d{4}-\d{2}-\d{2})', os.getcwd())
T = os.path.join(W, '_원본텍스트_' + (d.group(1) if d else datetime.date.today().isoformat()))
os.makedirs(T, exist_ok=True)
txt = f"""■ 이력서 제목
{title}

■ 공고 메모 (이력서에 넣지 마세요)
공고: {url}
==================== ■ 지원동기 및 입사 후 포부 ====================

{m}

==================== ■ 감점 요인 (면접관 3인 채점, 제출용 아님) ====================

평균 {avg}점 ({scoreline})

{ded}

==================== ■ 근무지 주소 ====================

{ADDR.get(key, "")}

==================== ■ 사원수 · 매출액 ====================

{SIZE.get(key, "확인 필요")}
"""
tp = os.path.join(T, f'{num}.txt')
io.open(tp, 'w', encoding='utf-8').write(txt)
safe_title = re.sub(r'[\/:*?"<>|]', '·', title)
import jobplanet
_r = jobplanet.get(co)
jp = JP.get(num) or ('잡플래닛 ' + _r['결과'] if _r else '잡플래닛 확인필요')
out = os.path.join(W, f'{num} ({site}) {safe_title}_지원동기_평균{avg}점{SUF.get(key, "")}_{jp}.pdf')
subprocess.run([sys.executable, os.path.join(TOOLS, 'to_pdf.py'), tp, out], check=True)
rows = ledger.load(); ledger.put(rows, ledger.key_of(url), 'PDF', co, title, os.path.basename(T)); ledger.save(rows)
print(out)
