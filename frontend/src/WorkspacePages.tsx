import {Likelihood} from './sentinel/Likelihood'

import {ExternalEvaluation} from './sentinel/ExternalEvaluation'

import {ActionCenter} from './sentinel/ActionCenter'

import {useState} from 'react'

import {Activity,ArrowRight,ArrowUpRight,Bell,BookOpen,Check,ChevronLeft,ChevronRight,FileText,FlaskConical,LayoutDashboard,LockKeyhole,LogOut,Play,RefreshCw,Search,Settings,Shield,ShieldAlert,Workflow as WorkflowIcon,Download,Clock,Command} from 'lucide-react'

import {Area,AreaChart,CartesianGrid,ResponsiveContainer,Tooltip,XAxis,YAxis,BarChart,Bar,Cell} from 'recharts'

import {api} from './api/client'

import {useApi} from './hooks/useApi'

import {Badge,Panel,Empty,ErrorBox,Skeleton,SourceCard,human,date} from './components/ui'

import type {Alert,Incident,Overview,Source} from './types'



const NAV=[['Overview',LayoutDashboard],['Alerts',ShieldAlert],['Incidents',Shield],['Investigations',WorkflowIcon],['Threat Knowledge',BookOpen],['Evaluation',FlaskConical],['Reports',FileText],['Settings',Settings]] as const

const COLORS=['#ef6b78','#edaa56','#6e8dec','#52bda6','#ad8ce4','#5fa8c7']



function Heading({eyebrow,title,description,children}:{eyebrow:string;title:string;description:string;children?:React.ReactNode}){return <div className="page-heading"><div><small>{eyebrow}</small><h1>{title}</h1><p>{description}</p></div><div className="heading-actions">{children}</div></div>}



function OverviewPage({onOpen}:{onOpen:(id:string)=>void}){

 const [queueSort,setQueueSort]=useState('timestamp')
 const stats=useApi<Overview>('/overview',5000), alerts=useApi<{items:Alert[];total:number}>(`/alerts?page_size=6&sort=${queueSort}`,5000)

 if(stats.error)return <ErrorBox message={stats.error}/>;if(!stats.data)return <Skeleton/>

 const s=stats.data,trend=Object.entries(s.trend).map(([day,count])=>({day:day.slice(5),count})),threats=Object.entries(s.threats).sort((a,b)=>b[1]-a[1]).slice(0,5).map(([name,value])=>({name:human(name),value}))

 return <><Heading eyebrow="SECURITY OPERATIONS" title="Your security, in focus." description="Monitor signals. Connect evidence. Investigate with confidence."><button className="button" onClick={()=>{stats.refresh();alerts.refresh()}}><RefreshCw size={15}/>Refresh</button><select aria-label="Dashboard alert order" value={queueSort} onChange={e=>setQueueSort(e.target.value)}><option value="timestamp">Newest alerts first</option><option value="risk_score">Highest risk first</option></select><span className="date-chip">Live FinPay + research records</span></Heading><div className="stat-grid">{['CRITICAL','HIGH','MEDIUM','LOW'].map((severity,i)=><div className="stat-card" key={severity}><div><span className="stat-dot" style={{background:COLORS[i]}}/>{human(severity)} alerts<ShieldAlert size={15}/></div><strong>{s.severity[severity]||0}</strong><small>Observed detection alerts</small></div>)}</div><div className="operations-strip"><span><span className="mini-icon"><Shield size={17}/></span><strong>{s.active_incidents}</strong> active incidents</span><span><span className="mini-icon green"><Check size={17}/></span><strong>{s.completed_investigations}</strong> completed investigations</span><span><Clock size={17}/><strong>{s.average_investigation_ms===null?'—':(s.average_investigation_ms/1000).toFixed(2)+'s'}</strong> average investigation</span></div><div className="chart-grid"><Panel title="Alert activity" subtitle="Recorded alerts by event date" action={<span className="chart-legend"><i/> Alerts</span>}>{trend.length?<div className="chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend} margin={{left:-20,right:20,top:20,bottom:0}}><defs><linearGradient id="area" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#7493ed" stopOpacity={.22}/><stop offset="100%" stopColor="#7493ed" stopOpacity={0}/></linearGradient></defs><CartesianGrid vertical={false} stroke="#232d3e" strokeDasharray="3 5"/><XAxis dataKey="day" tickLine={false} axisLine={false} tick={{fill:'#7e8ba1',fontSize:11}}/><YAxis tickLine={false} axisLine={false} tick={{fill:'#7e8ba1',fontSize:11}}/><Tooltip contentStyle={{background:'#172131',border:'1px solid #344159',borderRadius:8}}/><Area isAnimationActive={false} dot={{r:4}} type="monotone" dataKey="count" stroke="#819af0" strokeWidth={2.5} fill="url(#area)"/></AreaChart></ResponsiveContainer></div>:<Empty/>}</Panel><Panel title="Threat landscape" subtitle="Top categories from detection rules"><div className="threat-list">{threats.map((t,i)=><div key={t.name}><div><span><i style={{background:COLORS[i]}}/>{t.name}</span><strong>{t.value}</strong></div><div className="bar-track"><span style={{width:Math.max(3,t.value/(threats[0]?.value||1)*100)+'%',background:COLORS[i]}}/></div></div>)}</div><div className="panel-foot"><Activity size={14}/> Counts reflect detected hypotheses, not confirmed attacks.</div></Panel></div><Panel title="Alert queue" subtitle={queueSort==='timestamp'?'Newest detected activity first':'Highest-risk activity first'} action={<span className="muted">{alerts.data?.total||0} total alerts</span>}>{alerts.error?<ErrorBox message={alerts.error}/>:<AlertTable rows={alerts.data?.items||[]} onOpen={onOpen}/>}</Panel><div className="bottom-grid"><Panel title="Signals by source" subtitle="Separate data layers, shared investigation"><div className="source-counts">{Object.entries(s.sources).map(([name,n])=><div key={name}><span><span className="mini-icon"><Activity size={16}/></span>{human(name)}</span><strong>{n}</strong></div>)}</div></Panel><div className="explain-card"><span className="eyebrow">BUILT FOR EXPLAINABILITY</span><h2>Every signal has a story.<br/>Every decision needs evidence.</h2><p>Five specialized agents connect your event timeline with trusted security knowledge and a transparent risk assessment.</p><div className="agent-mini">{['Detect','Enrich','Investigate','Assess','Respond'].map((v,i)=><span key={v}>{i>0&&<ArrowRight size={11}/>}<b>{v}</b></span>)}</div></div></div></>

}



