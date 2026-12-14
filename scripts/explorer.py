"""Generate a standalone, read-only HTML viewer with no external requests."""
import json
from review import NOTICE, ROOT, FIELDS, LABEL, find, review


def build():
    rows = [r for name in FIELDS for r in review(ROOT/"examples"/(name+".csv"),name)]
    records = find(limit=10000)["items"]
    data = json.dumps(dict(rows=rows,cases=records,labels=LABEL),ensure_ascii=False,
                      separators=(",",":")).replace("<","\\u003c")
    return PAGE.replace("@notice@",NOTICE).replace("@data@",data)


PAGE="""<!doctype html><html lang="ko"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>예결산 검토 공개판 · 박주이</title>
<style>
:root{--blue:#102070;--ink:#171a23;--link:#005da3;--line:#d2d7df}
*{box-sizing:border-box}body{font:16px/1.65 "Apple SD Gothic Neo","Malgun Gothic",sans-serif;color:var(--ink);margin:0 auto;max-width:1160px;padding:30px 5vw 70px;word-break:keep-all;overflow-wrap:anywhere}
header,nav,.bar,.meta{display:flex;align-items:center;flex-wrap:wrap;gap:10px 22px}header{justify-content:space-between;border-bottom:3px solid var(--blue);padding-bottom:14px;font-weight:700;color:var(--blue)}
header span{font:13px monospace}h1{font-size:clamp(28px,5vw,43px);letter-spacing:-.045em;line-height:1.3;margin:38px 0 12px}
h2{font-size:23px;margin:14px 0 8px;line-height:1.45}p{margin:10px 0}small,.muted{color:#525b67;font-size:14px}
.notice{border-left:4px solid var(--blue);padding:7px 14px;background:#f3f6fa;font-size:14px;margin:18px 0 30px}
nav{border-bottom:1px solid var(--blue);gap:26px}button,input,select{font:inherit;color:inherit;background:white;border:1px solid #7d8894;padding:9px 12px;max-width:100%;min-width:0}
button{cursor:pointer}nav button{border:0;border-bottom:4px solid transparent;padding:10px 0;font-weight:bold}
button[aria-pressed=true]{border-color:var(--blue);color:var(--blue)}
button:hover{color:var(--link)}:focus-visible{outline:3px solid #137bc3;outline-offset:3px}
.bar{margin:20px 0;gap:10px;align-items:end}.bar label{flex:1;min-width:155px;font-size:14px;font-weight:700}.bar label:first-child{flex:2;min-width:min(245px,100%)}
label input,label select{display:block;margin-top:4px;width:100%;font-weight:400;font-size:16px}
.rows{border-top:2px solid var(--ink);margin:14px 0}
article{display:grid;grid-template-columns:130px 1fr 155px;gap:10px 22px;padding:16px 0;border-bottom:1px solid var(--line);align-items:start}
article strong{color:var(--blue);display:block}article small{display:block}
.meta{font-variant-numeric:tabular-nums;background:#f3f6fa;padding:15px;font-size:16px}
.meta b{display:block;font-size:21px;line-height:1.3;color:var(--blue)}
select#sample{width:100%;margin:12px 0 16px}#detail{border-top:2px solid var(--ink);padding-top:14px}
#detail p{margin:14px 0}.warn{color:#863600;font-weight:bold}footer{border-top:1px solid var(--ink);margin-top:40px;padding-top:14px}
[hidden]{display:none!important}@media(max-width:680px){body{padding:20px 18px 45px}article{grid-template-columns:1fr;gap:6px}.bar label{min-width:127px}nav{gap:16px}nav button{font-size:15px}.meta{gap:16px}.meta span{flex-basis:43%}}
</style></head><body>
<header>박주이 · 정책연구 도구<span>budget-review-open / 0.5.0</span></header>
<h1>국회 예결산 검토 사례 찾기</h1>
<p>2022~2026년 검토 항목을 찾고 19개 부의 표에서 계산을 다시 확인합니다.</p>
<p class="notice">@notice@</p>
<nav aria-label="보기 전환"><button id="topics" aria-pressed="true">검토 항목 1,016건</button><button id="checks" aria-pressed="false">실제 검산 38행</button></nav>
<main>
<section id="search">
<div class="bar"><label>검색어<input type="search" id="q" placeholder="예: 개인기초연구, 이월"></label>
<label>소관<select id="min"><option value="">전체 기관</option></select></label>
<label>검토 단계<select id="stage"><option value="">전체</option><option value="budget">예산안</option><option value="settlement">결산</option></select></label>
<button id="clear">초기화</button></div>
<p id="count" role="status"></p>
<div class="muted">쪽은 인쇄 면 기준입니다. 분류는 검색용이며 원문의 판단과 다를 수 있습니다.</div>
<div id="results" class="rows"></div><button id="more">20건 더 보기</button>
</section>
<section id="audit" hidden>
<p>산술 일치 28행 · 재확인 5행 · 보류 5행</p>
<label for="sample">부처 및 검토 항목</label><select id="sample"></select>
<div id="detail" aria-live="polite"></div>
</section>
</main>
<footer class="muted">자료는 국회 예결위 부처별 검토보고 10권과 상임위 검토보고서 공개 목차 5건에서 선별했습니다. 청구기호는 국회도서관 기준입니다. 원문·정정 사항과 법령 적용 시점을 별도 확인하세요.</footer>
<script type="application/json" id="data">@data@</script>
<script>
const el=id=>document.getElementById(id), {rows,cases,labels}=JSON.parse(el('data').textContent);
const node=(tag,text,cls='')=>{const x=document.createElement(tag);x.className=cls;x.textContent=text;return x};
const stage=s=>s==='budget'?'예산안':'결산';
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/[^가-힣a-z0-9]/g,'');
let size=20;
for(const name of [...new Set(cases.map(x=>x.ministry))].sort((a,b)=>a.localeCompare(b,'ko')))el('min').add(new Option(name,name));
function display(reset=true){
 if(reset)size=20;
 const words=el('q').value.trim().split(/\\s+/).map(norm).filter(Boolean);
 const matches=cases.filter(x=>(!el('stage').value||x.stage===el('stage').value)&&(!el('min').value||x.ministry===el('min').value)&&words.every(w=>norm(x.ministry+x.subject+x.topics+x.year).includes(w)));
 el('count').textContent=matches.length?matches.length.toLocaleString('ko')+'건 중 '+Math.min(size,matches.length)+'건 표시':'이 색인에 일치하는 항목이 없습니다. 기관명이나 연도 조건을 바꿔 보세요.';
 el('results').replaceChildren();
 for(const x of matches.slice(0,size)){
  const a=node('article',''),l=node('div',''),m=node('div',''),r=node('div','');
  l.append(node('strong',x.year+' '+stage(x.stage)),node('small',x.ministry));
  m.append(node('b',x.subject),node('small',x.report),node('small',x.location));
  r.append(node('strong',x.page+'쪽 · '+x.topics),node('small',x.scope));
  a.append(l,m,r);el('results').append(a)
 }
 el('more').hidden=matches.length<=size;
}
for(const id of ['q','min','stage'])el(id).oninput=()=>display();
el('clear').onclick=()=>{for(const id of ['q','min','stage'])el(id).value='';display();el('q').focus()};
el('more').onclick=()=>{size+=20;display(false)};
for(const [i,x] of rows.entries())el('sample').add(new Option(stage(x.source_info.stage)+' · '+x.input.ministry+' · '+x.status+' · '+x.input.program,i));
function detail(){
 const x=rows[+el('sample').value],r=x.input,d=el('detail'),s=x.source_info;
 d.replaceChildren(node('small',s.year+' '+s.report+' · '+r.page+'쪽부터 · '+s.location),node('h2',r.program));
 const stats=node('div','','meta');
 for(const k in r)if(labels[k]){const v=node('span',labels[k]);v.append(node('b',r[k]));stats.append(v)}
 d.append(node('p','금액 단위 '+r.unit,'muted'),stats,node('p',x.status+' · '+Object.entries(x.derived).map(([k,v])=>k+' '+v).join(' · '),x.status==='산술 일치'?'':'warn'));
 for(const msg of [...x.discrepancies,...x.unresolved])d.append(node('p','확인 필요 · '+msg));
 d.append(node('p',x.question),node('small','비율은 소수 첫째 자리로 반올림했습니다. 대시는 0으로 간주하지 않습니다. 차이가 있으면 원단위와 회계 범위를 확인하세요.'));
}
el('sample').onchange=detail;
for(const id of ['topics','checks'])el(id).onclick=()=>{el('audit').hidden=id!=='checks';el('search').hidden=id!=='topics';for(const item of ['topics','checks'])el(item).setAttribute('aria-pressed',String(id===item))};
display();detail();
</script></body></html>"""

if __name__=="__main__":
    print(build())
