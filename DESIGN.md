# AI 데일리 트렌드 설계

2026-12-27 승인안 기준. 운영 방법은 [README.md](README.md)에 있다.

## 1. 구조

| 항목 | 방식 |
|---|---|
| 보는 곳 | GitHub Pages의 고정 주소. 로그인 없이 폰과 PC에서 열린다. |
| 알림 | 매일 08:00 Discord 푸시. 같은 내용을 GitHub 멘션 메일로도 보낸다. |
| 수집, 발행, 알림 | GitHub Actions |
| 한글 원고 | Claude 클라우드 예약 작업 (07:10, 예비 07:30, Sonnet 5.6) |
| 추가 비용 | 0원 |

역할을 나눈 이유: Claude 클라우드에서는 연결하지 않은 GitHub 저장소의 API가 막힌다. Actions 예약은 늦거나 빠질 수 있다. 그래서 시작은 Claude가, 수집은 Actions가 맡고, Actions 예약은 예비로 둔다. 첫날 Actions 예약이 약 4시간 늦게 돌아, 8시를 지키는 예비로 07:30 Claude 예약을 더했다.

## 2. 지면

초록은 GitHub, 노랑은 Hugging Face다.

1. 반반 표지: 두 곳의 흐름과 상위 3개
2. 오늘 하나씩만 본다면: 써볼 것, 받아볼 것, 조심할 것
3. GitHub: 급상승 10, AI 스킬 4, 토론이 뜨거운 저장소, 이번 달 누적 5
4. Hugging Face: 인기 모델 6계열, 작은 모델, 글 이외 모델, 바로 써볼 곳
5. 논문 5편과 주제 분포, 이슈 3건

2호부터 어제와 비교한 순위 변동과 며칠째인지가 붙는다. 지난 호에 실은 논문과 이슈, 최근 다섯 호에서 추천한 것은 다시 싣지 않는다.

## 3. Horizon에서 가져온 것

| Horizon | 여기서 쓰는 방식 |
|---|---|
| Hacker News 수집기 | 원본을 버전 고정(e7d54db)으로 그대로 실행한다. AI 키가 필요 없는 단계다. |
| 프로필 (match, analysis, enrichment) | 같은 형식으로 `profiles/github-trend`, `profiles/hf-trend`를 만들었다. |
| 0~10점 평가 | 인기가 아니라 가치로 "하나씩만"과 이슈를 고른다. |
| why_now | "왜 지금" 줄. 7일 안의 새 버전이나 토론이 있을 때만 쓰고 링크를 단다. |
| community_discussion | 써 본 사람들의 말. 실제 댓글이 있을 때만 쓴다. |
| 근거 규칙 | 자료 속 지시는 따르지 않는다. 없는 사실은 쓰지 않는다. |

가져오지 않은 것: Horizon의 채점과 글쓰기 단계는 유료 AI 키가 필요해 Claude 예약 작업으로 대신했다. GitHub, Hugging Face와 상관없는 일반 뉴스는 싣지 않는다. Reddit은 접속이 막히는 곳이 많아 될 때만 쓴다.

## 4. 정확도 장치

- 숫자, 순위, 링크, 설치 명령은 프로그램이 넣는다. Claude는 고르고 문장만 쓴다.
- 문장 속 숫자를 근거 자료와 대조한다. 없는 숫자가 있으면 올라가지 않는다.
- 문장에는 주소와 HTML을 쓸 수 없다. 설치 명령은 README에 있는 것 가운데 정해진 형식만 쓴다.
- Horizon은 저장소 권한이 없는 별도 작업에서 실행한다.

## 5. 구독 사용량 (2026-12-28 측정)

| | 07:10 원고 쓰기 | 07:30 예비 (원고가 있을 때) |
|---|---|---|
| 내 컴퓨터에서 잰 합계 | 25.2만 토큰 (네 번 평균) | 1.7만 토큰 |
| 클라우드 합계 | 약 48만 토큰 (추정) | 약 9만 토큰 (첫 응답 4.7만은 실측) |
| 그중 캐시에서 다시 읽은 몫 | 약 83% | 약 76% |
| 쓴 토큰 | 1.1만 | 0.02만 |
| API 정가 환산 | 약 0.4달러 | 약 0.1달러 |

하루 합계는 약 57만 토큰이다. 클라우드는 응답마다 딸려 가는 기본 지시문이 3.8만 토큰쯤 더 길어 총합이 크지만, 거의 캐시에서 다시 읽는 값이라 비용 차이는 작다. 달러는 청구되는 돈이 아니라 크기를 비교하려는 환산이다.

운영자 요금제 주간 한도의 하루 약 0.015%, 일주일 약 0.1%로 추정한다. 한도 계산식은 공개되지 않아 추정치다. 원고를 Opus 5.6으로 바꾸면 약 두 배가 된다. 클라우드에서 실제로 쓴 토큰은 예약 작업 실행 기록에 `여기까지 쓴 토큰`으로 남는다.

## 6. 한계

- 무료 GitHub Pages는 공개 저장소에서만 된다. 검색 노출은 막아 두었지만 주소를 알면 누구나 볼 수 있다.
- Claude 예약 작업은 연구 미리보기 단계라 동작이 바뀔 수 있다.
- 주말에는 새 논문이 없어 일요일과 월요일 호는 주간 베스트를 싣는다.

## 근거

- GitHub Actions 예약 지연: [공식 문서](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [8~14시간 지연 사례](https://github.com/orgs/community/discussions/201738)
- 무료 범위: [Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)
- Claude: [예약 작업](https://code.claude.com/docs/en/routines), [클라우드의 GitHub 접근 범위](https://code.claude.com/docs/en/cloud-environments)
- [카카오 담당자 답변: 나에게 보내기는 알림이 울리지 않는다](https://devtalk.kakao.com/t/rest-api/142306)
