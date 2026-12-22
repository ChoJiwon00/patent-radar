---
name: patent-briefing
description: Patent Radar의 특허 브리핑. 뉴스 브리핑 키워드(또는 사용자가 준 키워드)와 고정 관심 키워드로 KIPRIS에서 한국·미국·중국 최신 특허를 찾고, 주제에 맞지 않는 분류·이미 본 특허는 빼고, 🔥 주목 특허는 순위를 매겨 맨 위에 올린 뒤, 청구항을 한국어로 자세히 해설하고 관련도를 판정해 claude.ai 페이지·GitHub 보고서·공개 사이트에 올린다. "특허 브리핑", "특허 찾아줘", "patent briefing"을 요청받거나 매일 0시 예약 작업에서 실행된다.
allowed-tools: PowerShell(.venv\Scripts\python.exe -m patent_radar *), Edit(data/**), Read(data/**), mcp__claude-artifacts__list_files, mcp__claude-artifacts__publish_files, mcp__claude-artifacts__db_list, Bash(git add reports docs), Bash(git diff --cached *), Bash(git commit *), Bash(git pull --rebase --autostash origin main), Bash(git rebase --abort), Bash(git push origin main)
---

# 특허 브리핑

프로젝트(Patent Radar) 루트 폴더에서 아래 순서대로 진행한다. Python 명령은 `.venv\Scripts\python.exe`로 실행한다.
사용자에게 보내는 말은 모두 한국어로 쓴다. claude.ai 브리핑 페이지 주소는 https://claude.ai/artifact/1BqRNiZ2mYqMX2t9bkegTd 이다.
페이지 도구(`mcp__claude-artifacts__…`)가 보이지 않으면 ToolSearch로 `select:`와 도구 이름을 넣어 불러온다.

## 0. ★ 관심 특허 가져오기

사용자가 페이지에서 별표한 특허를 로컬과 맞춘다.

1. `mcp__claude-artifacts__db_list`: `slug`는 `1BqRNiZ2mYqMX2t9bkegTd`, `collection: "stars"`, `limit: 1000`, `as_file: true`.
2. 결과에 따라 맞춘다.
   - 문서가 0건이면(`count`가 0이거나 `docs`가 빈 목록이고 저장된 파일이 없으면) `.venv\Scripts\python.exe -m patent_radar stars sync --empty`
   - 파일로 저장됐으면(결과 끝에 "saved to 경로"가 나온다) `.venv\Scripts\python.exe -m patent_radar stars sync "그 경로"`

실패하면 건너뛰고 보고에 적는다. 파일 형식을 못 읽으면 명령이 별표를 지우지 않고 멈춘다.

## 1. 특허 찾기

**사용자가 키워드를 함께 줬으면** (예: `/patent-briefing 전고체 전해질`) 키워드마다 미국 특허에서 쓰는 표준 영어 기술 용어를 정해
`"한국어|영어"` 형식으로 넘긴다. 한국어는 특허 문장처럼 띄어 쓴다. 여러 개면 `--keyword`를 반복한다.

```
.venv\Scripts\python.exe -m patent_radar patents search --keyword "전고체 전해질|solid electrolyte"
```

**키워드가 없으면** 오늘 뉴스 브리핑의 키워드를 쓴다 (오늘 브리핑이 없으면 가장 최근 브리핑).
주제(이차전지·ESS·반도체)마다 최대 앞의 4개로 한국 특허를, 그중 앞의 2개로 미국·중국 특허도 찾고,
`config/topics.toml`의 고정 관심 키워드도 함께 찾는다. 주제에 맞지 않는 특허 분류(IPC)는 자동으로 빠지고,
한국 특허가 0건이면 브리핑의 `alt` 표현으로 다시 찾는다.

```
.venv\Scripts\python.exe -m patent_radar patents search
```

KIPRIS 무료 한도는 계정 하나에 국내·해외를 합쳐 월 1,000회라서, 위 키워드를 매일 다 찾을 수는 없다.
그래서 코드가 **하루 호출 예산**(이번 달 남은 횟수 ÷ 남은 날짜)을 정하고 그 안에서 중요한 검색부터 한다:
주제별 1순위 키워드 → 고정 관심 키워드 → 2순위 → 나머지. 새로 고른 특허의 상세 조회 몫은 남겨 두고,
예산 때문에 건너뛴 검색은 경고에 한 줄로 나온다. 오늘 예산은 명령 출력 처음("오늘 하루 호출 예산 N회")에,
그중 쓴 횟수는 끝("오늘 하루 예산: N회 중 M회 씀")에 나온다.
직접 준 키워드(`--keyword`)는 하루 예산 없이 월 상한만 지킨다.

"뉴스 브리핑이 없어서" 메시지가 나오면 사용자에게 키워드를 묻거나 /daily-briefing 을 먼저 실행하자고 안내하고 멈춘다.

**명령이 코드 3으로 끝나거나 '⚠ KIPRIS 이번 달 한도' 줄이 나오면** 이번 달 호출 상한·무료 한도가 끝났거나
오늘 쓸 몫이 모자란 것이다. 다시 실행하지 않는다 (KIPRIS가 거부한 달에는 코드가 더 부르지 않고, 한도는 매월 1일에 다시 열린다).
코드 3과 함께 **'⚠ KIPRIS가 제대로 답하지 않아(점검 중일 수 있어요)'** 줄이 나오면 KIPRIS가 점검·장애로 연달아 3번
제대로 답하지 않아 코드가 그 실행의 호출을 멈춘 것이다. 이때도 다시 실행하지 않고 아래처럼 똑같이 처리한다 (다음 실행에서 다시 찾는다).
청구항을 못 가져온 특허는 "KIPRIS 점검으로 청구항을 가져오지 못해 제목(초록)만 보고 썼어요"처럼 밝힌다.
- 찾은 특허가 있으면 2단계(해설)는 찾은 것만 하고 그대로 진행한다.
  - 한도로 멈춘 날(또는 '상세 조회 N건을 다음 실행으로 미뤘어요' 경고가 나온 날)은 상세 조회를 못 해서 `claims`가
    (미국·중국은 `abstract`도) 비어 있을 수 있다. 그런 특허는 제목과 초록에 있는 것만 꼭지 3개로 짧게 쓰고,
    "한도가 끝나 청구항을 가져오지 못해 제목(초록)만 보고 썼어요"처럼 밝힌다. 제목만으로 관련도를 정하기 어려우면
    `relevance_note`에 그렇게 적는다.
- 새 특허가 0건이면 3단계(GitHub)와 4단계(claude.ai 페이지)를 건너뛰고 5단계 보고만 한다.

결과는 `data/patents-today.json`에 저장된다. 각 항목:

- `id`, `country`(KR/US/CN), `number`, `title`(원어 제목), `applicant`, `published_at`, `keyword`, `ipc`(특허 분류)
- `rank`: 🔥 주목 특허 순위 (없으면 null), `score`·`reasons`: 주목도 점수와 이유
- `new`: 오늘 처음 넣은 특허인지
- `needs_summary`: 한국어 해설이나 관련도 판정이 필요한지
- `claims`: 청구항 원문 (KR·US, 최대 8,000자), `abstract`: 초록 원문 (KR·CN, 최대 3,000자). 더 길면 잘려 있다.
- `claim_count`: 살아 있는 청구항 수. 심사 중에 삭제된 항은 코드가 빼고 셌으니, 청구항 수는 이 값을 쓴다.

검색 없이 그날 목록만 다시 만들려면 `.venv\Scripts\python.exe -m patent_radar patents list`를 쓴다 (KIPRIS 호출 없음).

## 2. 한국어로 해설하고 관련도 판정하기

`needs_summary`가 true인 특허마다 쓴다. **청구항·초록에 있는 내용만** 쓰고, 없는 효과·수치·용도·회사 사정을 지어내지 않는다.
읽는 사람이 원문을 열지 않아도 내용을 알 수 있을 만큼 자세히 쓴다. 길어도 괜찮다.
문체는 모든 항목을 해요체로 쓴다(예: '~하는 발명이에요'). '~이다', '~입니다'를 섞지 않는다.
물질 이름은 리튬인산철(LFP), 리튬인산망간철로 쓴다. 원문이 '인산철리튬', '인산망간철 리튬'이어도 해설에서는 바꾼다(한국 특허 원래 제목은 그대로).

- `relevant`: 이 특허가 검색 키워드(`keyword`)와 그 뉴스 주제의 **기술 자체**를 다루면 `true`,
  키워드 단어만 겹치고 다른 기술(예: 배터리 교환 중 화면 광고, 작업 기계 운전 제어)이면 `false`.
  검색 키워드와 다른 기술이라도 `config/topics.toml`의 고정 관심 키워드(`[[interests.keywords]]`, 예: 리튬인산철) 기술 자체를
  다루면 `true`로 하고, 이유에 그 관심 키워드를 적는다.
- `relevance_note`: 판정 이유 한 줄. 예: "황화물 고체 전해질 조성 자체를 청구", "배터리 교환이 아니라 화면 표시 기술"
- `title_ko`: 자연스러운 한국어 제목. 한국 특허는 원래 제목을 그대로 써도 된다.
- `summary_ko`: 2~3문장 요약. 무엇에 관한 발명인지, 무엇을 어떻게 했는지. 특허를 처음 보는 사람도 읽을 수 있게 쉬운 말로.
- `key_claim_ko`: 청구항 1(가장 넓은 권리)의 핵심을 쉬운 한국어 한 문장으로.
  중국(CN)처럼 `claims`가 없으면 초록에서 핵심 한 문장을 쓴다.
- `detail_ko`: 자세한 설명. `{"heading": 제목, "body": 본문}` 꼭지 3~8개짜리 배열. 아래 꼭지를 기본으로 하고, 원문에 없는 꼭지는 뺀다.
  - **어떤 발명인가요**: 무엇을 만들거나 하는 발명인지, 원문에 적힌 목적·해결하려는 문제. 3~5문장.
  - **구성·방법 자세히**: 청구항 1을 구성 요소나 단계별로 하나씩 풀어 쓴다. 각 줄을 `- `로 시작하면 목록으로 보인다.
  - **청구항으로 보호하는 범위**: 독립항(다른 항을 인용하지 않는 항)이 몇 개이고 각각 무엇(물건·방법·장치)을 보호하는지,
    종속항이 더하는 주요 조건(재료 종류, 온도·압력·비율 같은 수치 범위)을 목록으로.
    공정 단계 이름은 청구항이 쓴 말을 따른다. 한 번 굽는 안의 '제1 온도·제2 온도'를 '2차 소결'처럼
    두 번 굽는 말로 바꾸지 않는다(굽기 횟수와 온도 구간 수는 다른 공정이다).
    심사 중에 삭제된 항(미국 '(canceled)', 한국 '삭제')은 세지 않는다. 청구항 수는 `claim_count`를 쓰고,
    읽은 범위에서 삭제된 항 번호를 함께 적는다.
  - **눈여겨볼 점**: 원문에 나온 수치 조건이나 특징, 검색 키워드(`keyword`)와 어떻게 이어지는지.
    주목 특허는 여러 날 다시 나오므로 '오늘', '오늘 뉴스의 ○○'처럼 날짜에 묶인 말과 공개일은 쓰지 않는다.
  - **용어 풀이**: 어려운 용어 2~5개를 `- 용어: 쉬운 설명` 형식으로.
  - 청구항이 잘려 있으면(`…(생략)`) 읽은 범위까지만 쓰고, 중국 특허는 "청구항 원문이 없어 초록만 보고 썼어요"라고 밝힌다.
  - 관련도가 낮은 특허는 짧게 써도 된다 (꼭지 3개).

이미 해설이 있고 관련도만 없는 특허는 `id`, `relevant`, `relevance_note`만 보내도 된다.
`data/patent-summaries.json`에 저장한다 (UTF-8).

```json
{"items": [{"id": 12, "relevant": true, "relevance_note": "...", "title_ko": "...", "summary_ko": "...", "key_claim_ko": "...",
            "detail_ko": [{"heading": "어떤 발명인가요", "body": "..."},
                          {"heading": "구성·방법 자세히", "body": "- 첫째 구성...\n- 둘째 구성..."}]}]}
```

```
.venv\Scripts\python.exe -m patent_radar patents save-summaries data/patent-summaries.json
```

"형식 오류"가 나오면 메시지대로 고쳐 다시 저장한다. 저장이 끝나면 순위를 다시 매긴다 (KIPRIS 호출 없음).
'관련 낮음'으로 판정한 특허는 이때 🔥 주목 순위에서 빠진다.

```
.venv\Scripts\python.exe -m patent_radar patents rescore
```

## 3. GitHub에 올리기 (보고서와 공개 사이트)

1. `.venv\Scripts\python.exe -m patent_radar patents report` → `reports/날짜.md`
2. `.venv\Scripts\python.exe -m patent_radar site export` → `docs/` (GitHub Pages 공개 사이트)
3. git 명령은 Bash 도구로 실행한다.
   ```
   git add reports docs
   git diff --cached --name-only
   ```
   목록에 `reports/`·`docs/` 밖의 파일이 있으면 커밋하지 말고 멈춰서 보고한다. 바뀐 것이 없으면 커밋하지 않는다.
4. `git commit -m "특허 브리핑 YYYY-MM-DD"` 로 커밋한다. 세션에 커밋 끝에 붙이라고 안내된 Co-Authored-By 줄이 있으면 붙인다.
5. `git pull --rebase --autostash origin main`. 다른 컴퓨터에서 올린 커밋을 먼저 받고 오늘 커밋을 그 뒤에 붙인다.
   실패하면 push하지 말고 오류를 보고한다. 충돌로 멈췄으면 `git rebase --abort`로 되돌린 뒤 보고한다.
6. `git push origin main`. 실패하면 다시 시도하지 말고 오류를 보고한다.

## 4. claude.ai 브리핑 페이지에 올리기

`.claude/skills/claude-page/SKILL.md`의 순서를 따른다 (3단계에서 `site export`를 했으니 그 1번은 건너뛴다).
뉴스 브리핑과 오늘 특허 브리핑이 한 파일(그날 날짜 파일)로 함께 올라간다. 실패해도 다시 시도하지 말고 보고에 적는다.

## 5. 보고하기

한국어로 짧게 보고한다.

- 🔥 주목 특허 순위: 순위, 한국어 제목, 나라, 주목 이유
- 새 특허: 나라별 개수와 한 줄씩 (한국어 제목 · 출원인), 관련도 낮아 접은 특허 수
- 검색 경고(결과 없음, 다시 찾음, 실패, 예산 때문에 건너뜀, 한도로 멈춤)가 있었다면 그 목록
- 이번 달 KIPRIS 호출 수(국내+해외 합계)와 오늘 하루 예산. 1단계 출력 끝의 "이번 달 KIPRIS 호출" 줄과
  "오늘 하루 예산: N회 중 M회 씀" 줄을 그대로 옮긴다 (N은 출력 처음의 "오늘 하루 호출 예산 N회"와 같다).
  한도로 멈췄으면 그 사실과 올리지 않은 단계(페이지·GitHub)를 함께 적는다.
- claude.ai 브리핑 페이지, 공개 사이트(https://chojiwon00.github.io/patent-radar/),
  GitHub(https://github.com/ChoJiwon00/patent-radar/tree/main/reports)에서 볼 수 있다는 안내
