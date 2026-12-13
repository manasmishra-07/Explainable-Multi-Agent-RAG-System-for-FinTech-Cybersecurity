import {useApi} from '../hooks/useApi'
import {Panel,ErrorBox} from '../components/ui'
type Classification={accuracy:number;'macro avg':{'f1-score':number};RISKY:{precision:number;recall:number;'f1-score':number}}
type Model={test:{n:number;classification:Classification};test_seconds:number;calibration?:{promoted:boolean;test_brier:number}}
type Score={attack_recall_including_abstentions?:number;attempted:number;planned:number;abstentions:number;decision_coverage:number;correct_over_planned:number;decision_metrics?:{accuracy:number;macro_f1:number};input_tokens:number;output_tokens:number;mean_api_ms_per_completed_record:number|null}
type Data={classical:Record<string,{models:Record<string,Model>}>;live:null|{state:string;datasets:Record<string,Record<string,Score>>}}
const pct=(n:number|undefined)=>n===undefined?'—':(n*100).toFixed(2)+'%'
export function ResearchEvaluation(){
 const state=useApi<Data>('/evaluation/external_v3',15000)
 return <Panel title="Research comparison · v3" subtitle="Classical baselines, probability calibration and matched live investigations">
  {state.error?<ErrorBox message={state.error}/>:<>
   <p>Full-test classifier results and balanced live-agent comparisons are separate. Existing benchmark partitions were previously evaluated; these are not new independent external datasets.</p>
   {Object.entries(state.data?.classical||{}).map(([domain,data])=><section key={domain}><h3>{domain} · full classifier test</h3><div className="table-scroll"><table><thead><tr><th>Model</th><th>Records</th><th>Accuracy</th><th>Macro F1</th><th>Attack recall</th><th>Test seconds</th></tr></thead><tbody>{Object.entries(data.models).map(([name,m])=><tr key={name}><td>{name==='Calibrated specialist'&&!m.calibration?.promoted?'Specialist (calibration not promoted)':name}</td><td>{m.test.n.toLocaleString()}</td><td>{(m.test.classification.accuracy*100).toFixed(4)}%</td><td>{pct(m.test.classification['macro avg']['f1-score'])}</td><td>{pct(m.test.classification.RISKY.recall)}</td><td>{m.test_seconds.toFixed(2)}</td></tr>)}</tbody></table></div></section>)}
   <details><summary>Earlier V3 live comparison (superseded by V4)</summary><h3>Live comparison: {state.data?.live?.state||'not started'}</h3>
   <p>Decision accuracy and F1 exclude abstentions. Read coverage and correct/planned together. Attack recall includes review cases as undetected attacks; 100% decision accuracy does not mean every attack was detected. API time excludes deliberate pacing; tokens include all workflow stages. Explanation faithfulness has not been measured by an independent reviewer.</p>
   {Object.entries(state.data?.live?.datasets||{}).map(([domain,rows])=><section key={domain}><h3>{domain}</h3><div className="table-scroll"><table><thead><tr><th>Architecture</th><th>Completed</th><th>Decision accuracy</th><th>Decision macro F1</th><th>Coverage</th><th>Correct / planned</th><th>Abstentions</th><th>Attack recall (including review)</th><th>Tokens</th></tr></thead><tbody>{Object.entries(rows).map(([name,m])=><tr key={name}><td>{name}</td><td>{m.attempted}/{m.planned}</td><td>{pct(m.decision_metrics?.accuracy)}</td><td>{pct(m.decision_metrics?.macro_f1)}</td><td>{pct(m.decision_coverage)}</td><td>{pct(m.correct_over_planned)}</td><td>{m.abstentions}</td><td>{pct(m.attack_recall_including_abstentions)}</td><td>{m.input_tokens+m.output_tokens}</td></tr>)}</tbody></table></div></section>)}
  </details></>}
 </Panel>
}
