import {identityApi} from './urls'
export async function identityRequest(path:string,body?:unknown){
 const response=await fetch(identityApi+'/auth/'+path,{method:body===undefined?'GET':'POST',headers:{'Content-Type':'application/json',Authorization:'Bearer '+(sessionStorage.getItem('finpay-token')||'')},body:body===undefined?undefined:JSON.stringify(body)})
 if(response.status===204)return null
 const data=await response.json()
 if(!response.ok)throw new Error(data.detail||data.reason||'Authentication failed')
 return data
}
export function saveSession(data:{access:string;refresh:string}){sessionStorage.setItem('finpay-token',data.access);sessionStorage.setItem('sentinel-refresh',data.refresh)}
let pending:Promise<void>|undefined
export async function refreshSession(){
 if(!pending)pending=identityRequest('refresh',{refresh:sessionStorage.getItem('sentinel-refresh')}).then(saveSession).finally(()=>{pending=undefined})
 return pending
}
