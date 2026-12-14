const el = id => document.getElementById(id);
const sum = a => a.reduce((v,x)=>v+x,0);
const minutes = x => x == null ? '—' : x < 1 ? 'under 1m' : n(x)+'m';
const duration = x => x>=86400 ? (x/86400).toFixed(1)+' days' : x>=3600 ? (x/3600).toFixed(1)+'h' : x>=60 ? n(x/60)+'m' : n(x)+'s';
const cells = rows => '<div class="mosaic">'+rows.map(([v,l])=>`<div><strong>${esc(v)}</strong>${esc(l)}</div>`).join('')+'</div>';
const chips = obj => Object.entries(obj).map(([k,v])=>`<span class="chip">${esc(k)} <b>${n(v)}</b></span>`).join('');
const period = D => D.year || 'Selected years';
const motion = !matchMedia('(prefers-reduced-motion: reduce)').matches;
let raceTimer, active, slides, page;
function view(D){
  if(!el('privacy').checked) return D;
  return {...D, me:'', people:D.people.map((p,i)=>({...p,name:'Friend '+(i+1)})),
    groups:D.groups.map((g,i)=>({...g,name:'Group '+(i+1), quiet:g.quiet.map((_,j)=>'Member '+(j+1)),
      leaders:Object.fromEntries(Object.entries(g.leaders).map(([k,[who,v]])=>[k,[who==='You'?'You':'Member',v]]))}))};
}

function awards(P){
  const eligible=P.filter(p=>p.samples>=3);
  const cards=[];
  function win(title,list,score,detail){
    if(!list.length) return;
    const x=list.reduce((a,b)=>score(b)>score(a)?b:a);
    cards.push(`<button data-p="${P.indexOf(x)}"><small>${title}</small><strong>${esc(x.name)}</strong>${detail(x)}</button>`);
  }
  win('⚡ The Flash',eligible,p=>-p.their_reply,p=>minutes(p.their_reply)+' median reply');
  if(eligible.length>1) win('👻 The Ghost',eligible,p=>p.their_reply,p=>minutes(p.their_reply)+' median reply');
  for(const [title,key,unit] of [
    ['🌙 Midnight Buddy','night','messages before 5am'],['😂 The Comedian','fun','laughs from you'],
    ['🎙 The Podcaster','audio','of audio received'],['📢 The Spammer','run','in a row from them'],
    ['❤️ The Real One','days','days in touch'],['🪦 The Comeback','gap','between messages'],
    ['📸 The Photographer','photos','photos from them']]){
    win(title,P.filter(p=>p[key]>(key==='run'?1:0)),p=>p[key],p=>
      (['audio','gap'].includes(key)?duration(p[key]):n(p[key]))+' '+unit);
  }
  win('🤝 Perfect Balance',P.filter(p=>p.total>=20 && p.sent && p.received),
    p=>-Math.abs(p.sent/p.total-.5),p=>pct(p.sent,p.total)+'% from you');
  return `<section><h2>Friendship awards</h2><p class="quip">Tap a winner to explore your chat. Reply awards need three replies within six hours. Balance needs 20 messages.</p><div class="mosaic">${cards.join('')}</div></section>`;
}

function personality(D){
  const {stats:s,media}=D.insights, sent=D.sent||1;
  const traits=[
    ['Voice Note Addict',(media.Audio||0)/sent/.12,'audio messages sent',media.Audio||0],
    ['Night Owl',s.night/sent/.25,'sent between midnight and 5am',s.night],
    ['The Double Texter',s.double/sent/.5,'follow-ups before a reply',s.double],
    ['The Essay Writer',(s.words||0)/sent/14,'words per sent message',Math.round((s.words||0)/sent)],
    ['Social Butterfly',D.people.length/60,'chats with activity',D.people.length],
    ['The Inner Circle',D.people[0].total/(D.sent+D.received),'% of messages in your top chat',pct(D.people[0].total,D.sent+D.received)]];
  return traits.sort((a,b)=>b[1]-a[1])[0];
}

