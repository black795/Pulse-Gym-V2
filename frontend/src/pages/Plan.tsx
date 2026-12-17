/**
 * Mi plan semanal (PG-20, PG-23 a PG-27): elegir los días, ver la semana completa antes de empezar, entender por qué
 * tocó cada ejercicio y regenerarla (máximo 3 veces al día).
 */
import { useEffect, useState } from 'react';
import { Link } from 'react-router';
import { BloqueCardio } from '../components/BloqueCardio';
import { IconCalendar, IconChevronDown, IconClock, IconFlame, IconMapPin, IconRefresh, IconShield, IconZap } from '../components/Icons';
import { LineaPeso } from '../components/PesoSugerido';
import { Aviso, Insignia, ListaAvisos } from '../components/UI';
import { dietaApi, gymsApi, planApi } from '../lib/endpoints';
import { ApiError } from '../lib/http';
import type { Cardio, DiaSemana, DietaEstado, GymResumen, LugarEnvio, Plan, PlanEstado, RutinaDia } from '../lib/tipos';

export const DIAS: { valor: DiaSemana; corto: string }[] = [
  { valor: 'lunes', corto: 'Lun' }, { valor: 'martes', corto: 'Mar' }, { valor: 'miercoles', corto: 'Mié' },
  { valor: 'jueves', corto: 'Jue' }, { valor: 'viernes', corto: 'Vie' }, { valor: 'sabado', corto: 'Sáb' },
  { valor: 'domingo', corto: 'Dom' },
];
const DIA_DE_HOY = DIAS[(new Date().getDay() + 6) % 7].valor; // getDay(): 0 = domingo

/** 90 → "1:30 min", 45 → "45 s". */
export const descanso = (seg: number) => (seg < 60 ? `${seg} s` : `${Math.floor(seg / 60)}:${String(seg % 60).padStart(2, '0')} min`);
export const repeticiones = (min: number, max: number) => (min === max ? `${min}` : `${min}–${max}`);
const ORIGEN = { ia: 'IA', mixto: 'IA + reglas', reglas: 'Reglas' };
const CASA = 'casa';

/** F4: "casa" o "gym:12" ↔ lo que espera el backend. */
const aLugar = (valor: string): LugarEnvio | null =>
  valor === CASA ? { tipo: 'casa' } : valor.startsWith('gym:') ? { tipo: 'gym', gym_id: Number(valor.slice(4)) } : null;
const deLugar = (l: Plan['lugar']) => (!l ? '' : l.tipo === 'casa' ? CASA : `gym:${l.gym_id}`);
export const EQUIPO: Record<string, string> = { maquina: 'Máquina', peso_libre: 'Peso libre', sin_equipo: 'Sin equipo' };