function AlertTable({rows,onOpen}:{rows:Alert[];onOpen:(id:string)=>void}){return rows.length?<div className="table-scroll"><table><thead><tr><th>Alert / user</th><th>Severity</th><th>Source</th><th>Risk score</th><th>Status</th><th>Detected</th><th/></tr></thead><tbody>{rows.map(a=><tr key={a.alert_id} onClick={()=>onOpen(a.incident_id)}><td><button className="table-link" onClick={()=>onOpen(a.incident_id)}>{human(a.alert_type)}</button><small className="mono">{a.user_id} <span>· {a.alert_id.slice(-8)}</span></small></td><td><Badge value={a.severity}/></td><td><span className="source-label">{a.source.map(human).join(', ')}</span></td><td><div className="risk-cell"><strong>{a.risk_score}</strong><span><i style={{width:a.risk_score+'%',background:a.risk_score>=70?COLORS[0]:COLORS[1]}}/></span></div></td><td><span className={'status '+a.status}><i/>{human(a.status)}</span></td><td className="muted nowrap">{date(a.timestamp)}</td><td><ArrowUpRight size={16}/></td></tr>)}</tbody></table></div>:<Empty/>}



function AlertsPage({query,initialSeverity='',onOpen}:{query:string;initialSeverity?:string;onOpen:(id:string)=>void}){

 const [search,setSearch]=useState(query),[severity,setSeverity]=useState(['CRITICAL','HIGH','MEDIUM','LOW'].includes(initialSeverity)?initialSeverity:''),[status,setStatus]=useState(''),[sort,setSort]=useState('timestamp'),[page,setPage]=useState(1)

 const state=useApi<{items:Alert[];total:number}>(`/alerts?q=${encodeURIComponent(search)}&severity=${severity}&status=${status}&sort=${sort}&page=${page}`)

 return <><Heading eyebrow="DETECTION & TRIAGE" title="Alert queue" description="Prioritize suspicious activity using transparent risk factors."/><div className="filterbar"><label className="search-field"><Search size={16}/><input aria-label="Search alerts" placeholder="Search user, IP, device or alert..." value={search} onChange={e=>{setSearch(e.target.value);setPage(1)}}/></label><select aria-label="Severity filter" value={severity} onChange={e=>{setSeverity(e.target.value);setPage(1)}}><option value="">All severities</option>{['CRITICAL','HIGH','MEDIUM','LOW'].map(s=><option key={s}>{s}</option>)}</select><select aria-label="Status filter" value={status} onChange={e=>{setStatus(e.target.value);setPage(1)}}><option value="">All statuses</option><option value="pending">Pending</option><option value="completed">Completed</option></select><select aria-label="Sort alerts" value={sort} onChange={e=>setSort(e.target.value)}><option value="timestamp">Newest first</option><option value="risk_score">Highest risk</option></select></div><Panel title="Detected activity" subtitle={`${state.data?.total||0} matching alerts`}>{state.error?<ErrorBox message={state.error}/>:state.loading?<Skeleton/>:<AlertTable rows={state.data?.items||[]} onOpen={onOpen}/>}<div className="pagination"><span>Page {page}</span><button disabled={page===1} className="button" onClick={()=>setPage(page-1)}><ChevronLeft size={14}/> Previous</button><button className="button" disabled={page*20>=(state.data?.total||0)} onClick={()=>setPage(page+1)}>Next<ChevronRight size={14}/></button></div></Panel></>

}



