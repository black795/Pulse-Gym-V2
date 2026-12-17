/** N5: editar las actividades de un día (gym, trote/cardio, comidas, otras) y, si se quiere, repetirlas en otros días. */
import { useState } from 'react';
import { IconPlus, IconTrash } from '../../components/Icons';
import { Aviso } from '../../components/UI';
import { horarioApi } from '../../lib/endpoints';
import type { DiaSemana, Horario, HorarioItem, HorarioItemEnvio, Momento, TipoActividad } from '../../lib/tipos';
import { MOMENTOS, NOMBRE_MOMENTO, minutosDelDia } from './lineaDelDia';

const DIAS: { dia: DiaSemana; corto: string }[] = [
  { dia: 'lunes', corto: 'Lun' }, { dia: 'martes', corto: 'Mar' }, { dia: 'miercoles', corto: 'Mié' }, { dia: 'jueves', corto: 'Jue' },
  { dia: 'viernes', corto: 'Vie' }, { dia: 'sabado', corto: 'Sáb' }, { dia: 'domingo', corto: 'Dom' },
];
const NUEVO: Record<TipoActividad, { texto: string; fila: () => Fila }> = {
  gym: { texto: 'Gym', fila: () => ({ hora: '18:00', tipo: 'gym', comida: 'desayuno', titulo: '', minutos: '' }) },
  cardio: { texto: 'Trote / cardio', fila: () => ({ hora: '06:30', tipo: 'cardio', comida: 'desayuno', titulo: 'Trote', minutos: '20' }) },
  comida: { texto: 'Comida', fila: () => ({ hora: HORA_COMIDA.almuerzo, tipo: 'comida', comida: 'almuerzo', titulo: '', minutos: '' }) },
  otro: { texto: 'Otra cosa', fila: () => ({ hora: '21:00', tipo: 'otro', comida: 'desayuno', titulo: '', minutos: '' }) },
};

// Al agregar una comida se propone la siguiente que falta, con una hora típica.
const HORA_COMIDA: Record<Momento, string> = {
  desayuno: '07:30', media_manana: '10:30', almuerzo: '13:00', merienda: '17:00', cena: '20:30',
};
function nuevaFila(tipo: TipoActividad, filas: Fila[]): Fila {
  if (tipo !== 'comida') return NUEVO[tipo].fila();
  const comida = MOMENTOS.find(m => !filas.some(f => f.tipo === 'comida' && f.comida === m)) ?? 'almuerzo';
  return { ...NUEVO.comida.fila(), comida, hora: HORA_COMIDA[comida] };
}

interface Fila { hora: string; tipo: TipoActividad; comida: Momento; titulo: string; minutos: string }

const aFila = (i: HorarioItem): Fila => ({
  hora: i.hora, tipo: i.tipo, comida: i.comida ?? 'desayuno', titulo: i.titulo ?? '', minutos: i.minutos ? String(i.minutos) : '',
});

function aEnvio(f: Fila): HorarioItemEnvio {
  const minutos = f.minutos.trim() ? Number(f.minutos) : null;
  return {
    hora: f.hora, tipo: f.tipo, comida: f.tipo === 'comida' ? f.comida : null,
    titulo: f.tipo === 'cardio' || f.tipo === 'otro' ? f.titulo.trim() || null : null,
    minutos: f.tipo === 'cardio' || f.tipo === 'otro' ? minutos : null,
  };
}

/** Lo que el backend rechazaría, dicho antes de enviar. */
function problema(filas: Fila[]): string | null {
  if (filas.some(f => !/^\d{2}:\d{2}$/.test(f.hora))) return 'Revisa las horas: cada actividad necesita una.';
  if (filas.filter(f => f.tipo === 'gym').length > 1) return 'Pon una sola hora de gym por día.';
  if (filas.some(f => f.tipo === 'otro' && !f.titulo.trim())) return 'Escribe qué es cada "otra cosa".';
  if (filas.some(f => f.minutos.trim() && !(Number(f.minutos) >= 5 && Number(f.minutos) <= 240))) return 'Los minutos van de 5 a 240.';
  return null;
}

