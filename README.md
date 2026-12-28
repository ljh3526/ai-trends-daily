# AI 데일리 트렌드

GitHub의 인기 저장소와 AI 스킬, Hugging Face의 인기 모델과 논문과 이슈를 매일 아침 8시에 한 장으로 내는 한국어 매거진.

## 매일 일어나는 일

1. 07:10 Claude 예약 작업이 시작되고 `run/start.txt`를 올려 수집을 깨운다. 07:30에는 예비 예약이 한 번 더 돈다. 원고가 있으면 아무것도 하지 않고 끝나고, 없으면 처음부터 만든다.
2. `collect` 워크플로가 GitHub, Hugging Face, Hacker News를 모아 `data/`와 `brief/`에 저장한다.
3. Claude가 `EDITOR.md`에 따라 `editions/<날짜>.json`을 쓰고, 검사를 통과하면 올린다.
4. `publish` 워크플로가 지면을 만들어 GitHub Pages에 올리고 08:00에 Discord와 메일로 알린다.
5. 07:50까지 원고가 없으면 숫자 위주의 간이호가 나간다. Claude 예약이 둘 다 빠진 날에는 Actions 예비 수집이 간이호를 내는데, 몇 시간 늦을 수 있다(2026-12-28에는 약 4시간 늦었다).

## 자주 쓰는 일

| 하고 싶은 일 | 방법 |
|---|---|
| 수집만 시험하기 | Actions > collect > Run workflow에서 시험에 체크한다. 아무것도 올리지 않는다 |
| 오늘 원고 다시 쓰기 | `editions/<날짜>.json`을 지우고 claude.ai/code/routines에서 작업을 실행한다 |
| 간이호 내기 | Actions > publish > Run workflow 에 날짜 입력 |
| 알림 켜고 끄기 | Settings > Secrets and variables > Actions > Variables에서 `NOTIFY`를 `on`으로 두면 켜지고, 지우면 꺼진다 |
| 시험 알림 보내기 | Actions > publish > Run workflow에서 시험에 체크한다 |
| 알림 시각 바꾸기 | `.github/workflows/publish.yml`의 `--at 08:00` |
| 글의 기준 바꾸기 | `EDITOR.md`, `profiles/` |
| 한 줄, 자세히, 특집을 가르는 기준 바꾸기 | `pipeline/collect.py`의 `write_as`. 글자 수는 `EDITOR.md`와 `pipeline/check.py`의 `SIZE`를 함께 고친다 |
| 모양 바꾸기 | `pipeline/style.css` (지난 호까지 한꺼번에 바뀐다) |
| 잠시 멈추기 | claude.ai/code/routines 에서 작업 두 개(07:10, 07:30)를 끄고, Actions에서 collect를 끈다 |

## 내 컴퓨터에서 확인하기

```bash
python3 pipeline/collect.py && python3 pipeline/render.py --simple $(date +%F) && python3 -m http.server -d site 8000
```

테스트: `python3 -m unittest tests.test_pipeline`

## 바탕이 된 것

- 수집의 Hacker News 부분과 편집 기준(점수표, 왜 지금, 커뮤니티 의견, 근거 규칙)은 [Horizon](https://github.com/Thysrael/Horizon)(MIT)을 쓰고 고쳐 만들었다.
- 제목 글꼴은 Hahmlet(SIL OFL, `assets/Hahmlet-OFL.txt`), 본문 글꼴은 Pretendard(SIL OFL)다.
