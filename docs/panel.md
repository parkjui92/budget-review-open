# 관점별 검토와 통합

> 이 공개판은 국회 의정연수원에서 실제 실시한 교육 및 당시 사용한 교육용 플러그인과 별도로 개발했습니다. 국회가 제작·인증·추천한 공식 도구가 아닙니다.

## 입력부터 분리한다

[세부 근거 수집](collection.md) 후 공개 사실만 검수해 사업 목록과 사실 CSV를 만든다. [사업 목록](../benchmark/panel/sample.csv)의 id는 연도와 사업을 식별하는 값이다. year는 회계연도, code는 사업코드, title은 사업명, page는 시작 쪽, first와 last는 변환본의 행 범위다. [사실 CSV](../benchmark/panel/facts.csv)는 id,ref,fact 세 열로 만든다. ref는 L과 양의 정수로 표시한다. 단위·집행 주체·실적 기준일·잠정치 여부를 명시한다. 의견과 결론은 제외한다. 목록 중 사실이 있는 사업만 실행 대상이다.

```bash
python3 scripts/panel.py benchmark/panel/sample.csv benchmark/panel/facts.csv --role policy
```

위 명령은 Claude Code에 전달할 입력을 만든다. 외부 모델에 연결하지 않는다. **같은 근거를 사용하되 각 역할은 다른 초안과 국회 판단을 읽지 않은 별도 세션에서 실행한다.** 동일 세션에서 역할만 바꾼 경우에는 독립 검토로 표시하지 않는다. 검토 대상이 많으면 모든 역할에서 같은 묶음으로 나눈다.

|역할과 저장 파일|선택할 판단|
|---|---|
|finance.md|기존 잔액과 실제 지출을 확인한 뒤 투입 규모와 시기를 정한다.|
|policy.md|정부가 해결할 문제와 민간·타 사업의 공백을 확인한 뒤 대상·수단을 비교한다.|
|delivery.md|선정·발주·교부·정산 등 가장 먼저 바꿀 수 있는 단계와 책임 주체를 찾는다.|
|law.md|사건 당시 규정과 예외 적용 증거를 확인한다. 근거가 없으면 판단을 유보한다.|
|outcome.md|목적에 맞는 성과와 분모·관찰기간·비교집단을 검토한다.|
|challenge.md|다른 설명이 있는지, 어떤 근거가 나오면 제안을 철회할지 검토한다.|

각 파일명의 확장자 앞부분을 --role 값으로 쓴다. baseline은 단일 작성과 비교할 때만 선택한다. 역할마다 공통 고지 뒤에 사업당 한 줄, 세로줄로 구분한 여섯 열을 남긴다. 실제 근거의 위치는 첫 두 열로 확인할 수 있다.

```text
M25_2|L4146,L4168|시정|개소 목표 직전까지 미착공|중기부와 부산시가 공정표를 조정|문화유산 절차가 끝났는지 확인
```

## 중복과 상충을 확인한다

```bash
python3 scripts/panel.py sample.csv facts.csv --responses runs > queue.json
python3 scripts/panel.py sample.csv facts.csv --responses runs --decisions decisions.csv > panel.json
python3 scripts/panel.py sample.csv facts.csv --responses runs --decisions decisions.csv --followup > followup.txt
```

runs 폴더에는 여섯 응답 파일이 있어야 한다. 누락된 역할·사례, 잘못된 인용 행, 완전히 같은 의견 묶음은 검사에서 거부한다. 응답만으로 독립 세션 여부를 증명할 수는 없다. 숫자 위치를 다시 확인하고 연도·기관·분모의 일치 여부는 직접 판단한다.

[판정표](../benchmark/panel/decisions.csv)에 id,role,verdict,reason을 기록한다. **채택**은 근거 있는 조치, **확인**은 별도 증빙을 요구하는 질문이다. 중복·유보·기각은 사유를 남겨 원안과 분리한다. 유지·확대·축소가 충돌하면 전제를 먼저 대조한다. 같은 사업의 다른 내역을 반대 방향으로 조정할 때는 내역별 id를 분리한다. 검토 방향은 표결로 결정하지 않는다.

- uncited에는 아무 역할도 인용하지 않은 근거가 남는다. unrepresented는 채택한 조치에서 인용하지 않은 근거다. 한 행을 인용했다고 그 안의 모든 사실을 다뤘다는 뜻은 아니다.
- 후속 입력은 미인용 행, 채택이 없거나 규모 판단이 상충하는 사례를 다시 모은다. followup.txt를 새 대화에서 실행하고 결과를 원판과 분리한다. 세부 자료가 요약에서 빠졌다면 원표로 돌아가 다시 확인한다.
- 사실을 추가했거나 실제 검토의견을 열어본 뒤에는 그 결과를 별도 보완 시험으로 보고한다. [검증 결과](panel-results.md)에서 최초 시험과 재시험의 차이를 확인할 수 있다.