function IncidentsPage({page,onOpen}:{page:string;onOpen:(id:string)=>void}){

 const {data,error,loading}=useApi<Incident[]>('/incidents',5000)

 const rows=(data||[]).filter(i=>page!=='Reports'||i.status==='completed').sort((a,b)=>b.alert.risk_score-a.alert.risk_score)

 return <><Heading eyebrow="INVESTIGATION WORKSPACE" title={page} description={page==='Reports'?'Completed incident reports with evidence, decisions and workflow traces.':'Connect the activity timeline, supporting evidence and analyst decisions.'}/>{error?<ErrorBox message={error}/>:loading?<Skeleton/>:<div className="incident-grid">{rows.length?rows.map(i=><button className="incident-card" key={i.incident_id} onClick={()=>onOpen(i.incident_id)}><div><Badge value={i.alert.severity}/><span className={'status '+i.status}><i/>{human(i.status)}</span></div><small className="mono">{i.incident_id}</small><h2>{human(i.alert.alert_type)}</h2><p>{i.alert.user_id} · {i.alert.triggered_rules.length} observed signals</p><div className="incident-bottom"><span>Risk <strong>{i.alert.risk_score}<small>/100</small></strong></span><span>{i.agent_trace?.length||0}/5 agents <ArrowUpRight size={16}/></span></div></button>):<Empty text="No matching incidents. Complete an investigation to create a report."/>}</div>}</>

}



