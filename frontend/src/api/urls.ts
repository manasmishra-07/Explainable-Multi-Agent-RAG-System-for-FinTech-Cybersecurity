/// <reference types="vite/client" />
export const socApi = (import.meta.env.VITE_SOC_API_URL || '/api').replace(/\/$/, '')
export const identityApi = (import.meta.env.VITE_IDENTITY_API_URL || '/identity/api').replace(/\/$/, '')
