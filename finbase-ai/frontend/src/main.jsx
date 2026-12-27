import {requestAnswer,restoreChats} from './history.js'
import React,{useState as state,useEffect,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import axios from 'axios'
import Markdown from 'react-markdown'
import gfm from 'remark-gfm'
import {Layers,Menu,Plus,Moon,Sun,ArrowUp,ArrowUpRight,Landmark,Wallet,CreditCard,ShieldCheck,Coins,Banknote,Settings,Library,ChartColumn,Copy,RotateCw,Trash2,Pencil,MessageCircle} from 'lucide-react'
import './style.css'

const api=axios.create({baseURL:(import.meta.env.VITE_API_URL||'http://localhost:8000')+'/api',timeout:45000})
const topics=[
 [Coins,'Fixed deposits','What is the penalty for early FD withdrawal?'],
 [Wallet,'Payments & UPI','What is my UPI limit after resetting my PIN?'],
 [CreditCard,'Credit cards','What is the Luxe annual fee?'],
 [Landmark,'Savings accounts','Is there a minimum savings balance?'],
 [Banknote,'Personal loans','What are the personal loan foreclosure charges?'],
 [ShieldCheck,'KYC & security','When are video KYC agents available?']]
const fresh=()=>({id:crypto.randomUUID(),title:'New chat',turns:[]})
const pdf=(r)=>api.defaults.baseURL+'/documents/'+r.document_id+'?pdf=true#page='+(r.preview_page||r.page_number||1)

function Excerpt({text}){
 const blocks=[]
 let rows=[]
 function flush(){
  if(!rows.length)return
  blocks.push(<table key={blocks.length}><tbody>{rows.map((cells,i)=>
   <tr key={i}>{cells.map((cell,j)=><td key={j}>{cell}</td>)}</tr>)}</tbody></table>)
  rows=[]
 }
 for(const line of text.split('\n')){
  if(line.includes('|')) rows.push(line.split('|').map(cell=>cell.trim()))
  else{
   flush()
   blocks.push(<div key={blocks.length}>{line}</div>)
  }
 }
 flush()
 return blocks
}

function OfficialSources({turn}){
 const multi=turn.part_sources?.length
 const seen=new Set()
 const ids=multi?turn.part_sources:turn.sources.map(r=>r.chunk_id)
 return <>
  {!multi&&<small>AI generation is temporarily unavailable. Here is the most relevant information from the official knowledge base.</small>}
  {ids.map((id,i)=>{
   const source=turn.sources.find(r=>r.chunk_id===id)
   const repeat=seen.has(id)
   seen.add(id)
   return <div key={i}>
    {multi&&<b>Question {i+1}</b>}
    {!source?<p>No supporting information found in the knowledge base.</p>:repeat?
     <p>See the excerpt for question {ids.indexOf(id)+1}.</p>:
     <><Excerpt text={source.excerpt}/><Evidence r={source} compact/></>}
   </div>
  })}
 </>
}

function Retry({turn,onRetry}){
 const [now,tick]=state(Date.now)
 const remaining=Math.max(0,Math.ceil(((turn.retryAt||0)-now)/1000))
 useEffect(()=>{
  if(!remaining)return
  const timer=setInterval(()=>tick(Date.now()),250)
  return ()=>clearInterval(timer)
 },[remaining])
 return <button disabled={remaining>0} onClick={onRetry}><RotateCw/>
  {remaining?'Retry in '+remaining+'s':turn.error||turn.mode==='retrieval'?'Retry':'Regenerate'}
 </button>
}

function Evidence({r,compact}){
 return <details><summary>{r.filename} · §{r.section_number} · p. {r.page_number}–{r.page_end} · cosine {r.relevance_score}</summary>
 <b>{r.document_name}</b><p>{r.section_title}</p>{!compact&&<p className="whitespace-pre-line">{r.excerpt}</p>}
 <a href={pdf(r)} target="_blank" rel="noreferrer">View original PDF ↗</a></details>
}

function Evaluation({report}){
 const [method,choose]=state('hybrid')
 const labels={ms:'Mean retrieval (ms)',generation_ms:'Mean generation (ms)',correct:'Answer correctness',citation:'Exact citations',coverage:'Citation coverage',grounded:'Groundedness',numerical:'Numerical correctness',conditional:'Policy conditions',safe:'Safety proxy',abstention:'Retrieval abstention',final_abstention:'Final abstention'}
 if(!report.metrics)return <p>Run python evaluate.py in backend, then refresh.</p>
 const rows=report.rows.filter(x=>x.method===method)
 return <><select value={method} onChange={e=>choose(e.target.value)}>{Object.keys(report.metrics).map(k=><option key={k}>{k}</option>)}</select>
 <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 my-5">{Object.entries(report.metrics[method]).map(([k,v])=><article key={k}>{labels[k]||k}<h3>{v??'Unevaluated'}</h3></article>)}</div>
 {method==='hybrid'&&report.generation&&<p>Response modes · {Object.entries(report.generation.modes).map(([k,v])=>k+' '+v).join(' · ')}</p>}
 <h3>Cases passing by category</h3>
 {[...new Set(rows.map(x=>x.category))].map(c=>{const a=rows.filter(x=>x.category===c);return <span className="inline-block mr-4" key={c}>{c} {a.filter(x=>x.passed).length}/{a.length}</span>})}
 <p className="my-4">Pass measures retrieval within five results or correct rejection. Generation checks are heuristic. Failed responses count against generation scores.</p>
 <div className="overflow-auto"><table><thead><tr><th>Question</th><th>Expected</th><th>Retrieved</th><th>Result</th></tr></thead><tbody>{rows.map(x=><tr key={x.id}><td>{x.question}</td><td>{x.expected||'Abstain'} {x.targets.map(t=>t.document_id+' §'+t.section_number).join(', ')}</td><td>{x.actual||'None'} {x.answer}</td><td>{x.passed?'Pass':'Fail'}</td></tr>)}</tbody></table></div></>
}

function App(){
 const [chats,save]=state(()=>restoreChats(localStorage.chats,fresh))
 const [id,select]=state(chats[0].id), [page,setPage]=state('Chat'), [q,type]=state(''), [search,filter]=state('')
 const [dark,toggle]=state(localStorage.theme==='dark'), [open,show]=state(false),[busy,wait]=state(false)
 const [docs,load]=state([]),[report,result]=state({}),[health,status]=state(null),[term,find]=state(''),[copied,mark]=state('')
 const chat=chats.find(c=>c.id===id), end=useRef()
 useEffect(()=>{localStorage.chats=JSON.stringify(chats)},[chats])
 useEffect(()=>{localStorage.theme=dark?'dark':'light'},[dark])
 useEffect(()=>{
   const check=()=>api.get('/health').then(r=>status(r.data)).catch(()=>status(null))
   check()
   const timer=setInterval(check,20000)
   return ()=>clearInterval(timer)
 },[])
 useEffect(()=>{if(health){api.get('/documents').then(r=>load(r.data)).catch(()=>load([]));api.get('/evaluation/results').then(r=>result(r.data)).catch(()=>result({}))}},[health])
 useEffect(()=>{
   // React expects an optional cleanup function, never a scroll promise.
   end.current?.scrollIntoView({behavior:'smooth'})
 },[chats,busy,page,id])
 function go(p){setPage(p);show(false)}
 function change(c){select(c.id);go('Chat');type('')}
 function create(){const c=fresh();save([c,...chats]);change(c)}
 function patch(data){save(old=>old.map(c=>c.id===id?{...c,...data}:c))}
 function remove(){const rest=chats.filter(c=>c.id!==id);if(!rest.length)rest.push(fresh());save(rest);change(rest[0])}
 async function send(value,retry=false){
  const question=value.trim()
  if(!question||busy)return
  const prev=retry?chat.turns.slice(0,-1):chat.turns
  const turn={question}
  wait(true);type('')
  patch({title:chat.title==='New chat'?question.slice(0,44):chat.title,turns:[...prev,turn]})
  try{
   const {data}=await requestAnswer(api,question,id,prev)
   patch({turns:[...prev,{question,...data,retryAt:data.retry_after?Date.now()+data.retry_after*1000:0}]})
  }catch(e){patch({turns:[...prev,{question,error:e.response?.status===429?'Rate limited. Retry in a minute.':'Could not reach support. Please retry.'}]})}
  finally{wait(false)}
 }
 const theme=<button onClick={()=>toggle(!dark)}>{dark?<Sun/>:<Moon/>}{dark?'Light':'Dark'} mode</button>
 return <div className={'shell '+(dark?'night':'')}>
 {open&&<button aria-label="Close navigation" className="overlay" onClick={()=>show(false)}/>}
 <aside className={open?'visible':''}>
 <h2><i><Layers/></i>FinBase AI</h2>
 <button className="primary" disabled={busy} onClick={create}><Plus/>New chat</button>
 <input placeholder="Search conversations" value={search} onChange={e=>filter(e.target.value)}/>
 <small>RECENT</small>
 <div className="grow overflow-auto">{chats.filter(c=>c.title.toLowerCase().includes(search.toLowerCase())).map(c=><button className={page==='Chat'&&c.id===id?'active':''} key={c.id} onClick={()=>change(c)}><MessageCircle/><span className="truncate">{c.title}</span></button>)}</div>
 {[[Library,'Knowledge base'],[ChartColumn,'Evaluation'],[Settings,'Settings']].map(([Icon,name])=><button key={name} className={name===page?'active':''} onClick={()=>go(name)}><Icon/>{name}</button>)}
 {theme}<small>{health?'● Connected · '+(health.generation_configured?'Groq configured':'Excerpts only'):'○ Offline'}</small>
 </aside>
 <main><header><button className="mobile" aria-label="Menu" onClick={()=>show(true)}><Menu/></button><b className="grow truncate">{page==='Chat'?chat.title:page}</b>
 {page==='Chat'&&<><button disabled={busy} title="Rename" onClick={()=>{const title=window.prompt('Conversation name',chat.title)?.trim();if(title)patch({title})}}><Pencil/></button>
 <button disabled={busy} onClick={()=>{if(window.confirm('Clear messages?'))patch({turns:[]})}}>Clear</button>
 <button title="Delete" disabled={busy} onClick={()=>{if(window.confirm('Delete conversation?'))remove()}}><Trash2/></button></>}</header>
 <section><div className="content">
 {page!=='Chat'&&<h1>{page}</h1>}
 {page==='Evaluation'&&<Evaluation report={report}/>}
 {page==='Settings'&&<>{theme}<p>History stays in this browser. With Groq enabled, questions and retrieved passages go to Groq. Avoid personal details.</p><p>API · {api.defaults.baseURL}</p><button disabled={busy} onClick={()=>{if(window.confirm('Erase all chats?')){const c=fresh();save([c]);change(c)}}}>Erase all history</button></>}
 {page==='Knowledge base'&&<><input placeholder="Filter by category or filename" onChange={e=>find(e.target.value)}/>{!docs.length&&<p>Waiting for documents…</p>}{docs.filter(d=>JSON.stringify(d).toLowerCase().includes(term.toLowerCase())).map(d=><article key={d.filename}><small>{d.category} · {d.filename}</small><h3>{d.document_title}</h3>{d.pages} pages · {d.chunks} chunks · Indexed <a href={pdf(d)} target="_blank" rel="noreferrer">Preview ↗</a></article>)}</>}
 {page==='Chat'&&(!chat.turns.length?<div className="welcome"><small>INTELLIGENT FINANCIAL SUPPORT ASSISTANT</small><h1>How can I help today?</h1><p>Ask a question or explore a topic to see the policy behind the answer.</p>
 <div className="grid sm:grid-cols-2 gap-3 mt-7">{topics.map(([Icon,label,prompt])=><button disabled={busy} className="topic" key={label} onClick={()=>send(prompt)}><i><Icon/></i><span className="grow"><b>{label}</b><p>{prompt}</p></span><ArrowUpRight/></button>)}</div></div>:
 chat.turns.map((t,j)=><div key={j}><div className="bubble">{t.question}</div><h2><i><Layers/></i>{t.mode==='retrieval'?'Official document excerpts':'FinBase AI'}</h2>
 <div className="answer">{t.mode==='retrieval'&&t.sources?.length?<OfficialSources turn={t}/>:<Markdown remarkPlugins={[gfm]}>{t.answer||t.error||'Searching documents…'}</Markdown>}</div>
 {t.mode!=='retrieval'&&t.sources?.map(r=><Evidence key={r.chunk_id} r={r}/>)}
 <div className="flex items-center">{t.answer&&<><small>{t.mode} · {t.response_time_ms} ms</small><button title="Copy" onClick={async()=>{await navigator.clipboard.writeText(t.answer);mark(id+j)}}><Copy/>{copied===id+j?'Copied':''}</button></>}
 {j===chat.turns.length-1&&!busy&&!t.part_sources?.length&&<Retry turn={t} onRetry={()=>send(t.question,true)}/>}</div></div>))}
 <div ref={end}/></div></section>
 {page==='Chat'&&<footer><div><textarea rows="2" maxLength="800" value={q} placeholder="Ask about FinBase policies…" onChange={e=>type(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();send(q)}}}/><button aria-label="Send" className="primary" disabled={busy||!q.trim()} onClick={()=>send(q)}><ArrowUp/></button></div><p>Check the cited policy before acting. Never share passwords or OTPs.</p></footer>}
 </main></div>
}
createRoot(document.getElementById('root')).render(<App/>)