function Investigation({id,back}:{id:string;back:()=>void}){

 const state=useApi<Incident>('/incidents/'+id,1500),[error,setError]=useState(''),[feedback,setFeedback]=useState(''),[busy,setBusy]=useState(false)

 const i=state.data

 async function run(){setBusy(true);setError('');try{await api('/incidents/'+id+'/investigate',{});state.refresh()}catch(e){setError((e as Error).message)}finally{setBusy(false)}}

 async function review(verdict:string){try{await api('/feedback',{incident_id:id,verdict});setFeedback('Analyst feedback saved to audit history.')}catch(e){setError((e as Error).message)}}

 function download(){const url=URL.createObjectURL(new Blob([JSON.stringify(i,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=id+'.json';a.click();URL.revokeObjectURL(url)}

 if(state.error)return <ErrorBox message={state.error}/>;if(!i)return <Skeleton/>

 const investigationReady=i.agent_trace.some(t=>t.agent==='investigation'&&t.status==='completed')
 const assessment=i.agent_trace.some(t=>t.agent==='risk'&&t.status==='completed')?i.assessment:undefined

 return <><button className="back" onClick={back}><ChevronLeft size={14}/>Back to incidents</button><Heading eyebrow={id} title={human((investigationReady?i.investigation?.predicted_threat:undefined)||i.alert.alert_type)} description={`${i.alert.user_id} · ${date(i.alert.timestamp)} · ${i.events.length} correlated events`}><button className="button" onClick={()=>window.print()}><FileText size={15}/>Print report</button><button className="button" onClick={download}><Download size={15}/>JSON</button><button className="button primary" disabled={busy||i.status==='running'} onClick={run}><Play size={15}/>{i.status==='running'?'Investigating…':i.status==='completed'?'Run again':'Investigate'}</button></Heading><div className="incident-meta"><Badge value={i.alert.severity}/><span className={'status '+i.status}><i/>{human(i.status)}</span><span><LockKeyhole size={14}/> Recommendations only</span><span className="mode-label">{i.mode==='demo'?'Deterministic demo · not an LLM result':'Live LLM · analyst verification required'}</span></div>{(error||i.error)&&<ErrorBox message={error||i.error||''}/>}<div className="workflow-strip">{['detection','enrichment','investigation','risk','response'].map((agent,n)=>{const trace=i.agent_trace.find(t=>t.agent===agent);const running=i.status==='running'&&i.current_agent===agent;return <div className={trace?'done':running?'running':''} key={agent}><span className="step-number">{trace?<Check size={14}/>:n+1}</span><span><strong>{human(agent)} agent</strong><small>{trace?`${trace.duration_ms.toFixed(0)} ms · completed`:running?'Running':i.status==='failed'&&i.current_agent===agent?'Failed':'Waiting'}</small></span>{n<4&&<ChevronRight size={15}/>}</div>})}</div>{investigationReady&&i.investigation&&<div className="narrative"><span className="mini-icon"><WorkflowIcon size={20}/></span><div><small>INVESTIGATION HYPOTHESIS</small><p>{i.investigation.narrative}</p></div></div>}<div className="investigation-grid"><Panel title="Event timeline" subtitle="Observed activity - IST"><div className="timeline">{i.events.map(e=><div className="timeline-event" key={e.event_id}><span className={'timeline-node '+(e.event_type==='LOGIN_FAILURE'?'warning':'')}/><time>{new Date(e.timestamp).toLocaleTimeString('en-IN',{timeZone:'Asia/Kolkata',hour12:false})}</time><h3>{human(e.event_type)}</h3>{e.amount!==null&&<strong className="amount">₹{e.amount.toLocaleString('en-IN')}</strong>}<p>{e.device_id||e.user_id}<br/>{e.ip_address}</p><details><summary>Event details</summary><pre>{JSON.stringify(e.features,null,2)}</pre><small className="mono">{e.event_id}</small></details></div>)}</div></Panel><div className="evidence-column"><Panel title="Observed evidence" subtitle="Signals linked to actual event IDs"><div className="signal-list">{Object.entries(i.alert.detected_signals).map(([signal,ids])=><details key={signal}><summary><Check size={15}/><span>{human(signal)}</span><small>{ids.length} events</small></summary><p className="mono">{ids.join(', ')}</p></details>)}</div></Panel><Panel title="Retrieved intelligence" subtitle="Expand a source to inspect the supporting passage">{i.retrieved_evidence?.length?<div className="source-list">{i.retrieved_evidence.map(s=><SourceCard source={s} key={s.chunk_id}/>)}</div>:<Empty text="Run an investigation to retrieve relevant security knowledge."/>}</Panel>{investigationReady&&i.investigation&&<Panel title="Alternatives & claim review"><div className="prose">{i.investigation.alternatives.map(a=><p key={a}>{a}</p>)}{assessment?.unsupported_claims.map((c,n)=><div className="error" key={n}>Unsupported: {c.text}</div>)}{assessment?.claims_requiring_review.map((c,n)=><details key={n}><summary>Needs semantic verification</summary><p>{c.text}</p><small>{c.event_ids.join(', ')}</small></details>)}</div></Panel>}</div><div className="risk-column"><Panel title="Risk assessment" subtitle="Policy priority and investigation evidence"><Likelihood value={assessment?.decision?.attack_likelihood} investigated={!!assessment} status={i.status}/>{assessment?.decision?.scope==='provisional_security_screening'&&<p className="risk-note"><strong>Provisional screening: {human(assessment.decision.label||'REVIEW')}</strong><br/>This is a screening hypothesis, not a confirmed attack. Review the evidence before approving a response.</p>}<div className="risk-summary"><div className="score-ring" style={{'--score':(assessment?.risk_score??i.alert.risk_score)+'%'} as React.CSSProperties}><strong>{assessment?.risk_score??i.alert.risk_score}</strong><small>/ 100</small></div><div><Badge value={i.alert.severity}/><h3>{assessment?.confidence?human(assessment.confidence):'Investigation pending'}</h3><small>{assessment?'Evidence confidence':'Run Investigate to assess evidence'}</small></div></div><div className="weights">{Object.entries(assessment?.factor_weights||i.alert.factor_weights).map(([name,weight])=><div key={name}><span>{human(name)}</span><strong>+{weight}</strong></div>)}</div><p className="risk-note">{assessment?.explanation||'Configured factor weights, capped at 100. Not a probability.'}</p>{assessment?.mitre_mapping.map(m=><div className="mitre" key={m.technique_id}><span>{m.technique_id}</span>{m.name}<small>Possible mapping</small></div>)}</Panel><Panel title="Recommended actions" subtitle="Human approval required">{i.agent_trace.some(t=>t.agent==='response'&&t.status==='completed')&&i.recommendations?.length?<div className="actions">{i.recommendations.map((a,n)=><div key={n}><div className="action-title"><span>{n+1}</span><h3>{a.action}</h3></div><p>{a.reason}</p><small>Sources: {a.source_ids.join(', ')||'No supporting source retrieved'}</small><div><LockKeyhole size={12}/>Analyst review required</div></div>)}</div>:<Empty text="Recommendations will appear after investigation."/>}</Panel><ActionCenter incidentId={id}/><Panel title="Analyst decision"><div className="feedback"><p>Record your assessment. No operational action will be executed.</p><div><button className="button" onClick={()=>review('confirmed')}>Confirm</button><button className="button" onClick={()=>review('false_positive')}>False positive</button><button className="button" onClick={()=>review('needs_review')}>Needs review</button></div>{feedback&&<p role="status" className="success-text">{feedback}</p>}</div></Panel></div></div></>

}



function Knowledge(){

 const [query,setQuery]=useState('account takeover failed logins'),[type,setType]=useState(''),[draft,setDraft]=useState(query)

 const state=useApi<Source[]>(`/knowledge/search?q=${encodeURIComponent(query)}&source_type=${type}&limit=12`)

 return <><Heading eyebrow="TRUSTED CONTEXT" title="Threat knowledge" description="Explore the sources behind each investigation. Similarity is not proof."/><form className="filterbar" onSubmit={e=>{e.preventDefault();setQuery(draft||'incident response')}}><label className="search-field"><Search size={18}/><input aria-label="Knowledge query" value={draft} onChange={e=>setDraft(e.target.value)} placeholder="Search playbooks, techniques and incidents..."/></label><button className="button primary">Search knowledge<ArrowRight size={15}/></button></form><div className="tabs">{[['','All sources'],['HISTORY','Historical incidents'],['PLAYBOOK','Playbooks'],['POLICY','Policies'],['MITRE','MITRE ATT&CK'],['NIST','NIST guidance'],['SYSTEM','System']].map(([value,label])=><button key={value} className={type===value?'active':''} onClick={()=>setType(value)}>{label}</button>)}</div>{state.error?<ErrorBox message={state.error}/>:state.loading?<Skeleton/>:<div className="knowledge-results">{state.data?.length?state.data.map(s=><SourceCard source={s} key={s.chunk_id}/>):<Empty text="No matching indexed sources. Check ingestion and source filters."/>}</div>}</>

}



type EvaluationResult={status?:string;message?:string;provenance?:{generated_at:string;mode:string;test_scenarios:number;retrieval_mode:string};detection?:Record<string,number>;classification?:{accuracy:number;macro_f1:number};retrieval?:Record<string,number>;baselines?:{name:string;status:string;accuracy?:number;reason?:string}[];limitations?:string[]}

function Evaluation(){

 const state=useApi<EvaluationResult>('/evaluation/summary')

 const d=state.data

 return <><Heading eyebrow="RESEARCH & VALIDATION" title="Measured, not assumed." description="Completed live V4 evaluation, model comparisons and clearly separated historical experiments."><button className="button" onClick={state.refresh}><RefreshCw size={15}/>Reload results</button></Heading><ExternalEvaluation/><details className="panel"><summary>Archived synthetic rule tests - not current V4 performance</summary><p>This section preserves the original scenario-only experiment. Its NOT RUN labels apply to that historical experiment, not the completed live benchmarks above.</p>{state.error?<ErrorBox message={state.error}/>:state.loading?<Skeleton/>:!d||d.status==='not_run'?<Empty text={d?.message||'No experiments have been run.'}/>:<><div className="result-provenance"><FlaskConical size={18}/><span><strong>{d.provenance?.test_scenarios} test scenarios</strong> · {d.provenance?.mode} · {d.provenance?.retrieval_mode}</span><small>{d.provenance?.generated_at}</small></div><div className="stat-grid">{['accuracy','precision','recall','f1'].map(key=><div className="stat-card" key={key}><div>{human(key)}</div><strong>{((d.detection?.[key]||0)*100).toFixed(1)}<small>%</small></strong><small>Actual rule predictions</small></div>)}</div><div className="chart-grid"><Panel title="Detection quality" subtitle="Held-out templates · binary SAFE / RISKY"><div className="chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={['accuracy','precision','recall','f1'].map(k=>({name:human(k),value:Math.round((d.detection?.[k]||0)*1000)/10}))}><CartesianGrid vertical={false} stroke="#263142"/><XAxis dataKey="name" tick={{fill:'#8e9bb0'}}/><YAxis domain={[0,100]} tick={{fill:'#8e9bb0'}}/><Tooltip contentStyle={{background:'#172131',border:'1px solid #344159'}}/><Bar dataKey="value" radius={[5,5,0,0]}>{COLORS.slice(0,4).map(c=><Cell fill={c} key={c}/>)}</Bar></BarChart></ResponsiveContainer></div></Panel><Panel title="Retrieval & classification" subtitle="Computed from labeled queries and incident predictions"><div className="metric-list">{Object.entries(d.retrieval||{}).map(([key,value])=><div key={key}><span>{human(key)}</span><strong>{typeof value==='number'?value.toFixed(3):String(value)}</strong></div>)}<div><span>Threat classification accuracy</span><strong>{d.classification?.accuracy.toFixed(3)}</strong></div><div><span>Macro F1</span><strong>{d.classification?.macro_f1.toFixed(3)}</strong></div></div></Panel></div><Panel title="Archived scenario architecture comparison" subtitle="Unavailable model runs are explicitly marked; demo output is not LLM evidence"><div className="table-scroll"><table><thead><tr><th>Architecture</th><th>Run status</th><th>Accuracy</th><th>Notes</th></tr></thead><tbody>{d.baselines?.map(b=><tr key={b.name}><td>{b.name}</td><td><Badge value={b.status}/></td><td>{b.accuracy===undefined?'—':(b.accuracy*100).toFixed(1)+'%'}</td><td className="muted">{b.reason||'Measured from actual outputs'}</td></tr>)}</tbody></table></div></Panel><div className="research-notes"><h3>Historical scenario-test limitations</h3>{d.limitations?.map(l=><p key={l}>{l}</p>)}</div></>}</details></>

}



function SettingsPage(){

 const state=useApi<Record<string,unknown>>('/settings')

 return <><Heading eyebrow="WORKSPACE CONFIGURATION" title="Settings" description="Runtime configuration and central identity."/><Panel title="Runtime configuration"><div className="metric-list">{state.error?<ErrorBox message={state.error}/>:Object.entries(state.data||{}).map(([k,v])=><div key={k}><span>{human(k)}</span><strong>{String(v??'Not configured')}</strong></div>)}</div></Panel><div className="research-notes"><h3>Account access</h3><p>Sign in with your Django-managed SOC account. Customer accounts cannot access this workspace. SOC administrator approval is required for enforcement actions.</p><h3>Operational boundary</h3><p>Approved actions affect only fictional FinPay accounts. Model credentials remain on the server. Research simulations and interactive account activity are separate event sources.</p></div></>

}



export {OverviewPage,AlertsPage,IncidentsPage,Investigation,Knowledge,Evaluation,SettingsPage,Heading};