export default function Plan() {
  const [estado, setEstado] = useState<PlanEstado | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cargando, setCargando] = useState(true);
  const [armando, setArmando] = useState(false);
  const [dias, setDias] = useState<DiaSemana[]>([]);
  const [editarDias, setEditarDias] = useState(false);
  const [diaVisto, setDiaVisto] = useState<DiaSemana | null>(null);
  const [gyms, setGyms] = useState<GymResumen[] | null>(null);
  const [lugar, setLugar] = useState('');
  const [dieta, setDieta] = useState<DietaEstado | null>(null);
  const [armandoDieta, setArmandoDieta] = useState(false);

  function recibir(e: PlanEstado) {
    setEstado(e);
    // Los sugeridos son los del plan actual, salvo que hayas cambiado los días por semana en tu perfil.
    setDias(e.dias_sugeridos.length ? e.dias_sugeridos : e.plan?.dias.map(d => d.dia) ?? []);
    const diasPlan = e.plan?.dias.map(d => d.dia) ?? [];
    setDiaVisto(v => (v && diasPlan.includes(v) ? v : diasPlan.includes(DIA_DE_HOY) ? DIA_DE_HOY : diasPlan[0] ?? null));
    setLugar(l => l || deLugar(e.plan?.lugar));
  }

  useEffect(() => {
    planApi.ver().then(recibir).catch(e => setError(e.message)).finally(() => setCargando(false));
    gymsApi.listar().then(d => setGyms(d.gyms)).catch(() => setGyms([]));
    dietaApi.ver().then(setDieta).catch(() => setDieta(null)); // la dieta es un extra: si falla, el plan sigue
  }, []);

  /** N4: si la persona quiere dieta, se arma junto con el plan (en paralelo, para no alargar la espera). */
  async function armarDieta() {
    setArmandoDieta(true);
    try { setDieta(await dietaApi.generar()); } catch { /* el plan no depende de la dieta; se puede pedir desde /dieta */ }
    finally { setArmandoDieta(false); }
  }

  async function armar() {
    const donde = aLugar(lugar);
    if (!donde) { setError('Elige dónde vas a entrenar.'); return; }
    setError(null); setArmando(true);
    if (dieta?.puede_generar) void armarDieta();
    try { recibir(await planApi.generar(dias, donde)); setEditarDias(false); }
    catch (e) {
      setError(e instanceof ApiError && e.codigo === 'tiempo_agotado'
        ? 'El servidor tardó demasiado. Intenta de nuevo en un momento.'
        : e instanceof Error ? e.message : 'No se pudo armar el plan.');
    } finally { setArmando(false); }
  }

  const alternarDia = (d: DiaSemana) => setDias(l => (l.includes(d) ? l.filter(x => x !== d) : [...l, d]));
  const plan = estado?.plan;
  const dia = plan?.dias.find(d => d.dia === diaVisto) ?? null;

  if (cargando) return <div className="pantalla"><p className="muted pulse-latido" style={{ paddingTop: 40, textAlign: 'center' }}>Cargando tu plan…</p></div>;

  return (
    <div className="pantalla stack" style={{ gap: 16 }}>
      <header className="stack" style={{ gap: 6, paddingTop: 8 }}>
        <div className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
          <div className="fila" style={{ flexWrap: 'wrap' }}>
            <h1 style={{ fontSize: 24 }}>Mi plan semanal</h1>
            {plan && <Insignia tono={plan.origen === 'reglas' ? 'neutro' : 'ok'}>Versión {plan.version} · {ORIGEN[plan.origen]}</Insignia>}
          </div>
          {plan && !editarDias && <BotonRegenerar className="solo-escritorio btn-auto" restantes={estado!.regeneraciones_restantes} disabled={armando} onClick={() => setEditarDias(true)} />}
        </div>
        {!plan && <p className="muted" style={{ fontSize: 14 }}>Elige qué días entrenas y armamos tu semana según tu objetivo, tu cuerpo y tus lesiones.</p>}
      </header>
      {error && <Aviso>{error}</Aviso>}

      {estado && !estado.puede_generar && (
        <div className="card stack" style={{ gap: 10 }}>
          <h2 style={{ fontSize: 17 }}>Primero completa tu perfil</h2>
          <p className="muted" style={{ fontSize: 14 }}>Necesitamos tu objetivo, nivel, días y minutos por sesión.</p>
          <Link to="/onboarding" className="btn">Completar perfil</Link>
        </div>
      )}

      {plan && plan.lesiones.length > 0 && (
        <div className="aviso aviso-info fila" style={{ alignItems: 'flex-start' }}>
          <IconShield width={20} height={20} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>
            <b>Escudo de lesión activo:</b>{' '}
            {plan.lesiones.map(l => `${l.nombre} (${l.estado === 'activa' ? 'activa' : 'en recuperación'})`).join(', ')}.
            {' '}Quitamos {plan.ejercicios_excluidos} {plan.ejercicios_excluidos === 1 ? 'ejercicio que podía' : 'ejercicios que podían'} empeorarla.
          </span>
        </div>
      )}

      {plan && estado?.perfil_cambio && !editarDias && (
        <div className="card stack" style={{ gap: 8, borderColor: 'var(--primary)' }}>
          <p style={{ fontSize: 14 }}><b>Cambiaste tus datos.</b> ¿Quieres una nueva versión del plan con estos cambios?</p>
          <button className="btn" disabled={armando || estado.regeneraciones_restantes === 0} onClick={() => setEditarDias(true)}>
            <IconRefresh width={18} height={18} /> Actualizar mi plan
          </button>
        </div>
      )}

      {estado?.puede_generar && (!plan || editarDias) && (
        <div className="card stack">
          <h2 style={{ fontSize: 17 }}>{plan ? 'Regenerar el plan' : '¿Qué días entrenas?'}</h2>
          <div className="chips" role="group" aria-label="Días de entrenamiento">
            {DIAS.map(d => (
              <button key={d.valor} type="button" className="chip" aria-pressed={dias.includes(d.valor)} onClick={() => alternarDia(d.valor)}>{d.corto}</button>
            ))}
          </div>
          <p className="muted" style={{ fontSize: 13 }}>
            {dias.length === 0 ? 'Elige al menos un día.' : `${dias.length} ${dias.length === 1 ? 'día' : 'días'} por semana.`}
            {plan && ` Te quedan ${estado.regeneraciones_restantes} de ${estado.regeneraciones_max} regeneraciones hoy.`}
          </p>
          <ElegirLugar gyms={gyms} valor={lugar} onCambio={setLugar} />
          {armando && <Aviso tipo="info">La IA está armando tu semana. Puede tardar hasta 20 segundos…</Aviso>}
          <button className="btn" disabled={armando || dias.length === 0 || !aLugar(lugar) || (!!plan && estado.regeneraciones_restantes === 0)} onClick={armar}>
            <IconZap width={18} height={18} /> {armando ? 'Armando…' : plan ? 'Regenerar con estos días' : 'Armar mi plan'}
          </button>
          {plan && !armando && <button className="btn btn-texto" style={{ alignSelf: 'center' }} onClick={() => setEditarDias(false)}>Cancelar</button>}
        </div>
      )}

      {plan && (
        <>
          <section className="card stack" style={{ gap: 8, borderColor: 'var(--neon)', boxShadow: '0 0 0 3px var(--primary-tint)' }}>
            <h2 style={{ fontSize: 16 }}>Por qué este plan</h2>
            {plan.lugar && (
              <p className="muted fila" style={{ fontSize: 13, gap: 6 }}>
                <IconMapPin width={15} height={15} aria-hidden="true" /> Plan para: <b>{plan.lugar.nombre}</b>
              </p>
            )}
            <p style={{ fontSize: 14, lineHeight: 1.5, overflowWrap: 'anywhere' }}>{plan.explicacion}</p>
            <details>
              <summary className="control-detalles">
                Ver datos del plan
                <IconChevronDown width={16} height={16} aria-hidden="true" />
              </summary>
              <p className="muted" style={{ fontSize: 12.5, overflowWrap: 'anywhere' }}>
                Esquema: {plan.esquema_texto}.{plan.modelo ? ` Armado por ${plan.modelo === 'simulada' ? 'la IA simulada' : plan.modelo} en ${(plan.duracion_ms / 1000).toFixed(1)} s.` : ''}
              </p>
            </details>
          </section>

          <ListaAvisos key={plan.version} avisos={plan.avisos} />

          <TarjetaDieta dieta={dieta} armando={armandoDieta} />

          {!!plan.maquinas_fuera?.length && (
            <details className="card">
              <summary className="control-detalles">
                Máquinas de {plan.lugar?.nombre ?? 'tu gym'} que no usa este plan ({plan.maquinas_fuera.length})
                <IconChevronDown width={16} height={16} aria-hidden="true" />
              </summary>
              <ul className="stack" style={{ gap: 6, marginTop: 10, paddingLeft: 18, fontSize: 13.5 }}>
                {plan.maquinas_fuera.map(m => <li key={m.nombre}><b>{m.nombre}:</b> {m.motivo}</li>)}
              </ul>
            </details>
          )}

          <div className="tabs-dias" role="tablist" aria-label="Días del plan">
            {plan.dias.map(d => (
              <button key={d.dia} role="tab" aria-selected={d.dia === diaVisto} className="tab-dia" onClick={() => setDiaVisto(d.dia)}>
                <b>{DIAS.find(x => x.valor === d.dia)?.corto}{d.dia === DIA_DE_HOY ? ' · hoy' : ''}</b>
                <span>{d.enfoque.split(':')[0]}</span>
              </button>
            ))}
          </div>

          {dia && <DiaDelPlan dia={dia} origen={plan.origen} cardio={plan.cardio} />}

          {!editarDias && <BotonRegenerar className="solo-movil" restantes={estado!.regeneraciones_restantes} disabled={armando} onClick={() => setEditarDias(true)} />}
        </>
      )}
    </div>
  );
}

