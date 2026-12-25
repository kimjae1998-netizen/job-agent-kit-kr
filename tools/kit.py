# -*- coding: utf-8 -*-
"""모든 도구가 같이 쓰는 경로와 설정.

폴더 구조 (저장소 맨 위 기준):
  내정보/      내 설정·이력서·사실 파일 (초기세팅 때 템플릿/내정보 를 복사해서 채움, GitHub에 안 올라감)
  작업/        스크리닝 날짜 폴더, 만든 PDF, 공고 장부 같은 결과물 (GitHub에 안 올라감)
  tools/       이 프로그램들
  템플릿/      빈 양식
"""
import io, os, sys, json

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
ME = os.path.join(ROOT, '내정보')
TEMPLATE_ME = os.path.join(ROOT, '템플릿', '내정보')
WORK = os.path.join(ROOT, '작업')
DATA = os.path.join(WORK, '_데이터')                        # 공고장부·잡플래닛·회사규모 기록
OUT = os.environ.get('JOB_OUT') or os.path.join(WORK, '지원할것들')  # 만든 지원동기 PDF
IMG = os.path.join(WORK, '공고_이미지')                      # 이미지 공고 내려받은 것

# 터미널이 UTF-8이 아니어도 한글·기호 출력 때문에 멈추지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        if (_s.encoding or '').lower().replace('-', '') != 'utf8':
            _s.reconfigure(errors='replace')
    except Exception:
        pass

_warned = set()


def me(name):
    """내정보/<name> 경로. 아직 초기세팅 전이면 템플릿 파일을 쓰고 한 번 알려 준다."""
    p = os.path.join(ME, name)
    if os.path.exists(p):
        return p
    t = os.path.join(TEMPLATE_ME, name)
    if name not in _warned:
        _warned.add(name)
        print(f'[알림] 내정보/{name} 이 없어 템플릿을 씁니다. Claude Code에서 /초기세팅 을 먼저 하세요.', file=sys.stderr)
    return t


def data(name):
    os.makedirs(DATA, exist_ok=True)
    return os.path.join(DATA, name)


DEFAULTS = {
    '이름': '', '연락처': '', '이메일': '', '사는곳': '',
    '검색어': [],
    '직무_키워드': [],
    '제외_직무_키워드': ['방문판매', '매장', '판매사원', '보험', '텔레마케팅', '생산직', '운전', '배송', '인턴'],
    '공채_제목_키워드': ['하반기', '상반기', '공채', '공개', '수시', '각 ?부문', '부문별', '경력사원', '경력직', '경력 ?채용',
                    '신입 ?및 ?경력', '신입[/·]경력', '정기', '채용공고', '채용 공고', '인재 ?모집', '직원 ?모집', '사원 ?모집', '채용$'],
    '근무지_포함': [],
    '근무지_역세권': {'지역': [], '역': []},
    '근무지_확인필요': [],
    '사람인_지역코드': '101000,102000',
    '통과_기업형태': ['대기업', '중견', '공기업', '공공기관'],
    '중소_통과_사원수': 250,
    '중소_통과_매출_억': 700,
    '최소_사원수': 20,
    '예외_연봉_만원': 4000,
    '예외_복지_개수': 3,
    '계약직_제외': True,
    '제외_회사': [],
    '경력_상한_년': 0,
    '잡플래닛_최소_리뷰': 5,
}


def config():
    """내정보/설정.json 을 읽어 기본값과 합친다. '_' 로 시작하는 키는 설명이라 무시."""
    p = me('설정.json')
    try:
        user = json.load(io.open(p, encoding='utf-8-sig'))
    except FileNotFoundError:
        user = {}
    except json.JSONDecodeError as e:
        sys.exit(f'[설정 오류] {p} 를 읽을 수 없습니다 (JSON 형식): {e}')
    c = dict(DEFAULTS)
    c.update({k: v for k, v in user.items() if not k.startswith('_')})
    return c


def pdf_header():
    """PDF 맨 위 이름·연락처 줄. 설정에 비어 있는 칸은 빼고 잇는다."""
    c = config()
    return ' | '.join(x for x in (c['이름'], c['연락처'], c['이메일'], c['사는곳']) if x)


def alt(words):
    """키워드 목록 → 정규식 (a|b|c). 빈 목록이면 아무것도 안 맞는 식."""
    words = [w for w in words if w]
    return '(' + '|'.join(words) + ')' if words else r'(?!x)x'
