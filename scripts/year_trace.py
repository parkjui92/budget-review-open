"""Conservative committee report year links. All processing stays local."""
import argparse
import csv
from decimal import Decimal
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata

from review import ROOT, NOTICE, read_csv
from panel import COLUMNS
from evidence import digest, read, table

DATA = ROOT/"benchmark/panel"
TOPICS = {
    "운영사 발굴·투자 실적": r"운영사.*(?:발굴|추천).*투자",
    "시설 일정": r"(건립|준공|착공|공사).{0,10}(지연|지체)",
    "지방비 선집행": r"(자기부담금|지방비).{0,5}우선",
    "펀드 투자 진도": r"미투자잔액|투자집행지연",
    "보증부실": r"(만기연장|상환유예).*(부실|사고율)",
    "투자심사 위험": r"투자대상선정.*위험관리",
    "집행 지연·이월": r"실집행지연|사업지연|보조금이월|재이월",
    "정산 기한": r"정산.*(지연|적시|기한)",
    "수요 추계": r"수요(추계|예측|산정)",
    "수입 추계": r"수입(?:액|계획)?(?:추계|전망|예측|추정)",
    "보증사고율 추계": r"사고율(?:을|의)?(?:재)?(?:추정|예측|산정|추계)",
    "목표 미달": r"(성과|실적).*목표미달",
    "성과 측정": r"성과지표|사후(효과|평가)",
}
STATUSES = {"계획","시행","결과미흡","결과확인","취소"}
FINANCE = "id line label initial available spent actual following".split()


def norm(text):
    return re.sub(r"[\s·ㆍ‧․]+","",unicodedata.normalize("NFKC",text)).lower()


def topics(text):
    return {k for k,rule in TOPICS.items() if re.search(rule,norm(text))}


def num(s):
    if s in ("","-","–"):
        return None
    if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?",s):
        raise ValueError(f"숫자 확인 · {s}")
    return Decimal(s.replace(",",""))


def series(rows):
    by_id={}
    seen=set()
    for row in rows:
        k=row["id"]
        key=(row["year"],row["code"])
        if (k in by_id or key in seen or not all(row.values()) or not norm(row["title"])
                or not re.fullmatch(r"20\d\d",row["year"]) or not 0<int(row["first"])<=int(row["last"])):
            raise ValueError(f"같은 소관·회계 범위의 사업번호와 연도 확인 · {k}")
        seen.add(key)
        by_id[k]=row
    return by_id


def locate(rows, cases):
    for r in rows:
        k=r["id"]
        if k not in cases or not int(cases[k]["first"])<=int(r["line"])<=int(cases[k]["last"]):
            raise ValueError(f"근거 위치 확인 · {k}")
        if not all(v.strip() for v in r.values()):
            raise ValueError(f"빠진 값 · {k}")
        yield r


def money(rows,cases):
    out={}
    for r in locate(rows,cases):
        k=r["id"]
        if k in out:
            raise ValueError("중복 금액 행")
        vals={c:num(r[c]) for c in FINANCE[3:]}
        out[k]=dict(vals,line=r["line"],label=r["label"])
    return out


def change(a,b):
    if a is None or b is None:
        return None
    return b-a


