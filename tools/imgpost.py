# usage: imgpost.py <site SR|JK> <id> <name>  -> downloads posting images, saves PDF + PNG pages for reading
import sys, re, io, os, urllib.request, html
from PIL import Image
site, pid, name = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit
O = kit.IMG
os.makedirs(os.path.join(O, '_원본'), exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://www.saramin.co.kr/' if site == 'SR' else 'https://www.jobkorea.co.kr/'}
def get(u, binary=False):
    d = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read()
    return d if binary else d.decode('utf-8', 'replace')
url = ('https://www.saramin.co.kr/zf_user/jobs/relay/view-detail?rec_idx=' if site == 'SR' else 'https://www.jobkorea.co.kr/Recruit/GI_Read_Comt_Ifrm?Gno=') + pid
h = get(url)
srcs = [html.unescape(s) for s in re.findall(r'<img[^>]+src="([^"]+)"', h)]
srcs = [('https:' + s if s.startswith('//') else s) for s in srcs if not s.startswith('data:')]
imgs = []
for i, s in enumerate(srcs):
    try:
        b = get(s, True); im0 = Image.open(io.BytesIO(b)).convert('RGBA'); im = Image.new('RGB', im0.size, (255,255,255)); im.paste(im0, mask=im0.split()[3])
        if im.width < 300 or im.height < 200: continue
        imgs.append(im)
    except Exception as e:
        print('skip', s[:80], e)
if not imgs:
    print('NO IMAGES'); sys.exit()
safe = re.sub(r'[\/:*?"<>|]', '_', name)
imgs[0].save(f'{O}/{safe}.pdf', save_all=True, append_images=imgs[1:])
# split tall images into readable chunks for OCR reading
n = 0
for im in imgs:
    w = im.width; step = int(w * 1.4)
    for y in range(0, im.height, step):
        n += 1
        im.crop((0, y, w, min(im.height, y + step))).save(f'{O}/_원본/{safe}_{n:02d}.png')
print('pdf ok, chunks', n)
# 이미지 조각을 Windows 내장 한국어 OCR로 글자 변환 → 공고_이미지/<이름>_ocr.txt (먼저 이 글자를 읽고, '약함' 조각만 이미지로 확인)
import subprocess as _sp
_sp.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ocr_post.py'), safe])
