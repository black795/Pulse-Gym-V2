/**
 * N4: dieta sugerida. Primero se preguntan alergias, lo que no come, comidas al día, presupuesto y si hay una
 * condición médica (en ese caso se deriva a un profesional). Es orientativa: la persona decide si la sigue.
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { IconRefresh } from '../components/Icons';
import { Aviso, Insignia, Opciones, Volver } from '../components/UI';
import { dietaApi } from '../lib/endpoints';
import type { DiaDieta, DietaEstado, PreferenciasDieta } from '../lib/tipos';

const PREFS_INICIALES: PreferenciasDieta = {
  quiere_dieta: true, alergias: [], no_come: [], comidas_por_dia: 4, presupuesto: 'medio', condicion_medica: false,
};
const DIA_TEXTO = { entreno: 'Día de entrenamiento', descanso: 'Día de descanso' };

export default function Dieta() {
  const [estado, setEstado] = useState<DietaEstado | null>(null);
  const [editando, setEditando] = useState(false);
  const [generando, setGenerando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tipo, setTipo] = useState<DiaDieta['tipo']>('entreno');

  useEffect(() => {
    dietaApi.ver().then(e => { setEstado(e); setEditando(!e.preferencias); }).catch(e => setError(e.message));
  }, []);

  async function generar() {
    setGenerando(true); setError(null);
    try { setEstado(await dietaApi.generar()); } catch (e) { setError(e instanceof Error ? e.message : 'No se pudo armar tu dieta.'); }
    finally { setGenerando(false); }
  }

  async function guardar(p: PreferenciasDieta) {
    setError(null);
    try {
      const e = await dietaApi.preferencias(p);
      setEstado(e); setEditando(false);
      if (e.puede_generar && (!e.dieta || e.dieta.desactualizada)) await generar(); // primera vez o cambió algo
    } catch (e) { setError(e instanceof Error ? e.message : 'No se pudieron guardar tus preferencias.'); }
  }

  if (!estado) {
    return <div className="pantalla stack"><Volver a="/plan" />{error ? <Aviso>{error}</Aviso> : <p className="muted pulse-latido">Cargando…</p>}</div>;
  }
  const d = estado.dieta;
  const dia = d?.dias.find(x => x.tipo === tipo);
  // Lo que falta en el perfil o el consentimiento se resuelve en otra pantalla; las preferencias, aquí mismo.
  const bloqueo = estado.motivo && estado.preferencias ? estado.motivo : null;

  return (
    <div className="pantalla stack" style={{ gap: 16 }}>
      <Volver a="/plan" texto="Plan" />
      <header className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <h1 style={{ fontSize: 24 }}>Tu dieta sugerida</h1>
        {d && <Insignia tono={d.origen === 'ia' ? 'ok' : 'neutro'}>Versión {d.version} · {d.origen === 'ia' ? 'IA' : 'Reglas'}</Insignia>}
      </header>
      <Aviso tipo="info">{estado.aviso}</Aviso>
      {error && <Aviso>{error}</Aviso>}
      {!estado.preferencias && estado.motivo?.includes('consentimiento') && (
        <Aviso tipo="info">{estado.motivo} <Link to="/perfil">Ir a mi perfil</Link></Aviso>
      )}
      {bloqueo && <Aviso tipo="info">{bloqueo} {bloqueo.includes('perfil') && <Link to="/perfil">Completar perfil</Link>}</Aviso>}

      {editando || !estado.preferencias ? (
        <FormPreferencias estado={estado} onGuardar={guardar} onCancelar={estado.preferencias ? () => setEditando(false) : undefined} />
      ) : (
        <button type="button" className="btn btn-claro btn-auto" onClick={() => setEditando(true)}>Cambiar mis preferencias</button>
      )}

      {generando && <Aviso tipo="info">Armando tu dieta. Puede tardar hasta 20 segundos…</Aviso>}
      {d?.desactualizada && estado.puede_generar && !generando && (
        <Aviso tipo="info">Cambiaste tu peso, tu objetivo o tus preferencias: pide otra dieta para ajustarla.</Aviso>
      )}

      {d && (
        <>
          <section className="card stack" style={{ gap: 10 }}>
            <p style={{ fontSize: 14, lineHeight: 1.5 }}>{d.explicacion}</p>
            <div className="grid-3">
              <Dato titulo="Entrenas" valor={`${d.calorias_entreno} kcal`} />
              <Dato titulo="Descansas" valor={`${d.calorias_descanso} kcal`} />
              <Dato titulo="Proteína" valor={`${d.proteina_g} g`} />
            </div>
          </section>
          <div className="chips" role="tablist" aria-label="Tipo de día">
            {d.dias.map(x => (
              <button key={x.tipo} type="button" role="tab" className="chip" aria-selected={tipo === x.tipo} aria-pressed={tipo === x.tipo}
                onClick={() => setTipo(x.tipo)}>{DIA_TEXTO[x.tipo]}</button>
            ))}
          </div>
          {dia && (
            <section className="stack" style={{ gap: 10 }} aria-label={DIA_TEXTO[dia.tipo]}>
              <p className="muted" style={{ fontSize: 13 }}>Unas {dia.kcal} kcal y {dia.proteina_g} g de proteína (meta: {dia.meta_kcal} kcal).</p>
              {dia.comidas.map(c => (
                <article key={c.momento} className="card stack" style={{ gap: 6 }}>
                  <div className="fila" style={{ justifyContent: 'space-between', gap: 8 }}>
                    <span className="etiqueta-neon" style={{ fontSize: 11 }}>{c.momento_nombre.toUpperCase()}</span>
                    <span className="muted" style={{ fontSize: 12.5 }}>~{c.kcal} kcal</span>
                  </div>
                  <b style={{ fontSize: 15 }}>{c.plato}</b>
                  <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13.5 }}>
                    {c.items.map(i => <li key={i.codigo}>{i.texto}</li>)}
                  </ul>
                </article>
              ))}
            </section>
          )}
          {d.avisos.map(a => <Aviso key={a} tipo="info">{a}</Aviso>)}
          <p className="muted" style={{ fontSize: 13 }}>
            ¿Quieres ver tus comidas a su hora? Agrégalas en <Link to="/">Hoy → Tu día</Link>.
          </p>
        </>
      )}

      {estado.puede_generar && !editando && (
        <button type="button" className="btn" disabled={generando} onClick={() => void generar()}>
          <IconRefresh width={16} height={16} aria-hidden="true" /> {d ? 'Pedir otra dieta' : 'Armar mi dieta'}
        </button>
      )}
    </div>
  );
}

function Dato({ titulo, valor }: { titulo: string; valor: string }) {
  return <div className="stack" style={{ gap: 2 }}><span className="muted" style={{ fontSize: 12.5 }}>{titulo}</span><b style={{ fontSize: 16 }}>{valor}</b></div>;
}

function FormPreferencias({ estado, onGuardar, onCancelar }: {
  estado: DietaEstado; onGuardar: (p: PreferenciasDieta) => Promise<void>; onCancelar?: () => void;
}) {
  const [p, setP] = useState<PreferenciasDieta>(estado.preferencias ?? PREFS_INICIALES);
  const [guardando, setGuardando] = useState(false);
  const alternar = (campo: 'alergias' | 'no_come', codigo: string) =>
    setP(x => ({ ...x, [campo]: x[campo].includes(codigo) ? x[campo].filter(c => c !== codigo) : [...x[campo], codigo] }));

  return (
    <form className="card stack" style={{ gap: 14 }} onSubmit={async e => { e.preventDefault(); setGuardando(true); await onGuardar(p); setGuardando(false); }}>
      <h2 style={{ fontSize: 17 }}>Antes de sugerirte qué comer</h2>
      <div className="stack" style={{ gap: 8 }}>
        <b style={{ fontSize: 14 }}>¿Quieres una dieta sugerida junto con tu plan?</b>
        <Opciones valor={p.quiere_dieta ? 'si' : 'no'} onCambio={v => setP(x => ({ ...x, quiere_dieta: v === 'si' }))} columnas={2}
          opciones={[{ valor: 'si', texto: 'Sí, quiero verla' }, { valor: 'no', texto: 'No por ahora' }]} />
      </div>
      {p.quiere_dieta && (
        <>
          <Grupo titulo="¿Tienes alergia o intolerancia a algo?" ayuda="Nunca te sugeriremos esos alimentos.">
            {estado.alergenos.map(o => (
              <button key={o.codigo} type="button" className="chip" aria-pressed={p.alergias.includes(o.codigo)} onClick={() => alternar('alergias', o.codigo)}>{o.nombre}</button>
            ))}
          </Grupo>
          <Grupo titulo="¿Hay algo que no comes?">
            {estado.no_come.map(o => (
              <button key={o.codigo} type="button" className="chip" aria-pressed={p.no_come.includes(o.codigo)} onClick={() => alternar('no_come', o.codigo)}>{o.nombre}</button>
            ))}
          </Grupo>
          <div className="stack" style={{ gap: 8 }}>
            <b style={{ fontSize: 14 }}>¿Cuántas veces comes al día?</b>
            <Opciones valor={p.comidas_por_dia} onCambio={v => setP(x => ({ ...x, comidas_por_dia: v }))} columnas={3}
              opciones={[{ valor: 3, texto: '3' }, { valor: 4, texto: '4' }, { valor: 5, texto: '5' }]} />
          </div>
          <div className="stack" style={{ gap: 8 }}>
            <b style={{ fontSize: 14 }}>Tu presupuesto para comida</b>
            <Opciones valor={p.presupuesto} onCambio={v => setP(x => ({ ...x, presupuesto: v }))} columnas={3}
              opciones={[{ valor: 'bajo', texto: 'Ajustado' }, { valor: 'medio', texto: 'Normal' }, { valor: 'alto', texto: 'Holgado' }]} />
          </div>
          <label className="fila" style={{ gap: 10, fontSize: 14, alignItems: 'flex-start' }}>
            <input type="checkbox" checked={p.condicion_medica} style={{ width: 20, height: 20, marginTop: 2 }}
              onChange={e => setP(x => ({ ...x, condicion_medica: e.target.checked }))} />
            <span>Tengo diabetes, problemas de riñón u otra condición médica que afecta lo que como.</span>
          </label>
          {p.condicion_medica && (
            <Aviso tipo="info">En ese caso tu alimentación debe guiarla un profesional de salud, así que no te sugeriremos una dieta.</Aviso>
          )}
        </>
      )}
      <div className="fila" style={{ gap: 8 }}>
        <button className="btn" disabled={guardando}>{guardando ? 'Guardando…' : 'Guardar'}</button>
        {onCancelar && <button type="button" className="btn btn-claro" disabled={guardando} onClick={onCancelar}>Cancelar</button>}
      </div>
    </form>
  );
}

function Grupo({ titulo, ayuda, children }: { titulo: string; ayuda?: string; children: React.ReactNode }) {
  return (
    <fieldset className="stack" style={{ gap: 8, border: 0, padding: 0, margin: 0 }}>
      <legend style={{ fontSize: 14, fontWeight: 700, marginBottom: 8 }}>{titulo}</legend>
      {ayuda && <p className="muted" style={{ fontSize: 12.5 }}>{ayuda}</p>}
      <div className="chips">{children}</div>
    </fieldset>
  );
}
