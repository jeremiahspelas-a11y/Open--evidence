'use strict';
const q=document.querySelector('#q'), clear=document.querySelector('#clear'), out=document.querySelector('#results'), status=document.querySelector('#status'), count=document.querySelector('#count');
let records=[];
const timeline=document.querySelector('#timeline-results'), connections=document.querySelector('#connection-results');
function https(value){
  const u=new URL(value);
  if(u.protocol!=='https:'||u.username||u.password||!u.hostname)throw Error('Invalid source URL');
  return u.href;
}
function parseSnapshot(value){
  if(!Array.isArray(value))throw Error('Invalid snapshot');
  const ids=new Set();
  for(const record of value){
    if(!record||typeof record!=='object'||Array.isArray(record))throw Error('Invalid entry');
    const keys=['id','claim','source','locator','limitations','status','review'];
    if(Object.keys(record).some(k=>!keys.includes(k)&&!['year','relations'].includes(k))||keys.some(k=>typeof record[k]!=='string'||!record[k].trim()))throw Error('Missing publication metadata');
    if(record.status!=='reviewed'||!/^[A-Z]+-[0-9]{4,}$/.test(record.id)||ids.has(record.id))throw Error('Unreviewed or duplicate entry');
    https(record.source);
    const review=new URL(https(record.review));
    if(review.hostname!=='github.com'||review.port||!/^\/jeremiahspelas-a11y\/Open--evidence\/pull\/[1-9][0-9]*$/.test(review.pathname))throw Error('Invalid review reference');
    if('year' in record&&(!Number.isInteger(record.year)||record.year<1000||record.year>9999))throw Error('Invalid year');
    if('relations' in record&&!Array.isArray(record.relations))throw Error('Invalid relations');
    ids.add(record.id);
  }
  const edges=new Set();
  for(const record of value)for(const edge of record.relations||[]){
    if(!edge||typeof edge!=='object'||Array.isArray(edge)||Object.keys(edge).length!==3||!['corroborates','contradicts','contextualizes'].includes(edge.type)||!ids.has(edge.target)||edge.target===record.id||typeof edge.basis!=='string'||!edge.basis.trim())throw Error('Invalid relation');
    const key=record.id+'|'+edge.target+'|'+edge.type;
    if(edges.has(key))throw Error('Duplicate relation');
    edges.add(key);
  }
  return value;
}
function publicationSnapshot(value){
  const parsed=parseSnapshot(value);
  // Fail closed until a separately reviewed trusted export/release gate exists.
  if(parsed.length)throw Error('Publication locked pending trusted exporter');
  return parsed;
}
function timelineEntries(value){return value.filter(r=>Number.isInteger(r.year)).slice().sort((a,b)=>a.year-b.year||a.id.localeCompare(b.id));}
function relationshipEntries(value){
  const byId=new Map(value.map(r=>[r.id,r]));
  return value.flatMap(r=>(r.relations||[]).filter(e=>byId.has(e.target)).map(e=>({from:r,to:byId.get(e.target),type:e.type,basis:e.basis})));
}
function renderViews(value){
  timeline.replaceChildren();connections.replaceChildren();
  const dated=timelineEntries(value);
  if(!dated.length)timeline.append(element('p','No dated reviewed evidence available.','muted'));
  for(const r of dated){const item=element('article','','event');item.append(element('strong',String(r.year)),element('p',r.id+' · '+r.claim));timeline.append(item);}
  const edges=relationshipEntries(value);
  if(!edges.length)connections.append(element('p','No explicitly reviewed relationships available.','muted'));
  for(const edge of edges){
    const card=element('article','','edge');
    card.append(element('strong',edge.from.id),element('p',edge.from.claim),element('span','↓ '+edge.type,'edge-label'),element('strong',edge.to.id),element('p',edge.to.claim),element('p','Documented basis: '+edge.basis),link('Source for relationship ↗',edge.from.source));
    connections.append(card);
  }
}
function element(tag, value, css){
  const node=document.createElement(tag);node.textContent=value;if(css)node.className=css;return node;
}
function link(label,url){const a=element('a',label);a.href=https(url);a.rel='noopener noreferrer';return a;}
function render(){
  out.replaceChildren();
  const terms=q.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const matches=records.filter(r=>terms.every(t=>[r.id,r.claim,r.source,r.locator,r.limitations].join(' ').toLowerCase().includes(t)));
  status.textContent=records.length===0?'No reviewed records have been published. The provisional archive is available above.':matches.length===0?'No results. Try a different search.':matches.length+' of '+records.length+' reviewed records';
  for(const r of matches){
    const a=element('article','','record');
    a.append(element('h3',r.id+' · '+r.claim),element('p','Source location: '+r.locator),element('p','Limitations: '+r.limitations),link('Original source ↗',r.source),document.createTextNode(' · '),link('Review history ↗',r.review));
    out.append(a);
  }
  renderViews(matches);
  clear.disabled=!q.value;
}
q.addEventListener('input',render);
clear.addEventListener('click',()=>{q.value='';render();q.focus();});
fetch('./reviewed.json',{cache:'no-store',credentials:'omit'}).then(r=>{if(!r.ok)throw Error('Snapshot unavailable');return r.json();}).then(value=>{records=publicationSnapshot(value);count.textContent=String(records.length);q.disabled=false;render();}).catch(()=>{records=[];out.replaceChildren();renderViews([]);count.textContent='—';q.disabled=true;clear.disabled=true;status.textContent='Reviewed snapshot unavailable or invalid. No records are displayed.';});
