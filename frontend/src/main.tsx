import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { AvisoServidorLento } from './components/AvisoServidorLento';
import { despertarServidor } from './lib/http';
import './index.css';

despertarServidor();
createRoot(document.getElementById('root')!).render(<StrictMode><App /><AvisoServidorLento /></StrictMode>);

// PWA: el service worker solo se activa en la versión publicada (en desarrollo molestaría con cachés viejas).
if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => {}); });
}
