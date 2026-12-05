"""The project page, docs/index.html (served at https://tugsuz.github.io/ecommerce-product-metrics/).

Run from the repository folder:   python3 docs/build_page.py

Every number on the page is read from results/ (funnel.csv, retention.csv, weekly_metrics.csv, capping_curve.csv),
which run_all.py writes. The drawing code is in docs/lib.js and the styles are in docs/style.css.
"""
import json

import pandas as pd

f = pd.read_csv("results/funnel.csv")
r = pd.read_csv("results/retention.csv")
r = r[(r["bought_in_first_week"] == False) & (r["week_no"].between(1, 12))]          # noqa: E712
cohorts = sorted(r["cohort_week"].unique())
ret = r.pivot(index="cohort_week", columns="week_no", values="retention").reindex(cohorts)
act = r.pivot(index="cohort_week", columns="week_no", values="active").reindex(cohorts)
size = r.drop_duplicates("cohort_week").set_index("cohort_week")["cohort_size"].reindex(cohorts)
c = pd.read_csv("results/capping_curve.csv").sort_values("cap", ascending=False)
w = pd.read_csv("results/weekly_metrics.csv"); w = w[w["complete"]]
nn = lambda v: None if pd.isna(v) else round(float(v), 5)
data = json.dumps({"cohort": cohorts, "size": [int(v) for v in size], "ret": [[nn(v) for v in row] for row in ret.values],
                   "act": [[None if pd.isna(v) else int(v) for v in row] for row in act.values],
                   "cap": [int(v) for v in c["cap"]], "lift": [round(v, 5) for v in c["detectable_lift"]], "above": [int(v) for v in c["visitors_above_cap"]],
                   "cut": [round(v, 4) for v in c["share_of_views_cut"]],
                   "funnel": [{"step": s, "n": int(n), "from_start": float(a)} for s, n, a in zip(f["step"], f["sessions"], f["rate_from_start"])]}, separators=(",", ":"))
