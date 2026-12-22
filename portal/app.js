'use strict';
const q=document.querySelector('#q'), clear=document.querySelector('#clear'), out=document.querySelector('#results'), status=document.querySelector('#status'), count=document.querySelector('#count');
let records=[];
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
    if(Object.keys(record).length!==keys.length||keys.some(k=>typeof record[k]!=='string'||!record[k].trim()))throw Error('Missing publication metadata');
    if(record.status!=='reviewed'||!/^[A-Z]+-[0-9]{4,}$/.test(record.id)||ids.has(record.id))throw Error('Unreviewed or duplicate entry');
    https(record.source);
    const review=new URL(https(record.review));
    if(review.hostname!=='github.com'||review.port||!/^\/jeremiahspelas-a11y\/Open--evidence\/pull\/[1-9][0-9]*$/.test(review.pathname))throw Error('Invalid review reference');
    ids.add(record.id);
  }
  return value;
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
  clear.disabled=!q.value;
}
q.addEventListener('input',render);
clear.addEventListener('click',()=>{q.value='';render();q.focus();});
fetch('./reviewed.json',{cache:'no-store',credentials:'omit'}).then(r=>{if(!r.ok)throw Error('Snapshot unavailable');return r.json();}).then(value=>{records=parseSnapshot(value);count.textContent=String(records.length);q.disabled=false;render();}).catch(()=>{records=[];out.replaceChildren();count.textContent='—';q.disabled=true;clear.disabled=true;status.textContent='Reviewed snapshot unavailable or invalid. No records are displayed.';});
