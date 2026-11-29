'use strict';
const $ = id => document.getElementById(id);
const labels = ['1', 'X', '2', 'GG', '3+', '2+'];
const leagues = [
  ['🏴','Premier League'],
  ['🇪🇸','La Liga'],
  ['🇩🇪','Bundesliga'],
  ['🇮🇹','Serie A'],
  ['🇫🇷','Ligue 1'],
  ['🇳🇱','Eredivisie'],
  ['🇧🇪','Pro League'],
  ['🏴','Scottish Premiership'],
  ['🇵🇱','Ekstraklasa']
];
const euro = new Intl.NumberFormat('bs-BA', { style:'currency', currency:'EUR' });
const zone = 'Europe/Sarajevo';
const displayDate = new Intl.DateTimeFormat('bs-BA',{timeZone:zone,weekday:'short',day:'numeric',month:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'});
const formatDate = value => displayDate.formatToParts(value).map(part =>
  part.type === 'weekday' ? part.value[0].toLocaleUpperCase('bs-BA') + part.value.slice(1) : part.value
).join('');
const storageKey = 'gol-linija-v1';
const read = () => JSON.parse(localStorage.getItem(storageKey)) || {balance:100000,tickets:[],scores:{}};
let state = read();
const pageFromHash = () => ({'#xg':'xg','#tiketi':'tickets'}[location.hash] || 'offer');
let selection = new Map(), filter = -1, page = pageFromHash(), windowId, matches = [];
const money = cents => euro.format(cents/100);
const marketOdds = value => value.toFixed(2);
const save = () => localStorage.setItem(storageKey, JSON.stringify(state));
const statusText = {active:'Aktivan',won:'Dobitan',lost:'Gubitan'};
const btn = (text, attributes = '') => '<button type="button" '+attributes+'>'+text+'</button>';

const escaped = text => text.replace(/[&<>"']/g, char => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
})[char]);
function syncOffer(now = Date.now()) {
  const current = now < fairOffer.end ? fairOffer.start : fairOffer.end;
  if (windowId === current) return false;
  windowId = current;
  selection.clear();
  matches = now < fairOffer.end ? fairOffer.matches.map(match => ({
    ...match, home:escaped(match.home), away:escaped(match.away)
  })) : [];
  $('next').textContent = formatDate(fairOffer.end);
  return true;
}
function legStatus(market, score) {
  if (!score || (score.provider === 'ESPN' && !score.final)) return 'active';
  const {home,away,final} = score;
  let passed;
  switch (market) {
    case 'GG': passed = home > 0 && away > 0; break;
    case '3+': passed = home + away >= 3; break;
    case '2+': passed = home + away >= 2; break;
    case '1': passed = final && home > away; break;
    case 'X': passed = final && home === away; break;
    case '2': passed = final && home < away; break;
  }
  return passed ? 'won' : final ? 'lost' : 'active';
}
const ticketOdds = picks => picks.reduce((value,pick)=>value*pick.price,1);
const payout = (stake, picks) => Math.round(stake*ticketOdds(picks));
function settle() {
  for (const ticket of state.tickets) {
    if (ticket.status !== 'active') continue;
    const grades = ticket.picks.map(pick=>legStatus(pick.market,state.scores[pick.id]));
    if (grades.includes('lost')) ticket.status = 'lost';
    else if (grades.every(grade=>grade==='won')) {
      ticket.status = 'won';
      state.balance += ticket.payout;
    }
  }
}
function renderOffer() {
  $('leagues').innerHTML = '<div class="label">LIGE</div>'+[['⚽','Sve lige'],...leagues].map(([flag,name],i)=>
    btn('<span>'+flag+'</span>'+name,'data-league="'+(i-1)+'" class="'+(filter===i-1?'current':'')+'" aria-pressed="'+(filter===i-1)+'"')).join('');
  const isXg = page === 'xg';
  const groups = leagues.map(([flag,name],i)=>{
    if (filter!==-1 && filter!==i) return '';
    const fixtures=matches.filter(match=>match.league===i);
    if (!fixtures.length) return '';
    const rows=fixtures.map(match=>{
      const selected=selection.get(match.id)?.market;
      const closed=match.start<=Date.now() || Boolean(state.scores[match.id]);
      const source = isXg ? ' · <a class="source" href="'+escaped(match.source)+'" target="_blank" rel="noopener">FairXG ↗</a>' : '';
      const cells = labels.map((market,j)=>{
        const price = match.prices[j] == null ? '—' : marketOdds(match.prices[j]);
        const probability = match.probabilities?.[j] == null ? '—' : match.probabilities[j]+'%';
        const value = isXg ? probability : price;
        return btn('<small>'+market+'</small>'+value,'class="quote '+(selected===market?'selected':'')+
          '" aria-label="'+match.home+' – '+match.away+', '+market+', '+value+(isXg?', kvota '+price:'')+'" aria-pressed="'+(selected===market)+'" data-match="'+match.id+'" data-market="'+j+'" '+(closed || match.prices[j] == null?'disabled':''));
      });
      return '<div class="match'+(isXg?' probabilities':'')+'"><div class="teams">'+match.home+' – '+match.away+'<small>'+formatDate(match.start)+(closed?' · Zatvoreno':'')+source+'</small></div>'+cells.join('')+'</div>';
    }).join('');
    return '<section class="group"><div class="grouphead"><span>'+flag+'</span><h2>'+name+'</h2><small>'+fixtures.length+' utakm.</small></div>'+rows+'</section>';
  }).join('');
  const guide = isXg && groups ? '<p class="xg-guide">FairXG procjene prije meča. GG = oba tima daju gol, 3+ = najmanje tri gola, 2+ = najmanje dva gola. Klik na procenat dodaje tip po kvoti iz Ponude.</p>' : '';
  $('content').innerHTML = guide + (groups || '<div class="empty">'+(
    windowId===fairOffer.end ? 'Ova ponuda je istekla.' : 'Nema FairXG utakmica u ovoj ligi za odabrani termin.'
  )+'</div>');
}
const scoreboards = new Map(fairOffer.matches.filter(match=>match.scoreboard).map(match=>[match.id,match.scoreboard]));
function scoreText(pick, score) {
  if (!score) {
    if (pick.start>Date.now()) return 'Početak '+formatDate(pick.start);
    return scoreboards.has(pick.id) ? 'Čeka se rezultat' : 'Rezultat se unosi ručno';
  }
  const phase = score.final ? 'Kraj' : score.minute || 'U toku';
  return phase+' · '+score.home+' : '+score.away;
}
function renderMatchScore(pick, score) {
  if (!score || score.final) {
    return '<small class="ticket-match-time">'+scoreText(pick,score)+'</small>';
  }
  const minute = score.minute && score.minute !== 'U toku'
    ? '<span class="live-minute">'+escaped(score.minute)+'</span>' : '';
  return '<div class="ticket-live"><span class="live-badge"><span class="live-ball" aria-hidden="true">⚽</span> Uživo</span>'+
    minute+'<span class="live-score" aria-label="Rezultat '+score.home+' prema '+score.away+'">'+score.home+' : '+score.away+'</span></div>';
}
function renderTickets(preserveEditor = false) {
  const activeMatches = [...new Map(state.tickets.flatMap(ticket=>ticket.picks).filter(p=>!state.scores[p.id]?.final).map(p=>[p.id,p])).values()];
  const tester = activeMatches.length ? '<details class="test"><summary>Unesi rezultat</summary><p>Unesi potvrđene golove. „Kraj“ zaključava rezultat.</p><form id="scoreForm"><select aria-label="Utakmica" name="match">'+activeMatches.map(p=>'<option value="'+p.id+'">'+p.home+' – '+p.away+'</option>').join('')+'</select><input name="home" type="number" min="0" max="99" required aria-label="Golovi domaćina"><input name="away" type="number" min="0" max="99" required aria-label="Golovi gosta"><button type="submit">U toku</button><button type="submit" value="final">Kraj</button></form><p id="scoreMessage" role="status"></p></details>' : '';
  const history = state.tickets.length ? state.tickets.map(ticket=>
    '<article class="ticket '+ticket.status+'"><div class="tickethead"><div class="ticket-heading"><b>Tiket</b><span> · '+formatDate(ticket.created)+'</span></div><span class="pill status">'+statusText[ticket.status]+'</span></div>'+
    ticket.picks.map(pick=>{
      const score=state.scores[pick.id];
      const grade=legStatus(pick.market,score);
      return '<div class="pick '+grade+'"><div><b>'+pick.home+' – '+pick.away+'</b><span class="ticket-market"><span>'+pick.market+'</span><span class="ticket-market-separator" aria-hidden="true">·</span><span>'+marketOdds(pick.price)+'</span></span>'+renderMatchScore(pick,score)+'</div><span class="status">'+statusText[grade]+'</span></div>';
    }).join('')+'<div class="total"><span>Ulog '+money(ticket.stake)+' · Kvota '+marketOdds(ticketOdds(ticket.picks))+'</span><b>'+money(ticket.status==='lost'?0:ticket.payout)+'</b></div></article>'
  ).join('') : '<div class="empty">Još nema potvrđenih tiketa.</div>';
  if (preserveEditor && $('ticketHistory')) { $('ticketHistory').innerHTML=history; return; }
  $('content').innerHTML=tester+'<div id="ticketHistory">'+history+'</div>';
  fillScore();
}
function fillScore() {
  const form=$('scoreForm');
  if (!form) return;
  const score=state.scores[form.elements.match.value];
  form.elements.home.value=score?.home ?? 0;
  form.elements.away.value=score?.away ?? 0;
}
function renderSlip() {
  const picks=[...selection.values()];
  $('count').textContent=picks.length;
  $('legs').innerHTML=picks.length?picks.map(p=>'<div class="pick"><div><b>'+p.home+' – '+p.away+'</b><small>'+p.market+' · '+marketOdds(p.price)+'</small></div>'+
    btn('×','class="remove" data-remove="'+p.id+'" aria-label="Ukloni par"')+'</div>').join(''):'<p class="empty">Klikni na kvotu da dodaš par.</p>';
  updateTotals();
}
function stakeCents() { return Math.round(Number($('stake').value)*100); }
function updateTotals() {
  const picks=[...selection.values()], stake=stakeCents();
  $('odds').textContent=picks.length?marketOdds(ticketOdds(picks)):'—';
  $('return').textContent=money(picks.length?payout(stake,picks):0);
  $('confirm').disabled=!picks.length || stake<1 || stake>state.balance || !Number.isSafeInteger(stake);
}
function navigate(destination) {
  if (page === destination) return;
  page = destination;
  history.pushState(null,'',{offer:'#ponuda',xg:'#xg',tickets:'#tiketi'}[destination]);
}
window.addEventListener('hashchange',()=>{page=pageFromHash(); render();});
function render() {
  $('bank').textContent=money(state.balance);
  const active=state.tickets.filter(t=>t.status==='active').length;
  $('activeCount').textContent=active?'('+active+')':'';
  $('title').textContent={offer:'Fudbalska ponuda',xg:'xG · FairXG procjene',tickets:'Moji tiketi'}[page];
  $('subtitle').textContent={offer:'Izaberi kvote, složi tiket i prati svaki tip.',xg:'Procenti prolaza za svako tržište iz ponude.',tickets:'Prati rezultate, statuse tipova i stanje tiketa.'}[page];
  document.querySelectorAll('[data-page]').forEach(button=>button.classList.toggle('current',button.dataset.page===page));
  renderOffer();
  if(page==='tickets') renderTickets();
  renderSlip();
}
$('quick').innerHTML=[5,10,25,50].map(n=>btn(n+' €','data-stake="'+n+'"')).join('');
document.addEventListener('click',event=>{
  const target=event.target.closest('button');
  if (!target) return;
  if (target.dataset.page) { navigate(target.dataset.page); render(); }
  if ('league' in target.dataset) { filter=Number(target.dataset.league); if (page==='tickets') navigate('offer'); render(); }
  if (target.dataset.match) {
    if (syncOffer()) { render(); return; }
    const match=matches.find(m=>m.id===target.dataset.match);
    if (!match || match.start<=Date.now() || state.scores[match.id]) return;
    const index=Number(target.dataset.market), market=labels[index];
    if (!market || match.prices[index] == null) return;
    if (selection.get(match.id)?.market===market) selection.delete(match.id);
    else selection.set(match.id,{...match,market,price:match.prices[index]});
    $('message').textContent='';
    render();
  }
  if (target.dataset.remove) { selection.delete(target.dataset.remove); render(); }
  if (target.dataset.stake) { $('stake').value=target.dataset.stake; updateTotals(); }
});
$('stake').addEventListener('input',updateTotals);
function transact(task) {
  const run = () => { state=read(); task(); };
  return navigator.locks ? navigator.locks.request(storageKey,run) : Promise.resolve().then(run);
}
$('form').addEventListener('submit',event=>{
  event.preventDefault();
  const requested=[...selection.values()], stake=stakeCents();
  $('confirm').disabled=true;
  transact(()=>{
    syncOffer();
    if (!requested.length || !Number.isSafeInteger(stake) || stake<1 || stake>state.balance ||
        requested.some(p=>!selection.has(p.id) || p.start<=Date.now() || state.scores[p.id])) {
      render(); $('message').textContent='Provjeri ulog i dostupnost odabranih kvota.'; return;
    }
    state.balance-=stake;
    state.tickets.unshift({created:Date.now(),stake,payout:payout(stake,requested),status:'active',picks:requested});
    save();
    selection.clear();
    $('stake').value='';
    navigate('tickets'); render();
    $('message').textContent='Tiket je potvrđen.';
  }).catch(()=>{render(); $('message').textContent='Tiket nije sačuvan. Provjeri pohranu preglednika.';});
});
$('content').addEventListener('change',event=>{
  if (event.target.name==='match') fillScore();
});
$('content').addEventListener('submit',event=>{
  if (event.target.id!=='scoreForm') return;
  event.preventDefault();
  const form=event.target, id=form.elements.match.value;
  const home=Number(form.elements.home.value), away=Number(form.elements.away.value), final=event.submitter?.value==='final';
  transact(()=>{
    const old=state.scores[id];
    if (old?.final || (old?.provider !== 'ESPN' && (home<(old?.home??0) || away<(old?.away??0)))) {
      if ($('scoreMessage')) $('scoreMessage').textContent='Potvrđeni golovi se ne mogu smanjiti, a rezultat na kraju je zaključan.';
      return;
    }
    state.scores[id]={home,away,final};
    settle(); save(); render();
    if ($('scoreForm')) $('scoreForm').closest('details').open=true;
  }).catch(()=>{if ($('scoreMessage')) $('scoreMessage').textContent='Rezultat nije sačuvan.';});
});
window.addEventListener('storage',event=>{if(event.key===storageKey){state=read();render();}});
setInterval(()=>{
  const changed=syncOffer();
  if (changed) render();
  else if (page!=='tickets') renderOffer();
},30000);
syncOffer(); render();

function parseScore(event) {
  const competition = event.competitions?.[0];
  const status = competition?.status || event.status;
  const type = status?.type;
  const final = type?.completed === true && type.name === 'STATUS_FULL_TIME';
  if (!final && type?.state !== 'in') return null;
  const values = ['home','away'].map(side=>competition?.competitors?.find(team=>team.homeAway===side)?.score);
  if (values.some(value=>!/^\d+$/.test(String(value)))) return null;
  const clock = String(status.displayClock || '');
  const minute = type.name === 'STATUS_HALFTIME' ? 'Poluvrijeme'
    : /^\d{1,3}['′]?(?:\+\d{1,2}['′]?)?$/.test(clock) ? clock.replaceAll(/[′']/g,'')+'′'
    : 'U toku';
  return {home:Number(values[0]),away:Number(values[1]),final,minute:final?'':minute,provider:'ESPN'};
}

let refreshingScores = false;
async function refreshScores() {
  if (refreshingScores || document.hidden) return;
  const groups = new Map();
  for (const ticket of state.tickets) {
    for (const pick of ticket.picks) {
      const ref = scoreboards.get(pick.id);
      if (!ref || pick.start>Date.now() || state.scores[pick.id]?.final) continue;
      const key = ref.league+'/scoreboard?dates='+ref.date;
      if (!groups.has(key)) groups.set(key,new Map());
      groups.get(key).set(ref.event,pick.id);
    }
  }
  if (!groups.size) return;
  refreshingScores = true;
  try {
    const feeds = await Promise.allSettled([...groups].map(async ([query, refs])=>{
      const response = await fetch('https://site.api.espn.com/apis/site/v2/sports/soccer/'+query,{
        cache:'no-store', signal:AbortSignal.timeout(10000)
      });
      if (!response.ok) throw new Error('Rezultat nedostupan');
      const {events} = await response.json();
      return events.filter(event=>refs.has(String(event.id))).map(event=>[refs.get(String(event.id)),parseScore(event)]);
    }));
    await transact(()=>{
      let changed = false;
      for (const result of feeds) {
        if (result.status !== 'fulfilled') continue;
        for (const [id,score] of result.value) {
          const old = state.scores[id];
          if (!score || old?.final || (old && old.provider !== 'ESPN' && !score.final)) continue;
          if (JSON.stringify(old) === JSON.stringify(score)) continue;
          state.scores[id] = score;
          changed = true;
        }
      }
      if (changed) {
        settle(); save();
        if (!$('scoreForm')?.closest('details').open) render();
        else {
          renderTickets(true);
          $('bank').textContent=money(state.balance);
          const active=state.tickets.filter(ticket=>ticket.status==='active').length;
          $('activeCount').textContent=active?'('+active+')':'';
        }
      }
    });
  } catch (error) {
    console.warn('Osvježavanje rezultata nije uspjelo.',error);
  } finally {
    refreshingScores = false;
  }
}
document.addEventListener('visibilitychange',refreshScores);
setInterval(refreshScores,20000);
refreshScores();
