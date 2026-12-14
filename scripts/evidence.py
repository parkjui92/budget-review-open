"""Local extraction for committee report sections. No network or model calls."""
import argparse
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import tempfile
from review import NOTICE

TOP = re.compile(r"^(#{1,6})\s+(.+)")
NUMBER = re.compile(r"\d")
DATE = re.compile(r"(?<![\d,])(?:(?:19|20)\d{2}(?:년(?:도)?(?:\s*\d{1,2}월(?:\s*\d{1,2}일)?)?|[./-]\s*\d{1,2}(?:[./-]\s*\d{1,2})?\.?)|[’']\d\d(?:[.년]\d{1,2})?|\d{1,2}월(?:\s*\d+일)?)")
PHASES = {
    "계획": "계획|예산|편성|목표|신청|공모|선정",
    "착수": "설계|부지|허가|협약|계약|입찰|착공|착수|발주",
    "집행": "기성|집행|교부|지급|이월|불용|실적|공정|진도|지연|연장|중단|변경",
    "종료": "준공|완료|종료|정산|반납|회수|환수|반환",
    "성과": "성과|보급|운영|활용|이용|고용|취업|사업화|등록|특허|매출|달성",
}
RISK = re.compile(r"검토\s*의견|필요|요구|시정|바람직|타당|부적절|부진|문제점|우려|곤란|하여야|해야|보임|판단|권고|주의|미흡|제안|지적|불합리|만전|바람|첫째|둘째|셋째|넷째|다섯째|따라서|이에\s*따라|할\s*것|검토할|의견임|사료|노력|바람직|적절|개선방안|보완할|[가-힣]도록\s*할")
PRIVATE = re.compile(r"@|0\d{1,2}[- )]\d{3,4}-\d{4}|문의\s*[:：]|전문위원|조사관|담당자|010[ -]?\d{4}[ -]?\d{4}")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("**", "").replace(r"\~", "~")).strip()


def name(s):
    return norm(re.split(r"[:：\t]", s)[0])


def digest(data):
    return sha256(data).hexdigest()


def read(path, converter="kordoc"):
    raw = path.read_bytes()
    if path.suffix.lower() in (".md", ".txt"):
        return raw, raw.decode("utf-8-sig")
    if path.suffix.lower() not in (".hwpx", ".hwp"):
        raise ValueError("지원 형식은 HWP, HWPX, Markdown, UTF-8 텍스트입니다")
    with tempfile.TemporaryDirectory() as d:
        output = Path(d) / "volume.md"
        subprocess.run([converter, str(path.resolve()), "-o", str(output)], cwd=d,
                       check=True, timeout=180, stdout=subprocess.DEVNULL)
        return raw, output.read_text(encoding="utf-8-sig")


def sections(lines):
    for i, line in enumerate(lines):
        m = TOP.match(line)
        if m and name(m[2]):
            yield i + 1, len(m[1]), name(m[2])


def span(lines, start, stop=None):
    if not 1 <= start <= len(lines):
        raise ValueError("시작 행 범위 확인")
    headings = list(sections(lines))
    depth = next((d for n, d, _ in headings if n == start), None)
    if depth is None and stop is None:
        raise ValueError("일반 텍스트는 마지막 행도 지정하세요")
    limit = next((n-1 for n,d,_ in headings if n > start and depth and d <= depth), len(lines))
    end = limit if stop is None else stop
    if not start <= end <= limit:
        raise ValueError("선택한 항목의 경계를 벗어났습니다")
    return end


class Grid(HTMLParser):
    """Retain merged headers by expanding spans, including across later rows."""
    def __init__(self):
        super().__init__()
        self.rows, self.active = [], {}
        self.row = self.cell = None
        self.spans = {}

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            if self.row is not None:
                raise ValueError("표 행 중첩")
            self.row = {j:v for j,(ttl,v) in self.active.items()}
            self.active = {j:(ttl-1,v) for j,(ttl,v) in self.active.items() if ttl > 1}
        elif tag in ("td","th"):
            if self.row is None or self.cell is not None:
                raise ValueError("셀 경계 확인")
            self.cell, self.spans = [], dict(attrs)
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td","th") and self.cell is not None:
            x = 0
            while x in self.row:
                x += 1
            w,h = (int(self.spans.get(k, "1")) for k in ("colspan","rowspan"))
            if not (1 <= w <= 256 and 1 <= h <= 10000):
                raise ValueError("병합 크기 확인")
            value = norm("".join(self.cell))
            for j in range(x,x+w):
                if j in self.row:
                    raise ValueError("셀 중첩")
                self.row[j] = value
                if h > 1:
                    self.active[j] = (h-1,value)
            self.cell = None
        elif tag == "tr" and self.row is not None:
            if self.cell is not None:
                raise ValueError("닫히지 않은 셀")
            self.rows.append([self.row.get(i, "") for i in range(max(self.row,default=-1)+1)])
            self.row = None


