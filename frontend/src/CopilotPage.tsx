import {useEffect,useState,type FormEvent} from 'react';
import {Sparkles,Send,Plus,MessageSquare,BarChart3,PackageSearch,TrendingUp,Users,ArrowUpRight} from 'lucide-react';
import {money,title} from './format';
import './copilot.css';
type Row=Record<string,any>;
function value(v:any){return v===null||v===undefined?'Unavailable':typeof v==='object'?JSON.stringify(v):typeof v==='number'?v.toLocaleString('en-IN',{maximumFractionDigits:2}):String(v)}
const quickActions = [
 {title:'Sales performance',description:'Compare recent sales and identify changes.',prompt:'Summarize sales performance for the latest completed month and compare it with the previous month.',icon:BarChart3},
 {title:'Inventory watch',description:'Investigate products with possible stock risks.',prompt:'Identify products with low inventory or possible stockout risk and include supporting data.',icon:PackageSearch},
 {title:'Forecast explained',description:'Understand the latest forecast and its limits.',prompt:'Explain the latest sales forecast, key drivers, assumptions, and limitations.',icon:TrendingUp},
 {title:'Customer signals',description:'Explore the customer patterns in available data.',prompt:'Summarize the customer segments contributing most to recent sales, if segment data is available.',icon:Users},
] as const;
export default function CopilotPage({api,token}:{api:(path:string,method?:string,body?:unknown)=>Promise<any>;token:string}){
 const [cap,setCap]=useState<Row|null>(null),[history,setHistory]=useState<Row[]>([]),[turns,setTurns]=useState<Row[]>([]),[conversation,setConversation]=useState<string|null>(null),[question,setQuestion]=useState(''),[start,setStart]=useState(''),[end,setEnd]=useState(''),[llm,setLlm]=useState(false),[busy,setBusy]=useState(false),[loading,setLoading]=useState(true),[error,setError]=useState(''),[refresh,setRefresh]=useState(0);
 useEffect(()=>{let live=true;setLoading(true);Promise.all([api('/copilot/capabilities'),api('/copilot/history')]).then(([c,h])=>{if(live){setCap(c);setHistory(h);setError('')}}).catch(e=>live&&setError(e.message)).finally(()=>live&&setLoading(false));return()=>{live=false}},[token,refresh]);
 async function ask(e:FormEvent){e.preventDefault();setBusy(true);setError('');try{const r=await api('/copilot','POST',{question,conversation_id:conversation,start:start||null,end:end||null,use_llm:llm});setTurns(t=>[...t,r]);setConversation(r.conversation_id);setQuestion('');setHistory(await api('/copilot/history'))}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 async function load(id:string){setBusy(true);setError('');try{const t=await api('/copilot/history/'+id);setTurns(t);setConversation(id)}catch(e){setError((e as Error).message)}finally{setBusy(false)}}
 return <div className="nexora-copilot">
 <section className="panel nexi-hero">
  <div className="nexi-pet-stage">
   <span className="nexi-orbit nexi-orbit-one"/>
   <span className="nexi-orbit nexi-orbit-two"/>
   <img className="nexi-pet" src="/assets/nexi-pet.svg" alt="Nexi, the friendly Nexora business copilot pet"/>
   <span className="nexi-pet-status"><span/>HERE TO HELP</span>
  </div>
  <div className="nexi-hero-copy">
   <div className="nexi-hero-eyebrow"><Sparkles size={15}/> YOUR BUSINESS SIDEKICK <span className="pill">COPILOT</span></div>
   <h2>Hi, I'm Nexi <span aria-hidden="true">👋</span></h2>
   <p>Your curious little business pet, ready to help you understand sales, spot useful patterns, and make better-informed decisions.</p>
   <div className="nexi-value-pills"><span>Evidence-backed answers</span><span>Forecast explanations</span><span>Human-in-control</span></div>
   <small>Answers use available synthetic business data; verify recommendations before acting.</small>
  </div>
 </section>
 {loading&&<p role="status">Loading your copilot workspace…</p>}{error&&<div role="alert" className="error">{error}<button onClick={()=>setRefresh(n=>n+1)}>Retry loading workspace</button></div>}
 <div className="copilot-layout"><aside className="panel copilot-history"><button disabled={busy} onClick={()=>{setConversation(null);setTurns([]);setQuestion('');setError('')}}><Plus size={15}/>New conversation</button><h3>Conversation history</h3>{history.length?history.map(h=><button className={h.conversation_id===conversation?'selected':''} key={h.conversation_id} disabled={busy} onClick={()=>load(h.conversation_id)}><MessageSquare size={14}/>{h.title}</button>):<p>No conversations yet.</p>}<small>Private to your account. Saved answers retain their original data period.</small></aside>
 <section className="copilot-chat">
 <div className="panel nexi-quick-actions">
  <div className="nexi-section-heading"><div><h3>What should we explore?</h3><p>Pick a starting point and Nexi will prepare a question using your business data.</p></div><span className="nexi-sparkle-mark"><Sparkles size={16}/> SMART SHORTCUTS</span></div>
  <div className="nexi-quick-grid">
   {quickActions.map(({title:actionTitle,description,prompt,icon:Icon})=><button className="nexi-quick-card" type="button" key={actionTitle} disabled={busy||loading} onClick={()=>{setQuestion(prompt);setError('')}}><span className="nexi-quick-icon"><Icon size={19}/></span><span className="nexi-quick-copy"><strong>{actionTitle}</strong><small>{description}</small></span><ArrowUpRight className="nexi-quick-arrow" size={16}/></button>)}
  </div>
 </div>
 <div className="copilot-suggestion-label"><Sparkles size={14}/> Suggested questions from your workspace</div>
 <div className="copilot-suggestions">{cap?.suggestions.map((q:string)=><button key={q} disabled={busy} onClick={()=>setQuestion(q)}>{q}</button>)}</div>
 {!turns.length&&<div className="panel"><h3>Start with a question</h3><p>Try a suggested question or specify a month, quarter, or reference dates. Relative dates use the latest recorded sale; the answer shows the exact period.</p></div>}
 <div role="log" aria-label="Copilot conversation" aria-live="polite">{turns.map(t=><article className="copilot-turn" key={t.id}><div className="copilot-question">{t.question}</div><div className="panel"><div className="copilot-answer-head"><strong>Nexora Business Copilot</strong><span className="pill">{t.mode}</span></div><p className="copilot-answer">{t.answer}</p><p className="copilot-period">Period: {t.period.start} – {t.period.end} · Data through {t.period.data_as_of}</p>{t.model&&<p>Model snapshot: {t.model.as_of} · Version {t.model.version}</p>}
 <div className="copilot-metrics">{t.key_metrics.map((m:Row,i:number)=><div key={i}><small>{m.label}</small><strong>{m.format==='money'?money(m.value):value(m.value)}{m.format==='percent'&&m.value!==null?'%':''}</strong>{m.note&&<small>{m.note}</small>}</div>)}</div>
 {t.evidence.length>0&&<><h3>Evidence / contributing factors</h3><ul>{t.evidence.map((e:Row)=><li key={e.id}>{e.text}<small>Source: {e.source}</small></li>)}</ul></>}
 <h3>Recommended management action</h3><ul>{t.recommended_actions.map((a:Row)=><li key={a.id}>{a.text}</li>)}</ul><div className="copilot-links">{t.links.map((l:Row)=><a href={l.href} key={l.href}>{l.label} ↗</a>)}</div>
 <details><summary>View supporting data</summary>{t.supporting_data.map((table:Row,i:number)=><section key={i}><h4>{table.title}</h4><small>Showing {table.displayed_rows} of {table.total_rows} retrieved rows.</small><div className="table-scroll"><table><thead><tr>{Object.keys(table.rows[0]||{}).map(k=><th key={k}>{title(k)}</th>)}</tr></thead><tbody>{table.rows.map((r:Row,j:number)=><tr key={j}>{Object.keys(table.rows[0]||{}).map(k=><td key={k}>{value(r[k])}</td>)}</tr>)}</tbody></table></div></section>)}{!t.supporting_data.length&&<p>No supporting records for this answer.</p>}{t.model&&<details><summary>Model metrics and methodology</summary><pre>{JSON.stringify(t.model.metadata,null,2)}</pre></details>}</details>
 <details className="copilot-limitations" open><summary>Data limitations</summary><ul>{t.limitations.map((n:string,i:number)=><li key={i}>{n}</li>)}</ul></details></div></article>)}</div>
 <form className="panel copilot-composer" onSubmit={ask}><fieldset disabled={busy||loading}><label htmlFor="copilot-question">Business question</label><textarea id="copilot-question" value={question} onChange={e=>setQuestion(e.target.value)} minLength={3} maxLength={1000} required placeholder="Why did profit decline last quarter?"/><div className="copilot-dates"><label>Reference start (optional)<input type="date" value={start} onChange={e=>setStart(e.target.value)} required={!!end}/></label><label>Reference end (optional)<input type="date" value={end} onChange={e=>setEnd(e.target.value)} required={!!start}/></label></div>{cap?.llm_available?<label className="copilot-optin"><input type="checkbox" checked={llm} onChange={e=>setLlm(e.target.checked)}/>{cap.llm_disclosure}</label>:<small>Deterministic mode · no external API required</small>}<button className="primary" disabled={!question.trim()||busy||loading}><Send size={15}/>{busy?'Retrieving business evidence…':'Ask Copilot'}</button></fieldset></form>
 </section></div></div>
}
