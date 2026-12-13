import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './sentinel/Application'
import './sentinel/styles/source.css'
import './sentinel/styles/workspace.css'
import './sentinel/styles/integration.css'
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><App/></React.StrictMode>)
