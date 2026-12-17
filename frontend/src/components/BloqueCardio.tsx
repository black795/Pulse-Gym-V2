import { IconActivity } from './Icons';
import { Insignia } from './UI';
import type { Cardio } from '../lib/tipos';

/** F6: bloque de cardio al final del día (minutos y opciones según equipo y lesiones). */
export function BloqueCardio({ cardio }: { cardio: Cardio }) {
  return (
    <article className="card ejercicio">
      <span className="ejercicio-orden"><IconActivity width={16} height={16} aria-hidden="true" /></span>
      <div className="stack" style={{ gap: 4, minWidth: 0 }}>
        <div className="fila" style={{ gap: 8, flexWrap: 'wrap' }}>
          <b style={{ fontSize: 15 }}>Cardio · {cardio.minutos} min</b>
          {cardio.opciones[0]?.precaucion && <Insignia tono="aviso">Con precaución</Insignia>}
        </div>
        <p className="muted" style={{ fontSize: 13 }}>{cardio.texto}</p>
      </div>
    </article>
  );
}
