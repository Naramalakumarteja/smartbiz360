import {useEffect,useState,type FormEvent} from 'react';
import {LineChart,Line,BarChart,Bar,XAxis,YAxis,CartesianGrid,Tooltip,Legend,ResponsiveContainer} from 'recharts';
import {Download,RefreshCw,Search} from 'lucide-react';
import {money,title} from './format';
import { apiUrl } from './apiUrl';
import './predictive.css';

type Row=Record<string,any>;
type Dashboard={version:string;as_of:string;horizon:number;metadata:Record<string,Row>;models:Record<string,any>};
const names:Record<string,string>={revenue:'Revenue forecast',churn:'Customer churn',attrition:'Employee attrition',demand:'Product demand',segmentation:'Customer clusters',marketing:'Campaign prediction'};
const colors=['#218d73','#dfaa57','#c16c63','#7e91bd'];
const percent=(v:number)=>`${(v*100).toFixed(1)}%`;
const number=(v:number)=>v.toLocaleString('en-IN',{maximumFractionDigits:2});
const metricLabel=(key:string)=>({ROC_AUC:'ROC-AUC',F1:'F1',R2:'R²',MAE:'MAE',RMSE:'RMSE',Brier:'Brier loss',majority_accuracy:'Majority baseline accuracy',seasonal_naive_MAE:'Seasonal-naive MAE',mean_baseline_MAE:'Mean baseline MAE'}[key]||title(key));
function metricValue(key:string,value:any){if(value===null)return 'Unavailable';return ['accuracy','precision','recall','F1','majority_accuracy'].includes(key)?percent(value):number(value)}