export function EditorHorario({ dia, diaNombre, items, onGuardado, onCancelar }: {
  dia: DiaSemana; diaNombre: string; items: HorarioItem[]; onGuardado: (h: Horario) => void; onCancelar: () => void;
}) {
  const [filas, setFilas] = useState<Fila[]>(() => items.map(aFila));
  const [copiar, setCopiar] = useState<DiaSemana[]>([]);
  const [guardando, setGuardando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const cambiar = (n: number, cambio: Partial<Fila>) => setFilas(fs => fs.map((f, i) => (i === n ? { ...f, ...cambio } : f)));

  async function guardar() {
    const p = problema(filas);
    if (p) { setError(p); return; }
    setGuardando(true); setError(null);
    try {
      const ordenadas = [...filas].sort((a, b) => minutosDelDia(a.hora) - minutosDelDia(b.hora));
      onGuardado(await horarioApi.guardarDia(dia, ordenadas.map(aEnvio), copiar));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo guardar tu horario.');
      setGuardando(false);
    }
  }

  return (
    <div className="stack" style={{ gap: 12 }}>
      <p className="muted" style={{ fontSize: 13.5 }}>Horario del {diaNombre.toLowerCase()}. Toca una hora para cambiarla.</p>
      {filas.length === 0 && <p className="muted" style={{ fontSize: 13.5 }}>Todavía no hay actividades. Agrega la primera:</p>}
      {filas.map((f, n) => (
        <div key={n} className="fila-horario">
          <input className="input" type="time" aria-label="Hora" value={f.hora} onChange={e => cambiar(n, { hora: e.target.value })} />
          {f.tipo === 'gym' && <span className="fila-horario-tipo">Gym</span>}
          {f.tipo === 'comida' && (
            <select className="input" aria-label="Qué comida" value={f.comida} onChange={e => cambiar(n, { comida: e.target.value as Momento })}>
              {MOMENTOS.map(m => <option key={m} value={m}>{NOMBRE_MOMENTO[m]}</option>)}
            </select>
          )}
          {(f.tipo === 'cardio' || f.tipo === 'otro') && (
            <div className="fila" style={{ gap: 6, minWidth: 0 }}>
              <input className="input" aria-label={f.tipo === 'cardio' ? 'Tipo de cardio' : 'Qué actividad'} maxLength={60}
                placeholder={f.tipo === 'cardio' ? 'Trote' : 'Ej. Trabajo'} value={f.titulo} onChange={e => cambiar(n, { titulo: e.target.value })} />
              <input className="input" style={{ width: 76 }} inputMode="numeric" aria-label="Minutos" placeholder="min"
                value={f.minutos} onChange={e => cambiar(n, { minutos: e.target.value.replace(/\D/g, '') })} />
            </div>
          )}
          <button type="button" className="btn btn-texto" aria-label="Quitar actividad" onClick={() => setFilas(fs => fs.filter((_, i) => i !== n))}>
            <IconTrash width={18} height={18} />
          </button>
        </div>
      ))}
      <div className="chips" role="group" aria-label="Agregar actividad">
        {(Object.keys(NUEVO) as TipoActividad[]).map(t => (
          <button key={t} type="button" className="chip" disabled={filas.length >= 12 || (t === 'gym' && filas.some(f => f.tipo === 'gym'))}
            onClick={() => setFilas(fs => [...fs, nuevaFila(t, fs)])}>
            <IconPlus width={14} height={14} aria-hidden="true" /> {NUEVO[t].texto}
          </button>
        ))}
      </div>
      <fieldset style={{ border: 0, padding: 0, margin: 0 }}>
        <legend style={{ fontSize: 13, fontWeight: 700, marginBottom: 8 }}>Repetir este horario también el:</legend>
        <div className="chips" role="group" aria-label="Repetir en otros días">
          {DIAS.filter(d => d.dia !== dia).map(d => (
            <button key={d.dia} type="button" className="chip" aria-pressed={copiar.includes(d.dia)}
              onClick={() => setCopiar(c => (c.includes(d.dia) ? c.filter(x => x !== d.dia) : [...c, d.dia]))}>{d.corto}</button>
          ))}
        </div>
      </fieldset>
      {error && <Aviso>{error}</Aviso>}
      <div className="fila" style={{ gap: 8 }}>
        <button type="button" className="btn" disabled={guardando} onClick={() => void guardar()}>{guardando ? 'Guardando…' : 'Guardar horario'}</button>
        <button type="button" className="btn btn-claro" disabled={guardando} onClick={onCancelar}>Cancelar</button>
      </div>
    </div>
  );
}