function monthRange(D){
  return Object.keys(D.years).flatMap(y=>MONTHS.map((_,i)=>y+'-'+String(i+1).padStart(2,'0')))
    .filter(m=>m>=D.first.slice(0,7)&&m<=D.last.slice(0,7));
}
function evolution(D){
  const months=monthRange(D), P=D.people, half=Math.floor(months.length/2);
  const delta=P.map(p=>sum(months.slice(-half).map(m=>p.monthly[m]||0))-sum(months.slice(0,half).map(m=>p.monthly[m]||0)));
  const changes=[];
  if(half) for(const dir of [1,-1]){
    const i=argmax(delta.map(d=>d*dir));
    if(delta[i]*dir>0) changes.push([P[i].name,(dir>0?'Biggest rise · +':'Biggest drop · ')+n(delta[i])+' messages']);
  }
  const fresh=P.map((p,i)=>p.new?`<button data-p="${i}">${esc(p.name)}</button>`:'').join('');
  return `<section><h2>Friendship timeline</h2>
    ${half?`<p class="quip">First ${half} vs last ${half} months with coverage. Partial months count.</p>${cells(changes)}`:''}
    <details><summary>First recorded in this period (${P.filter(p=>p.new).length})</summary>${fresh||'No new chats'}</details>
    <h3>Compare monthly messages</h3>
    <div class="picks">${[0,1,2].map(j=>`<select aria-label="Chat ${j+1}" onchange="graph()"> <option value="">Choose a chat</option>${P.map((p,i)=>`<option value="${i}" ${j===i?'selected':''}>${esc(p.name)}</option>`).join('')}</select>`).join('')}</div>
    <div id="graph"></div>
    <div class="controls"><button id="play" onclick="playRace()">Play rankings</button>
    <input aria-label="Month" type="range" id="month" min="0" max="${months.length-1}" value="0" oninput="race()"><strong id="stamp"></strong></div>
    <div id="race"></div>
    <details><summary>Monthly leaders</summary>${months.map(m=>{
      const i=argmax(P.map(p=>p.monthly[m]||0)),p=P[i];
      return `<p>${m} · ${p.monthly[m]?esc(p.name)+' · '+n(p.monthly[m]):'No messages'}</p>`;
    }).join('')}</details></section>`;
}
function graph(){
  const months=monthRange(active);
  const series=Array.from(document.querySelectorAll('.picks select'),s=>active.people[s.value]);
  const max=Math.max(1,...series.flatMap(p=>Object.values(p?.monthly||{})));
  el('graph').innerHTML=`<svg viewBox="0 0 660 190" role="img" aria-label="Monthly messages, maximum ${max}">
    ${[20,90,160].map(y=>`<path stroke="var(--line)" d="M15 ${y}H645"/>`).join('')}
    ${series.map((p,j)=>{
      if(!p)return '';
      const pts=months.map((m,i)=>[15+i*630/Math.max(1,months.length-1),160-140*(p.monthly[m]||0)/max]);
      return `<g style="color:${['var(--green)','var(--accent)','#9660da'][j]}"><polyline fill="none" stroke="currentColor" stroke-width="3" points="${pts.join(' ')}"/>${pts.map(([x,y],i)=>`<circle cx="${x}" cy="${y}" r="5" fill="currentColor"><title>${esc(p.name)} · ${months[i]} · ${p.monthly[months[i]]||0}</title></circle>`).join('')}</g>`;
    }).join('')}</svg><div class="axis"><span>${months[0]}</span> <span>Peak · ${n(max)}</span> <span>${months[months.length-1]}</span></div>`;
}
function race(){
  const m=monthRange(active)[el('month').value];
  el('stamp').textContent=m;
  const rows=active.people.map((p,i)=>[i,p.monthly[m]||0]).filter(r=>r[1]).sort((a,b)=>b[1]-a[1]).slice(0,6);
  const root=el('race');
  root.style.height=Math.max(1,rows.length)*39+'px';
  for(const bar of [...root.children]) if(!rows.some(([i])=>i===+bar.dataset.p))bar.remove();
  rows.forEach(([i,v],rank)=>{
    let bar=root.querySelector('[data-p="'+i+'"]');
    if(!bar){
      bar=document.createElement('button');bar.dataset.p=i;
      bar.innerHTML='<i></i><span></span><b></b>';root.append(bar);
      bar.querySelector('span').textContent=active.people[i].name;
      bar.getBoundingClientRect();
    }
    bar.style.transform='translateY('+rank*39+'px)';
    bar.firstChild.style.width=100*v/rows[0][1]+'%';
    bar.lastChild.textContent=n(v);
  });
}
function playRace(){
  const slider=el('month');
  if(raceTimer){clearInterval(raceTimer);raceTimer=null;el('play').textContent='Play rankings';return}
  if(slider.value===slider.max)slider.value=0;
  race();el('play').textContent='Pause';
  raceTimer=setInterval(()=>{
    if(slider.value===slider.max)return playRace();
    slider.stepUp();race();
  },1200);
}
function ramadan(D){
  const fmt=new Intl.DateTimeFormat('en-u-ca-islamic-civil',{month:'numeric',timeZone:'UTC'});
  if(fmt.resolvedOptions().calendar!=='islamic-civil')return '<p>Ramadan estimates need Islamic calendar support in this browser.</p>';
  const {dates,suhoor}=D.insights;
  let other=0, rest=0, dawn=0, during=0;
  const days=[];
  for(let t=Date.parse(D.first);t<=Date.parse(D.last);t+=86400000){
    const date=new Date(t).toISOString().slice(0,10);
    if(!(date.slice(0,4) in D.years))continue;
    const v=dates[date]||0;
    if(+fmt.formatToParts(t).find(x=>x.type==='month').value===9){
      days.push([date,v]);during+=v;dawn+=suhoor[date]||0;
    }else{other++;rest+=v}
  }
  if(!days.length)return '<p>No Ramadan dates in this period.</p>';
  const max=Math.max(1,...days.map(r=>r[1]));
  return cells([[(during/days.length).toFixed(1),'messages per Ramadan day'],[other?(rest/other).toFixed(1):'—','per other day'],[dawn,'sent around suhoor · 3–6am']])+
    '<div class="dawn">'+days.map(([d,v])=>`<button title="${d} · ${v}" onclick="this.parentNode.nextElementSibling.textContent=this.title" style="opacity:${.18+.82*v/max}" aria-label="${d} · ${v}"></button>`).join('')+'</div><small>Tap a day for its count. Civil calendar estimate. Local dates and suhoor times vary.</small>';
}
function extras(D){
  const {stats:s,media,languages,terms,laughs,peak,known}=D.insights;
  const reach=Object.values(D.reach), total=D.sent+D.received;
  const [title,,reason,v]=personality(D);
  const top=sum(D.people.slice(0,3).map(p=>p.total));
  return `<section><div class="kicker">Your texting personality · just for fun</div><h2>${title}</h2>
    <p class="quip">${n(v)} ${reason}</p>
    ${cells([[n(s.words||0),'words sent'],[n(s.characters||0),'characters sent'],[((s.words||0)/80000).toFixed(2),'80,000-word books'],
      [pct(top,total)+'%','in your top three chats'],[(sum(reach)/reach.length).toFixed(1),'people per active day'],
      [n(peak[1]),'messages at '+peak[0]],[duration(D.silence),'longest gap in direct chats'],
      [n(s.session),'messages in one chat with no gap over 30m'],[n(sum(D.weekdays.slice(0,5))),'weekday messages'],[n(sum(D.weekdays.slice(5))),'weekend messages']])}
    <details><summary>People per day</summary><div class="scroll">${Object.entries(D.reach).sort().map(([d,v])=>`<p>${d} · ${v}</p>`).join('')}</div></details>
    <h3>Media you sent</h3>${chips(media)||'None'}
    <p>${known?duration(s.audio)+' across '+known+' audio messages with recorded durations.':'No recorded audio durations.'} Audio includes voice notes and other audio files.</p>
    </section><section><h2>Darija & friends</h2><p class="quip">Estimated from common words and scripts in sent texts. Mixed languages and dialects can be misclassified.</p>
    ${chips(languages)}<h3>Darija favourites</h3>${chips(terms)||'No words from the built-in list.'}
    <h3>Your laugh in numbers</h3>${chips(laughs)}<p>Messages containing each style. Longest run of h’s · ${n(s.longest||0)}</p>
    <h3>Ramadan rhythm</h3>${ramadan(D)}</section>`;
}