function BotonRegenerar({ className, restantes, disabled, onClick }: { className: string; restantes: number; disabled: boolean; onClick: () => void }) {
  return (
    <button className={`btn btn-claro ${className}`} disabled={disabled || restantes === 0} onClick={onClick}>
      <IconRefresh width={18} height={18} />
      {restantes === 0 ? 'Ya regeneraste 3 veces hoy' : `Regenerar o cambiar días (quedan ${restantes})`}
    </button>
  );
}

/** N4: acceso a la dieta sugerida desde el plan. */
function TarjetaDieta({ dieta, armando }: { dieta: DietaEstado | null; armando: boolean }) {
  if (!dieta) return null;
  const d = dieta.dieta;
  const texto = armando ? 'Armando tu dieta junto con tu plan…'
    : d ? `Unas ${d.calorias_entreno} kcal los días que entrenas y ${d.calorias_descanso} los de descanso, con ${d.proteina_g} g de proteína.`
    : dieta.preferencias?.quiere_dieta === false ? 'Desactivaste la dieta sugerida. Puedes activarla cuando quieras.'
    : 'Cuéntanos tus gustos y alergias y te sugerimos qué comer los días que entrenas y los de descanso.';
  return (
    <Link to="/dieta" className="card fila" style={{ textDecoration: 'none', color: 'inherit', gap: 12 }}>
      <IconFlame width={22} height={22} style={{ color: 'var(--primary-dark)', flexShrink: 0 }} aria-hidden="true" />
      <span className="stack" style={{ gap: 2 }}>
        <b style={{ fontSize: 15 }}>{d ? 'Tu dieta sugerida' : '¿Quieres una dieta sugerida?'}{d?.desactualizada ? ' · conviene actualizarla' : ''}</b>
        <span className={armando ? 'muted pulse-latido' : 'muted'} style={{ fontSize: 13.5 }}>{texto}</span>
      </span>
    </Link>
  );
}

