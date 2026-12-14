"""Build a facts-only packet and reconcile two independently written reviews."""
import argparse
import csv
import json
from pathlib import Path
import re
from evidence import digest, PRIVATE
from review import NOTICE, read_csv

DECISIONS = ("보완", "중복", "기각", "유보")
KEY = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
REF = re.compile(r"L[1-9]\d*(?:T[1-9]\d*)?")


def packet(section, case, facts):
    if not KEY.fullmatch(case):
        raise ValueError("사례 번호 오류")
    src = section["source"]
    valid = {b["id"]: b for b in section["blocks"] + section.get("embedded", [])}
    chosen = {}
    for row in facts:
        if row["case"] != case:
            continue
        ref, fact = row["ref"], row["fact"].strip()
        if not REF.fullmatch(ref) or ref not in valid or ref in chosen:
            raise ValueError(f"{case} · 근거 행 누락·중복 또는 보류 {ref}")
        if not fact or PRIVATE.search(fact) or "\n" in fact:
            raise ValueError(f"{case} · 사실 요약 확인 {ref}")
        chosen[ref] = fact
    if not chosen:
        raise ValueError(f"{case} · 확인한 근거가 없습니다")
    return dict(case=case, volume=src["volume"], page=src["page"], subject=src["subject"],
                sha256=src["sha256"], text_sha256=src["text_sha256"], facts=chosen)


def parse(text, case, valid):
    active = False
    seen = False
    points = []
    for line in text.splitlines():
        line = line.strip().replace("**","")
        if line.startswith("## "):
            active = line[3:].strip() == case
            if active and seen:
                raise ValueError(f"{case} 중복 제목")
            seen |= active
        elif active and line:
            if line in ("판단 유보", "- 판단 유보") and not points:
                points.append(dict(refs=[], issue="판단 유보", action="자료 추가 확인"))
                continue
            fields = [v.strip() for v in line.removeprefix("- ").split("|")]
            if not line.startswith("- ") or len(fields) != 3 or not all(fields):
                raise ValueError(f"{case} 의견 형식 확인 · {line[:25]}")
            refs = [v.strip() for v in fields[0].split(",")]
            if set(refs)-valid or len(set(refs)) != len(refs):
                raise ValueError(f"{case} 근거 확인 · {refs}")
            inline = re.findall(r"(?<![A-Za-z0-9])L[0-9]+(?:T[0-9]+)?", " ".join(fields[1:]))
            if set(inline)-valid:
                raise ValueError(f"{case} 본문 근거 확인 · {inline}")
            refs = list(dict.fromkeys(refs+inline))
            points.append(dict(refs=refs,issue=fields[1],action=fields[2]))
    if not points or (len(points)>1 and not points[0]["refs"]):
        raise ValueError(f"{case} 의견 누락 또는 유보 상태 충돌")
    return points


def number_checks(point, facts):
    """Show exact numeric tokens that need a source or independent recalculation."""
    def numbers(s):
        s = re.sub(r"L\d+(?:T\d+)?", "", s)
        return set(re.findall(r"(?<!\d)\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)))
    values = numbers(point["issue"]+" "+point["action"])
    cited = set()
    for ref in point["refs"]:
        cited.update(numbers(facts[ref]))
    return {v:[k for k,s in facts.items() if v in numbers(s)] for v in sorted(values-cited)
            if len(v)>1}


def reconcile(pack, draft, second, decisions=None):
    case, valid = pack["case"], set(pack["facts"])
    first = parse(draft,case,valid)
    other = parse(second,case,valid)
    if first == other:
        raise ValueError("두 의견이 완전히 동일합니다. 별도 작성 여부를 확인하세요")
    for point in first+other:
        point["verify_numbers"] = number_checks(point, pack["facts"])
    used = {ref for p in first for ref in p["refs"]}
    cited = used.copy()
    additions = []
    supplements = []
    queue = []
    for n, point in enumerate(other,1):
        refs = set(point["refs"])
        cited |= refs
        key = f"{case}.{n}"
        item = dict(number=key, **point, new_refs=sorted(refs-used),
                    related=[i for i,p in enumerate(first,1) if refs.intersection(p["refs"])])
        if decisions is not None:
            if key not in decisions:
                raise ValueError(f"판정이 없습니다 · {key}")
            verdict, reason = decisions[key]
            if verdict not in DECISIONS or not reason.strip():
                raise ValueError(f"판정과 사유 확인 · {key}")
            item.update(verdict=verdict,reason=reason)
            if verdict=="보완":
                if not refs:
                    raise ValueError("근거 없는 의견은 보완으로 채택할 수 없습니다")
                additions.append(key)
                supplements.append(dict(number=key,refs=point["refs"],text=reason))
        queue.append(item)
    if decisions is not None and set(decisions)!={p["number"] for p in queue}:
        raise ValueError("판정 대상이 다릅니다")
    return dict(notice=NOTICE,case=case,source=pack,original=first,review=queue,
                uncited=sorted(valid-cited), accepted=additions, supplements=supplements,
                inputs={name:digest(value.encode()) for name,value in
                        [("draft",draft),("second",second),
                         ("packet",json.dumps(pack,sort_keys=True,ensure_ascii=False))]})


def decisions_for(path,case):
    out = {}
    for r in read_csv(path, ["number","verdict","reason"]):
        key = r["number"]
        if key.startswith(case+"."):
            if key in out:
                raise ValueError(f"중복 판정 · {key}")
            out[key] = (r["verdict"],r["reason"])
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("section",type=Path)
    parser.add_argument("facts",type=Path)
    parser.add_argument("case")
    for key in ("draft","second","decisions"):
        parser.add_argument("--"+key,type=Path)
    args=parser.parse_args()
    try:
        pack=packet(json.loads(args.section.read_text(encoding="utf8")),args.case,
                    read_csv(args.facts))
        if bool(args.draft)!=bool(args.second) or args.decisions and not args.draft:
            parser.error("두 검토 파일을 함께 지정하세요")
        if args.draft:
            pack=reconcile(pack,args.draft.read_text(encoding="utf8"),
                           args.second.read_text(encoding="utf8"),
                           decisions_for(args.decisions,args.case) if args.decisions else None)
        print(json.dumps(pack,ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError,TypeError,csv.Error) as exc:
        parser.error(str(exc))


if __name__=="__main__":
    main()