def track(cases,issues,amounts,actions=(),links=(),metrics=()):
    records=defaultdict(list)
    for r in locate(issues,cases):
        records[r["id"]].append(r)
    updates=defaultdict(list)
    for r in locate(actions,cases):
        if r["status"] not in STATUSES:
            raise ValueError("이행 상태 확인")
        updates[r["id"]].append(r)
    performance=defaultdict(dict)
    for row in locate(metrics,cases):
        k=row["id"]
        ident=tuple(row[v] for v in ("metric","scope","unit","basis","direction"))
        if ident in performance[k] or row["direction"] not in ("상향","하향"):
            raise ValueError("성과지표 중복 또는 방향 확인")
        performance[k][ident]=dict(value=num(row["value"]),line=row["line"])
    parent={k:k for k in cases}
    def root(k):
        while parent[k]!=k:
            k=parent[k]
        return k
    approved={}
    for row in links:
        a,b=row["earlier"],row["later"]
        if (a not in cases or b not in cases or cases[a]["year"]>=cases[b]["year"]
                or not row["reason"] or (a,b) in approved):
            raise ValueError("연결 근거와 방향 확인")
        approved[a,b]=row["reason"]
    same=defaultdict(list)
    for k,c in cases.items():
        same[c["code"]].append(k)
    pending=[]
    for keys in same.values():
        keys.sort(key=lambda k:cases[k]["year"])
        for a,b in zip(keys,keys[1:]):
            if norm(cases[a]["title"])==norm(cases[b]["title"]):
                parent[root(b)]=root(a)
            elif (a,b) not in approved:
                pending.append((a,b,"동일 코드·명칭 변경"))
    for a,b in approved:
        parent[root(b)]=root(a)
    groups=defaultdict(list)
    for k in cases:
        groups[root(k)].append(k)
    for a in cases:
        for b in cases:
            if (int(cases[b]["year"])==int(cases[a]["year"])+1 and root(a)!=root(b)
                    and norm(cases[a]["title"])==norm(cases[b]["title"])):
                pending.append((a,b,"동일 명칭·코드 변경"))
    pairs=[]
    for keys in groups.values():
        keys.sort(key=lambda k:cases[k]["year"])
        if len({cases[k]["year"] for k in keys})!=len(keys):
            raise ValueError("같은 연도 복수 사업이 묶였습니다. 분할·통합은 별도 대조하세요")
        for a,b in zip(keys,keys[1:]):
            gap=int(cases[b]["year"])-int(cases[a]["year"])
            repeated=[]
            related=[]
            for x in records[a]:
                for y in records[b]:
                    common=topics(x["issue"]) & topics(y["issue"])
                    if not common and norm(x["issue"])==norm(y["issue"]):
                        common={"동일 요구"}
                    if not common:
                        continue
                    target=repeated if norm(x["scope"])==norm(y["scope"]) else related
                    target.append(dict(topics=sorted(common),earlier=x,later=y))
            if not records[a] or not records[b]:
                state="자료 부족"
            elif repeated:
                state="연속 후보" if gap==1 else "비연속 재등장 후보"
            else:
                state="다른 대상의 유사 쟁점" if related else "반복 미확인"
            flags=[]
            if any(not topics(x["issue"]) for x in records[a]+records[b]):
                flags.append("분류되지 않은 원문 요구 있음 · 직접 대조")
            amounts_diff={}
            if a in amounts and b in amounts:
                x,y=amounts[a],amounts[b]
                amounts_diff["initial_change"]=change(x["initial"],y["initial"])
                amounts_diff["spent_change"]=change(x["spent"],y["spent"])
                amounts_diff["actual_change"]=change(x["actual"],y["actual"])
                if gap==1:
                    diff=change(x["following"],y["initial"])
                    amounts_diff["next_year_gap"]=diff
                    if diff:
                        flags.append("전년 보고의 차년도액과 당해 당초액 대조")
                if any(norm(amounts[i]["label"])!=norm(cases[i]["title"]) for i in (a,b)):
                    flags.append("표 제목과 사업명 대조")
                if (a,b) in approved:
                    flags.append("연결 승인과 금액 범위 동일성은 별개")
            else:
                flags.append("금액 자료 없음")
            comparisons=[]
            for ident,obs in performance[b].items():
                if ident not in performance[a]:
                    flags.append(ident[0]+" · 이전 연도 동일 범위·단위·기준 확인")
                    continue
                prior=performance[a][ident]
                delta=change(prior["value"],obs["value"])
                weaker=delta is not None and (delta<0 if ident[-1]=="상향" else delta>0)
                grew=(amounts_diff.get("initial_change") or 0)>0
                comparisons.append(dict(metric=ident[0],scope=ident[1],unit=ident[2],basis=ident[3],
                                        previous=prior,current=obs,delta=delta,weakening=weaker))
                if grew and weaker:
                    flags.append(ident[0]+" · 당초액 증가와 지표 악화 동시 관찰. 원인·범위 별도 확인")
            follow=[]
            for action in updates[a]:
                if action["status"]!="계획":
                    continue
                evidence=[v for v in updates[b] if norm(action["scope"])==norm(v["scope"])]
                follow.append(dict(plan=action,evidence=evidence,assessment="이행 미확인" if not evidence else ("계획 재기재 · 완료 미확인" if all(v["status"]=="계획" for v in evidence) else "후속 증거 대조 필요")))
            pairs.append(dict(earlier=a,later=b,gap=gap,link=approved.get((a,b),"코드·명칭 일치"),
                              status=state,repeated=repeated,related=related,changes=amounts_diff,
                              warnings=flags,actions=updates[b],follow=follow,metrics=comparisons))
    return dict(notice=NOTICE,pending=pending,pairs=pairs,years=cases,issues=dict(records),
                actions=dict(updates),amounts=amounts)