/** F4: antes de armar o regenerar, siempre se pregunta dónde vas a entrenar. */
function ElegirLugar({ gyms, valor, onCambio }: { gyms: GymResumen[] | null; valor: string; onCambio: (v: string) => void }) {
  return (
    <fieldset className="stack" style={{ gap: 8, border: 0, padding: 0, margin: 0 }}>
      <legend style={{ fontSize: 15, fontWeight: 700, marginBottom: 8 }}>¿Dónde vas a entrenar?</legend>
      {gyms === null
        ? <p className="muted" style={{ fontSize: 13 }}>Cargando tus gyms…</p>
        : (
          <div className="chips" role="group" aria-label="Lugar de entrenamiento">
            {gyms.map(g => (
              <button key={g.id} type="button" className="chip" aria-pressed={valor === `gym:${g.id}`} onClick={() => onCambio(`gym:${g.id}`)}>
                {g.nombre}
              </button>
            ))}
            <button type="button" className="chip" aria-pressed={valor === CASA} onClick={() => onCambio(CASA)}>En casa, sin equipo</button>
          </div>
        )}
      <p className="muted" style={{ fontSize: 13 }}>
        {gyms?.length === 0 ? 'Todavía no registraste un gym. ' : 'El plan usa solo el equipo de ese lugar. '}
        <Link to="/gyms">Registrar un gym</Link>
      </p>
    </fieldset>
  );
}

