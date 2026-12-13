import {useApi} from '../hooks/useApi'
import {useState} from 'react'
import {Panel,ErrorBox} from '../components/ui'
type Score={attempted:number;planned:number;abstentions:number;correct_over_planned:number;decision_coverage:number;attack_recall_including_abstentions:number|null;decision_metrics?:{accuracy:number;precision:number;macro_f1:number};mean_api_ms_per_completed_record:number|null;input_tokens:number;output_tokens:number}
type Run={state:string;datasets:Record<string,Record<string,Score>>}
const pct=(n:number|null|undefined)=>n==null?'—':(n*100).toFixed(2)+'%'
export function ScreeningEvaluation(){
 const state=useApi<{development:Run|null;test:Run|null}>('/evaluation/external_v4',15000)
 const [dataset,setDataset]=useState('paysim')
 const current=state.data?.test?.datasets[dataset]?.['V4 multi-agent']
 return <Panel title="Multi-agent V4 · live evaluation" subtitle="Latest completed workflow results · provisional screening, not confirmed attacks">
  {state.error?<ErrorBox message={state.error}/>:<>
   <label>Dataset <select aria-label="V4 evaluation dataset" value={dataset} onChange={e=>setDataset(e.target.value)}><option value="paysim">PaySim · simulated transactions</option><option value="cicids2017">CIC-IDS2017 · Friday DDoS / benign</option></select></label>
   {current&&<><p><strong>V4 multi-agent: {current.attempted}/{current.planned} cases processed</strong></p><div className="stat-grid">
    <div className="stat-card"><div>Correct / all cases</div><strong>{pct(current.correct_over_planned)}</strong><small>Reviews are not counted as correct decisions</small></div>
    <div className="stat-card"><div>Attack recall</div><strong>{pct(current.attack_recall_including_abstentions)}</strong><small>Includes attacks referred for review</small></div>
    <div className="stat-card"><div>Decision coverage</div><strong>{pct(current.decision_coverage)}</strong><small>Cases receiving an automatic verdict</small></div>
    <div className="stat-card"><div>Human review</div><strong>{current.abstentions}</strong><small>Processed cases without a final verdict</small></div>
   </div><p>On answered cases only: precision <strong>{pct(current.decision_metrics?.precision)}</strong> · macro F1 <strong>{pct(current.decision_metrics?.macro_f1)}</strong>. These conditional metrics exclude review cases.</p></>}
   <p>The same trained detector supports both one-call RAG and multi-agent screening. Test records exclude earlier live cases but come from previously evaluated benchmark partitions. These are not new external datasets.</p>
   <p><strong>Test status: {state.data?.test?.state||'not started'}</strong> · Development: {state.data?.development?.state||'not started'}</p>
   <p>Correct / planned includes the entire sample. Review cases remain visible. Accuracy on answered cases alone must not be described as overall detection accuracy. All actions still require analyst approval.</p>
   {Object.entries(state.data?.test?.datasets||{}).map(([domain,rows])=><section key={domain}><h3>{domain}</h3><div className="table-scroll"><table><thead><tr><th>Method</th><th>Completed</th><th>Correct / planned</th><th>Attack recall incl. review</th><th>Review</th><th>Coverage</th><th>Answered accuracy</th><th>Answered macro F1</th><th>API ms / record</th><th>Tokens</th></tr></thead><tbody>{Object.entries(rows).map(([name,m])=><tr key={name}><td>{name}</td><td>{m.attempted}/{m.planned}</td><td>{pct(m.correct_over_planned)}</td><td>{pct(m.attack_recall_including_abstentions)}</td><td>{m.abstentions}</td><td>{pct(m.decision_coverage)}</td><td>{pct(m.decision_metrics?.accuracy)}</td><td>{pct(m.decision_metrics?.macro_f1)}</td><td>{m.mean_api_ms_per_completed_record?.toFixed(0)??'—'}</td><td>{m.input_tokens+m.output_tokens}</td></tr>)}</tbody></table></div></section>)}
   <div className="research-notes"><h3>Current V4 interpretation & limitations</h3><p>PaySim is simulated transaction data. CIC covers one Friday DDoS/benign subset. The live test contains 64 records per dataset, not the full classifier training or test datasets.</p><p>All-case correctness, attack recall and review coverage are reported separately. A 100% score on answered cases does not mean every case was correctly classified.</p><p>The specialist detector is shared with the matched RAG control. Identical investigation requests reuse the same cached result. The extra stages add review and response handling; these results do not demonstrate superior classification over the specialist.</p><p>Reference IDs are validated, but independent explanation-faithfulness and analyst-productivity studies remain outstanding. API times exclude deliberate rate-limit waiting.</p></div>
  </>}
 </Panel>
}