export default function PredictivePage({api,token}:{api:(path:string,method?:string,body?:unknown)=>Promise<any>;token:string}){
 const [data,setData]=useState<Dashboard|null>(null),[horizon,setHorizon]=useState(6),[active,setActive]=useState('revenue'),[loading,setLoading]=useState(true),[error,setError]=useState(''),[refresh,setRefresh]=useState(0),[exporting,setExporting]=useState(false);
 const [scenario,setScenario]=useState<Row|null>(null),[estimate,setEstimate]=useState<Row|null>(null),[estimating,setEstimating]=useState(false);
 useEffect(()=>{let live=true;setLoading(true);setError('');api(`/predictive/dashboard?horizon=${horizon}`).then(d=>{if(live){setData(d);setScenario(s=>s||d.models.marketing.examples[0])}}).catch(e=>live&&setError(e.message)).finally(()=>live&&setLoading(false));return()=>{live=false}},[horizon,refresh,token]);
 async function download(){setExporting(true);setError('');try{const r=await fetch(apiUrl(`/predictive/export/${active}?horizon=${horizon}`),{headers:{Authorization:`Bearer ${token}`}});if(!r.ok)throw Error('Prediction export failed');const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download=`smartbiz-${active}-predictions.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch(e){setError((e as Error).message)}finally{setExporting(false)}}
 async function predictCampaign(e:FormEvent){e.preventDefault();if(!scenario)return;setEstimating(true);setEstimate(null);setError('');try{const {name,...body}=scenario;setEstimate(await api('/predictive/marketing/estimate','POST',body))}catch(e){setError((e as Error).message)}finally{setEstimating(false)}}
 const meta=data?.metadata[active];const model=data?.models[active];
 const revenue=data?.models.revenue.forecast.reduce((s:number,r:Row)=>s+r.forecast,0)||0;
 const high=(name:string)=>data?.models[name].rows.filter((r:Row)=>r.risk==='High').length||0;
 return <div className="predictive-page">
  <div className="ml-intro"><div><h2>Predictive intelligence</h2><p>Learned from Nexora database history. Forecasts and risk estimates are exploratory, not guarantees.</p></div><span className="pill">Reproducible · seed 360</span></div>
  <div className="business-toolbar"><label>Forecast horizon<select aria-label="Forecast horizon" value={horizon} onChange={e=>setHorizon(Number(e.target.value))}>{[1,3,6,9,12].map(n=><option key={n} value={n}>{n} {n===1?'month':'months'}</option>)}</select></label><div className="business-actions"><button onClick={()=>setRefresh(r=>r+1)} disabled={loading}><RefreshCw size={15}/>Refresh predictions</button><button disabled={!data||exporting||loading} onClick={download}><Download size={15}/>Export predictions</button></div></div>
  {error&&<div className="error" role="alert">{error}<button onClick={()=>setRefresh(r=>r+1)}>Retry</button></div>}
  {loading&&<div role="status" className="module-loading">Loading trained models and database predictions…</div>}
  {data&&<>
   <p className="ml-scope">Snapshot through <strong>{data.as_of}</strong> · version {data.version} · horizon applies to revenue and demand. Classifiers estimate the next 90 days. Historical date filters do not alter a trained model.</p>
   <div className="business-kpis"><MLCard label={`${data.horizon}-month revenue estimate`} value={money(revenue)}/><MLCard label="High churn scores" value={String(high('churn'))}/><MLCard label="High attrition scores" value={String(high('attrition'))}/><MLCard label="Products with projected shortfall" value={String(data.models.demand.rows.filter((r:Row)=>r.stock_out_risk==='High').length)}/></div>
   <div className="ml-tabs" role="tablist" aria-label="Predictive model">{Object.entries(names).map(([key,label])=><button role="tab" aria-selected={active===key} key={key} className={active===key?'selected':''} onClick={()=>{setActive(key);setEstimate(null)}}>{label}</button>)}</div>
   {active==='revenue'&&<>
    <Chart title="Historical revenue and monthly forecast"><LineChart data={[...model.history,...model.forecast]}><CartesianGrid vertical={false}/><XAxis dataKey="month" minTickGap={45}/><YAxis width={85} tickFormatter={money}/><Tooltip formatter={(v:any)=>money(Number(v))}/><Legend/><Line type="monotone" dataKey="actual" name="Historical revenue" stroke={colors[0]} dot={false}/><Line type="monotone" dataKey="forecast" name="Forecast" stroke={colors[1]} strokeWidth={3}/><Line dataKey="lower" name="Lower error scenario" stroke="#8496a1" strokeDasharray="5 5" dot={false}/><Line dataKey="upper" name="Upper error scenario" stroke="#8496a1" strokeDasharray="5 5" dot={false}/></LineChart></Chart>
    <p className="ml-caution">Error bands use six holdout residuals. They are approximate scenarios, not calibrated 90% prediction intervals.</p>
    <MLTable rows={model.forecast} columns={['month','forecast','lower','upper']}/>
    <Chart title="Forecast validation: last six complete months"><BarChart data={model.validation}><CartesianGrid vertical={false}/><XAxis dataKey="month"/><YAxis width={85} tickFormatter={money}/><Tooltip/><Legend/><Bar dataKey="actual" fill={colors[0]}/><Bar dataKey="predicted" fill={colors[1]}/></BarChart></Chart>
   </>}
   {['churn','attrition'].includes(active)&&<>
    <div className="ml-caution">{active==='attrition'?'Employee-level estimates are exploratory and must not determine employment decisions. Promotion history is unavailable and excluded.':'Churn means no purchase in the next 90 days, not permanent customer loss.'} Factors describe associations within the model, not causes.</div>
    <div className="business-charts"><Chart title="Risk distribution"><BarChart data={['Low','Medium','High'].map(risk=>({risk,entities:model.rows.filter((r:Row)=>r.risk===risk).length}))}><XAxis dataKey="risk"/><YAxis allowDecimals={false}/><Tooltip/><Bar dataKey="entities" fill={colors[0]}/></BarChart></Chart><Chart title="Most influential model features"><BarChart data={meta?.important_features.slice(0,7)} layout="vertical" margin={{left:20,right:20}}><XAxis type="number"/><YAxis type="category" dataKey="feature" width={135} tick={{fontSize:10}}/><Tooltip/><Bar dataKey="importance" name="Absolute coefficient" fill={colors[1]}/></BarChart></Chart></div>
    <h3>Highest estimated risks first</h3><p>Low &lt;40% · Medium 40–70% · High ≥70%. A high-risk group may be empty. Classification metrics use a separate 50% decision threshold.</p>
    <MLTable key={active} rows={model.rows.map((r:Row)=>({...r,probability:percent(r.probability),factors:r.important_factors.map((f:Row)=>`${title(f.feature)} (${r.features[f.feature]===undefined?'category':numberValue(r.features[f.feature])}): associated with higher modeled risk`).join('; ')||'No positive contribution among the displayed factors'}))} columns={['id','name','probability','risk','factors']} filter="risk"/>
   </>}
   {active==='demand'&&<>
    <Chart title="Category demand versus current inventory"><BarChart data={model.categories}><CartesianGrid vertical={false}/><XAxis dataKey="category"/><YAxis/><Tooltip/><Legend/><Bar dataKey="predicted_demand" name={`${data.horizon}-month demand`} fill={colors[0]}/><Bar dataKey="inventory" name="Current inventory" fill={colors[1]}/></BarChart></Chart>
    <p className="ml-caution">Stock-out risk assumes no replenishment: High if predicted demand exceeds stock; Medium if the upper error scenario exceeds stock. It is not a probability.</p>
    <MLTable rows={model.rows} columns={['id','name','category','predicted_demand','inventory','shortfall','stock_out_risk']} filter="stock_out_risk"/>
   </>}
   {active==='segmentation'&&<>
    <Chart title="Learned customer clusters"><BarChart data={model.centroids}><CartesianGrid vertical={false}/><XAxis dataKey="segment" tick={{fontSize:10}} interval={0}/><YAxis/><Tooltip/><Bar dataKey="customers" fill={colors[0]}/></BarChart></Chart>
    <h3>Cluster profiles</h3><MLTable rows={model.centroids} columns={['segment','customers','recency','frequency','monetary']}/>
    <h3>Customer assignments</h3><MLTable rows={model.rows} columns={['id','name','segment','recency','frequency','monetary']} filter="segment"/>
   </>}
   {active==='marketing'&&<>
    <Chart title="Out-of-time campaign validation"><BarChart data={model.rows}><CartesianGrid vertical={false}/><XAxis dataKey="id"/><YAxis/><Tooltip/><Legend/><Bar dataKey="actual_remaining_conversions" name="Actual remaining conversions" fill={colors[0]}/><Bar dataKey="predicted_remaining_conversions" name="Predicted at day 7" fill={colors[1]}/></BarChart></Chart>
    <MLTable rows={model.rows} columns={['id','name','channel','observed_first_week','actual_remaining_conversions','predicted_remaining_conversions','predicted_total_conversions']}/>
    {scenario&&<section className="panel"><h3>Estimate a campaign from its first week</h3><p>Starting inputs are observed database activity. Edited inputs are a conditional scenario, not a causal marketing forecast.</p><form className="ml-scenario" onSubmit={predictCampaign}><label>Load observed example<select aria-label="Observed campaign example" value={scenario.name||''} onChange={e=>{setScenario({...model.examples.find((x:Row)=>x.name===e.target.value)});setEstimate(null)}}>{model.examples.map((x:Row)=><option key={x.name}>{x.name}</option>)}</select></label>{['spend_7d','impressions_7d','clicks_7d','conversions_7d','remaining_days'].map(k=><label key={k}>{title(k)}<input aria-label={title(k)} required type="number" min={k==='remaining_days'?1:0} step={k==='spend_7d'?'.01':1} max={k==='remaining_days'?90:1000000000} value={scenario[k]} onChange={e=>{setScenario({...scenario,[k]:Number(e.target.value)});setEstimate(null)}}/></label>)}<label>Channel<select aria-label="Campaign channel" value={scenario.channel} onChange={e=>{setScenario({...scenario,channel:e.target.value});setEstimate(null)}}>{Array.from(new Set(model.examples.map((x:Row)=>x.channel))).map((c:any)=><option key={c}>{c}</option>)}</select></label><button className="primary" disabled={estimating}>{estimating?'Estimating…':'Estimate conversions'}</button></form>{estimate&&<div role="status" className="notice">Estimated remaining conversions: {number(estimate.remaining_conversions)} · Estimated total: {number(estimate.total_conversions)}. {estimate.note}</div>}</section>}
   </>}
   {meta&&<section className="panel ml-model-info"><div className="panel-head"><div><h2>Model performance & information</h2><p>{meta.algorithm}</p></div><span className="pill">{meta.name}</span></div>
    {meta.metrics.R2<0&&<p className="ml-caution">Negative R²: predictions perform worse than the holdout mean on squared error. Treat this forecast cautiously.</p>}
    {meta.metrics.accuracy!==undefined&&meta.metrics.accuracy<=meta.metrics.majority_accuracy&&<p className="ml-caution">Accuracy does not exceed the majority-class baseline. Review recall and class counts before interpreting this model.</p>}
    {meta.metrics.positive_labels!==undefined&&meta.metrics.positive_labels<20&&<p className="ml-caution">Only {meta.metrics.positive_labels} positive outcomes in validation; estimates of performance are unstable.</p>}
    <div className="ml-metrics">{Object.entries(meta.metrics).map(([key,value])=><div key={key}><span>{metricLabel(key)}</span><strong>{metricValue(key,value)}</strong></div>)}</div>
    <dl className="ml-metadata"><div><dt>Training date</dt><dd>{new Date(meta.trained_at).toLocaleString()}</dd></div><div><dt>Version</dt><dd>{meta.version}</dd></div><div><dt>Dataset size</dt><dd>{number(meta.dataset_size)} observations</dd></div><div><dt>Evaluation train / holdout</dt><dd>{number(meta.training_rows)} / {number(meta.validation_rows)}</dd></div><div><dt>Features</dt><dd>{meta.feature_names.map(title).join(', ')}</dd></div>{meta.validation_start&&<div><dt>Temporal boundary</dt><dd>Train through {meta.train_end}; validation from {meta.validation_start}</dd></div>}</dl>
    <div className="methodology"><h3>How to interpret this model</h3>{meta.notes.map((note:string)=><p key={note}>{note}</p>)}<p>Metrics describe synthetic historical holdouts, not future or real-world performance. Models refresh through the reproducible training script; page refresh does not retrain.</p></div>
   </section>}
  </>}
 </div>
}
function numberValue(v:any){return typeof v==='number'?number(v):String(v)}
function MLCard({label,value}:{label:string;value:string}){return <section className="kpi"><div>{label}</div><strong>{value}</strong><small>Saved model snapshot</small></section>}
function Chart({title:heading,children}:{title:string;children:React.ReactElement}){return <section className="panel ml-chart"><h3>{heading}</h3><div className="module-chart"><ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer></div></section>}
function MLTable({rows,columns,filter}:{rows:Row[];columns:string[];filter?:string}){
 const [search,setSearch]=useState(''),[selected,setSelected]=useState(''),[page,setPage]=useState(0);
 const filtered=rows.filter(r=>(!selected||r[filter||'']===selected)&&columns.some(k=>String(r[k]??'').toLowerCase().includes(search.toLowerCase())));const pages=Math.max(1,Math.ceil(filtered.length/20));const current=Math.min(page,pages-1);
 return <section className="panel business-data"><div className="table-search"><Search size={16}/><input aria-label="Search predictions" placeholder="Search predictions…" value={search} onChange={e=>{setSearch(e.target.value);setPage(0)}}/>{filter&&<select aria-label={title(filter)+' filter'} value={selected} onChange={e=>{setSelected(e.target.value);setPage(0)}}><option value="">All {title(filter)}</option>{Array.from(new Set(rows.map(r=>r[filter]))).map(v=><option key={v}>{v}</option>)}</select>}<span>{filtered.length} records</span></div><div className="table-scroll"><table><thead><tr>{columns.map(k=><th key={k}>{title(k)}</th>)}</tr></thead><tbody>{filtered.slice(current*20,(current+1)*20).map((r,i)=><tr key={i}>{columns.map(k=><td key={k} className={k==='factors'?'ml-factors':''}>{r[k]===null?'—':numberValue(r[k])}</td>)}</tr>)}</tbody></table></div>{!filtered.length&&<p>No matching predictions.</p>}<div className="pagination"><button disabled={!current} onClick={()=>setPage(current-1)}>Previous</button><span>Page {current+1} of {pages}</span><button disabled={current===pages-1} onClick={()=>setPage(current+1)}>Next</button></div></section>
}
