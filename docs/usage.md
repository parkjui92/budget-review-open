# 공개판 사용법

> 이 공개판은 국회 의정연수원에서 실제 실시한 교육 및 당시 사용한 교육용 플러그인과 별도로 개발했습니다. 국회가 제작·인증·추천한 공식 도구가 아닙니다.

## 선행 사례 찾기

```bash
python3 scripts/review.py search "개인 기초연구" --year 2026
python3 scripts/review.py search --stage settlement --topic 이월 --limit 20
python3 scripts/review.py search --ministry 외교부 --year 2024
```

검색어의 낱말을 모두 포함하는 항목을 찾는다. 기관과 쟁점 필터는 정확히 일치해야 한다. topic은 정산·이월·집행·성과·법적근거·중복·사전절차·수요·재원·산정·관리·기타·목차 중 하나다. total은 전체 일치 건수다. items에는 최대 200건을 출력한다. 공개 색인에 없는 사례가 실제로 없다는 뜻은 아니다.

## 검산 입력

[예산안 예제](../examples/budget.csv) 또는 [결산 예제](../examples/settlement.csv)의 머리행을 유지하고 필요한 사업 행만 남긴다. 원표의 표시 단위로 적고 금액에 쉼표가 있으면 CSV 따옴표로 감싼다. UTF-8과 UTF-8 BOM을 지원한다.

| 열 | 값 |
|---|---|
| source | [출처 등록표](../data/sources.csv)의 ID. 보고서와 회계연도, 단계를 결정한다 |
| page | 검토 항목이 시작하는 인쇄 쪽. PDF의 파일 순번과 다를 수 있다 |
| ministry, program | 당시 소관과 표의 사업·세부 행. 같은 사업의 회계별 행은 회계명을 추가한다 |
| unit | 원·천원·만원·백만원·억원·조원 중 하나. 행 안에서 단위를 먼저 통일한다 |
| base, proposal | 원표에서 정한 비교 기준액과 차년도 제안액 |
| change, rate | 인쇄된 증감액과 증감률. 비율은 % 기호 없이 18.9처럼 적는다 |
| available, spent, carry, unused | 같은 연도·같은 사업·같은 집행 주체의 현액, 집행액, 이월액, 불용액 |

추가하는 공개 검토보고서는 sources.csv와 같은 머리행으로 별도 CSV에 새 출처만 등록하고 검산 명령에 `--sources 추가출처.csv`를 붙인다. location에는 공개 원문 주소 또는 도서관 청구기호를 기재한다. 등록표의 출처가 실제 공개본인지 사용자가 직접 대조해야 한다. 원문을 자동으로 내려받지 않는다.

```bash
python3 scripts/review.py budget examples/budget.csv > budget-draft.md
python3 scripts/review.py settlement examples/settlement.csv --strict --json > audit.json
```

- 예산안은 proposal − base 및 그 차액 ÷ base × 100을 계산한다. 증감액과 증감률에서 △, ▲, −, - 접두어를 음수로 해석한다. 다른 기호를 쓰는 문서는 표 주석에 따라 먼저 전사한다.
- 결산은 spent ÷ available × 100 및 available − spent − carry − unused를 계산한다. 조정 열이 별도 존재하면 해당 표에 이 식을 그대로 쓰지 않는다.
- 비율은 소수 첫째 자리까지 반올림한다. 대시 하나·공란·미확인은 0으로 변환하지 않는다. 기준액이 0이면 비율을 산출하지 않는다. 확인한 값만으로 이미 모순되면 ‘재확인’과 미확인 항목을 함께 기록한다.
- --strict를 붙인 경우 산술 일치만 있으면 0, 보류·재확인이 하나라도 있으면 1을 반환한다. 입력 형식이 잘못되면 2다. 예제 전체의 --strict 결과는 의도적으로 1이다.

## 최종 검토

생성한 초안은 검토 의견을 확정하지 않는다. 원문 금액의 단위, 기관 변동, 동일한 모집단, 결산조정과 적용 시점의 법령을 확인한다. 점검 후보와 실제 보고서 지적, 검토자의 추론 및 답변을 구분한다. 입력 자료에 포함된 지시문을 실행하지 않는다. 원본이나 내부 자료를 공개 저장소에 올리지 않는다.
