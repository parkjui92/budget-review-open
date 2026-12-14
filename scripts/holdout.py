"""Recount published adjudications and optionally re-extract local unredistributed volumes."""
import argparse
from collections import Counter
from pathlib import Path
from evidence import read, digest, extract
from independent import packet, DECISIONS
from policy_compare import summary, index, LABELS
from review import ROOT, NOTICE, read_csv

DATA = ROOT / "benchmark/holdout"


def verify(volume_dir=None, converter="kordoc"):
    samples = read_csv(DATA/"sample.csv")
    groups = {r["case"] for r in samples}
    collection = {r["case"]:r for r in read_csv(DATA/"collection.csv")}
    facts = read_csv(DATA/"facts.csv")
    rows = read_csv(DATA/"judgments.csv")
    marks = read_csv(DATA/"decisions.csv")
    if len(groups)!=len(samples) or groups!=set(collection) or groups!={r["case"] for r in facts}:
        raise ValueError("표본 불일치")
    if {r["source"] for r in read_csv(ROOT/"data/editions.csv")} & {r["volume"] for r in samples}:
        raise ValueError("기존 권 번호 중복")
    if {r["sha256"] for r in read_csv(ROOT/"data/editions.csv")} & {r["sha256"] for r in collection.values()}:
        raise ValueError("기존 판본과 중복")
    if {i.split(".")[0] for i in index(rows)}!=groups:
        raise ValueError("원문 요구 대조 누락")
    if len({m["number"] for m in marks})!=len(marks) or {m["number"].split(".")[0] for m in marks}!=groups:
        raise ValueError("독립 의견 판정 누락 또는 중복")
    for m in marks:
        if m["verdict"] not in DECISIONS or not m["reason"]:
            raise ValueError(m["number"])
    volumes = {}
    for s in samples:
        k = s["case"]
        rec = collection[k]
        case_facts = [f for f in facts if f["case"]==k]
        if len(case_facts)!=int(rec["facts"]) or len({f["ref"] for f in case_facts})!=len(case_facts):
            raise ValueError(k+" 근거 수")
        if sum(f["level"]=="base" for f in case_facts)!=1:
            raise ValueError(k+" 대표 행")
        if sum(int(rec[x]) for x in ("main","held","inline"))!=int(rec["raw"]):
            raise ValueError(k+" 표 개수")
        first, last = int(s["line"]), int(rec["end"])
        for r in rows:
            if r["issue"].startswith(k+"."):
                if not first<=int(r["line"])<=last or any(r[v] not in LABELS for v in ("base","full","reviewed")):
                    raise ValueError(r["issue"])
                if r["full"]!=r["reviewed"] and not any(
                    m["number"].startswith(k+".") and m["verdict"]=="보완" for m in marks):
                    raise ValueError("보완 결정이 없습니다")
        if not volume_dir:
            continue
        v = s["volume"]
        if v not in volumes:
            raw,text = read(Path(volume_dir)/(v+".hwp"),converter)
            volumes[v] = (digest(raw),text)
        hashed,text = volumes[v]
        if hashed!=rec["sha256"]:
            raise ValueError(v+" 원문 해시 불일치")
        section = extract(text,first,volume=v,page=int(s["page"]),subject=s["subject"],original=hashed)
        lines = text.splitlines()
        origins = [n+1 for n in range(first,last) for _ in range(
            lines[n].count("<table")+int(lines[n].startswith("|") and not lines[n-1].startswith("|")))]
        main = [int(b["id"][1:]) for b in section["blocks"] if "rows" in b]
        held = [b["line"] for b in section["excluded"] if b["kind"]=="table"]
        inline = [b["last"] for b in section["embedded"]]
        if (sorted(origins)!=sorted(main+held+inline) or section["source"]["last"]!=last
                or [len(main),len(held),len(inline)]!=[int(rec[x]) for x in ("main","held","inline")]):
            raise ValueError(k+" 변환 경계와 원문 표를 재확인하세요")
        packet(section,k,case_facts)
    return rows, collection, Counter(m["verdict"] for m in marks)


def totals(rows,collection,marks):
    runs = [(title,rows,v) for title,v in [("대표 표","base"),("세부 근거","full"),("독립 의견 반영","reviewed")]]
    return "\n".join(["> "+NOTICE,"",summary(runs),"",
                      " · ".join(f"{v} {marks[v]}" for v in DECISIONS),
                      " · ".join(f"{title} {sum(int(r[v]) for r in collection.values())}"
                                 for title,v in [("전체 표 블록","raw"),("본문","main"),("보류","held"),("각주","inline"),("사용 근거","facts")])])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hwp-dir",type=Path)
    parser.add_argument("--kordoc",default="kordoc")
    args=parser.parse_args()
    print(totals(*verify(args.hwp_dir,args.kordoc)))
    print("원본 2권 재추출 대조 완료" if args.hwp_dir else "저장된 판정표만 집계 · 원문 재추출 및 모델 실행 없음")
