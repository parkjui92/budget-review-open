# 예결산 검토 공개판 · budget-review-open

> **이 공개판은 국회 의정연수원에서 실제 실시한 교육 및 당시 사용한 교육용 플러그인과 별도로 개발했습니다. 국회가 제작·인증·추천한 공식 도구가 아닙니다.**
>
> 교육 당시의 강의안·실습·교재·플러그인을 재현하거나 배포하지 않습니다. 이 저장소는 박주이의 독립 연구 프로젝트입니다.

국회 예산안과 결산 검토보고서에서 **검토 근거를 찾고, 표의 숫자를 다시 계산하고, 추가 확인이 필요한 쟁점을 정리**하는 Claude Code 플러그인입니다. Python 3.10 이상에서는 가입이나 API 키 없이 검색과 검산을 실행할 수 있습니다.

[3개년 사업 추적](docs/year-trace.md) · [여섯 관점으로 검토하기](docs/panel.md) · [상임위 보고서 비교 결과](docs/panel-results.md) · [기존 결산 보고서 2권 재검증](docs/holdout.md) · [수집과 독립 검토](docs/collection.md) · [기존 검증](docs/judgment-results.md) · [실제 R&D 검토 사례](docs/field-notes.md) · [부처별 검증 결과](docs/results.md) · [입력 방법](docs/usage.md) · [원문 찾기](docs/sources.md) · [배포본](https://github.com/parkjui92/budget-review-open/releases)

**설치 없이 보기**　[오프라인 검색·검산 화면 내려받기](https://github.com/parkjui92/budget-review-open/releases/download/v0.5.0/budget-review-open-cases.html) · [플러그인 ZIP](https://github.com/parkjui92/budget-review-open/releases/download/v0.5.0/budget-review-open-v0.5.0.zip)

HTML 파일을 내려받아 브라우저에서 열면 외부 서버에 연결하지 않고 검색할 수 있습니다. 직접 생성하려면 저장소에서 `python3 scripts/explorer.py > cases.html`을 실행합니다.

## 어떤 질문에 답할 수 있나요?

| 검토 질문 | 먼저 확인할 자료 |
|---|---|
| 개인기초연구의 예산안이 18.9% 늘어나는 근거는 무엇인가? | 2026년도 예산안 검토보고 부처별 Ⅱ 314쪽부터. 전년 본예산과 증감액, 과제 선정 일정 |
| 연구비 관리사업의 집행률이 100%면 정산금도 모두 회수됐는가? | 2025회계연도 결산 검토보고 부처별 Ⅱ 416쪽부터. 집행표와 과제 종료 후 회수 내역을 따로 검토 |
| 결산표의 현액과 집행·이월·불용 합계가 다르면 어떻게 판단하는가? | [잔차가 남은 실제 사례](docs/results.md)에서 표의 범위·주석·단위 확인 |

## 설치

Claude Code에서 두 명령을 차례로 실행합니다.

```text
/plugin marketplace add parkjui92/budget-review-open
/plugin install budget-review-open@budget-review-open
```

설치한 뒤 다음과 같이 요청합니다.

```text
/budget-review-open:evidence-collect 공개 결산 검토보고서에서 해당 사업의 세부 내역과 집행 경과를 근거 행별로 정리해 줘.
/budget-review-open:omission-review 새 세션에서 초안 없이 제공한 사실 묶음만 보고 놓치기 쉬운 쟁점을 독립적으로 작성해 줘.
/budget-review-open:policy-compare 기존 초안과 공개된 국회 검토보고서 본문을 대조해 누락한 조치와 근거가 약한 판단을 구분하고 수정안을 따로 작성해 줘.
/budget-review-open:precedent-search 과기정통부 개인기초연구의 선행 검토 쪽을 찾아 줘.
/budget-review-open:budget-review 예제에서 개인기초연구만 보고 전년 기준액과 증감률을 검산해 줘.
/budget-review-open:settlement-review 2025년 결산 예제에서 잔차가 남은 표와 대시가 있는 표를 나눠 줘.
```

검산, 법적 근거, 성과지표, 초안 작성 전용 스킬도 포함합니다. [스킬 12개](skills)와 [검토 역할 6개](agents)를 필요에 따라 사용합니다. 각 역할은 원문을 읽고 의견을 반환하며 파일 변경이나 외부 발송을 하지 않습니다.

## 터미널에서 바로 실행

```bash
git clone https://github.com/parkjui92/budget-review-open.git
cd budget-review-open
python3 scripts/review.py search 개인기초연구 --ministry 과학기술정보통신부
python3 scripts/review.py budget examples/budget.csv
python3 scripts/review.py settlement examples/settlement.csv --json
python3 scripts/year_trace.py
python3 scripts/verify_panel.py
python3 scripts/policy_compare.py
python3 scripts/holdout.py
python3 -m unittest discover -s tests
```

## 같은 지적이 다음 해에도 반복됐나요?

중소벤처기업부 소관 결산 검토보고서 3개년에서 8개 사업을 연결했습니다. 인접 연도 16쌍 중 9쌍에서 반복 후보를 확인했습니다. 예비공모제 도입 이후에도 실집행 문제가 남은 소공인 복합지원센터 사례, 두 판본의 금액이 달랐던 사업, 추가 4쌍에서 처음 놓친 지적은 [검증 기록](docs/year-trace.md)에 공개합니다.

```text
/budget-review-open:year-trace 소공인특화지원의 3개년 지적과 실제 조치, 남은 근거를 대조해 줘.
```

## 여섯 관점 검토

재정·정책·사업관리·법령·성과·반론을 별도 세션에서 검토한 뒤 근거 행과 조치의 상충 여부를 대조합니다. 2025회계연도 중소벤처기업부 결산 8개 사업의 요구 20개 중 단일 초안에서는 6개 일치·5개 부분 일치, 여섯 관점 검토에서는 7개 일치·10개 부분 일치였습니다. [한계와 보완 결과](docs/panel-results.md)를 함께 보세요.

## 새 보고서에서 확인한 효과와 한계

2023·2024회계연도 결산 검토보고서에서 처음 시험한 12개 사업의 국회 요구 29개를 비교했습니다. 대표 표만 쓴 초안은 7개를 일부 포착했습니다. 세부 근거를 추가하자 9개 일치와 14개 부분 일치로 늘었습니다. 별도 세션의 독립 의견을 반영한 뒤에는 10개 일치, 13개 부분 일치, 6개 누락이었습니다. [사례별 보완안과 후속 시험](docs/holdout.md)을 함께 확인하세요.

수집은 보유한 공개 보고서 파일에서 실행합니다. HWP·HWPX는 kordoc이 필요합니다. [검토 절차](docs/collection.md)에 따라 수집 후보를 확인한 다음 초안 작성과 독립 검토를 서로 다른 세션에서 진행합니다.

## 기존 18건의 정책 판단 비교

국회 예결위 검토보고서에서 18개 사업을 골라 원문 의견을 가리고 실제 초안을 작성했습니다. 지침을 고치는 데 쓴 6건을 제외하면 12건에서 대조한 정책 쟁점은 20개입니다. 최초 공개판은 7개, 1차 개선판은 8개에서 문제와 조치 방향이 함께 맞았습니다. 두 판 모두 7개를 놓쳤습니다. 같은 사례로 지침을 더 고쳐 재시험하니 10개가 일치했고, 일부 사례에 사실을 추가했을 때는 12개가 일치했습니다. 이 수치를 새 사례의 정확도로 볼 수 없습니다. [배포 지침 재시험과 사례별 수정안](docs/judgment-results.md)에서 남은 한계를 확인하세요.

검토 초안은 사람이 원문과 대조해야 합니다. [대조 스킬](skills/policy-compare/SKILL.md)은 쟁점별 판정 근거와 별도 보완안을 작성합니다. 집계 명령은 판정표를 검사하고 합계를 냅니다.

## 검증 범위

- 예산안 5권과 결산 5권에서 목차와 본문 제목을 대조한 **1,003건**, 별도 상임위 공개 목차 **13건**을 검색할 수 있습니다. 2022~2026년을 포함하며 연도별 수록 범위가 다릅니다.
- 검토보고서에 수록된 19개 부의 예산안과 결산에서 각각 한 행씩 총 38행을 검산했습니다. **28행 산술 일치, 5행 재확인, 5행 보류**입니다. 당시 기획재정부 표기를 보존했습니다. [부처별 질문](data/ministry.csv)은 현행 19개 행정각부와 기획예산처, 과거 기획재정부를 구분합니다.
- 실제 자료의 이상 탐지율, 자동 집필 정확도, 집행의 적법성을 인증하는 시험은 아닙니다. 인공 변형 시험은 [결과표](docs/results.md)에 따로 적었습니다.
- [공개판 검증 설계](docs/protocol.md)에 따라 원문과 교육자료는 배포 파일에서 제외했습니다. 입력은 공개 법령과 국회 검토보고서에 한정합니다.

## 이용조건

직접 작성한 코드와 설명에 [MIT](LICENSE)를 적용합니다. 법령, 국회 검토보고서와 제3자 자료의 권리 및 이용조건은 원출처에 따릅니다. 보고서 전문과 원래의 표·그림은 포함하지 않습니다. [오류 신고](https://github.com/parkjui92/budget-review-open/issues) 시에는 공개된 보고서의 연도·권·인쇄 쪽과 오류만 알려 주세요.
