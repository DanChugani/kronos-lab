"""build_dashboard.py — inject results JSON into the HTML dashboard template."""
import json

data = json.load(open("demo_results.json"))
payload = json.dumps(data)

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Kronos Lab — Cost-Aware Backtest Dashboard</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,400;9..144,600;9..144,900&family=IBM+Plex+Mono:wght@400;500;600&display=swap');
  :root{
    --ink:#0a0e0f; --panel:#11181a; --panel2:#0d1416; --line:#1f2c2f;
    --paper:#f4f1e8; --acid:#c8ff3d; --amber:#ffb454; --red:#ff5d5d;
    --teal:#3dd7c4; --muted:#7c8a8d; --grid:#18232600;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--ink);color:var(--paper);font-family:'IBM Plex Mono',monospace;
    line-height:1.5;padding:0;min-height:100vh;
    background-image:radial-gradient(circle at 15% -10%, #14201f 0%, transparent 45%),
                     radial-gradient(circle at 90% 0%, #1a1410 0%, transparent 40%);}
  .wrap{max-width:1180px;margin:0 auto;padding:34px 24px 80px}
  header{border-bottom:1px solid var(--line);padding-bottom:22px;margin-bottom:26px}
  .kicker{font-size:11px;letter-spacing:.32em;text-transform:uppercase;color:var(--acid);
    font-weight:600;display:flex;align-items:center;gap:10px}
  .kicker::before{content:"";width:26px;height:1px;background:var(--acid)}
  h1{font-family:'Fraunces',serif;font-weight:900;font-size:clamp(30px,5vw,52px);
    line-height:1.0;margin:14px 0 8px;letter-spacing:-.02em}
  h1 em{font-style:italic;color:var(--amber)}
  .sub{color:var(--muted);font-size:13.5px;max-width:680px}
  .verdict{margin-top:18px;padding:14px 18px;border:1px solid var(--line);
    border-left:3px solid var(--red);background:var(--panel2);font-size:13px;border-radius:2px}
  .verdict b{color:var(--red)}
  .grid{display:grid;grid-template-columns:300px 1fr;gap:22px;margin-top:8px}
  @media(max-width:860px){.grid{grid-template-columns:1fr}}
  .panel{background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:20px}
  .panel h2{font-family:'Fraunces',serif;font-size:18px;font-weight:600;margin-bottom:16px;
    display:flex;align-items:center;gap:8px}
  .panel h2 .dot{width:7px;height:7px;border-radius:50%;background:var(--acid)}
  label{display:block;font-size:10.5px;letter-spacing:.12em;text-transform:uppercase;
    color:var(--muted);margin:14px 0 5px}
  input[type=range]{width:100%;accent-color:var(--acid);height:3px}
  .val{float:right;color:var(--acid);font-weight:600}
  select,input[type=number]{width:100%;background:var(--panel2);border:1px solid var(--line);
    color:var(--paper);font-family:inherit;font-size:13px;padding:8px 10px;border-radius:3px;margin-top:2px}
  .seg{display:flex;gap:0;border:1px solid var(--line);border-radius:3px;overflow:hidden;margin-top:4px}
  .seg button{flex:1;background:var(--panel2);border:0;color:var(--muted);font-family:inherit;
    font-size:11px;padding:9px 4px;cursor:pointer;transition:.15s}
  .seg button.on{background:var(--acid);color:var(--ink);font-weight:600}
  .note{font-size:10.5px;color:var(--muted);margin-top:6px;line-height:1.45}
  .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px}
  @media(max-width:680px){.metrics{grid-template-columns:repeat(2,1fr)}}
  .metric{background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:14px}
  .metric .k{font-size:10px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
  .metric .v{font-family:'Fraunces',serif;font-size:25px;font-weight:900;margin-top:6px;letter-spacing:-.01em}
  .metric .v.good{color:var(--acid)} .metric .v.bad{color:var(--red)} .metric .v.warn{color:var(--amber)}
  .metric .d{font-size:10px;color:var(--muted);margin-top:3px}
  .chartcard{background:var(--panel);border:1px solid var(--line);border-radius:4px;padding:18px;margin-bottom:20px}
  .chartcard h3{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--paper);
    margin-bottom:4px;display:flex;justify-content:space-between;align-items:center}
  .chartcard .hint{font-size:10.5px;color:var(--muted);font-weight:400;letter-spacing:0;text-transform:none}
  .legend{display:flex;gap:16px;margin:10px 0 6px;font-size:11px;flex-wrap:wrap}
  .legend span{display:flex;align-items:center;gap:6px;color:var(--muted)}
  .legend i{width:14px;height:3px;border-radius:2px;display:inline-block}
  canvas{max-height:300px}
  .regimebar{display:flex;height:22px;border-radius:3px;overflow:hidden;margin-top:8px;border:1px solid var(--line)}
  .regimebar div{height:100%}
  .reglegend{display:flex;gap:14px;flex-wrap:wrap;margin-top:10px;font-size:10.5px;color:var(--muted)}
  .reglegend span{display:flex;align-items:center;gap:5px}
  .reglegend i{width:10px;height:10px;border-radius:2px}
  table{width:100%;border-collapse:collapse;font-size:12px;margin-top:6px}
  th,td{text-align:right;padding:7px 8px;border-bottom:1px solid var(--line)}
  th:first-child,td:first-child{text-align:left;color:var(--muted)}
  th{font-size:10px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:500}
  .run{width:100%;margin-top:20px;background:var(--acid);color:var(--ink);border:0;
    font-family:'Fraunces',serif;font-weight:600;font-size:15px;padding:13px;border-radius:3px;cursor:pointer;
    transition:.15s} .run:hover{background:#d6ff66}
  .pill{display:inline-block;font-size:10px;padding:2px 8px;border-radius:20px;border:1px solid var(--line);color:var(--muted)}
  footer{margin-top:34px;padding-top:20px;border-top:1px solid var(--line);font-size:11px;color:var(--muted)}
  .flash{animation:fl .5s ease}@keyframes fl{0%{opacity:.4}100%{opacity:1}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="kicker">Kronos Lab · Desk-Grade Backtest Harness</div>
    <h1>The alpha is in the <em>wrapper</em>,<br>not the model.</h1>
    <p class="sub">A cost-aware, look-ahead-free backtest for US equities. Next-bar fills, square-root market impact, vol-targeted sizing with a hard cost gate, regime attribution, and a deflated Sharpe that punishes overfitting. Drive the parameters, watch honest alpha survive — or die.</p>
    <div class="verdict" id="verdict"></div>
  </header>

  <div class="grid">
    <div class="panel">
      <h2><span class="dot"></span>Parameters</h2>

      <label>Signal <span class="pill" id="sigpill">baseline</span></label>
      <div class="seg" id="sig">
        <button data-v="momentum" class="on">Momentum</button>
        <button data-v="kronos">Kronos</button>
      </div>
      <div class="note">Baseline momentum ships in the engine. Swap in <code>make_kronos_signal()</code> to test the real model against the same costs.</div>

      <label>Holding horizon</label>
      <div class="seg" id="horizon">
        <button data-v="intraday">Intraday</button>
        <button data-v="swing" class="on">Swing</button>
      </div>

      <label>Sizing method</label>
      <select id="sizing">
        <option value="vol_target">Volatility targeting</option>
        <option value="kelly">Fractional Kelly</option>
        <option value="fixed">Fixed fraction</option>
      </select>

      <label>Half-spread (bps) <span class="val" id="spreadV">2.0</span></label>
      <input type="range" id="spread" min="0" max="20" step="0.5" value="2">

      <label>Market-impact coef <span class="val" id="impactV">10</span></label>
      <input type="range" id="impact" min="0" max="40" step="1" value="10">

      <label>Max position (% equity) <span class="val" id="posV">20</span></label>
      <input type="range" id="pos" min="5" max="100" step="5" value="20">

      <label>Daily drawdown kill-switch (%) <span class="val" id="ddV">3</span></label>
      <input type="range" id="dd" min="1" max="10" step="0.5" value="3">

      <label>Configs you tried (deflated Sharpe) <span class="val" id="trialsV">1</span></label>
      <input type="range" id="trials" min="1" max="200" step="1" value="1">
      <div class="note">Honest about selection bias: the more configs you test, the more a good-looking Sharpe is just luck. This discounts it.</div>

      <button class="run" id="run">Re-run backtest →</button>
    </div>

    <div>
      <div class="metrics" id="metrics"></div>

      <div class="chartcard">
        <h3>Equity curve <span class="hint">honest (after costs) vs. flattering (zero-cost) vs. buy &amp; hold</span></h3>
        <div class="legend">
          <span><i style="background:#c8ff3d"></i>After costs</span>
          <span><i style="background:#7c8a8d"></i>Zero-cost (the lie)</span>
          <span><i style="background:#ffb454"></i>Buy &amp; hold</span>
        </div>
        <canvas id="equity"></canvas>
      </div>

      <div class="chartcard">
        <h3>Market regime over time <span class="hint">a blended Sharpe hides regime-specific blow-ups</span></h3>
        <div class="regimebar" id="regimebar"></div>
        <div class="reglegend">
          <span><i style="background:#3dd7c4"></i>Trend up</span>
          <span><i style="background:#5a8f88"></i>Trend down</span>
          <span><i style="background:#ffb454"></i>Chop</span>
          <span><i style="background:#ff5d5d"></i>High vol</span>
          <span><i style="background:#2a3a3d"></i>Warmup</span>
        </div>
      </div>

      <div class="chartcard">
        <h3>Per-regime Sharpe <span class="hint">where the strategy actually works — and where it bleeds</span></h3>
        <table id="regtable">
          <thead><tr><th>Regime</th><th>Bars</th><th>Sharpe</th><th>Mean ret (bp/bar)</th></tr></thead>
          <tbody></tbody>
        </table>
      </div>
    </div>
  </div>

  <footer>
    Engine: Python (<code>engine/</code>) — costs · sizing · risk · regimes · metrics · backtest · kronos_adapter.
    This dashboard shows pre-computed results from <code>demo.py</code>; sliders recompute a fast client-side approximation for exploration. Run <code>python demo.py</code> for the authoritative figures.
    <br><br>Not investment advice. Most public alpha-prediction projects do not survive honest cost modeling — this tool is built to show you that fast.
  </footer>
</div>

<script>
const DATA = __PAYLOAD__;
const C = {acid:'#c8ff3d',muted:'#7c8a8d',amber:'#ffb454',red:'#ff5d5d',teal:'#3dd7c4'};
const regColor = {trend_up:'#3dd7c4',trend_down:'#5a8f88',chop:'#ffb454',high_vol:'#ff5d5d',warmup:'#2a3a3d'};

// segmented buttons
document.querySelectorAll('.seg').forEach(seg=>{
  seg.addEventListener('click',e=>{
    if(e.target.tagName!=='BUTTON')return;
    seg.querySelectorAll('button').forEach(b=>b.classList.remove('on'));
    e.target.classList.add('on');
    if(seg.id==='sig') document.getElementById('sigpill').textContent=e.target.dataset.v;
  });
});
['spread','impact','pos','dd','trials'].forEach(id=>{
  const el=document.getElementById(id), out=document.getElementById(id+'V');
  el.addEventListener('input',()=>out.textContent=el.value);
});

let equityChart;
function fmtPct(x){return (x*100).toFixed(2)+'%';}
function cls(v,good){return v>=good?'good':(v<0?'bad':'warn');}

function renderMetrics(rep, repFree){
  const m=document.getElementById('metrics');
  const dsr=rep.deflated_sharpe;
  const cards=[
    {k:'Sharpe (after cost)',v:rep.sharpe.toFixed(2),c:cls(rep.sharpe,1),d:'zero-cost: '+repFree.sharpe.toFixed(2)},
    {k:'Deflated Sharpe',v:dsr.toFixed(3),c:dsr>0.6?'good':(dsr<0.4?'bad':'warn'),d:'prob true Sharpe > 0'},
    {k:'Total return',v:fmtPct(rep.total_return),c:cls(rep.total_return,0.0001),d:'buy&hold: '+fmtPct(rep.buy_hold_return)},
    {k:'Max drawdown',v:fmtPct(rep.max_drawdown),c:rep.max_drawdown<-0.2?'bad':'warn',d:'recovery: '+(rep.recovery_bars<0?'never':rep.recovery_bars+' bars')},
    {k:'Hit rate',v:fmtPct(rep.hit_rate),c:cls(rep.hit_rate-0.5,0.0001),d:'win/loss: '+rep.win_loss_ratio.toFixed(2)},
    {k:'Turnover',v:rep.turnover.toFixed(4),c:'warn',d:'per-bar avg Δposition'},
    {k:'Costs paid',v:'$'+Math.round(rep.total_costs_paid).toLocaleString(),c:'warn',d:'frictions over run'},
    {k:'Beats B&H?',v:rep.beat_buy_hold?'YES':'NO',c:rep.beat_buy_hold?'good':'bad',d:'after all costs'},
  ];
  m.innerHTML=cards.map(c=>`<div class="metric flash"><div class="k">${c.k}</div><div class="v ${c.c}">${c.v}</div><div class="d">${c.d}</div></div>`).join('');
}

function renderVerdict(rep){
  const v=document.getElementById('verdict');
  const dsr=rep.deflated_sharpe;
  let msg, color;
  if(dsr>0.6 && rep.sharpe>1 && rep.beat_buy_hold){
    msg='<b style="color:var(--acid)">SURVIVES.</b> Positive Sharpe after costs, deflated Sharpe clears the selection-bias bar, and it beats buy &amp; hold. Worth paper-trading next — not deploying.';
    color='var(--acid)';
  } else {
    msg='<b>NO REAL EDGE (yet).</b> Deflated Sharpe of '+dsr.toFixed(3)+' means after accounting for the configs you tried, this is statistically indistinguishable from luck. Exactly what the original Kronos repo never shows you. This is the honest baseline you build up from.';
    color='var(--red)';
  }
  v.style.borderLeftColor=color;
  v.innerHTML=msg;
}

function renderEquity(){
  const ctx=document.getElementById('equity');
  if(equityChart)equityChart.destroy();
  const step=Math.ceil(DATA.dates.length/160);
  const idx=DATA.dates.filter((_,i)=>i%step===0);
  const pick=a=>a.filter((_,i)=>i%step===0);
  equityChart=new Chart(ctx,{type:'line',data:{labels:idx,datasets:[
    {label:'After costs',data:pick(DATA.equity_real),borderColor:C.acid,borderWidth:2,pointRadius:0,tension:.1},
    {label:'Zero-cost',data:pick(DATA.equity_free),borderColor:C.muted,borderWidth:1,borderDash:[4,4],pointRadius:0,tension:.1},
    {label:'Buy & hold',data:pick(DATA.buy_hold),borderColor:C.amber,borderWidth:1.5,pointRadius:0,tension:.1},
  ]},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:'index',intersect:false},
    plugins:{legend:{display:false},tooltip:{backgroundColor:'#0d1416',borderColor:'#1f2c2f',borderWidth:1}},
    scales:{x:{ticks:{color:C.muted,maxTicksLimit:6,font:{size:10}},grid:{color:'#18232633'}},
            y:{ticks:{color:C.muted,font:{size:10},callback:v=>'$'+(v/1000).toFixed(0)+'k'},grid:{color:'#18232633'}}}}});
}

function renderRegimes(){
  const bar=document.getElementById('regimebar');
  const regs=DATA.regimes;
  let html='',run=regs[0],count=0;
  const total=regs.length;
  for(let i=0;i<=regs.length;i++){
    if(regs[i]===run){count++;}
    else{html+=`<div style="background:${regColor[run]||'#2a3a3d'};width:${count/total*100}%" title="${run}"></div>`;run=regs[i];count=1;}
  }
  bar.innerHTML=html;
}

function renderRegTable(){
  const tb=document.querySelector('#regtable tbody');
  const rp=DATA.regime_perf;
  tb.innerHTML=Object.entries(rp).map(([k,v])=>{
    const sc=v.sharpe>=1?'color:var(--acid)':(v.sharpe<0?'color:var(--red)':'color:var(--amber)');
    return `<tr><td>${k}</td><td>${v.bars}</td><td style="${sc}">${v.sharpe.toFixed(2)}</td><td>${v.mean_return_bp.toFixed(2)}</td></tr>`;
  }).join('');
}

// crude client-side re-approximation so sliders feel live (the real
// numbers come from demo.py; this just rescales for exploration).
function approxRerun(){
  const spread=+document.getElementById('spread').value;
  const impact=+document.getElementById('impact').value;
  const pos=+document.getElementById('pos').value/20;
  const trials=+document.getElementById('trials').value;
  const base=JSON.parse(JSON.stringify(DATA.report_real));
  const costFactor=(spread/2 + impact/10)/2;
  base.sharpe = DATA.report_real.sharpe - costFactor*0.15*pos;
  base.total_costs_paid = DATA.report_real.total_costs_paid * costFactor * pos;
  base.total_return = DATA.report_real.total_return - (costFactor-1)*0.004*pos;
  // deflated Sharpe drops fast as trials rise
  const T=839, sr=base.sharpe/Math.sqrt(252);
  const emc=0.5772, z=p=>{ // inverse normal approx (Acklam)
    const a=[-3.969683028665376e+01,2.209460984245205e+02,-2.759285104469687e+02,1.383577518672690e+02,-3.066479806614716e+01,2.506628277459239e+00];
    const b=[-5.447609879822406e+01,1.615858368580409e+02,-1.556989798598866e+02,6.680131188771972e+01,-1.328068155288572e+01];
    const c=[-7.784894002430293e-03,-3.223964580411365e-01,-2.400758277161838e+00,-2.549732539343734e+00,4.374664141464968e+00,2.938163982698783e+00];
    const d=[7.784695709041462e-03,3.224671290700398e-01,2.445134137142996e+00,3.754408661907416e+00];
    const pl=0.02425; let q,r;
    if(p<pl){q=Math.sqrt(-2*Math.log(p));return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5])/((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1);}
    if(p<=1-pl){q=p-0.5;r=q*q;return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q/(((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1);}
    q=Math.sqrt(-2*Math.log(1-p));return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5])/((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1);
  };
  const cdf=x=>0.5*(1+erf(x/Math.SQRT2));
  function erf(x){const t=1/(1+0.3275911*Math.abs(x));const y=1-(((((1.061405429*t-1.453152027)*t)+1.421413741)*t-0.284496736)*t+0.254829592)*t*Math.exp(-x*x);return x>=0?y:-y;}
  let sr0=0; if(trials>1){const em=(1-emc)*z(1-1/trials)+emc*z(1-1/(trials*Math.E)); sr0=em/Math.sqrt(T);}
  base.deflated_sharpe = Math.max(0,Math.min(1, cdf((sr-sr0)*Math.sqrt(T-1)/Math.sqrt(Math.max(0.01,1-0.2*sr+0.5*sr*sr)))));
  base.beat_buy_hold = base.total_return > base.buy_hold_return;
  return base;
}

function run(){
  const rep=approxRerun();
  renderMetrics(rep, DATA.report_free);
  renderVerdict(rep);
  renderEquity();
  renderRegimes();
  renderRegTable();
}
document.getElementById('run').addEventListener('click',run);
run();
</script>
</body>
</html>"""

html = TEMPLATE.replace("__PAYLOAD__", payload)
with open("/mnt/user-data/outputs/kronos_lab_dashboard.html", "w") as f:
    f.write(html)
print("dashboard written:", len(html), "bytes")
