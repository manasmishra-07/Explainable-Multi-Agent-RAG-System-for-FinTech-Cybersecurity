import type {ReactNode} from 'react'
import {AlertTriangle,ArrowUpRight,Database} from 'lucide-react'
import type {Source} from '../types'
export const human=(text:string)=>text.replaceAll('_',' ').toLowerCase().replace(/\b\w/g,c=>c.toUpperCase())
export const date=(text:string)=>new Date(text).toLocaleString('en-IN',{day:'2-digit',month:'short',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Kolkata'})+' IST'
export function Badge({value}:{value:string}){return <span className={'badge '+value.toLowerCase().replaceAll(' ','-')}>{human(value)}</span>}
export function Panel({title,subtitle,children,action}:{title:string;subtitle?:string;children:ReactNode;action?:ReactNode}){return <section className="panel"><header><div><h2>{title}</h2>{subtitle&&<p>{subtitle}</p>}</div>{action}</header>{children}</section>}
export function Empty({text='No records yet. Seed the FinPay dataset to begin.'}:{text?:string}){return <div className="empty"><Database size={30}/><h3>Nothing to show yet</h3><p>{text}</p></div>}
export function ErrorBox({message}:{message:string}){return <div className="error" role="alert"><AlertTriangle size={18}/>{message}</div>}
export function Skeleton(){return <div className="skeleton" aria-label="Loading data"><div/><div/><div/></div>}
export function SourceCard({source}:{source:Source}){const safeUrl=source.url&&/^https:\/\//.test(source.url)?source.url:undefined;return <details className="source-card"><summary><span className="source-icon"><Database size={17}/></span><span><small>{source.source_type} · {source.source_id}</small><strong>{source.title}</strong></span><span className="relevance" title="Retrieval similarity; not a probability">{source.relevance.toFixed(2)}</span></summary><div className="source-body"><p className="muted">{source.section} · {source.retrieval_mode} · {source.document_version}</p><pre>{source.text}</pre>{safeUrl&&<a href={safeUrl} target="_blank" rel="noreferrer">Open original source <ArrowUpRight size={14}/></a>}</div></details>}