function detail(x,group,i){
  if(group){
    const monthly={};
    for(const [day,v] of Object.entries(x.daily)){
      const m=day.slice(0,7); monthly[m]=(monthly[m]||0)+v;
    }
    return `<h3>Who carried the chat?</h3>${cells(Object.entries(x.leaders).map(([title,[who,v]])=>[who,title+' · '+n(v)+(title==='Most messages'?' · '+pct(v,x.total)+'%':'')]).concat([[n(x.peak[1]),'peak hour · '+x.peak[0]]]))}
      ${x.quiet.length?`<details><summary>Current members with no recorded posts (${x.quiet.length})</summary>${x.quiet.map(esc).join(', ')}<p>Membership may have changed during the period.</p></details>`:''}
      <h3>Monthly activity</h3>${Object.entries(monthly).sort().map(([m,v])=>`<p>${m} <meter min="0" max="${Math.max(...Object.values(monthly))}" value="${v}"></meter> ${n(v)}</p>`).join('')}`;
  }
  return cells([[minutes(x.their_reply),'their typical reply'],[duration(x.gap),'longest gap'],[x.icon||'—','signature emoji'],[n(x.fun),'laughs from you'],[pct(x.night,x.total)+'%','midnight to 5am']])+
    `<button class="primary" onclick="story(${i})">Friendship card & download ↗</button>`;
}
function comparisons(){
  const years=Object.keys(ALL).filter(k=>k!=='all');
  if(years.length<2)return '';
  return `<section><h2>Year by year</h2><table><tr><th>Year</th><th>Chats</th><th>Sent</th><th>Received</th><th>Change</th></tr>${years.map((y,i)=>{
    const d=ALL[y],old=ALL[y-1],base=old&&old.sent+old.received;
    return `<tr><td>${y}</td><td>${n(d.people.length)}</td><td>${n(d.sent)}</td><td>${n(d.received)}</td><td>${base?n(100*((d.sent+d.received)/base-1))+'%':'—'}</td></tr>`;
  }).join('')}</table><small>Direct messages compared with the previous calendar year. Coverage can vary.</small></section>`;
}

