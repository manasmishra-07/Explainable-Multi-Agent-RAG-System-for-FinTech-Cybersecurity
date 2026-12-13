import {useSession} from './Shell'
import {date} from '../components/ui'
import {useState} from 'react'
import {useApi} from '../hooks/useApi'
import {api} from '../api/client'
import {Panel,ErrorBox,human} from '../components/ui'
type Action={action_id:string;action:string;status:string;user_id:string;duration_hours:number;execution_request?:{duration_hours:number};enforcement?:{expires_at?:string};reason:string;source_ids:string[];approved_by?:number;evidence:Record<string,string[]>}
export function ActionCenter({incidentId}:{incidentId:string}){
 const {user}=useSession(); const canApprove=['SOC_ADMIN','SYSTEM_ADMIN'].includes(user?.role||'')
 const state=useApi<Action[]>('/incidents/'+encodeURIComponent(incidentId)+'/actions',5000),[error,setError]=useState(''),[busy,setBusy]=useState(''),[duration,setDuration]=useState(12)
 async function decide(row:Action,decision:'APPROVE'|'REJECT'){
  if(decision==='APPROVE'&&!window.confirm(`Apply ${human(row.action)} to ${row.user_id}? This changes the fictional customer's access.`))return
  setBusy(row.action_id);setError('')
  try{await api('/actions/'+row.action_id+'/decision',{decision,duration_hours:duration});state.refresh()}catch(e){setError((e as Error).message)}finally{setBusy('')}
 }
 return <Panel title="Security action center" subtitle="Only SOC administrators can approve or reject account controls.">{(error||state.error)&&<ErrorBox message={error||state.error||''}/>}<div className="actions">{state.data?.length?state.data.map(row=><article key={row.action_id}><h3>{human(row.action)}</h3><p>{row.user_id} · {row.execution_request?.duration_hours ?? row.duration_hours} hours · {row.status}</p>{row.enforcement?.expires_at&&<p>Expires {date(row.enforcement.expires_at)}</p>}<p>{row.reason}</p><details><summary>Supporting evidence and sources</summary><pre>{JSON.stringify(row.evidence,null,2)}</pre><p>{row.source_ids.join(', ')||'No playbook reference available'}</p></details>{row.approved_by&&<p>Approved by administrator {row.approved_by}</p>}{['SUGGESTED','FAILED'].includes(row.status)&&!canApprove&&<p>SOC analyst: review the evidence and request an administrator decision.</p>}{['SUGGESTED','FAILED'].includes(row.status)&&canApprove&&<div><label>Duration<select aria-label="Restriction duration" value={duration} onChange={e=>setDuration(Number(e.target.value))}>{[1,6,12,24].map(h=><option key={h} value={h}>{h} hours</option>)}</select></label><button className="button" disabled={!!busy} onClick={()=>decide(row,'REJECT')}>Reject</button><button className="button primary" disabled={!!busy} onClick={()=>decide(row,'APPROVE')}>{busy===row.action_id?'Submitting…':row.status==='FAILED'?'Retry approved action':'Approve action'}</button></div>}</article>):<p>Actions become available after investigating an interactive FinPay incident.</p>}</div></Panel>
}