def table(block):
    if block[0].strip().startswith("|"):
        rows = []
        for line in block:
            cells = [norm(re.sub(r"<br\s*/?>", " ", c)).replace(r"\|","|")
                     for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                rows.append(cells)
        return rows
    parser = Grid()
    parser.feed("\n".join(block))
    parser.close()
    if parser.row is not None or parser.cell is not None or parser.active:
        raise ValueError("미완성 표")
    return parser.rows


def progress(blocks):
    result = []
    for b in blocks:
        lines = [" | ".join(dict.fromkeys(r)) for r in b["rows"]] if "rows" in b else [b["text"]]
        for n, line in enumerate(lines, 1):
            marks = list(dict.fromkeys(DATE.findall(line)))
            stages = [k for k,p in PHASES.items() if re.search(p,line)]
            if not marks and not stages:
                continue
            result.append(dict(ref=b["id"], row=n if "rows" in b else None,
                               dates=marks, phases=stages))
    return result


def extract(text, start, *, volume, page, subject, stop=None, original=None):
    lines = text.splitlines()
    end = span(lines, start, stop)
    if not subject.strip() or not volume.strip() or page < 1:
        raise ValueError("사업명·판본·쪽을 확인하세요")
    if TOP.match(lines[start-1]) and re.sub(r"\s+","",subject) not in re.sub(r"\s+","",name(TOP.match(lines[start-1])[2])):
        raise ValueError("시작 행과 사업명이 다릅니다")
    source = dict(volume=volume, page=page, subject=subject, first=start, last=end,
                  sha256=original or digest(text.encode()), text_sha256=digest(text.encode()))
    blocks, excluded, warnings, embedded = [], [], [], []
    overview = True
    unit = caption = ""
    i = start if TOP.match(lines[start-1]) else start-1
    while i < end:
        line = lines[i].strip()
        a = i
        i += 1
        if "<table" in line and not line.startswith("<table"):
            pieces = re.findall(r"<table\b[^>]*>.*?</table>",line,flags=re.I)
            if not pieces or len(pieces) != line.count("<table"):
                raise ValueError(f"L{a+1} 인라인 표 경계 확인")
            for idx, piece in enumerate(pieces,1):
                rows = table([piece])
                if PRIVATE.search(piece):
                    excluded.append(dict(line=a+1,last=i,kind="inline",reason="민감정보 후보"))
                    continue
                embedded.append(dict(id=f"L{a+1}T{idx}", last=i, kind="inline", rows=rows,
                                     overview=overview, unit="", caption="각주 표 · 별도 검수"))
            warnings.append(f"L{a+1} 본문 내 표 {len(pieces)}개 · 원문 의견과 분리해 검수")
            line = re.sub(r"<table\b[^>]*>.*?</table>", " ",line,flags=re.I)
        if not line or line.startswith("!["):
            continue
        if TOP.match(line) or re.match(r"^[가-힣]\.\s*검토\s*의견", line):
            if "검토" in line or "의견" in line:
                overview = False
            unit = caption = ""
            continue
        cleaned = norm(line)
        if re.match(r"^\(?단\s*위\s*[:：]",cleaned):
            unit = cleaned
            continue
        if cleaned.startswith(("[","【","<표")) and len(cleaned) <= 145:
            caption = cleaned
            continue
        is_html = line.startswith("<table")
        if is_html or (line.startswith("|") and line.endswith("|")):
            if is_html:
                while "</table>" not in lines[i-1]:
                    if i == end:
                        raise ValueError(f"{a+1}행 표가 항목 경계를 넘습니다")
                    i += 1
            else:
                while i < end and lines[i].strip().startswith("|") and lines[i].strip().endswith("|"):
                    i += 1
            rows = table(lines[a:i])
            if not rows:
                raise ValueError(f"{a+1}행 빈 표")
            if len(set(map(len, rows))) > 1:
                warnings.append(f"L{a+1} 열 수 불일치")
            if RISK.search(caption) or PRIVATE.search(caption):
                caption = ""
                warnings.append(f"L{a+1} 표제 가림")
            body = dict(rows=rows, unit=unit, caption=caption)
            cleaned = " ".join([caption,unit]+[" ".join(r) for r in rows])
            caption = unit = ""
            kind = "table"
        else:
            cleaned = re.split(r"\(주\s*[:：]",cleaned)[0].strip()
            if not cleaned or re.match(r"^(자료\s*[:：]|※|출처\s*[:：])",cleaned):
                continue
            if not NUMBER.search(cleaned) and not any(re.search(p,cleaned) for p in PHASES.values()):
                continue
            body = dict(text=cleaned)
            kind = "paragraph"
        if RISK.search(cleaned.replace("집행부진 사유","집행 사유") if kind == "table" else cleaned) or PRIVATE.search(cleaned) or (kind != "table" and (line.startswith("**") or re.search("기대할|해석됨|예상됨|어려운 상황|미진한|저조|발생할 수|여지가",cleaned))):
            excluded.append(dict(line=a+1, last=i, kind=kind, reason="의견·민감정보 후보"))
            continue
        blocks.append(dict(id=f"L{a+1}", last=i, kind=kind, overview=overview,
                           dates=list(dict.fromkeys(DATE.findall(cleaned))),
                           phases=[k for k,p in PHASES.items() if re.search(p,cleaned)], **body))
    if not blocks and not embedded:
        raise ValueError("수집된 사실 후보 없음")
    if any(b["kind"]=="paragraph" and b["text"].startswith(("|","<tr")) for b in blocks):
        warnings.append("표 경계 재검토 필요")
    return dict(notice=NOTICE, source=source, blocks=blocks, embedded=embedded, excluded=excluded, warnings=warnings, progress=progress(blocks+embedded))


def render(data):
    src = data["source"]
    lines = [f"# {src['subject']} · {src['volume']} p.{src['page']}", "", "> " + NOTICE, "",
             "검수 전 자료입니다. 날짜는 본문에 나타난 순서이며 완료·예정 여부는 원문에서 확인합니다.",
             "", "## 집행 경과와 단계", ""]
    for event in data["progress"]:
        loc = event["ref"] + (f" 표 {event['row']}행" if event["row"] else "")
        lines.append(f"- {loc} · {', '.join(event['dates']) or '날짜 미확인'} · {', '.join(event['phases']) or '단계 미확인'}")
    lines += ["", "## 세부 근거", ""]
    for b in data["blocks"] + data["embedded"]:
        lines.append("### " + b["id"])
        if "text" in b:
            lines.append(escape(b["text"]))
        else:
            lines.append(escape(b["caption"] + " " + b["unit"]))
            lines.extend("    " + str(i) + "  " + " | ".join(r) for i,r in enumerate(b["rows"],1))
        lines.append("")
    lines.append("## 보류 및 확인")
    lines.extend(f"- L{b['line']}~{b['last']} · {b['reason']}" for b in data["excluded"])
    lines.extend("- " + w for w in data["warnings"])
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("--kordoc",default="kordoc")
    p.add_argument("--list",action="store_true")
    p.add_argument("--view", choices=["json","md"], default="json")
    for key in ("start","stop","page"):
        p.add_argument("--"+key,type=int)
    p.add_argument("--volume")
    p.add_argument("--subject")
    args = p.parse_args()
    try:
        raw,text = read(args.report,args.kordoc)
        if args.list:
            for n,d,s in sections(text.splitlines()):
                print(n,d,s,sep="\t")
            return
        if not all([args.start,args.volume,args.page,args.subject]):
            p.error("--start --volume --page --subject 필요")
        data = extract(text,args.start,volume=args.volume,page=args.page,subject=args.subject,
                       stop=args.stop,original=digest(raw))
        print(render(data) if args.view == "md" else json.dumps(data,ensure_ascii=False,indent=2))
    except (OSError,ValueError,subprocess.SubprocessError) as err:
        p.error(str(err))


if __name__ == "__main__":
    main()
