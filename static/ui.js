'use strict';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const modal=$('modal'), main=$('main');
let current, filter='All fields', timer;
function notify(message){
  (modal.open?modal:document.body).append($("toast"));
  clearTimeout(timer); $('toast').textContent=message; $('toast').hidden=false;
  timer=setTimeout(()=>$('toast').hidden=true,5000);
}
window.onunhandledrejection=e=>notify(e.reason.message);
async function request(path,body){
  const res=await fetch(path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
  const data=await res.json();
  if(!res.ok) throw Error(data.error);
  return data;
}
function dialog(html){
  $('inner').innerHTML=html;
  if(!modal.open) modal.showModal();
  modal.scrollTop=0;
}
$('close').onclick=()=>modal.close();
$('library').onclick=async()=>{
  const list=await request('/cases');
  dialog('<div class="cap">LOCAL ARCHIVE</div><h2>Comparison history</h2>'+list.map(c=>
    `<button class="entry" data-id="${c.id}">${esc(c.name)}<small>#${c.id} · ${c.created} UTC</small></button>`).join(''));
  document.querySelectorAll('[data-id]').forEach(el=>el.onclick=async()=>show(await request('/cases/'+el.dataset.id)));
};
$('new').onclick=()=>editor();
function editor(source={}){
  dialog(`<div class="cap">NEW COMPARISON</div><h2>Compare documents</h2>
  <p>Paste one style per comparison. Use one Field: value per line. Include units, such as 120 dozen or 500 kg.</p>
  <details><summary>Supported fields</summary>Product, Style, Quantity, Composition, Fabric, GSM, Color, Size ratio, Shrinkage, Packing, Delivery, Width, Finish, Price, Incoterm, Payment, Label</details>
  <form id="create"><label>Comparison name<input required maxlength="100" name="name" placeholder="PO number and style" value="${esc(source.name||'')}"></label>
  ${['buyer','supplier'].map((k,i)=>`<label>${i?'Supplier quotation':'Buyer order'}<textarea required maxlength="40000" name="${k}" rows="8">${esc(source[k]||'')}</textarea></label>`).join('')}
  <div class="flex"><button type="button" id="sample">Load example</button><button class="primary">Compare & save →</button></div></form>`);
  $('sample').onclick=async()=>editor(await request('/sample'));
  $('create').onsubmit=async e=>{
    e.preventDefault(); show(await request('/cases',Object.fromEntries(new FormData(e.target))));
  };
}
function show(data){
  modal.close(); current=data; filter='All fields'; render(); window.scrollTo(0,0);
}
const flagged=r=>r.status!=='Match';
const pending=r=>!['Accepted','Resolved'].includes(r.state)&&(flagged(r)||r.history.length);
const badge=r=>`<span class="badge ${r.status}">${({Match:'✓',Mismatch:'≠',Missing:'–',Check:'?'})[r.status]} &nbsp;${r.status}</span>`;
function evidence(list,full=false){
  return list.map(e=>`<div class="line"><code>L${e.line}</code><span>${esc(full?e.text:e.value||'Empty')}</span></div>`).join('')||'<em>No recognized line</em>';
}
function render(){
  const c=current, rows=c.rows, open=rows.filter(pending).length;
  const ignored=c.ignored.flat().length;
  const counts=['Mismatch','Missing','Check','Match'].map(s=>rows.filter(r=>r.status===s).length);
  const filters={'All fields':()=>true,'Needs review':pending,'Flagged':flagged,'Matches':r=>!flagged(r)};
  main.innerHTML=`<div class="flex heading"><div><div class="cap">ORDER REVIEW &nbsp; / &nbsp; #${String(c.id).padStart(3,'0')}</div><h1>${esc(c.name)}</h1><div class="muted">Saved ${c.created} UTC · ${rows.length} fields compared</div></div>
  <div class="actions"><button id="revise">Revise inputs</button> <button id="export">↓ Export JSON</button></div></div>
  <section class="metrics"><div class="focus"><span>Needs review</span><b>${open}</b><small>${open?'Open or awaiting reply':'Check source coverage'}</small></div>
  ${['Mismatches','Missing','Manual checks','Matches'].map((s,i)=>`<div><span><i class="dot d${i}"></i>${s}</span><b>${counts[i]}</b></div>`).join('')}</section>
  <div class="flex coverage"><span>${ignored?ignored+' unrecognized nonblank lines · Check for missed terms':'All nonblank lines have recognized labels'} </span><button id="sources">View sources ↗</button></div>
  <section class="sheet"><div class="tabs">${Object.keys(filters).map(k=>`<button aria-pressed="${filter===k}">${k}</button>`).join('')}</div>
  <div class="grid labels"><span>Specification</span><span>Buyer order</span><span>Supplier quote</span><span>Comparison</span><span>Review</span></div>
  ${rows.map((r,i)=>filters[filter](r)?`<button class="grid row" data-row="${i}"><strong>${esc(r.field)}</strong><div>${evidence(r.buyer)}</div><div>${evidence(r.supplier)}</div><div>${badge(r)}</div><div class="state">${!flagged(r)&&!r.history.length?'—':r.state} <span>›</span></div></button>`:'').join('')||'<p class="empty">No fields in this view.</p>'}</section>
  <footer>Rule-based comparison · Review the original documents before production. Matches do not indicate approval.</footer>`;
  document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{filter=b.textContent;render()});
  document.querySelectorAll('[data-row]').forEach(b=>b.onclick=()=>review(rows[b.dataset.row]));
  $('revise').onclick=()=>editor(c);
  $('sources').onclick=()=>dialog('<h2>Source documents</h2><p>Highlighted lines were excluded from comparison.</p>'+['buyer','supplier'].map((key,i)=>
    `<h3>${i?'Supplier quote':'Buyer order'}</h3>`+c[key].split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/).map((line,n)=>
    `<div class="${c.ignored[i].some(x=>x.line===n+1)?'warn':''}">${evidence([{text:line,line:n+1}],true)}</div>`).join('')).join(''));
  $('export').onclick=()=>{
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([JSON.stringify({...c,draftNotice:'All drafts are unverified'},null,2)],{type:'application/json'}));
    a.download='SpecBridge-'+c.id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
}
function review(r){
  const path='/cases/'+current.id;
  dialog(`<div class="cap">FIELD REVIEW</div><h2>${r.field}</h2>${badge(r)} <p>${esc(r.reason)}</p>
  <div class="panel"><h3>Buyer order</h3>${evidence(r.buyer,true)}<h3>Supplier quote</h3>${evidence(r.supplier,true)}</div>
  <label>Clarification draft · <mark>Unverified</mark><textarea id="draft" rows="5">${esc(r.draft)}</textarea></label>
  <div class="flex"><small id="origin">Offline template · Edit before copying</small><button id="copy">Copy draft</button></div>
  <details><summary>Optional local Ollama</summary><p>Use only a locally installed, offline model. This sends the field evidence to Ollama on this machine and replaces your draft on success.</p><label>Model<input id="model" placeholder="Installed model name"></label><button id="generate">Draft with Ollama</button></details>
  <hr><form id="save"><label>Review decision<select id="decision">${['Open','Asked supplier','Accepted','Resolved'].map(s=>`<option ${s===r.state?'selected':''}>${s}</option>`).join('')}</select></label>
  <label>Review note<textarea id="note" rows="3" maxlength="2000" placeholder="Record the reason, reviewer or reply reference"></textarea></label>
  <div class="flex"><small>No messages are sent.</small><button class="primary">Save review</button></div></form>
  ${r.history.map(h=>`<hr><strong>${h.state}</strong><small>${h.at} UTC</small><p>${esc(h.note)}</p>`).join('')}`);
  $('copy').onclick=async()=>{await navigator.clipboard.writeText($('draft').value);notify('Copied unverified draft')};
  $('generate').onclick=async()=>{
    const button=$('generate'), draft=$('draft'), origin=$('origin');
    button.disabled=true;button.textContent='Drafting…';draft.readOnly=true;
    try{
      const data=await request(path+'/draft',{model:$('model').value,field:r.field});
      draft.value=data.draft;origin.textContent='Ollama · Unverified';
    }finally{button.disabled=false;button.textContent='Draft with Ollama';draft.readOnly=false}
  };
  $('save').onsubmit=async e=>{
    e.preventDefault();
    const data=await request(path+'/review',{state:$('decision').value,note:$('note').value,field:r.field,version:r.history.length});
    modal.close();current=data;render();notify('Review saved');
  };
}
async function start(){
  const list=await request('/cases');
  show(list.length?await request('/cases/'+list[0].id):await request('/cases',await request('/sample')));
}
start();