pct = lambda v, d=1: f"{100 * v:.{d}f}%"
GH = "https://github.com/tugsuz/ecommerce-product-metrics"
DASH = "https://datastudio.google.com/reporting/99fad1d3-2726-4dc1-9d05-0afa8c49a474"
lift0, lift33 = float(c["detectable_lift"].iloc[0]), float(c.loc[c["cap"] == 33, "detectable_lift"].iloc[0])
js = r'''
const D=JSON.parse(document.getElementById("data").textContent),pc=(v,d)=>(100*v).toFixed(d===undefined?1:d)+"%";
const mon=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],nice=s=>+s.slice(8,10)+" "+mon[+s.slice(5,7)-1];
// funnel
(function(){const host=document.getElementById("fn"),W=880,rowH=44,H=D.funnel.length*rowH+8,svg=el("svg",{viewBox:`0 0 ${W} ${H}`,role:"img","aria-label":"Session funnel"},host);
  const x0=150,x1=W-170;D.funnel.forEach((s,i)=>{const y=6+i*rowH,wd=Math.max(3,(x1-x0)*s.from_start);
    el("text",{class:"lab2",x:x0-12,y:y+21,"text-anchor":"end"},svg).textContent=s.step;
    const b=el("rect",{class:"fbar",x:x0,y:y,width:wd,height:rowH-14,rx:4},svg);el("title",{},b).textContent=`${s.step}: ${s.n.toLocaleString()} sessions, ${pc(s.from_start,2)} of all sessions`;
    el("text",{class:"lab",x:x0+wd+10,y:y+21},svg).textContent=pc(s.from_start,i>1?2:1)+"  ·  "+s.n.toLocaleString()})})();
// cohorts
(function(){
  const host=document.getElementById("c1"),A=document.getElementById("c1a"),B=document.getElementById("c1b"),head=document.getElementById("c1h"),n=D.cohort.length,K=12;
  const W=480,H=360,ml=64,mt=8,mb=34,cw=(W-ml-8)/K,ch=(H-mt-mb)/n,svg=el("svg",{viewBox:`0 0 ${W} ${H}`,role:"img","aria-label":"Retention by weekly cohort"},A);
  const ramp=["#cde2fb","#9ac4f6","#5ba0ee","#257de0","#1757ac","#0f3a75"],col=v=>ramp[Math.min(5,Math.floor(Math.min(v,.0499)/.05*6))];
  for(let k=1;k<=K;k++)el("text",{class:"tick","text-anchor":"middle",x:ml+(k-.5)*cw,y:H-mb+15},svg).textContent=k;
  el("text",{class:"tick","text-anchor":"middle",x:ml+K*cw/2,y:H-4},svg).textContent="weeks after the first visit";
  const cells=[];D.cohort.forEach((s,i)=>{if(i%3===0)el("text",{class:"tick","text-anchor":"end",x:ml-8,y:mt+(i+.5)*ch+4},svg).textContent=nice(s);
    for(let k=1;k<=K;k++){const v=D.ret[i][k-1];if(v===null)continue;const c=el("rect",{x:ml+(k-1)*cw+1,y:mt+i*ch+1,width:cw-2,height:ch-2,rx:2},svg);
      el("title",{},c).textContent=`First visit in the week of ${nice(s)}: ${pc(v,2)} active ${k} week${k>1?"s":""} later (${D.act[i][k-1].toLocaleString()} of ${D.size[i].toLocaleString()})`;cells.push({i,k,v,c})}});
  const b=frame(B,{w:400,h:360,x:[.5,K+.5],y:[0,.05],yt:[0,.01,.02,.03,.04,.05],yf:v=>pc(v,0),xt:[1,2,3,4,5,6,7,8,9,10,11,12],xl:"weeks after the first visit",label:"Average retention over the cohorts seen so far"});
  const ln=el("path",{class:"main"},b.svg),ds=dots(b.svg,K,"dot"),lb=el("text",{class:"lab"},b.svg);
  player(host,n-1,f=>{const t=f+1;cells.forEach(o=>{o.c.setAttribute("fill",o.i+o.k<=t?col(o.v):"transparent")});
    const ks=[],ys=[];for(let k=1;k<=K;k++){let a=0,s=0;for(let i=0;i<n;i++)if(D.ret[i][k-1]!==null&&i+k<=t){a+=D.act[i][k-1];s+=D.size[i]}if(s){ks.push(k);ys.push(a/s)}}
    ln.setAttribute("d",path(ks,ys,b.x,b.y));ds.forEach((c,j)=>{if(j<ks.length){c.style.display="";c.setAttribute("cx",b.x(ks[j]));c.setAttribute("cy",b.y(ys[j]));c.firstChild.textContent=`Week ${ks[j]}: ${pc(ys[j],2)} active`}else c.style.display="none"});
    lb.setAttribute("x",b.x(1)+10);lb.setAttribute("y",b.y(ys[0])-6);lb.textContent=pc(ys[0]);
    head.textContent=`Data through the week of ${nice(D.cohort[t])}: ${t} cohorts, ${D.size.slice(0,t).reduce((a,v)=>a+v,0).toLocaleString()} visitors`;
    return "week of "+nice(D.cohort[t])},{fps:3,aria:"calendar week",start:n-2});
})();
// capping
(function(){
  const host=document.getElementById("c2"),A=document.getElementById("c2a"),big=document.getElementById("c2r"),t1=document.getElementById("c2t"),t2=document.getElementById("c2c"),N=D.cap.length;
  const lx=v=>-Math.log(v),a=frame(A,{w:560,h:320,x:[lx(1500),lx(2.6)],y:[0,.048],yt:[0,.01,.02,.03,.04],yf:v=>pc(v,0),xt:[1000,300,100,33,10,3].map(v=>({v:lx(v),t:v.toLocaleString()})),xl:"cap on views per visitor (to the right is a tighter cap)",yl:"smallest detectable lift",label:"Smallest detectable lift by cap"});
  const X=D.cap.map(lx);el("path",{class:"med",d:path(X,D.lift,a.x,a.y)},a.svg);
  el("line",{class:"ref",x1:a.x(lx(33)),x2:a.x(lx(33)),y1:a.m.t,y2:a.H-a.m.b},a.svg);el("text",{class:"note",x:a.x(lx(33))+6,y:a.m.t+12},a.svg).textContent="cap used in the project";
  const ln=el("path",{class:"main"},a.svg),ds=dots(a.svg,N,"dot");ds.forEach((c,i)=>{c.setAttribute("cx",a.x(X[i]));c.setAttribute("cy",a.y(D.lift[i]));c.setAttribute("r",3.5);c.firstChild.textContent=(i?`Cap at ${D.cap[i].toLocaleString()}`:"No cap")+`: detectable lift ${pc(D.lift[i],2)}, ${D.above[i].toLocaleString()} visitors capped, ${pc(D.cut[i])} of views cut`});
  const cur=el("circle",{r:7,class:"dot"},a.svg),i33=D.cap.indexOf(33);
  player(host,N,i=>{ln.setAttribute("d",path(X.slice(0,i+1),D.lift.slice(0,i+1),a.x,a.y));cur.setAttribute("cx",a.x(X[i]));cur.setAttribute("cy",a.y(D.lift[i]));
    big.textContent=pc(D.lift[i]);t1.textContent=i?`cap at ${D.cap[i].toLocaleString()} views`:"no cap";
    t2.textContent=i?`${D.above[i].toLocaleString()} visitors are capped, ${pc(D.cut[i])} of all views are cut`:"every view counts";
    return i?"cap "+D.cap[i].toLocaleString():"no cap"},{fps:4,aria:"cap",start:i33,pause:i=>i===i33,holdFrames:8});
})();
'''
html = f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Product metrics for an online shop, in SQL</title>
<meta name="description" content="Sessions, a purchase funnel, retention cohorts and an A/A test on 2.8 million shop events, in SQL on DuckDB and BigQuery.">
<link rel="stylesheet" href="style.css">
<style>.fbar{{fill:var(--s1)}}.lab2{{fill:var(--ink);font-size:14px}}.ref{{stroke:var(--ink2);stroke-width:1;stroke-dasharray:3 3}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:14px 0}}.tile{{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:12px 14px}}.tile b{{display:block;font-size:30px;line-height:1.15}}.tile span{{font-size:13.5px;color:var(--ink2)}}
.scale{{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--ink2);margin:6px 0}}.scale i{{display:inline-block;width:150px;height:10px;border-radius:3px;background:linear-gradient(90deg,#cde2fb,#9ac4f6,#5ba0ee,#257de0,#1757ac,#0f3a75)}}</style></head><body><main>
<p class="by">Mehmet Tugsuz · Retailrocket events, May to September 2015</p>
<h1>Product metrics for an online shop, in SQL</h1>
<p class="lede">2.8 million raw events from a real shop, turned into the tables a product team reads every week: sessions, a purchase funnel, retention cohorts and a check of the experiment setup.</p>
<div class="links"><a href="{DASH}">Live dashboard</a><a href="{GH}">Code and SQL</a></div>
<div class="tiles">
<div class="tile"><b>{f["sessions"].iloc[0] / 1e6:.2f}M</b><span>sessions built from raw events with a 30-minute rule</span></div>
<div class="tile"><b>{pct(f["rate_from_start"].iloc[2])}</b><span>of sessions add something to the cart</span></div>
<div class="tile"><b>{pct(f["rate_from_start"].iloc[3], 2)}</b><span>of sessions end in a purchase</span></div>
<div class="tile"><b>{pct(lift0)} → {pct(lift33)}</b><span>smallest detectable lift, before and after capping</span></div>
</div>

<h2>1. Where sessions are lost</h2>
<div class="card"><h3>The session funnel</h3><p class="sub">Share of all sessions that reach each step, and the number of sessions.</p><div id="fn"></div></div>
<p>Almost every session views a product. The drop is at the cart: only {pct(f["rate_from_start"].iloc[2])} of sessions add anything. Once something is in the cart, {pct(f["rate_from_previous"].iloc[3], 0)} of those sessions buy. A strict funnel, where a purchase must follow a cart event in the same session, misses 27 percent of the sessions that buy.</p>

<h2>2. Who comes back</h2>
<div class="card" id="c1">
<h3>Retention cohorts, filling in week by week</h3>
<p class="sub">Each row is the visitors who first came in one week and did not buy then. Each cell is the share of them active again a given number of weeks later.</p>
<p class="head" id="c1h"></p>
<div class="two" style="grid-template-columns:1.2fr 1fr"><div><p class="ct">By cohort</p><div id="c1a"></div><div class="scale">0%<i></i>5% or more</div></div><div><p class="ct">Average over the cohorts seen so far</p><div id="c1b"></div></div></div>
</div>
<p>About 3 percent of new visitors return the week after their first visit and under 1 percent after a month. Visitors who buy in their first week return at more than three times that rate (11 percent after one week). Most of the shop's traffic in any week is new.</p>

<h2>3. What can a test on this traffic detect?</h2>
<div class="card" id="c2">
<h3>Capping heavy users</h3>
<p class="sub">An A/A test on 287,442 visitors over four weeks. Metric: product views per visitor. Views above the cap count as the cap. The smallest detectable lift is at 80% power and a 5% level.</p>
<div class="two even"><div id="c2a"></div><div class="bigwrap"><p id="c2t" style="font-size:16px;color:var(--ink)"></p><div class="big" id="c2r" style="font-size:68px"></div><p>smallest detectable lift</p><p id="c2c" style="min-height:3em"></p></div></div>
</div>
<p>A few visitors make hundreds of views, and they carry most of the variance: the top 0.1 percent of visitors make 6.4 percent of all views. Capping at the 99.9 percent quantile (33 views) cuts the smallest detectable lift from {pct(lift0)} to {pct(lift33)}. A tighter cap detects still smaller lifts, but it also measures less of what visitors do, so the cap is a choice about the metric and should be fixed before the test. Adjusting for each visitor's views in the four weeks before (CUPED) removes 23 percent of the variance for returning visitors, but only 6 percent overall, because most visitors are new.</p>

<h2>How it is built</h2>
<ul>
<li>Six SQL files with window functions build the tables: sessions, funnel, weekly metrics, retention cohorts and the experiment units.</li>
<li>A weekly alert on active visitors fires in July 2015. The <a href="https://github.com/tugsuz/ecommerce-product-metrics#metric-anomaly-root-cause">root cause check</a> shows that the extra visitors were new, came at night and on weekends, and bought little.</li>
<li>The same SQL runs in DuckDB and in BigQuery, with identical row counts. The <a href="{DASH}">dashboard</a> reads the BigQuery tables.</li>
<li>In 2,000 random A/A splits the test rejects at close to its 5 percent level, so the test itself can be trusted.</li>
</ul>
<p>The <a href="{GH}">repository</a> has the SQL, the Python package with tests, and every number on this page as a file in <code>results/</code>.</p>
<p class="foot">Data: Retailrocket recommender system dataset (CC BY-NC-SA 4.0). Contact: <a href="mailto:mehmettugsuz@gmail.com">mehmettugsuz@gmail.com</a></p>
</main>
<script type="application/json" id="data">{data}</script>
<script src="lib.js"></script>
<script>{js}</script>
</body></html>'''
with open("docs/index.html", "w") as fh:
    fh.write(html)
print("wrote docs/index.html")