function DiaDelPlan({ dia, origen, cardio }: { dia: RutinaDia; origen: Plan['origen']; cardio?: Cardio | null }) {
  return (
    <section className="stack" style={{ gap: 10 }} aria-label={`${dia.dia_nombre}: ${dia.enfoque}`}>
      <div className="stack" style={{ gap: 4 }}>
        <h2 style={{ fontSize: 18 }}>{dia.dia_nombre} · {dia.enfoque}</h2>
        <p className="muted fila" style={{ fontSize: 13, gap: 6 }}>
          <IconCalendar width={15} height={15} /> {dia.ejercicios.length} ejercicios
          <IconClock width={15} height={15} style={{ marginLeft: 6 }} /> ~{dia.minutos_estimados} min
        </p>
        {dia.explicacion && <p style={{ fontSize: 13.5, lineHeight: 1.45 }}>{dia.explicacion}</p>}
      </div>
      <div className="grilla-ejercicios">
        {dia.ejercicios.map(e => {
          const equipo = e.ejercicio.maquinas.length ? e.ejercicio.maquinas.join(' o ') : EQUIPO[e.ejercicio.categoria_equipo];
          const sugerencia = e.peso_sugerido;
          // Los planes con IA no distinguen los motivos con instrucciones de seguridad.
          const motivoVisible = origen !== 'reglas' || e.precaucion;
          // El texto de retorno también puede indicar que se empiece suave sin una lesión registrada.
          const pesoVisible = e.precaucion || sugerencia?.tipo === 'retorno';
          const apartados = [
            { titulo: '¿Por qué este ejercicio?', texto: motivoVisible ? null : e.motivo },
            { titulo: 'Recomendación de peso', texto: pesoVisible ? null : sugerencia?.texto },
            { titulo: 'Equipamiento', texto: equipo },
          ].filter(({ texto }) => texto);
          return (
            <article key={e.id} className="card ejercicio">
              <span className="ejercicio-orden">{e.orden}</span>
              <div className="stack" style={{ gap: 4, minWidth: 0, overflowWrap: 'anywhere' }}>
                <div className="fila" style={{ gap: 8, flexWrap: 'wrap' }}>
                  <b style={{ fontSize: 15 }}>{e.ejercicio.nombre}</b>
                  {e.precaucion && <Insignia tono="aviso">Con precaución</Insignia>}
                </div>
                {e.ejercicio.musculo_principal && <span className="muted" style={{ fontSize: 12.5 }}>{e.ejercicio.musculo_principal}</span>}
                <div className="fila" style={{ flexWrap: 'wrap', gap: '2px 12px', fontSize: 14, fontWeight: 700 }}>
                  <span>{e.series} series × {repeticiones(e.reps_min, e.reps_max)} reps</span>
                  <span>Descanso {descanso(e.descanso_seg)}</span>
                </div>
                <LineaPeso s={sugerencia} compacta />
                {motivoVisible && e.motivo && <p className="muted" style={{ fontSize: 13 }}>{e.motivo}</p>}
                {pesoVisible && sugerencia?.texto && <p className="muted" style={{ fontSize: 13 }}>{sugerencia.texto}</p>}
                {apartados.length > 0 && (
                  <details className="detalles-ejercicio">
                    <summary className="control-detalles">
                      <span>
                        <span className="detalles-ver">Ver detalles</span>
                        <span className="detalles-ocultar">Ocultar detalles</span>
                        <span className="sr-only">{` de ${e.ejercicio.nombre}`}</span>
                      </span>
                      <IconChevronDown width={16} height={16} aria-hidden="true" />
                    </summary>
                    <dl className="stack" style={{ gap: 8 }}>
                      {apartados.map(({ titulo, texto }) => (
                        <div key={titulo} className="stack" style={{ gap: 2 }}>
                          <dt className="muted" style={{ fontSize: 12.5, fontWeight: 700 }}>{titulo}</dt>
                          <dd style={{ fontSize: 13 }}>{texto}</dd>
                        </div>
                      ))}
                    </dl>
                  </details>
                )}
              </div>
            </article>
          );
        })}
        {cardio && <BloqueCardio cardio={cardio} />}
      </div>
    </section>
  );
}
