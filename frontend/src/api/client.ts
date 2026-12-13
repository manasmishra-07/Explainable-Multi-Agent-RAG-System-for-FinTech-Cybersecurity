import {refreshSession} from './identity'
import {socApi} from './urls'
export async function api<T>(path:string, body?:unknown):Promise<T> {
  const send=()=>fetch(socApi+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+(sessionStorage.getItem('finpay-token')||'')},body:body===undefined?undefined:JSON.stringify(body)})
  let response=await send()
  if(response.status===401&&sessionStorage.getItem('sentinel-refresh')){await refreshSession();response=await send()}
  if(!response.ok) { const message=await response.json().catch(()=>({detail:response.statusText}));throw new Error(typeof message.detail==='string'?message.detail:`Request failed (${response.status})`) }
  return response.json()
}
