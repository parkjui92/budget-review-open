"""Replay real tables and report outcomes separately from artificial mutations."""
from collections import Counter
from review import ROOT, NOTICE, FIELDS, catalog, check, read_csv

def evaluate():
    sources=catalog()
    lines=["# 실제 검토보고서 검산 결과","","> "+NOTICE,"",
           "출처는 [자료 목록](sources.md)에 정리했다. 쪽은 검토 항목의 시작 면이다. 금액 단위는 백만원이다.",
           "과기정통부 2행은 개발용이며 나머지 36행은 타 부처 적용 표본이다. 같은 발간물에서 뽑은 행으로 실무 전반의 정확도를 추정하지 않는다.",""]
    for stage,title in [("budget","2026년도 예산안"),("settlement","2025회계연도 결산")]:
        rows=read_csv(ROOT/"examples"/(stage+".csv"))
        summary=Counter()
        changed=held=0
        lines += ["## "+title,"",
                  "| 부처 | 출처·쪽 | 구분 | 산술 결과 | 재계산 | 확인 사항 |",
                  "|---|---|---|---|---|---|"]
        for row in rows:
            r=check(row,stage,sources)
            sample="개발" if row["ministry"]=="과학기술정보통신부" else "적용"
            summary[sample,r["status"]]+=1
            notes=" · ".join(r["discrepancies"]+r["unresolved"]) or "—"
            values=" · ".join(k+" "+v for k,v in r["derived"].items())
            lines.append(f"| {row['ministry']} | {row['source']} {row['page']}쪽 | {sample} | {r['status']} | {values} | {notes} |")
            if sample=="적용" and r["status"]=="산술 일치":
                col="proposal" if stage=="budget" else "spent"
                delta=str(int(row[col].replace(",",""))+17)
                changed += check(dict(row,**{col:delta}),stage,sources)["status"]=="재확인"
                held += check(dict(row,**{col:"-"}),stage,sources)["status"]=="보류"
        n=summary["적용","산술 일치"]
        lines+=["","타 부처 적용 표본 · "+" · ".join(f"{s} {summary['적용',s]}건" for s in ("산술 일치","재확인","보류")),"",
                f"산술 일치 행에만 별도 적용한 인공 시험에서 금액 17백만원 추가 시 {changed}/{n}건 재확인, 해당 값을 대시로 변경 시 {held}/{n}건 보류.",""]
        if not n or changed!=n or held!=n:
            raise ValueError("변형 시험 실패")
    lines+=["## 해석","",
            "- 통일부 예산안의 표시는 −24.2%다. 비교 기준액 1,756과 제안액 1,330으로 계산하면 −24.3%다. 원단위 및 반올림 규칙을 확인한다.",
            "- 기획재정부 결산 33쪽 검토 항목의 상위 사업 ‘국가경쟁력 강화 지원’은 현액 898에서 집행 536, 이월 215, 불용 97을 빼면 50이 남는다. 원문 지출 구분과 조정 내역 확인이 필요하다. 하위 사업의 현액 573과 구분한다.",
            "- 교육부·국방부·기후에너지환경부는 각 1백만원의 잔차가 있다. 원단위 자료를 대조해야 한다.",
            "- 과기정통부를 포함한 5개 결산 행은 일부 항목이 대시다. 집행률을 산출할 수 있어도 잔차는 확정하지 않는다.",
            "- 원본 검토보고서를 이용한 전사 검사는 scripts/check_originals.py가 담당한다. 표 일치와 정책 판단, 분류 정확도, 실제 부처의 위법 여부는 별도 문제다."]
    return "\n".join(lines)

if __name__=="__main__":
    print(evaluate())
