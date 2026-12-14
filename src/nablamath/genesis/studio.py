"""Portable, network-free, read-only view of an experiment archive."""

from ..core.semantic_ir import canonical_json


def render(report):
    data = canonical_json(report).replace("<", r"\u003c")
    return PAGE.replace("DATA_HERE", data)


PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'unsafe-inline'">
<title>Nabla · Research notebook</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f7f6ef;color:#192f2a;font:16px/1.55 system-ui}
main{max-width:1100px;margin:auto;padding:4vw}header,nav,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header{border-bottom:1px solid #bdbfb4;padding-bottom:18px}b,summary{font-weight:600}
small,header,button,a{font:13px monospace;letter-spacing:.05em}
h1{font:normal clamp(38px,6vw,68px)/1.1 Georgia;margin:36px 0 24px}
nav{gap:4px}button,a{border:1px solid #bdbfb4;border-radius:5px;background:none;color:inherit;padding:12px;cursor:pointer;text-decoration:none}
button{flex:1}button[aria-pressed=true],a{background:#124b40;color:white}
article{margin:24px 0;background:white;border:1px solid #ddded5;border-radius:10px;padding:clamp(16px,3vw,32px)}
h2{font:normal 32px Georgia;margin:0}strong{color:#116651}pre{overflow:auto;max-height:420px;background:#eff3ee;padding:18px}
details{margin-top:14px;border-top:1px solid #ddded5;padding-top:12px}summary{cursor:pointer}canvas{width:240px;max-width:100%;image-rendering:pixelated;display:block}
input,select{max-width:100%;padding:6px;accent-color:#124b40}meter{width:55%;height:24px}p{overflow-wrap:anywhere}
</style><main><header><b>∇ &nbsp; NABLA / GENESIS</b><span id="seed"></span><a download="evidence.json" id="save">↓ Export JSON</a></header>
<h1>Research notebook</h1><nav></nav><article id="view"></article>
<details><summary>Evidence graph</summary><pre id="graph"></pre></details>
<p>Offline snapshot · Acceptance applies only to the stated test. Receipts record observations.</p></main>
<script id="raw" type="application/json">DATA_HERE</script><script>
const raw=document.getElementById("raw").textContent,data=JSON.parse(raw);
const el=s=>document.querySelector(s), pretty=x=>JSON.stringify(x,null,2);
el('#seed').textContent='SEED '+data.seed;
el('#save').href=URL.createObjectURL(new Blob([raw],{type:'application/json'}));
el('#graph').textContent=pretty(data.graph);
const view=el('#view');
function add(tag,text,parent=view){let n=document.createElement(tag);n.textContent=text;parent.append(n);return n}
function fold(title,obj){let d=add('details','');add('summary',title,d);add('pre',pretty(obj),d)}
function show(k){
 let {inputs:i,result:r,...meta}=data.records[k];view.replaceChildren();
 document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.textContent===k)));
 let row=add('div','');row.className='row';add('h2',i.hypothesis,row);add('strong',r.accepted?'Accepted':'Rejected',row);
 add('p',i.criterion+' · '+i.budget);add('p','Baseline — '+i.baseline);
 if(k==='A'){
 let rejected=r.lineage.filter(x=>x.counterexample);
 add('b',rejected.length+' rejected candidates · select a counterexample ');
 let s=add('select','');rejected.forEach(x=>add('option',x.source,s));let p=add('p','');
 s.onchange=()=>{let [x,y,z]=rejected[s.selectedIndex].counterexample;p.textContent='x = '+x+' · expected '+y+' · observed '+z};s.onchange();
 fold('Accepted expression and domain comparison',r.witness)
 }else if(k==='D'){
 let c=add('canvas','');c.width=c.height=16;let ctx=c.getContext('2d');
 let label=add('label','Frame '),s=add('input','',label);s.type='range';s.min=0;s.max=r.frames.length-1;s.value=0;
 let n=add('span','',label);s.oninput=()=>{ctx.fillStyle='#eef1e8';ctx.fillRect(0,0,16,16);ctx.fillStyle='#126954';for(let [x,y] of r.frames[s.value])ctx.fillRect(x,y,1,1);n.textContent=s.value};s.oninput();fold('Probe decisions',r.trace)
 }else if(k==='C'){
 add('b','Held-out mean squared error · lower is better');
 for(let [name,v] of Object.entries(r.summaries)){let row=add('div','');row.className='row';add('span',name,row);let m=add('meter','',row);m.max=Math.max(...Object.values(r.summaries).map(x=>x.mean));m.value=v.mean;add('code',v.mean.toPrecision(5),row)}
 fold('Activations and retention',r.runs)
 }else if(k==='B'){add('b','Holdout MSE '+r.holdout_mse.toPrecision(5)+' · constant '+r.constant_mse.toPrecision(5));fold('Fitted models',r.report.candidates)}
 else if(k==='E'){add('b','Exact calibration vectors');add('pre',pretty(r.package.examples))}
 else{add('b','Peak position error · midpoint '+Math.max(...r.midpoint_errors)+' · Euler '+Math.max(...r.euler_errors).toPrecision(5));fold('Execution trace',r.trace)}
 add('p','Limits — '+i.limitations);fold('Complete result',r);fold('Receipt and parents',meta)
}
for(let k of Object.keys(data.records))add('button',k,el('nav')).onclick=()=>show(k);show('A');
</script></html>"""
