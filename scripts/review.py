"""공개 예결산 검토 도구. Python 3.10+, standard library only."""
import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext
import html
import json
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
NOTICE = "이 공개판은 국회 의정연수원에서 실제 실시한 교육 및 당시 사용한 교육용 플러그인과 별도로 개발했습니다. 국회가 제작·인증·추천한 공식 도구가 아닙니다."
KEYS = ["source", "page", "ministry", "program", "unit"]
FIELDS = {"budget": ["base", "proposal", "change", "rate"],
          "settlement": ["available", "spent", "carry", "unused"]}
LABEL = dict(base="비교 기준액", proposal="예산안", change="표시 증감액", rate="표시 증감률(%)",
             available="예산현액", spent="집행액", carry="이월액", unused="불용액")
AMOUNT = re.compile(r"([+△▲−-]?)([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.([0-9]+))?")
UNITS = {"원", "천원", "만원", "백만원", "억원", "조원"}


def read_csv(path, required=None):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        names = reader.fieldnames or []
        if not names or len(set(names)) != len(names) or (required and set(required) != set(names)):
            raise ValueError(f"CSV 열 확인 필요 · {required or path.name}")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{reader.line_num}행 열 수 불일치")
            rows.append({k: v.strip() for k,v in row.items()})
    if not rows:
        raise ValueError("CSV가 비어 있습니다")
    return rows


def catalog(extra=None):
    base = read_csv(DATA/"sources.csv")
    if extra:
        base.extend(read_csv(extra,list(base[0])))
    sources = {}
    for item in base:
        key = item["source"]
        if (key in sources or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}",key)
                or item["stage"] not in FIELDS or not re.fullmatch(r"20[0-9]{2}",item["year"])
                or not item["location"] or not item["report"]):
            raise ValueError(f"출처 ID 중복 또는 정보 누락 · {key}")
        sources[key] = item
    return sources


def number(value):
    if value in {"", "-", "–", "—", "미상", "미확인"}:
        return None
    m = AMOUNT.fullmatch(value)
    if not m or len(value) > 26 or len(m[3] or "") > 6:
        raise ValueError("숫자·단위·자릿수 확인 필요")
    sign = "-" if m[1] in {"△","▲","−","-"} else ""
    return Decimal(sign+m[2].replace(",","")+("." + m[3] if m[3] else ""))


def percentage(n, d):
    return (n * 100 / d).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP)


def check(row, stage, sources):
    """One source, reporting entity, year basis and unit per row. No automatic clearance."""
    if not all(row.get(k,"").strip() for k in KEYS):
        raise ValueError("출처·쪽·부처·사업명·단위 필수")
    src = sources.get(row["source"])
    if not src or src["stage"] != stage:
        raise ValueError("출처 미등록 또는 검토 단계 불일치")
    if not re.fullmatch("[1-9][0-9]{0,4}", row["page"]) or row["unit"] not in UNITS:
        raise ValueError("인쇄 쪽 또는 금액 단위 확인 필요")
    x = {k:number(row[k]) for k in FIELDS[stage]}
    issues, missing, derived = [], [], {}
    for k,v in x.items():
        if v is None:
            missing.append(LABEL[k])
        elif v < 0 and k not in ("change","rate"):
            raise ValueError("음수 금액은 별도 회계 검토 필요")
    with localcontext() as ctx:
        ctx.prec = 60
        if stage == "budget":
            if x["base"] is not None and x["proposal"] is not None:
                diff = x["proposal"] - x["base"]
                derived["증감액"] = str(diff)
                if x["change"] is not None and x["change"] != diff:
                    issues.append("증감액 차이")
                if x["base"] == 0:
                    missing.append("기준액 0으로 증감률 산출 불가")
                else:
                    rate = percentage(diff,x["base"])
                    derived["증감률(%)"] = str(rate)
                    if x["rate"] is not None and rate != x["rate"]:
                        issues.append("증감률 차이")
        else:
            a,s,c,u = (x[k] for k in FIELDS[stage])
            if a == 0:
                missing.append("현액 0으로 집행률 산출 불가")
            if a is not None:
                if s is not None and a > 0:
                    derived["집행률(%)"] = str(percentage(s,a))
                known = sum(v for v in (s,c,u) if v is not None)
                if None not in (s,c,u):
                    delta = a-known
                    derived["잔차"] = str(delta)
                    if delta:
                        issues.append("현액과 집행·이월·불용 합계 차이")
                elif known > a:
                    issues.append("확인한 금액만으로 현액 초과")
    status = "재확인" if issues else "보류" if missing else "산술 일치"
    return dict(input=row,source_info=src,status=status,derived=derived,
                discrepancies=issues,unresolved=missing)


def key(text):
    return re.sub("[^a-z0-9가-힣]","",unicodedata.normalize("NFKC",text).lower())


def find(query="", ministry="", stage="", year="", topic="", limit=10):
    words = [key(w) for w in query.split() if key(w)]
    if query.strip() and not words:
        raise ValueError("검색어에 글자 또는 숫자를 넣으세요")
    sources = catalog()
    hits = []
    for name in ("cases.csv","history.csv"):
        for row in read_csv(DATA/name):
            src = sources[row["source"]]
            if ((ministry and key(row["ministry"]) != key(ministry)) or
                    (stage and src["stage"] != stage) or (year and year != src["year"]) or
                    (topic and topic not in row["topics"].split("/"))):
                continue
            haystack = key(" ".join([row["ministry"],row["subject"],row["topics"]]))
            if not all(w in haystack for w in words):
                continue
            hits.append(dict(row,**src,scope="목차" if name=="history.csv" else "목차·본문 제목 대조"))
    hits.sort(key=lambda r:(-int(r["year"]),r["source"],int(r["page"])))
    return dict(total=len(hits),items=hits[:limit])


