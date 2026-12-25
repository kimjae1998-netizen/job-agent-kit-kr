# -*- coding: utf-8 -*-
"""설치·설정 점검. 저장소 맨 위 폴더에서:  python tools/점검.py
문제가 있으면 무엇을 하면 되는지 같이 알려 줍니다. 아무것도 바꾸지 않습니다."""
import io, os, sys, json, platform, importlib.util

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

ok_all = True


def line(ok, text, fix=''):
    global ok_all
    ok_all &= bool(ok)
    print(('  [OK]   ' if ok else '  [필요] ') + text + ('' if ok or not fix else '\n           → ' + fix))


print('1) 프로그램')
line(sys.version_info >= (3, 10), f'Python {platform.python_version()}', 'Python 3.10 이상 설치: winget install --id Python.Python.3.13 -e')
for mod, pkg in (('fpdf', 'fpdf2'), ('PIL', 'Pillow'), ('pymupdf', 'pymupdf')):
    line(importlib.util.find_spec(mod) is not None, f'파이썬 패키지 {pkg}', 'python -m pip install -r requirements.txt')
win = os.name == 'nt'
line(win, f'운영체제 {platform.system()}', 'PDF 글꼴(맑은 고딕)과 이미지 공고 글자 인식(Windows 내장 OCR)은 Windows에서만 됩니다.')
if win:
    line(os.path.exists(r'C:\Windows\Fonts\malgun.ttf'), '맑은 고딕 글꼴 (PDF용)', 'Windows 설정 > 글꼴에서 맑은 고딕 설치')

print('\n2) 내정보 폴더 (/초기세팅 이 채움)')
line(os.path.isdir(kit.ME), '내정보/ 폴더', 'Claude Code에서 /초기세팅')
REQUIRED = ('프로필.md', '설정.json', '스크리닝_규칙.txt', '기본이력서.txt')
OPTIONAL = ('사실검사_규칙.txt', '추가사실.txt', '공통감점.txt', '지원서_인적사항.txt')  # 처음엔 비어 있어도 됨
for name in REQUIRED + OPTIONAL:
    p = os.path.join(kit.ME, name)
    if not os.path.exists(p):
        line(False, f'내정보/{name}', '/초기세팅')
        continue
    same = io.open(p, encoding='utf-8-sig').read() == io.open(os.path.join(kit.TEMPLATE_ME, name), encoding='utf-8-sig').read()
    if same and name in OPTIONAL:
        print(f'  [참고] 내정보/{name} (아직 빈 양식. 쓰다 보면 Claude가 채움)')
    else:
        line(not same, f'내정보/{name}' + (' (아직 빈 양식 그대로)' if same else ''), '/초기세팅 으로 채우거나 직접 작성')

print('\n3) 스크리닝 설정 (내정보/설정.json)')
if os.path.exists(os.path.join(kit.ME, '설정.json')):
    c = kit.config()
    for k in ('검색어', '직무_키워드', '근무지_포함'):
        line(bool(c[k]), f'{k}: {len(c[k])}개', f'설정.json 의 "{k}" 를 채우세요')
    line(bool(c['이름']), f'PDF 머리줄: {kit.pdf_header() or "(비어 있음)"}', '설정.json 의 이름·연락처·이메일·사는곳 (PDF 맨 위에 나옴)')

print('\n4) 브라우저 작업 (잡플래닛·원티드·지원서·이력서 수정)')
print('  [확인] Chrome에 "Claude in Chrome" 확장이 설치되어 있고, Claude Code에서 /chrome 으로 연결되어 있어야 합니다.')

print('\n' + ('모두 준비됐습니다.' if ok_all else '[필요] 항목을 해결하세요. Claude Code에서 "점검 결과 고쳐줘"라고 해도 됩니다.'))
