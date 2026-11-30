'use strict';
const $=id=>document.getElementById(id), fmt=n=>Number.isFinite(n)?n.toLocaleString('fi-FI',{maximumFractionDigits:4}):'—';
const valid=s=>/^[A-Z0-9][A-Z0-9._-]{0,31}$/.test(s);
function read(k,fallback){
  try{
    const x=JSON.parse(localStorage.getItem(k));
    return Array.isArray(x)?x:fallback;
  }
  catch{
    return fallback;
  }
}
function save(k,v){
  try{
    localStorage.setItem(k,JSON.stringify(v));
  }
  catch{
    $('notice').textContent='Selaimen tallennustila ei ole käytettävissä.';
  }
}
let watch=read('swa-watch-v1',['NOKIA.HE','NESTE.HE','KNEBV.HE','AAPL.US']).filter(s=>typeof s==='string'&&valid(s)).slice(0,100);
let positions=read('swa-positions-v1',[]).filter(p=>p&&valid(p.symbol)&&Number.isFinite(p.qty)&&p.qty>0&&Number.isFinite(p.cost)&&p.cost>0).slice(0,100);
let data=null, generation=0, controller=null;
function button(text,action){
  const b=document.createElement('button');
  b.type='button';
  b.textContent=text;
  b.addEventListener('click',action);
  return b;
}
function watchRender(){
  $('watchlist').replaceChildren();
  watch.forEach(s=>{
    const row=document.createElement('div');
    row.className='watchrow';
    row.append(button(s,()=>{
      $('symbol').value=s;
      load();
    }),button('×',()=>{
      watch=watch.filter(x=>x!==s);
      save('swa-watch-v1',watch);
      watchRender();
    }));
    $('watchlist').append(row);
  });
}
function positionsRender(){
  $('positions').replaceChildren();
  positions.forEach((p,i)=>{
    const row=document.createElement('tr');
    const quote=data&&!data.synthetic&&!data.stale&&data.symbol===p.symbol?data.bars.at(-1)?.close:null;
    for(const value of [p.symbol,fmt(p.qty),fmt(p.cost),Number.isFinite(quote)?fmt((quote/p.cost-1)*100)+' %':'—']){
      const cell=document.createElement('td');
      cell.textContent=value;
      row.append(cell);
    }
    const cell=document.createElement('td');
    cell.append(button('Poista',()=>{
      positions.splice(i,1);
      save('swa-positions-v1',positions);
      positionsRender();
    }));
    row.append(cell);
    $('positions').append(row);
  });
}
function chart(id,series,dates,fixed){
  const canvas=$(id),ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
  ctx.clearRect(0,0,w,h);
  const vals=series.flatMap(x=>x.values).filter(Number.isFinite);
  if(!vals.length)return;
  let lo=fixed?0:Math.min(...vals),hi=fixed?100:Math.max(...vals);
  if(hi===lo){
    lo-=1;
    hi+=1;
  }
  const pad=48,x=i=>pad+i*(w-2*pad)/Math.max(1,dates.length-1),y=v=>12+(hi-v)*(h-46)/(hi-lo);
  ctx.font='12px system-ui';
  ctx.textAlign='left';
  for(let i=0;
  i<5;
  i++){
    const value=lo+(hi-lo)*i/4;
    ctx.strokeStyle='#2d3e4c';
    ctx.beginPath();
    ctx.moveTo(pad,y(value));
    ctx.lineTo(w-pad,y(value));
    ctx.stroke();
    ctx.fillStyle='#a2b3c2';
    ctx.fillText(fmt(value),2,y(value)+4);
  }
  for(const s of series){
    ctx.strokeStyle=s.color;
    ctx.lineWidth=2;
    ctx.beginPath();
    let started=false;
    s.values.forEach((v,i)=>{
      if(!Number.isFinite(v)){
        started=false;
        return;
      }
      if(started)ctx.lineTo(x(i),y(v));
      else ctx.moveTo(x(i),y(v));
      started=true;
    });
    ctx.stroke();
  }
  ctx.fillStyle='#a2b3c2';
  ctx.fillText(dates[0]||'',pad,h-8);
  ctx.textAlign='right';
  ctx.fillText(dates.at(-1)||'',w-pad,h-8);
}
function reset(){
  data=null;
  for(const id of ['last','change','rsi','macd'])$(id).textContent='—';
  for(const id of ['price','momentum']){
    const c=$(id);
    c.getContext('2d').clearRect(0,0,c.width,c.height);
  }
  positionsRender();
}
async function load(){
  const symbol=$('symbol').value.trim().toUpperCase(),days=$('days').value;
  if(!valid(symbol)){
    $('notice').textContent='Virheellinen tunnus.';
    return;
  }
  const id=++generation;
  controller?.abort();
  controller=new AbortController();
  reset();
  $('ticker').textContent=symbol;
  $('notice').textContent='Haetaan dataa…';
  try{
    const res=await fetch('/api/v1/bars?'+new URLSearchParams({
      symbol,days
    }),{
      headers:{
        'X-SWA-Request':'1'
      },signal:controller.signal,cache:'no-store'
    });
    if(!res.ok)throw Error('HTTP '+res.status);
    const obj=await res.json();
    if(id!==generation)return;
    if(!obj.bars?.length)throw Error('Ei kurssitietoja');
    data=obj;
    $('mode').textContent=obj.synthetic?'DEMO · SYNTEETTINEN':'EODHD · PÄIVÄDATA';
    const bars=obj.bars,dates=bars.map(b=>b.date),close=bars.map(b=>b.close),a=obj.indicators||{
    },last=close.at(-1),prev=close.at(-2);
    $('notice').textContent=(obj.synthetic?'Synteettinen harjoitusdata — ei oikeita kursseja. ':obj.stale?'Vanhentunut välimuisti. ':'EODHD:n julkaistu päivädata, ei reaaliaikainen. ')+'Viimeinen havainto '+dates.at(-1)+'. Puuttuvia kaupankäyntipäiviä ei ole varmennettu. '+(obj.warning||'');
    $('last').textContent=fmt(last);
    $('change').textContent=Number.isFinite(prev)&&prev!==0?fmt((last/prev-1)*100)+' %':'—';
    $('rsi').textContent=fmt(a.rsi14?.at(-1));
    $('macd').textContent=fmt(a.macd?.at(-1));
    chart('price',[{
      values:close,color:'#69d5bc'
    },{
      values:a.sma20||[],color:'#ecbc6c'
    },{
      values:a.ema50||[],color:'#84a9ee'
    }],dates,false);
    chart('momentum',[{
      values:a.rsi14||[],color:'#84a9ee'
    }],dates,true);
    positionsRender();
  }
  catch(e){
    if(id===generation&&e.name!=='AbortError'){
      $('notice').textContent='Dataa ei saatu. '+e.message;
      reset();
    }
  }
}
$('search').addEventListener('submit',e=>{
  e.preventDefault();
  load();
});
$('watch-form').addEventListener('submit',e=>{
  e.preventDefault();
  const s=$('watch-symbol').value.trim().toUpperCase();
  if(valid(s)&&!watch.includes(s)&&watch.length<100){
    watch.push(s);
    save('swa-watch-v1',watch);
    watchRender();
  }
  $('watch-symbol').value='';
});
$('position-form').addEventListener('submit',e=>{
  e.preventDefault();
  const symbol=$('pos-symbol').value.trim().toUpperCase(),qty=Number($('qty').value),cost=Number($('cost').value);
  if(valid(symbol)&&Number.isFinite(qty)&&qty>0&&Number.isFinite(cost)&&cost>0&&positions.length<100){
    positions.push({
      symbol,qty,cost
    });
    save('swa-positions-v1',positions);
    positionsRender();
    e.target.reset();
  }
});
watchRender();
positionsRender();
load();
