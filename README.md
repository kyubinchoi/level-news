# 레벨업 뉴스 🪜

내 영어 실력에 맞춰서 오늘의 뉴스를 읽는 웹앱이에요. 회원가입하면 5문제짜리 진단 테스트로
초급(A1~A2) / 중급(B1~B2) / 고급(C1~, 실제 신문에 가까움) 중 내 단계를 정해주고,
매일 자동으로 수집되는 뉴스를 그 단계에 맞는 영어로 읽을 수 있어요. 언제든 다른 단계로
바꿔서 비교해볼 수도 있어요.

## 어떻게 동작하나요

1. `feeds.py`에 등록된 RSS 피드에서 매일 최신 기사를 가져와요.
2. 기사 하나당 Claude API를 한 번 호출해서 초급/중급/고급 3개 버전을 한 번에 만들어요.
   - 초급: 아주 쉬운 단어, 짧은 문장, 한국어 설명 자세히
   - 중급: 일반적인 뉴스 어휘, 한국어 설명 보통
   - 고급: 실제 신문 문체에 가깝게, 한국어 설명은 한 줄로 최소화
3. 회원가입 시 5문제 진단 테스트(어휘/문법 객관식)를 풀면 맞은 개수로 시작 단계가 정해져요.
4. 로그인하면 내 단계에 맞는 오늘의 다이제스트가 보이고, 상단 탭으로 언제든 다른 단계로 전환 가능해요.
5. 앱에 내장된 스케줄러가 매일 정해진 시각(기본 KST 오전 7시)에 자동으로 새 기사를 만들어요.

## 로컬에서 먼저 테스트하기

```bash
cd level-news
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt

copy .env.example .env
# .env 파일을 열어서 ANTHROPIC_API_KEY=발급받은키 를 채워넣기
# SECRET_KEY도 아무 임의의 문자열로 바꿔주기

python app.py
```

브라우저에서 http://localhost:5001 접속 → 회원가입 → 진단 테스트 → 오늘의 뉴스 확인.

수동으로 한 번 수집+생성을 돌려보고 싶다면:

```bash
python fetch_and_summarize.py
```

## 외부에서 접속 가능하게 배포하기 (Render, 무료 티어)

`news-digest` 프로젝트와 같은 방식이에요.

1. Supabase(또는 Neon)에서 Postgres 프로젝트 준비, **Session Pooler** 연결 문자열 확보
   (Supabase 기본 Direct Connection은 IPv6라서 Render에서 접속이 안 될 수 있어요 — 반드시 Session Pooler 사용)
2. GitHub에 이 폴더 push
3. Render에서 New → Blueprint → 이 저장소 선택 (render.yaml 자동 인식)
4. 환경변수에 `ANTHROPIC_API_KEY`, `DATABASE_URL`(Session Pooler 연결 문자열) 입력
   - `SECRET_KEY`는 Render가 자동 생성해줘요
5. Deploy → 몇 분 후 배포된 주소로 접속 가능

## 커스터마이징

- **뉴스 소스**: `feeds.py`의 `FEEDS`
- **레벨 난이도/문체 지침**: `summarizer.py`의 `_level_schema` 설명 문구
- **진단 테스트 문제**: `placement_quiz.py`의 `QUESTIONS`, 등급 기준은 `level_from_score`
- **디자인**: `static/style.css`
