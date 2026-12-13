import {useEffect,useState} from 'react'
import {identityApi} from '../api/urls'
import {Heading} from '../WorkspacePages'
import {Panel,ErrorBox} from '../components/ui'
export function Scenarios(){
 const [names,setNames]=useState<string[]>([]),[error,setError]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false)
 async function call(body?:unknown){const r=await fetch(identityApi+'/developer/scenarios',{method:body?'POST':'GET',headers:{Authorization:'Bearer '+sessionStorage.getItem('finpay-token'),'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const d=await r.json();if(!r.ok)throw new Error(d.detail||'Scenario access requires a SOC administrator.');return d}
 useEffect(()=>{call().then(d=>setNames(d.scenarios)).catch(e=>setError(e.message))},[])
 return <><Heading eyebrow="CONTROLLED EVENT GENERATION" title="Presentation scenarios" description="Creates isolated fictional accounts and persisted events. Manual FinPay interaction remains the primary workflow."/>{error&&<ErrorBox message={error}/>}<div className="incident-grid">{names.map(name=><Panel key={name} title={name}><p>Generate reproducible events and deliver them through the normal outbox.</p><button className="button primary" disabled={busy} onClick={async()=>{setBusy(true);setError('');try{const d=await call({name});setMessage(`${name}: ${d.events} events queued. Scenario ${d.id}`)}catch(e){setError((e as Error).message)}finally{setBusy(false)}}}>Run scenario</button></Panel>)}</div>{message&&<p role="status">{message}</p>}</>
}
