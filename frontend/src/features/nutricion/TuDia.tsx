/** N5 + N4: "Tu día" en Hoy: horario (gym, trote, comidas) con la sesión de hoy y los platos de la dieta sugerida. */
import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router';
import { IconActivity, IconClock, IconDumbbell, IconEdit } from '../../components/Icons';
import { dietaApi, horarioApi } from '../../lib/endpoints';
import type { DiaSemana, DietaEstado, Horario, TipoActividad } from '../../lib/tipos';
import { EditorHorario } from './EditorHorario';
import { lineaDelDia, proxima } from './lineaDelDia';

const ICONO: Partial<Record<TipoActividad, typeof IconClock>> = { gym: IconDumbbell, cardio: IconActivity };

export function TuDia({ dia, diaNombre, sesion, esDiaEntreno }: {
  dia: DiaSemana; diaNombre: string; sesion: { enfoque: string; minutos: number } | null; esDiaEntreno: boolean;
}) {
  const [horario, setHorario] = useState<Horario | null>(null);
  const [dieta, setDieta] = useState<DietaEstado | null>(null);
  const [editando, setEditando] = useState(false);
  const [error, setError] = useState(false);

  // Es un extra de Hoy: si falla, el resto de la pantalla sigue funcionando.
  useEffect(() => {
    horarioApi.ver().then(setHorario).catch(() => setError(true));
    dietaApi.ver().then(setDieta).catch(() => setDieta(null));
  }, []);

  const items = useMemo(() => horario?.dias[dia] ?? [], [horario, dia]);
  const linea = useMemo(
    () => lineaDelDia(items, { sesion, esDiaEntreno, dieta: dieta?.dieta ?? null }),
    [items, sesion, esDiaEntreno, dieta],
  );
  const siguiente = proxima(linea, new Date());

  if (error) return null;
  if (!horario) return null;

  return (
    <section className="card stack" aria-labelledby="tu-dia" style={{ gap: 12 }}>
      <div className="fila" style={{ justifyContent: 'space-between' }}>
        <h2 id="tu-dia" style={{ fontSize: 17 }}>Tu día</h2>
        {!editando && (
          <button type="button" className="btn btn-texto" onClick={() => setEditando(true)}>
            <IconEdit width={16} height={16} aria-hidden="true" /> {items.length ? 'Editar horario' : 'Armar horario'}
          </button>
        )}
      </div>

      {editando ? (
        <EditorHorario dia={dia} diaNombre={diaNombre} items={items}
          onGuardado={h => { setHorario(h); setEditando(false); }} onCancelar={() => setEditando(false)} />
      ) : linea.length === 0 ? (
        <p className="muted" style={{ fontSize: 14 }}>
          Organiza tu {diaNombre.toLowerCase()}: a qué hora vas al gym, sales a trotar y comes. Te lo mostramos aquí cada día.
        </p>
      ) : (
        <ol className="linea-dia">
          {linea.map(e => {
            const Icono = ICONO[e.tipo] ?? IconClock;
            return (
              <li key={e.clave} className="linea-dia-item" aria-current={e.clave === siguiente ? 'time' : undefined}>
                <span className="linea-dia-hora">{e.hora ?? 'Sin hora'}</span>
                <div className="stack" style={{ gap: 2, minWidth: 0 }}>
                  <b className="fila" style={{ gap: 6, fontSize: 14.5 }}><Icono width={15} height={15} aria-hidden="true" />{e.titulo}</b>
                  {e.detalle && <span style={{ fontSize: 13.5 }}>{e.detalle}</span>}
                  {e.porciones.length > 0 && <span className="muted" style={{ fontSize: 12.5 }}>{e.porciones.join(' · ')}</span>}
                </div>
              </li>
            );
          })}
        </ol>
      )}

      {!editando && dieta && !dieta.dieta && (
        <Link to="/dieta" className="muted" style={{ fontSize: 13.5 }}>
          ¿Quieres ver aquí qué comer? Pide tu dieta sugerida →
        </Link>
      )}
      {!editando && dieta?.dieta && (
        <Link to="/dieta" className="muted" style={{ fontSize: 13 }}>
          Menú de día {esDiaEntreno ? 'de entrenamiento' : 'de descanso'} · ver tu dieta completa →
        </Link>
      )}
    </section>
  );
}
