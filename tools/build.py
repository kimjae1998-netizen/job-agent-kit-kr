# -*- coding: utf-8 -*-
"""그날 지원동기 PDF 전부 만들기 (사실검사 통과한 것만). 그날 motives 폴더에서 실행.
usage: python ../../../tools/build.py [ver=v1] [--force]
그날 폴더에 필요한 파일:
  scores.tsv   키<TAB>인사<TAB>실무<TAB>임원  (첫 줄은 제목)
  ded.txt      @@키 다음 줄부터 그 공고 감점 요인
  reasons.py   (선택) R = {'키': '중소기업. 복지 조건 충족: ...'}  중소기업 포함 사유
  common.txt   (선택) 공통 감점. 없으면 내정보/공통감점.txt
--force: 사실검사 '오류'가 있어도 PDF를 만듦 (기본은 건너뜀)
"""
import io, subprocess, sys, os
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.getcwd()); sys.path.insert(1, TOOLS)
import kit
ENV = dict(os.environ, PYTHONIOENCODING='utf-8')  # 하위 프로그램 출력을 UTF-8로 받아 한글이 안 깨지게
args = [a for a in sys.argv[1:] if not a.startswith('--')]
FORCE = '--force' in sys.argv
VER = args[0] if args else 'v1'
try:
    from reasons import R
except ImportError:
    R = {}
_c = kit.config()
RULE = f"(스크리닝 규칙: 중소기업도 복지가 {_c['예외_복지_개수']}가지 이상이거나 연봉 {_c['예외_연봉_만원']:,}만원 이상 표기면 포함)"
cp = 'common.txt' if os.path.exists('common.txt') else kit.me('공통감점.txt')
COMMON = io.open(cp, encoding='utf-8').read().strip() if os.path.exists(cp) else ''
S = {}
for line in io.open('scores.tsv', encoding='utf-8').read().split('\n')[1:]:
    if line.strip():
        k, h, l, e = line.split('\t')[:4]; S[k] = (int(h), int(l), int(e))
D = io.open('ded.txt', encoding='utf-8').read().split('\n@@')
D = {b.split('\n', 1)[0].strip('@ '): (b.split('\n', 1) + [''])[1].strip() for b in D if b.strip()}
os.makedirs('_ded', exist_ok=True)
rows = []
for k, (h, l, e) in S.items():
    fc = subprocess.run([sys.executable, os.path.join(TOOLS, 'factcheck.py'), '--strict', f'{k}/m_{VER}.txt'],
                        capture_output=True, text=True, encoding='utf-8', errors='replace', env=ENV)
    if fc.returncode and not FORCE:
        rows.append(f'{k}\t-\t건너뜀\t사실검사 오류 → 고친 뒤 다시 실행\n{fc.stdout.strip()}')
        continue
    avg = f'{(h + l + e) / 3:.1f}'
    pre = f'[포함 사유 - 중소기업인데 넣은 이유]\n- {R[k]}\n{RULE}\n\n' if R.get(k) else ''
    io.open(f'_ded/{k}.txt', 'w', encoding='utf-8').write(pre + D.get(k, '') + ('\n\n' + COMMON if COMMON else ''))
    line = f'인사팀장 {h} / 실무팀장 {l} / 임원 {e}'
    r = subprocess.run([sys.executable, os.path.join(TOOLS, 'make_pdf.py'), k, VER, avg, line, f'_ded/{k}.txt'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', env=ENV)
    rows.append(f'{k}\t{avg}\t{r.returncode}\t{((r.stdout or "") + (r.stderr or "")).strip()[-200:]}')
io.open('_build_log.txt', 'w', encoding='utf-8').write('\n'.join(rows))
print('\n'.join(rows))
