import {useEffect,useState} from 'react'
import {api} from '../api/client'
export function useApi<T>(path:string, interval=0) {
 const [data,setData]=useState<T|null>(null),[error,setError]=useState(''),[loading,setLoading]=useState(true),[revision,setRevision]=useState(0)
 useEffect(()=>{let active=true;setLoading(true); const load=()=>api<T>(path).then(value=>{if(active){setData(value);setError('');setLoading(false)}}).catch(e=>{if(active){setError(e.message);setLoading(false)}});load();const timer=interval?setInterval(load,interval):undefined;return()=>{active=false;clearInterval(timer)}},[path,revision,interval])
 return {data,error,loading,refresh:()=>setRevision(v=>v+1)}
}
