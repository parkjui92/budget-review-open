"""Replay annotations without any model, using stored release inputs."""
import argparse
from collections import Counter
from pathlib import Path
from panel import inputs, prompt, ROLES, load_decisions
from year_trace import topics, DATA, run, extract_batch, FINANCE
from policy_compare import summary, index, LABELS
from review import read_csv, ROOT, NOTICE
from evidence import digest


def verify(folder=DATA):
    cases=inputs(folder/"sample.csv",folder/"facts.csv")
    sample={r["id"]:r for r in read_csv(folder/"sample.csv")}
    sources=read_csv(folder/"sources.csv")
    previous={r["sha256"] for sub in ["data/editions.csv","benchmark/holdout/collection.csv"]
              for r in read_csv(ROOT/sub)}
    hashes={r["sha256"] for r in sources}
    if len(hashes)!=len(sources) or hashes & previous:
        raise ValueError("이전 검증 판본과 중복")
    runs=read_csv(folder/"runs.csv")
    if {r["role"] for r in runs}!={*ROLES,"baseline"} or len(runs)!=7:
        raise ValueError("실행 수 확인")
    for r in runs:
        if digest(prompt(cases,r["role"]).encode())!=r["input"]:
            raise ValueError("검증용 입력 변경")
    marks=load_decisions(folder/"decisions.csv")
    if set(marks)!={(k,role) for k in cases for role in ROLES}:
        raise ValueError("의견 판정 확인")
    scores=read_csv(folder/"score.csv")
    if {k.split(".")[0] for k in index(scores)}!=set(cases):
        raise ValueError("검증 사례 누락")
    for r in scores:
        c=cases[r["issue"].split(".")[0]]
        if not int(c["first"])<=int(r["line"])<=int(c["last"]):
            raise ValueError("원문 범위 확인")
        if any(r[tag] not in LABELS for tag in ("baseline","raw","selected")):
            raise ValueError("비교 기준 확인")
    result=run(folder)
    by_pair={(p["earlier"],p["later"]):p for p in result["pairs"]}
    gold=read_csv(folder/"expected.csv")
    if len(gold)!=len(by_pair) or {(r["earlier"],r["later"]) for r in gold}!=set(by_pair):
        raise ValueError("비교 연도쌍 누락·중복")
    confusion=Counter()
    for r in gold:
        p=by_pair[r["earlier"],r["later"]]
        if p["gap"]!=1 or r["recurs"] not in {"0","1"} or p["status"]=="자료 부족":
            raise ValueError("인접 연도 기준표 확인")
        match=bool(p["repeated"])
        truth=r["recurs"]=="1"
        confusion[("T" if match==truth else "F")+("P" if match else "N")]+=1
    if set(result["amounts"])!=set(sample):
        raise ValueError("금액 행 누락")
    return scores,confusion,result


def report():
    scores,confusion,result=verify()
    lines=["> "+NOTICE,"",summary([(label,scores,tag) for label,tag in
        [("단일","baseline"),("6개 관점","raw"),("검수 후","selected")]]),"",
        "반복 후보와 수동 기준 대조 · "+" · ".join(f"{k} {confusion[k]}" for k in ("TP","FP","FN","TN"))]
    for p in result["pairs"]:
        lines.append(f'- {p["earlier"]} → {p["later"]} · {p["status"]}')
    for r in read_csv(DATA/"extra.csv"):
        matched=bool(topics(r["summary1"]) & topics(r["summary2"]))
        lines.append(f'- 추가 확인 {r["code"]} · 후보 {int(matched)} · 기준 {r["recurs"]}')
    return "\n".join(lines)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--hwp-dir",type=Path)
    parser.add_argument("--kordoc",default="kordoc")
    args=parser.parse_args()
    if args.hwp_dir:
        if extract_batch(DATA,args.hwp_dir,args.kordoc)!=read_csv(DATA/"finance.csv",FINANCE):
            raise ValueError("원본의 총괄 금액과 다릅니다")
        print("HWP와 변환본 지문 및 결산표 24개 행 재추출 일치")
    print(report())
    print("저장된 정책 판정 재집계 · 모델 호출 없음")