def run(folder):
    cases=series(read_csv(folder/"sample.csv",COLUMNS))
    def optional(name,cols):
        path=folder/(name+".csv")
        return read_csv(path,cols.split()) if path.exists() else []
    values=money(read_csv(folder/"finance.csv",FINANCE),cases) if (folder/"finance.csv").exists() else {}
    return track(cases,read_csv(folder/"issues.csv","id line scope issue".split()),values,
                 optional("actions","id line scope status evidence"),optional("links","earlier later reason"),
                 optional("metrics","id line metric scope unit basis direction value"))


def render(result):
    lines=["# 사업별 연도 대조","","> "+NOTICE,"","금액 단위는 백만원이다. 미확인은 이행 완료로 해석하지 않는다.",""]
    for a,b,note in result["pending"]:
        lines.append(f"- 연결 보류 · {a} → {b} · {note}")
    paired={p[k] for p in result["pairs"] for k in ("earlier","later")}
    for k,row in result["years"].items():
        if k not in paired:
            lines.append(f"- 비교 연도 미연결 · {k} {row['title']}")
    for pair in result["pairs"]:
        a,b=pair["earlier"],pair["later"]
        x,y=(result["years"][k] for k in (a,b))
        lines.extend(["",f"## {x['year']}년 {x['title']} → {y['year']}년 {y['title']}","",
                      f"{pair['status']} · {pair['link']} · 시작 쪽 {x['page']} → {y['page']}",""])
        for k in (a,b):
            for r in result["issues"].get(k,[]):
                lines.append(f"- {k} L{r['line']} · {r['scope']} · {r['issue']}")
        for key,label in (("initial_change","당초액 증감"),("spent_change","집행액 증감"),
                          ("actual_change","실집행액 증감"),("next_year_gap","차년도액 대조 차이")):
            v=pair["changes"].get(key)
            if v is not None:
                lines.append(f"- {label} {v:+,}")
        for topic in pair["repeated"]:
            lines.append("- 반복 후보 근거 · "+topic["earlier"]["scope"]+" · "+", ".join(topic["topics"]))
        for m in pair["metrics"]:
            lines.append(f"- {m['metric']} · {m['previous']['value']} → {m['current']['value']} {m['unit']} ({m['basis']})")
        for item in pair["follow"]:
            lines.append(f"- 이전 계획 {item['plan']['evidence']} · {item['assessment']}")
        for item in pair["actions"]:
            lines.append(f"- 조치 {item['status']} · {item['scope']} L{item['line']} · {item['evidence']}")
        if not pair["actions"]:
            lines.append("- 후속 조치 · 확인 자료 없음")
        lines.extend("- 재확인 · "+note for note in pair["warnings"])
    return "\n".join(lines)


