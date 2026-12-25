# -*- coding: utf-8 -*-
"""면접관 채점 묶음 — 이력서는 한 번만, 공고+지원동기는 여러 개를 한 파일로 묶는다 (토큰 절약).

그날 motives 폴더에서 실행:
  python ../../../tools/review_pack.py pack [ver=v1] [--size 6] [키 ...]
      → _review/pack_01.txt, pack_02.txt ... 생성 (키를 안 주면 <키>/m_<ver>.txt 가 있는 공고 전부)
      → 면접관 3명(hr / team-lead / executive)에게 pack 파일 하나씩 '묶음 모드'로 읽게 한다.
        각 면접관 답은 _review/<hr|lead|exec>_pack_01.txt 로 저장.
  python ../../../tools/review_pack.py parse
      → _review/*_pack_*.txt 를 읽어 scores.tsv (키, 인사, 실무, 임원) 와 _review/ded_draft.txt (감점 초안) 생성

묶음 크기는 6개 기본 (너무 크면 뒤쪽 공고 심사가 대충 될 수 있어 8개 이하 권장).
"""
import io, os, re, sys, glob

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import kit
BASE = kit.me('기본이력서.txt')
WHO = {'hr': '인사', 'lead': '실무', 'exec': '임원'}


def posting_brief(p, limit=1800):
    s = io.open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    head, _, body = s.partition('본문:')
    keep = [l for l in head.split('\n') if re.match(r'(URL|제목|업종|사원수|기업형태|근무지역?|\(기업정보\) 사업내용)', l)]
    body = re.sub(r'\s+', ' ', body).strip()
    return '\n'.join(keep) + '\n본문 요약: ' + body[:limit]


def pack(argv):
    ver = 'v1'; size = 6; keys = []
    it = iter(argv)
    for a in it:
        if a == '--size':
            size = int(next(it))
        elif re.fullmatch(r'v\d+\w*', a):
            ver = a
        else:
            keys.append(a)
    if not keys:
        keys = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(f'*/m_{ver}.txt'))
    os.makedirs('_review', exist_ok=True)
    resume = io.open(BASE, encoding='utf-8').read().strip()
    n = 0
    for i in range(0, len(keys), size):
        n += 1
        part = keys[i:i + size]
        out = [f'[묶음 심사 {n:02d}] 공고 {len(part)}개. 이력서는 아래 하나를 모든 공고에 공통으로 씀.',
               '각 공고는 서로 비교하지 말고 따로 심사할 것. 순서가 뒤라고 대충 보지 말 것.',
               '', '==================== 공통 이력서 (내 기본 이력서) ====================', resume, '']
        for k in part:
            m = io.open(f'{k}/m_{ver}.txt', encoding='utf-8').read().strip()
            out += [f'==================== ### {k} ====================', '[공고]', posting_brief(f'{k}/posting.txt'),
                    '', '[이 공고용 지원동기]', m, '']
        fn = f'_review/pack_{n:02d}.txt'
        io.open(fn, 'w', encoding='utf-8').write('\n'.join(out))
        print(fn, '←', ', '.join(part), f'({len(chr(10).join(out))}자)')


def parse(_):
    S, D = {}, {}
    for fn in sorted(glob.glob('_review/*_pack_*.txt')):
        who = os.path.basename(fn).split('_pack_')[0]
        if who not in WHO:
            continue
        s = io.open(fn, encoding='utf-8').read()
        for blk in re.split(r'\n?###\s*', s)[1:]:
            k = blk.split('\n', 1)[0].strip().strip('=').strip()
            m = re.search(r'점수\s*[:：]\s*(\d+)', blk)
            if not m:
                continue
            S.setdefault(k, {})[who] = int(m.group(1))
            body = '\n'.join(l for l in blk.split('\n')[1:] if re.match(r'\s*-\s*(이유|면접 질문|고칠 문장)', l))
            D.setdefault(k, []).append(f'[{WHO[who]}] ' + body.strip().replace('\n', '\n    '))
    rows = ['키\t인사\t실무\t임원']
    miss = []
    for k in sorted(S):
        v = S[k]
        if len(v) < 3:
            miss.append(f"{k}: {', '.join(WHO[w] for w in WHO if w not in v)} 점수 없음")
        rows.append(f"{k}\t{v.get('hr', '')}\t{v.get('lead', '')}\t{v.get('exec', '')}")
    io.open('scores.tsv', 'w', encoding='utf-8').write('\n'.join(rows) + '\n')
    io.open('_review/ded_draft.txt', 'w', encoding='utf-8').write('\n'.join(f'@@{k}\n' + '\n'.join(D[k]) for k in sorted(D)))
    print(f'scores.tsv {len(S)}건, _review/ded_draft.txt 작성 (ded.txt 로 다듬어 쓰기)')
    for x in miss:
        print('  빠짐 →', x)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    {'pack': pack, 'parse': parse}.get(cmd, lambda a: print(__doc__))(sys.argv[2:])
