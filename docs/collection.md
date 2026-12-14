# 사업 세부 내역 수집과 독립 검토

> 이 공개판은 국회 의정연수원에서 실제 실시한 교육 및 당시 사용한 교육용 플러그인과 별도로 개발했습니다. 국회가 제작·인증·추천한 공식 도구가 아닙니다.

공개 국회 보고서의 보유 파일에서 사업별로 수집한다. Python 3.10 이상을 사용한다. Markdown과 UTF-8 텍스트는 표준 라이브러리로 처리하고 HWP·HWPX는 설치한 kordoc 실행 파일을 사용한다. 변환 파일은 임시 디렉터리에서 처리한다. 수집기가 네트워크로 전송하거나 모델을 호출하지 않는다.

## 1. 원문 위치 찾기

```bash
python3 scripts/evidence.py S24.hwp --list
python3 scripts/evidence.py S24.hwp --start 16529 --subject 글로벌창업허브구축 --volume S24 --page 626 > A11.json
python3 scripts/evidence.py S24.hwp --start 16529 --subject 글로벌창업허브구축 --volume S24 --page 626 --view md > A11.md
```

예시는 이번 검증 판본의 행이다. 변환기 버전과 파일에 따라 달라지므로 본문 제목을 먼저 맞춘다. kordoc이 경로에 없다면 `--kordoc /path/to/kordoc`을 추가한다. 행 번호는 1부터 시작한다. 자동 범위는 다음 동급 또는 상위 제목 직전까지다. 제목이 없는 텍스트는 `--stop`에 마지막 행을 지정한다. 인쇄 시작 쪽은 사용자가 목차에서 확인한 값이다.

- **blocks**는 일반 표와 본문의 근거 후보다. 병합된 표 머리글은 각 열로 펼친다. 대시와 공란을 보존한다. 금액 단위가 없는 표는 원문 확인이 필요하다.
- **progress**는 계획·착수·집행·종료·성과에 해당하는 표현과 날짜의 위치다. 표 안에서는 행 순번까지 기록한다. 원문 순서이며 시간 순서나 인과관계를 자동 확정하지 않는다. 최초 계획, 수정, 실제, 예정 여부를 구별한다.
- **embedded**는 본문에 삽입된 각주 표다. L3172T1은 변환본 3172행의 첫 번째 삽입 표다. 법령 인용과 의견이 있을 수 있어 별도 검수한다.
- **excluded**와 **warnings**는 보류한 후보와 표 경계 등의 확인 사항이다. 의견·연락처를 가리는 규칙은 완전하지 않다. 그림·스캔·비정형 표는 원문과 대조한다. 검수 전 결과를 공개하거나 통째로 모델에 넘기지 않는다.

## 2. 공개 사실만 추리기

선별한 행마다 case,ref,level,fact 열을 갖는 CSV를 만든다. [실제 요약 예](../benchmark/holdout/facts.csv)에서 A11을 확인할 수 있다. base는 대표 표, detail은 추가 근거다. fact에 단위, 날짜, 변경 전후, 집행 주체를 적고 검토자의 판단과 개인정보를 제외한다. 검증기는 행이 존재하는지 검사한다. 의미가 정확히 옮겨졌는지는 사람이 원문에서 확인한다.

```bash
python3 scripts/independent.py A11.json benchmark/holdout/facts.csv A11 > packet.json
```

## 3. 별개 세션에서 두 의견 작성

동일한 packet.json 내용만 각각 새 대화에 붙여 넣는다. 파일 접근과 검색을 끄고 초안이나 국회 의견이 없는 환경을 사용한다. 첫 대화에는 `/budget-review-open:report-writing`, 둘째에는 `/budget-review-open:omission-review`를 쓴다. 두 대화에 다음 출력 규격을 함께 준다.

```text
고지 뒤에 ## A11 제목을 쓰고 쟁점마다 한 줄씩 아래 형식으로 작성한다.
- L16577,L16572 | 문제와 근거 | 조치와 한계
근거가 전혀 없으면 제목 아래에 판단 유보만 쓴다.
```

각 결과를 draft.md와 independent.md로 보존한다. 별도 세션을 만들 수 없으면 동일 대화의 자기 검토로 기록한다. 스크립트는 두 결과가 같은지 확인할 수 있지만 실제 세션의 독립성을 증명하지는 못한다.

## 4. 두 결과를 대조한 뒤 반영

```bash
python3 scripts/independent.py A11.json benchmark/holdout/facts.csv A11 --draft draft.md --second independent.md > queue.json
python3 scripts/independent.py A11.json benchmark/holdout/facts.csv A11 --draft draft.md --second independent.md --decisions decisions.csv > reviewed.json
```

- review의 related는 인용 행이 겹친 초안 순번이다. new_refs는 새로 인용한 행이다. 같은 표에서도 다른 조치가 나올 수 있다. uncited는 두 검토에서 모두 쓰지 않은 승인 근거다.
- verify_numbers는 인용된 요약에서 찾을 수 없는 두 자리 이상 숫자와 같은 사업의 다른 후보 행이다. 계산값이나 단위 변환도 표시될 수 있다. 숫자가 같아도 연도·주체·분모가 다르면 틀릴 수 있다.
- [판정표 예시](../benchmark/holdout/decisions.csv)처럼 number,verdict,reason 세 열에 검토 순번, 보완·중복·유보·기각 중 하나, 근거를 쓴다. 보완일 때 reason에 검수한 보완 문장을 직접 쓴다. 미판정·중복 번호와 출처 없는 보완은 거부한다.
- original에 원래 쟁점을, supplements에 채택한 보완문과 근거를 따로 남긴다. 결과를 고정한 후에만 원문과 policy-compare로 대조한다. 동일 사례를 보고 지침을 수정했다면 이후 결과는 재시험으로 구분한다.