def extract_amounts(text,case,raw_cells=None):
    lines=text.splitlines()
    start=int(case["first"])-1
    end=int(case["last"])
    if end>len(lines) or case["code"] not in lines[start] or norm(case["title"]) not in norm(lines[start]):
        raise ValueError("사업 제목과 코드 확인")
    first=next((i for i in range(start+1,end) if lines[i].startswith("<table")),None)
    if first is None or not any("백만원" in l for l in lines[start:first]):
        raise ValueError("백만원 단위 결산표 확인")
    last=next((i for i in range(first,end) if "</table>" in lines[i]),None)
    if last is None:
        raise ValueError("표 경계 확인")
    grid=table(lines[first:last+1])
    if len(grid)<4 or len(set(map(len,grid[:4])))!=1:
        raise ValueError("표 구조 확인")
    years,sub,headers,values=grid[:4]
    def find(cols,candidates):
        return next((j for j,v in enumerate(cols) if norm(v) in candidates),-1)
    initial=find(headers,("당초","본예산"))
    available=find(sub,("계획현액","예산현액"))
    spent=find(sub,("집행액","집행액[실집행액]"))
    if min(initial,available,spent)<0 or str(case["year"]) not in years[initial]:
        raise ValueError(f"{case['id']} 머리글 확인")
    match=re.fullmatch(r"([\d,.-]+)(?:\s*\[([\d,.-]+)\])?",values[spent])
    if not match:
        raise ValueError("실집행 표기 확인")
    following="-"
    if str(int(case["year"])+1) in years[-1]:
        following=values[-1]
        # Attached footnote numbers cannot be safely distinguished from amounts.
        if "(주" in following or ")" in following:
            prefix=following.split(")",1)[0]
            candidates=set()
            if raw_cells is not None:
                for n in range(1,len(prefix)):
                    base,foot=prefix[:n],prefix[n:]
                    if (foot.isdigit() and len(foot)<=4 and base in raw_cells
                            and re.fullmatch(r"\d{1,3}(?:,\d{3})+",base)):
                        candidates.add(base)
            following=next(iter(candidates)) if len(candidates)==1 else "-"
    def clean(s):
        return "-" if num(s) is None else str(num(s))
    return dict(id=case["id"],line=str(first+1),label=values[0],initial=clean(values[initial]),
                available=clean(values[available]),spent=clean(match[1]),actual=clean(match[2] or "-"),
                following=clean(following))


def extract_batch(folder,raw,converter):
    sources={r["volume"]:r for r in read_csv(folder/"sources.csv")}
    cache={}
    extracted=[]
    for case in series(read_csv(folder/"sample.csv",COLUMNS)).values():
        volume=case["id"].split("_")[0]
        if volume not in cache:
            binary,text=read(raw/(volume+".hwp"),converter)
            # kordoc bases relative image references on the output stem.
            text=text.replace("images/volume/",f"images/{volume}/")
            if digest(binary)!=sources[volume]["sha256"] or digest(text.encode())!=sources[volume]["text_sha256"]:
                raise ValueError(f"{volume} 판본 또는 변환본 불일치")
            from check_originals import paragraphs
            raw_cells=set(paragraphs(raw/(volume+".hwp")))
            cache[volume]=(text,raw_cells)
        text,cells=cache[volume]
        result=extract_amounts(text,case,cells)
        for name in ("initial","available","spent","following"):
            if result[name]=="-":
                continue
            target=format(num(result[name]),",")
            if not any(x==target or x.startswith(target+" [") or x.startswith(target+"\n[") for x in cells):
                raise ValueError(f"{volume} HWP 원시 금액 대조 · {name} {target}")
        extracted.append(result)
    return extracted


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path,nargs="?",default=DATA)
    p.add_argument("--json",action="store_true")
    p.add_argument("--extract",type=Path)
    p.add_argument("--kordoc",default="kordoc")
    args=p.parse_args()
    try:
        if args.extract:
            import sys
            rows=extract_batch(args.folder,args.extract,args.kordoc)
            writer=csv.DictWriter(sys.stdout,fieldnames=FINANCE,lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        else:
            result=run(args.folder)
            print(json.dumps(result,ensure_ascii=False,default=str,indent=2) if args.json else render(result))
    except (ValueError,KeyError,OSError,csv.Error) as err:
        p.error(str(err))


if __name__=="__main__":
    main()
