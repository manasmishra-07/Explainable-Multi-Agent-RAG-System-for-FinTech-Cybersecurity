import {useApi} from '../hooks/useApi'
import {Panel, ErrorBox} from '../components/ui'
import {RevisedEvaluation} from './RevisedEvaluation'
import {ResearchEvaluation} from './ResearchEvaluation'
import {ScreeningEvaluation} from './ScreeningEvaluation'

type Score = {attempted:number;planned:number;failures:number;abstentions:number;decisions:number;decision_coverage:number;correct_over_planned:number;decision_metrics?:{accuracy:number;precision:number;recall:number;f1:number;macro_f1:number};accuracy_wilson_95?:number[]}
type Run = {run_id:string;provenance:{dataset:string;model:string;embedding_provider:string};sampling:{task:string};updated_at:string;architectures:Record<string,Score>}
const pct = (v:number|undefined) => v===undefined?'—':`${(v*100).toFixed(1)}%`

export function ExternalEvaluation(){
 const state=useApi<{runs:Run[]}>('/evaluation/external')
 return <><ScreeningEvaluation/><ResearchEvaluation/><details className="panel"><summary>Earlier benchmark versions - V1 and V2 archive</summary><RevisedEvaluation/><Panel title="Original architecture · v1 archived benchmarks" subtitle="Balanced diagnostic samples · these precede the v2 architecture changes">
  <button className="button" onClick={state.refresh}>Reload benchmark results</button>
  <p>Small samples do not establish production accuracy. Accuracy, precision, recall and F1 below use decided records only; review coverage, abstentions and failures alongside them.</p>
  {state.error?<ErrorBox message={state.error}/>:state.data?.runs.map(run=><section key={run.run_id}>
   <h3>{run.provenance.dataset==='paysim'?'PaySim — published simulated transactions':'CIC-IDS2017 — Friday DDoS / benign subset'}</h3>
   <p>{run.sampling.task} · {run.provenance.model} · Embeddings: {run.provenance.embedding_provider}</p>
   <div className="table-scroll"><table><thead><tr><th>Architecture</th><th>Attempted / planned</th><th>Accuracy</th><th>Precision</th><th>Recall</th><th>F1</th><th>Coverage</th><th>Abstain / failed</th><th>Accuracy 95% interval</th></tr></thead><tbody>
    {Object.entries(run.architectures).map(([name,s])=><tr key={name}><td>{name}</td><td>{s.attempted} / {s.planned}</td><td>{pct(s.decision_metrics?.accuracy)}</td><td>{pct(s.decision_metrics?.precision)}</td><td>{pct(s.decision_metrics?.recall)}</td><td>{pct(s.decision_metrics?.f1)}</td><td>{pct(s.decision_coverage)}</td><td>{s.abstentions} / {s.failures}</td><td>{s.accuracy_wilson_95?.map(pct).join(' – ')||'—'}</td></tr>)}
   </tbody></table></div>
   <p>Updated {run.updated_at}. Multi-Agent RAG uses the existing rule gate; records below its threshold do not invoke the LLM.</p>
  </section>)}
 </Panel></details></>
}
