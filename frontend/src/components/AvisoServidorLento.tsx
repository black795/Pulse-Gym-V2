import { useSyncExternalStore } from 'react';
import { servidorLento } from '../lib/http';

/** F10: aviso global mientras alguna petición lleva más de unos segundos sin respuesta. */
export function AvisoServidorLento() {
  const lento = useSyncExternalStore(servidorLento.suscribir, servidorLento.hayLentas);
  if (!lento) return null;
  return (
    <div className="aviso aviso-info aviso-servidor" role="status" aria-live="polite">
      Despertando el servidor… la primera vez puede tardar hasta un minuto. No cierres la app.
    </div>
  );
}
