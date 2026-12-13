import httpx
from fastapi import HTTPException

def verify_soc(settings, authorization):
    try:
        response=httpx.get(settings.finpay_identity_url+'/api/auth/soc',headers={'Authorization':authorization},timeout=5)
    except httpx.HTTPError:
        raise HTTPException(503,'Identity service is unavailable')
    if response.status_code in (401,403):raise HTTPException(response.status_code,'Valid SOC account required')
    if response.status_code != 200:raise HTTPException(503,'Identity verification failed')
    identity=response.json()
    if identity.get('role') not in ['SOC_ANALYST','SOC_ADMIN','SYSTEM_ADMIN']:raise HTTPException(403,'SOC role required')
    return identity