function story(i){
  const D=active,p=D.people[i],best=D.people[0],s=D.insights?.stats;
  const friendship=x=>['You & '+x.name,n(x.total),'messages exchanged',[
    x.days+' days together · '+x.streak+' day streak',
    'Replies   You '+minutes(x.reply)+' / Them '+minutes(x.their_reply),
    pct(x.i_start,x.i_start+x.they_start)+'% started by you',
    pct(x.night,x.total)+'% midnight–5am · '+x.fun+' laughs',
    'Longest gap   '+duration(x.gap),'Signature   '+(x.icon||'—')]];
  const groupCard=g=>[g.name,n(g.total),'group messages',[n(g.sent)+' from you',g.members+' active posters',g.days+' active days']];
  slides=!best?D.groups.map(groupCard):p?[friendship(p)]:[
    ['Your year in chats',n(D.sent+D.received),'messages exchanged',[n(D.people.length)+' people',D.active_days+' active days',D.streak+' days in a row']],
    ['Your texting style',personality(D)[0],'',[n(s.words||0)+' words sent',n(D.media)+' media messages',n(D.laughs)+' laughs']],
    friendship(best),
    ['Your peak',hh(argmax(D.hours)),'your busiest hour of day',[n(D.best_day_n)+' messages on '+D.best_day,'Favourite emoji   '+(D.emoji[0]?.[0]||'—')]],
    ...D.groups.slice(0,1).map(groupCard)];
  page=0;paint();el('story').showModal();
}
function paint(step=0){
  page=(page+step+slides.length)%slides.length;
  const c=el('poster'),g=c.getContext('2d'),style=getComputedStyle(document.body);
  const [heading,value,caption,lines]=slides[page];
  g.fillStyle='#141521';g.fillRect(0,0,1080,1920);
  const accent=style.getPropertyValue('--recv');
  for(let i=0;i<8;i++){
    g.strokeStyle=i%2?accent:style.getPropertyValue('--accent');g.lineWidth=22;
    g.beginPath();g.arc(940,30,100+i*48,0,7);g.stroke();
  }
  function line(text,y,size,color='#fff'){
    g.fillStyle=color;g.font='bold '+size+'px system-ui';g.fillText(text,80,y,920);
  }
  line('WHATSAPP   /   '+period(active),180,38,accent);
  line(heading,580,78);line(value,830,168,accent);line(caption,925,54);
  lines.forEach((l,i)=>line(l,1110+i*100,45));
  line('WRAPPED     •     '+(page+1)+' / '+slides.length,1790,38,accent);
  for(const b of document.querySelectorAll('#story .step'))b.hidden=slides.length===1;
  if(motion)c.animate([{opacity:.5,transform:'scale(.97)'},{opacity:1,transform:'scale(1)'}],220);
}
function savePoster(){
  const a=document.createElement('a');a.download='Wrapped-'+current+'-'+(page+1)+'.png';
  a.href=el('poster').toDataURL();a.click();
}
let startX;
el('poster').ontouchstart=e=>startX=e.touches[0].clientX;
el('poster').ontouchend=e=>{const dx=e.changedTouches[0].clientX-startX;if(Math.abs(dx)>40)paint(dx<0?1:-1)};
el('story').onkeydown=e=>{if(e.key==='ArrowRight')paint(1);if(e.key==='ArrowLeft')paint(-1)};
function mount(D){
  if(!D.people.length)return;
  graph();race();
  if(motion)document.querySelectorAll('#r .tile b').forEach(b=>{
    const target=Number(b.textContent.replaceAll(',',''));
    if(!Number.isFinite(target))return;
    const start=performance.now();
    function tick(t){
      const f=Math.min(1,Math.max(0,(t-start)/650));
      b.textContent=n(target*(1-(1-f)**3));if(f<1)requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  });
}
