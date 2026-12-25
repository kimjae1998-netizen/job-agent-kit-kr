# -*- coding: utf-8 -*-
"""이미지 공고를 Windows 내장 한국어 OCR로 글자로 바꾼다 (Claude가 이미지를 직접 보지 않아도 되게).

usage: python ocr_post.py <이름>            공고_이미지/_원본/<이름>_NN.png 전부 → 공고_이미지/<이름>_ocr.txt
       python ocr_post.py --files a.png b.png  지정한 이미지들만
결과 파일 맨 위에 '판정'이 붙는다:
  OCR 양호 → 이 글자만 읽으면 됨
  OCR 약함 → 글자가 너무 적거나 깨짐. 이 조각(파일 이름 표시)만 Claude가 이미지로 확인
"""
import io, os, re, sys, glob, subprocess

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import kit
IMG = kit.IMG
PS1 = os.path.join(TOOLS, 'ocr.ps1')


def prep(files):
    """작은 글씨·어두운 배경 대비: 2배 확대 + 흑백 이미지를 임시로 만들어 OCR (원본은 그대로)."""
    from PIL import Image, ImageOps
    tmp = os.path.join(IMG, '_원본', '_ocrtmp'); os.makedirs(tmp, exist_ok=True)
    out = []
    for f in files:
        im = ImageOps.grayscale(Image.open(f))
        w, h = im.size
        sc = 2 if max(w, h) * 2 <= 9000 else 1
        im = im.resize((w * sc, h * sc), Image.LANCZOS)
        g = os.path.join(tmp, os.path.basename(f)); im.save(g); out.append(g)
    return out


KEY = {'마감·기간': r'(마감|모집\s*기간|접수\s*기간|~\s*\d{1,2}[./]\d{1,2})', '근무지': r'(근무\s*지|근무\s*장소|근무\s*지역)',
       '경력·자격': r'(경력|자격|요건|우대)'}


def ocr(files):
    r = subprocess.run(['powershell.exe', '-NoProfile', '-File', PS1] + prep(files),
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    out, cur = {}, None
    for ln in (r.stdout or '').split('\n'):
        if ln.startswith('=== '):
            cur = ln[4:].strip(); out[cur] = []
        elif cur is not None and ln.strip():
            out[cur].append(ln.strip())
    if r.returncode or not out:
        print('[OCR 실패]', (r.stderr or '')[-500:])
    return out


def weak(lines):
    t = ''.join(lines)
    han = len(re.findall(r'[가-힣]', t))
    junk = len(re.findall(r'[^\w\s가-힣.,:;()\-~/%·\[\]]', t))
    return han < 30 or junk > han * 0.3


def main(a):
    if not a:
        print(__doc__); return
    if a[0] == '--files':
        files, name = a[1:], os.path.splitext(os.path.basename(a[1]))[0] + '_묶음'
    else:
        name = a[0]
        files = sorted(glob.glob(os.path.join(IMG, '_원본', glob.escape(name) + '_*.png')))
    if not files:
        print('이미지 없음:', name); return
    res = ocr(files)
    bad = [f for f, ls in res.items() if weak(ls)]
    body = []
    for f in res:
        body.append(f'--- {f}' + ('  [약함: 이미지로 확인 필요]' if f in bad else ''))
        body += res[f]
    alltext = ' '.join(l for ls in res.values() for l in ls)
    miss = [k for k, rx in KEY.items() if not re.search(rx, alltext)]
    verdict = 'OCR 양호' if not bad else f'OCR 약함 {len(bad)}/{len(res)}조각 → 표시된 조각만 이미지로 확인'
    if miss:
        verdict += f' / 핵심 항목 못 찾음: {"·".join(miss)} → 첫 조각(제목·기간 부분)을 이미지로 확인'
    out = os.path.join(IMG, f'{name}_ocr.txt')
    io.open(out, 'w', encoding='utf-8').write(f'판정: {verdict}\n\n' + '\n'.join(body) + '\n')
    print(verdict, '→', out)


if __name__ == '__main__':
    main(sys.argv[1:])
