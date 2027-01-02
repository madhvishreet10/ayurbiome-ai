'use strict'
const $=id=>document.getElementById(id)
function el(tag,parent,text,cls){
 const node=document.createElement(tag)
 if(text!=null)node.textContent=text
 if(cls)node.className=cls
 parent.append(node)
 return node
}
// Markdown subset rendered exclusively as DOM text. No model HTML or links.
function markdown(parent,text){
 parent.replaceChildren()
 let list,pre
 for(const line of text.split('\n')){
  if(line.startsWith('```')){pre=pre?null:el('pre',parent,'');continue}
  if(pre){pre.textContent+=line+'\n';continue}
  const item=/^[-*] /.test(line),heading=/^#{1,4} /.test(line)
  if(!item)list=null
  if(!line.trim())continue
  if(item&&!list)list=el('ul',parent)
  const p=el(item?'li':heading?'h3':'p',list||parent)
  for(const part of line.replace(/^(?:#{1,4}|[-*]) /,'').split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g)){
   if(part.startsWith('**')&&part.endsWith('**'))el('strong',p,part.slice(2,-2))
   else if(part.startsWith('`')&&part.endsWith('`'))el('code',p,part.slice(1,-1))
   else if(part.startsWith('*')&&part.endsWith('*'))el('em',p,part.slice(1,-1))
   else p.append(document.createTextNode(part))
  }
 }
}
const KEY='ayurbiome.study.v1'
let chats=[],active=null,busy=null,memory=false,note='',signed=false,enabled=false
function readSettings(saved){
 // Older versions bundled note consent with chat storage.
 memory=saved?.consent===true&&Array.isArray(saved.chats)
 const allowed=saved?.rememberNote===true||(memory&&saved.rememberNote===undefined)
 note=allowed&&typeof saved.note==='string'?saved.note.slice(0,400):''
}
try{
 const saved=JSON.parse(localStorage.getItem(KEY))
 readSettings(saved)
 if(memory)chats=saved.chats.slice(0,15)
}catch{}
window.addEventListener('storage',event=>{
 if(event.key!==KEY&&event.key!==null)return
 const wasSaving=memory
 let saved=null
 try{saved=JSON.parse(localStorage.getItem(KEY))}catch{}
 readSettings(saved)
 // Never opt another tab into storing its temporary conversations.
 memory=wasSaving&&memory
 if(!saved&&wasSaving){chats=[];openChat(null)}
 if($('prefs').open)$('prefs').close()
 syncMemory()
})
function persist(settings=false){
 if(!settings&&!memory)return
 try{
  if(memory||note)localStorage.setItem(KEY,JSON.stringify({
   consent:memory,rememberNote:!!note,note,chats:memory?chats:[]
  }))
  else localStorage.removeItem(KEY)
 }catch{alert('Browser storage unavailable. Changes could not be saved. Check site data in your browser.')}
}
function menu(open){
 $('rail').classList.toggle('open',open);$('shade').hidden=!open
 $('menu').setAttribute('aria-expanded',String(open))
}
$('menu').onclick=()=>menu(true)
$('shade').onclick=()=>menu(false)
document.addEventListener('keydown',e=>{if(e.key==='Escape')menu(false)})
function historyList(){
 const nav=$('history');nav.replaceChildren()
 if(!chats.length)el('p',nav,'Your conversations will appear here.')
 for(const c of chats){
  const b=el('button',nav,c.title)
  b.setAttribute('aria-current',String(c===active))
  b.onclick=()=>openChat(c)
 }
}
function sources(rows){
 const root=$('sources');root.replaceChildren();el('h2',root,'Sources')
 for(const r of rows){
  const s=el('section',root)
  const kinds={
   CLASSICAL_TEXT:'Classical text · Traditional description',
   PROTEIN_ANNOTATION:'Protein annotation · Molecular function',
   OBSERVATIONAL_METHODS:'Observational research · Methods',
   REVIEW:'Research review',
   JOURNAL_ARTICLE:'Journal article'
  }
  el('small',s,kinds[r.source_type] || 'Reference','evidence')
  el('strong',s,'['+r.source_id+'] '+r.source_name)
  el('p',s,r.source_identifier)
  if(r.original_passage)el('q',s,r.original_passage)
  if(r.study_note)el('p',s,r.study_note)
  el('p',s,r.attribution)
  for(const [title,path] of [['View source →',r.citation_or_url],['Licence →',r.licence_url]]){
   try{
    const url=new URL(path)
    if(url.protocol!=='https:')continue
    const link=el('a',s,title)
    link.href=url.href;link.target='_blank';link.rel='noopener noreferrer'
   }catch{}
  }
 }
 $('panel').showModal()
}
function message(turn){
 if(turn.role==='user')return el('article',$('thread'),turn.content,'user')
 const article=el('article',$('thread'))
 el('small',article,'AyurBiome   ·   '+turn.mode)
 markdown(el('div',article),turn.content)
 if(turn.rows?.length)el('button',article,turn.rows.length===1?'1 source →':turn.rows.length+' sources →','refs').onclick=()=>sources(turn.rows)
 return article
}
function bottom(){$('scroll').scrollTop=$('scroll').scrollHeight}
function stop(){
 if(busy){busy.abort();busy=null}
 $('send').textContent='↑';$('send').setAttribute('aria-label','Send message')
 $('question').required=true
}
function openChat(chat){
 if(busy&&active&&!active.turns.length)chats=chats.filter(c=>c!==active)
 stop();active=chat;menu(false)
 $('question').value='';$('thread').replaceChildren();$('welcome').hidden=!!chat
 for(const turn of chat?.turns||[])message(turn)
 historyList();bottom()
}
$('fresh').onclick=()=>openChat(null)
function post(path,data,signal,accept='application/json'){
 return fetch(path,{method:'POST',headers:{'Content-Type':'application/json',Accept:accept},body:JSON.stringify(data),signal})
}
async function ask(input){
 const q=input.trim()
 if(!q||busy)return
 if(!active)active={title:q.slice(0,60),turns:[]}
 const chat=active
 chats=[chat,...chats.filter(c=>c!==chat)].slice(0,15)
 const history=chat.turns.slice(-8).map(t=>({role:t.role,content:t.content.slice(0,1800)}))
 const user={role:'user',content:q}
 $('welcome').hidden=true;$('question').value=''
 message(user);historyList()
 const article=el('article',$('thread'))
 const info=el('small',article,'AyurBiome · Checking sources…')
 const body=el('div',article)
 bottom()
 const controller=new AbortController()
 busy=controller;$('question').required=false
 $('send').textContent='■';$('send').setAttribute('aria-label','Stop response')
 const timer=setTimeout(()=>controller.abort(),55000)
 let result
 try{
  const r=await post('/api/converse',{question:q,history,memory:note},controller.signal,'application/x-ndjson')
  if(!r.ok)throw Error(String(r.status))
  const reader=r.body.getReader(),decoder=new TextDecoder()
  let buf='',draft=''
  while(true){
   const {done,value}=await reader.read()
   if(done)break
   buf+=decoder.decode(value,{stream:true})
   const lines=buf.split('\n');buf=lines.pop()
   for(const line of lines){
    const event=JSON.parse(line)
    if(event.delta){
     draft+=event.delta;info.textContent='AyurBiome · Draft · Checking citations…'
     markdown(body,draft);bottom()
    }else if(event.answer)result=event
   }
  }
  if(!result)throw Error()
 }catch(e){
  result={answer:e.message==='429'?'Too many requests. Please wait a minute.':'The response was interrupted. Please try again.',mode:'Unavailable',sources:[]}
 }finally{clearTimeout(timer)}
 if(busy!==controller)return
 stop();article.remove()
 const answer={role:'assistant',content:result.answer,mode:result.mode,rows:result.sources}
 chat.turns=[...chat.turns,user,answer].slice(-40)
 const reply=message(answer)
 persist()
 const scroller=$('scroll')
 if(reply.offsetHeight>scroller.clientHeight)reply.scrollIntoView({block:'start'})
 else bottom()
 if(result.generated!==enabled)refresh()
}
$('composer').onsubmit=e=>{e.preventDefault();if(busy){if(!active.turns.length)chats=chats.filter(c=>c!==active);openChat(active?.turns.length?active:null)}else ask($('question').value)}
$('question').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!matchMedia('(pointer:coarse)').matches){e.preventDefault();ask(e.target.value)}}
for(const b of document.querySelectorAll('[data-q]'))b.onclick=()=>ask(b.dataset.q)
for(const b of document.querySelectorAll('.close'))b.onclick=()=>b.closest('dialog').close()
function prefs(){
 menu(false)
 $('consent').checked=memory
 $('rememberNote').checked=!!note
 $('note').value=note
 $('note').disabled=!note
 $('prefs').showModal()
}
$('memory').onclick=$('settings').onclick=prefs
$('rememberNote').onchange=()=>{$('note').disabled=!$('rememberNote').checked}
$('prefs').onclose=()=>{$('note').value=''}
function syncMemory(){$('memory').textContent=memory||note?'Memory on':'Memory off'}
$('save').onclick=()=>{
 memory=$('consent').checked
 note=$('rememberNote').checked?$('note').value.trim():''
 persist(true);syncMemory();$('prefs').close()
}
function erase(){
 chats=[];memory=false;note='';$('note').value='';persist(true);syncMemory();openChat(null)
}
$('clear').onclick=()=>{if(confirm('Erase all chats and saved preferences from this browser?')){erase();$('prefs').close()}}
async function refresh(){
 let status={}
 try{status=await (await fetch('/api/session',{cache:'no-store'})).json()}catch{}
 signed=!!status.signed;enabled=!!status.enabled
 $('session').textContent=enabled?'GPT enabled':signed?'Signed in · Study notes':status.invites?'Sign in':'Study notes'
 $('session').classList.toggle('on',enabled)
 $('state').textContent=enabled?'GPT is enabled. Questions, recent messages and your optional note are shared with OpenAI.':signed?'Your session is authenticated. GPT generation is disabled.':status.invites?'Enter your private Alpha invitation.':'This preview is in public study mode. GPT and invitation access are disabled.'
 $('checkLedger').hidden=!signed
 $('login').hidden=signed||!status.invites;$('logout').hidden=!signed
 $('question').placeholder=enabled?'Ask AyurBiome anything…':'Ask about the available study notes…'
 $('notice').textContent=enabled?'GPT may make mistakes · Avoid personal health details':'Study notes only · GPT off · Avoid personal health details'
}
$('session').onclick=()=>{$('account').showModal();refresh()}
$('account').onclose=()=>{$('ledgerResult').textContent='';$('invite').value=''}
$('login').onsubmit=async e=>{
 e.preventDefault()
 const code=$('invite').value;$('invite').value=''
 try{
  if(!(await post('/api/session',{invite:code})).ok)throw Error()
  await refresh()
  if(!signed)throw Error()
  $('account').close()
 }catch{$('state').textContent='Sign-in failed. Check your invite or try again later.'}
}
$('logout').onclick=async()=>{
 try{
  if(!(await post('/api/session',{logout:true})).ok)throw Error()
  erase();await refresh();$('account').close()
 }catch{$('state').textContent='Could not sign out. Clear browser site data before leaving.'}
}
syncMemory();openChat(null);refresh()

$('checkLedger').onclick=async()=>{
 const out=$('ledgerResult')
 $('checkLedger').disabled=true
 out.textContent='Checking storage without sending a model request…'
 try{
  const response=await post('/api/ledger-check',{})
  if(!response.ok)throw Error()
  const data=await response.json()
  out.textContent=data.verified?'Ledger write and readback verified. Budget ceiling remaining $'+(data.remaining_cents/100).toFixed(2)+' · at most '+data.maximum_attempts+' attempts.':'Ledger unavailable during '+data.stage+(data.reason?' ('+data.reason+')':'')+'. GPT remains off.'
  await refresh()
 }catch{out.textContent='Check failed. Sign in again or review Alpha service logs.'}
 finally{$('checkLedger').disabled=false}
}
