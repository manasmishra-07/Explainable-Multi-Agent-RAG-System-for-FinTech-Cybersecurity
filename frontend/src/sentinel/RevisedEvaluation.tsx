import {useApi} from '../hooks/useApi'
import {Panel,ErrorBox} from '../components/ui'
type Score={attempted:number;planned:number;failures:number;abstentions:number;decision_coverage:number;decision_metrics?:{accuracy:number;precision:number;recall:number;f1:number;macro_f1:number}}
type Run={provenance:{domain:string;model:string;sample_count:number};architectures:Record<string,Score>;limitations:string[]}
type Specialist={domain:string;n:number;classification:{accuracy:number;RISKY:{precision:number;recall:number;'f1-score':number}};confusion_matrix:number[][];roc_auc:number;average_precision:number}
const percent=(value:number|undefined)=>value===undefined?'—':`${(value*100).toFixed(2)}%`
export function RevisedEvaluation(){
 const state=useApi<{runs:Run[];specialist_tests:Specialist[]}>('/evaluation/external_v2',15000)
 return <Panel title="Revised architecture · v2" subtitle="Five-agent investigations with domain specialist evidence and disagreement review">
  <button className="button" onClick={state.refresh}>Reload v2 measurements</button>
  {state.error?<ErrorBox message={state.error}/>:<>
   <p>Statistical detector results below are not LLM or multi-agent accuracy. PaySim tests post-transaction fraud; CIC tests only the Friday DDoS capture.</p>
   <div className="table-scroll"><table><thead><tr><th>Specialist alone</th><th>Held-out records</th><th>Accuracy</th><th>Attack precision</th><th>Attack recall</th><th>Attack F1</th></tr></thead><tbody>{state.data?.specialist_tests.map(s=><tr key={s.domain}><td>{s.domain}</td><td>{s.n.toLocaleString()}</td><td>{percent(s.classification.accuracy)}</td><td>{percent(s.classification.RISKY.precision)}</td><td>{percent(s.classification.RISKY.recall)}</td><td>{percent(s.classification.RISKY['f1-score'])}</td></tr>)}</tbody></table></div>
   <p>Live comparisons use a separate balanced sample with the same observed fields for every architecture. Accuracy and F1 are conditional on a decision; coverage and abstentions must also be considered.</p>
   {!state.data?.runs.length&&<p>Live v2 comparison has not produced results yet.</p>}
   {state.data?.runs.map(r=><section key={r.provenance.domain}><h3>{r.provenance.domain} · {r.provenance.sample_count} records · {r.provenance.model}</h3>
    <p>{Object.values(r.architectures).every(s=>s.attempted===s.planned&&s.failures===0)?'Run complete. Review coverage alongside accuracy.':'Evaluation incomplete. These are partial measurements, not final results.'} Saved results refresh every 15 seconds.</p>
    <div className="table-scroll"><table><thead><tr><th>Architecture</th><th>Attempted</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1</th><th>Coverage</th><th>Abstain / failed</th></tr></thead><tbody>{Object.entries(r.architectures).map(([name,s])=><tr key={name}><td>{name}</td><td>{s.attempted}/{s.planned}</td><td>{percent(s.decision_metrics?.accuracy)}</td><td>{percent(s.decision_metrics?.precision)}</td><td>{percent(s.decision_metrics?.recall)}</td><td>{percent(s.decision_metrics?.f1)}</td><td>{percent(s.decision_coverage)}</td><td>{s.abstentions} / {s.failures}</td></tr>)}</tbody></table></div>
    <details><summary>Evaluation limitations</summary>{r.limitations.map(l=><p key={l}>{l}</p>)}</details>
   </section>)}
  </>}
 </Panel>
}