def guidance(row,stage):
    # Join only by edition, printed section page and historical ministry.
    index = [r for r in read_csv(DATA/"cases.csv")+read_csv(DATA/"history.csv")
             if all(r[k]==row[k] for k in ("source","page","ministry"))]
    related = index[0] if len(index)==1 else None
    laws = {r["tag"]:r for r in read_csv(DATA/"laws.csv")}
    prompts = {r["ministry"]:r["question"] for r in read_csv(DATA/"ministry.csv")}
    topics = ["절차","성과"]
    if stage=="settlement":
        topics += ["결산","목적","이월"]
    for pattern,tag in [(r"연구|과학|기술개발|r&d","연구비"),(r"보조","보조금"),
                        (r"건립|건설|구축","사전절차"),(r"전용","전용")]:
        if re.search(pattern,row["program"],re.I):
            topics.append(tag)
    if related and "사전절차" in related["topics"] and "사전절차" not in topics:
        topics.append("사전절차")
    return dict(section=related,question=prompts.get(row["ministry"],"기관의 소관·사업 이관과 최종 수혜 단위를 확인했는가"),
                laws=[laws[tag] for tag in topics])


def review(path,stage,extra=None):
    sources = catalog(extra)
    results,seen = [],set()
    for i,row in enumerate(read_csv(path,KEYS+FIELDS[stage]),2):
        identity = tuple(row[k] for k in KEYS[:-1])
        if identity in seen:
            raise ValueError(f"{i}행 같은 출처와 사업이 중복됨")
        seen.add(identity)
        try:
            result = check(row,stage,sources)
        except ValueError as e:
            raise ValueError(f"{i}행 {e}") from e
        results.append(dict(result,**guidance(row,stage)))
    return results


def safe(value):
    return html.escape(str(value),quote=False).replace("|","&#124;").replace("\n"," ").replace("\r"," ")


def render(results):
    lines = ["# 예결산 검토 초안","","> "+NOTICE,"",
             "금액과 비율은 입력 표의 표시값 기준이다. 차이는 원단위 반올림·비교 기준·이체 여부와 함께 확인한다. 판정은 산술에 한정한다.",""]
    for item in results:
        r,src = item["input"],item["source_info"]
        stage = src["stage"]
        title = "예산안" if stage=="budget" else "결산"
        lines += [f"## {src['year']} {title} · {safe(r['ministry'])} · {safe(r['program'])}","",
                  f"출처  {safe(src['report'])} · {safe(src['location'])} · 검토 항목 시작 {r['page']}쪽","",
                  f"**{item['status']}** · 금액 단위 {r['unit']}","",
                  " | ".join(f"{LABEL[k]} {safe(r[k]) or '미기재'}" for k in FIELDS[stage]),"",
                  " · ".join(f"{k} {v}" for k,v in item["derived"].items()) or "산출값 없음",""]
        section=item["section"]
        if section:
            lines.append("같은 쪽 검토 항목 · "+safe(section["subject"])+" · 검색 분류 "+safe(section["topics"])+" (표 행과 범위 대조 필요)")
        else:
            lines.append("해당 위치의 색인 없음 · 원문과 소관을 직접 확인하세요.")
        for msg in item["discrepancies"]+item["unresolved"]:
            lines.append("- 확인 필요 · "+msg)
        lines += ["","### 검토 의견","",item["question"],"",
                  "예산안은 직전 본예산과 추경 중 비교 기준 및 산출 단가를 확인한다." if stage=="budget"
                  else "집행 주체와 최종 수혜자의 지출을 구분하고 이월 사유 및 불용 원인을 대조한다.","",
                  "### 근거 확인 후보","",
                  "적용 시점의 법령 연혁과 예외를 확인한 뒤 판단한다.",""]
        lines.extend(f"- [{l['article']}]({l['url']}) · {l['question']}" for l in item["laws"])
        lines += ["","추가 확인 자료와 부처 설명을 기재한 뒤 최종 의견을 작성한다.",""]
    return "\n".join(lines)


def main(argv=None):
    ap=argparse.ArgumentParser(description=NOTICE)
    sub=ap.add_subparsers(dest="command",required=True)
    search=sub.add_parser("search",help="소관·사업·쟁점·쪽 조회")
    search.add_argument("query",nargs="?",default="")
    for field in ("ministry","year","topic"):
        search.add_argument("--"+field,default="")
    search.add_argument("--stage",choices=list(FIELDS),default=None)
    search.add_argument("--limit",type=int,default=10)
    for stage in FIELDS:
        action=sub.add_parser(stage)
        action.add_argument("csv",type=Path)
        action.add_argument("--sources",type=Path,help="별도 공개 국회 검토보고서 등록표")
        action.add_argument("--json",action="store_true")
        action.add_argument("--strict",action="store_true")
    args=ap.parse_args(argv)
    try:
        if args.command=="search":
            if not 1<=args.limit<=200:
                raise ValueError("출력 건수는 1~200")
            obj=find(args.query,args.ministry,args.stage,args.year,args.topic,args.limit)
            print(json.dumps(dict(notice=NOTICE,**obj),ensure_ascii=False,indent=2))
            return 0
        rows=review(args.csv,args.command,args.sources)
        print(json.dumps(dict(notice=NOTICE,results=rows),ensure_ascii=False,indent=2)
              if args.json else render(rows))
        return int(args.strict and any(r["status"]!="산술 일치" for r in rows))
    except (ValueError,InvalidOperation,csv.Error,OSError) as exc:
        ap.error(str(exc))


if __name__=="__main__":
    sys.exit(main())
