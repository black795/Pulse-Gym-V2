/**
 * Inicio = "Hoy" (PG-28). Si tienes más de un gym, lo primero es elegir dónde estás (el último usado va primero y
 * preseleccionado); con uno solo se salta. Luego se ve el día que toca del plan adaptado a las máquinas de ese gym,
 * con qué ejercicios cambiaron y por qué. Si hoy no toca, se ofrece adelantar el siguiente día.
 * Sprint 4: "Iniciar rutina de hoy" congela esa sesión y abre la sesión en vivo; si quedó una a medias, se continúa.
 */
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { Aviso, Insignia } from '../components/UI';
import { BloqueCardio } from '../components/BloqueCardio';
import { TuDia } from '../features/nutricion/TuDia';
import { IconActivity, IconCamera, IconDumbbell, IconFlame, IconLock, IconMapPin, IconPlay, IconRefresh, IconZap } from '../components/Icons';
import { useAuth } from '../features/auth/AuthContext';
import { LineaPeso } from '../components/PesoSugerido';
import { fechaLocal, gymsApi, planApi, progresoApi, sesionesApi } from '../lib/endpoints';
import { ApiError } from '../lib/http';
import type { Constancia, DiaSemana, Hoy } from '../lib/tipos';
import { usePerfil } from '../lib/usePerfil';
import { EQUIPO, descanso, repeticiones } from './Plan';

const ETIQUETAS: Record<string, string> = {
  edad: 'edad', sexo: 'sexo', altura_cm: 'altura', peso_kg: 'peso', objetivo: 'objetivo', nivel: 'nivel',
  dias_por_semana: 'días por semana', minutos_por_sesion: 'minutos por sesión',
};

// El gym elegido se recuerda solo por hoy: mañana se vuelve a preguntar.
const CLAVE_GYM = 'pulse.gymDeHoy';
function gymGuardado(): number | null {
  try {
    const g = JSON.parse(localStorage.getItem(CLAVE_GYM) ?? 'null') as { fecha: string; gymId: number } | null;
    return g && g.fecha === fechaLocal() ? g.gymId : null;
  } catch { return null; }
}
function guardarGym(gymId: number | null) {
  try {
    if (gymId == null) localStorage.removeItem(CLAVE_GYM);
    else localStorage.setItem(CLAVE_GYM, JSON.stringify({ fecha: fechaLocal(), gymId }));
  } catch { /* sin almacenamiento: se vuelve a preguntar */ }
}

export default function Inicio() {
  const { usuario } = useAuth();
  const { perfil, error: errorPerfil } = usePerfil();
  const [hoy, setHoy] = useState<Hoy | null>(null);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [eligiendo, setEligiendo] = useState(false);
  const [seleccion, setSeleccion] = useState<number | null>(null);
  const [adelantado, setAdelantado] = useState<DiaSemana | null>(null);
  const [iniciando, setIniciando] = useState(false);
  const [constancia, setConstancia] = useState<Constancia | null>(null);
  const nav = useNavigate();
  const primerNombre = usuario?.nombre.split(' ')[0] ?? '';

  const cargar = useCallback(async (gymId: number | null, dia: DiaSemana | null) => {
    setCargando(true); setError(null);
    try {
      const h = await planApi.hoy({ gym_id: gymId ?? undefined, dia: dia ?? undefined });
      setHoy(h);
      setEligiendo(h.requiere_elegir_gym);
      setSeleccion(s => s ?? h.gyms[0]?.id ?? null); // el último usado, preseleccionado
    } catch (e) {
      if (e instanceof ApiError && e.status === 404 && gymId != null) { guardarGym(null); return cargar(null, dia); } // ese gym ya no existe
      setError(e instanceof Error ? e.message : 'No se pudo cargar tu sesión de hoy.');
    } finally { setCargando(false); }
  }, []);

  useEffect(() => { void cargar(gymGuardado(), null); }, [cargar]);
  // Los indicadores son un extra: si fallan, Hoy funciona igual.
  useEffect(() => { progresoApi.constancia().then(setConstancia).catch(() => setConstancia(null)); }, []);

  async function elegirGym() {
    if (seleccion == null) return;
    guardarGym(seleccion);
    void gymsApi.usar(seleccion).catch(() => {}); // PG-06: se recuerda el último gym usado
    await cargar(seleccion, adelantado);
  }

  function adelantar(dia: DiaSemana) {
    setAdelantado(dia);
    void cargar(gymGuardado(), dia);
  }

  // PG-30: la sesión se congela al iniciar; desde aquí ya no se cambia de gym ni de día.
  async function iniciar() {
    if (!hoy?.sesion) return;
    setIniciando(true); setError(null);
    try {
      const s = await sesionesApi.iniciar({ gym_id: hoy.sesion.gym_id ?? undefined, dia: hoy.sesion.dia });
      nav(`/sesion/${s.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.codigo === 'sesion_en_curso') { const a = await sesionesApi.actual().catch(() => null); if (a) return nav(`/sesion/${a.id}`); }
      setError(e instanceof Error ? e.message : 'No se pudo iniciar la rutina.');
      setIniciando(false);
    }
  }

  const sesion = hoy?.sesion;
  const variosGyms = (hoy?.gyms.length ?? 0) > 1;
  const enCurso = hoy?.sesion_en_curso_id ?? null;

  return (
    <div className="pantalla stack" style={{ gap: 16 }}>
      <header style={{ padding: '8px 0 4px' }}>
        <p className="muted" style={{ fontSize: 14 }}>Hola,</p>
        <h1 style={{ fontSize: 26 }}>{primerNombre}</h1>
      </header>

      {(errorPerfil || error) && <Aviso>{errorPerfil ?? error}</Aviso>}

      {perfil && !perfil.puede_generar_plan && (
        <div className="card stack" style={{ gap: 10, borderColor: 'var(--primary)' }}>
          <h2 style={{ fontSize: 17 }}>Completa tu perfil</h2>
          <p className="muted" style={{ fontSize: 14 }}>
            Para armar tu plan nos falta: {perfil.faltan.map(c => ETIQUETAS[c] ?? c).join(', ')}.
          </p>
          <Link to="/onboarding" className="btn">Completar en 3 pasos</Link>
        </div>
      )}

      {perfil && perfil.consentimiento.estado === 'pendiente' && (
        <Link to="/consentimiento" className="card fila" style={{ textDecoration: 'none', color: 'inherit' }}>
          <IconLock width={22} height={22} style={{ color: 'var(--primary-dark)', flexShrink: 0 }} />
          <span style={{ fontSize: 14 }}><b>Decide sobre tus datos de salud.</b> Necesitamos tu permiso para guardar peso, medidas y lesiones.</span>
        </Link>
      )}

      {enCurso != null && (
        <Link to={`/sesion/${enCurso}`} className="hero-hoy fila" style={{ textDecoration: 'none', gap: 12 }}>
          <IconActivity style={{ color: 'var(--neon)', flexShrink: 0 }} />
          <span className="stack" style={{ gap: 2 }}>
            <b style={{ color: 'var(--ink)', fontSize: 16 }}>Tienes una rutina en curso</b>
            <span style={{ color: 'var(--muted)', fontSize: 13.5 }}>Toca para continuar donde la dejaste.</span>
          </span>
        </Link>
      )}

      {cargando && !hoy && <p className="muted pulse-latido" style={{ textAlign: 'center', padding: 20 }}>Preparando tu sesión de hoy…</p>}

      {hoy && !hoy.plan_existe && perfil?.puede_generar_plan && (
        <Link to="/plan" className="card stack" style={{ gap: 8, textDecoration: 'none', color: 'inherit', borderColor: 'var(--primary)' }}>
          <div className="fila"><IconZap style={{ color: 'var(--primary-dark)' }} /><h2 style={{ fontSize: 17 }}>Arma tu plan semanal</h2></div>
          <p className="muted" style={{ fontSize: 14 }}>Elige qué días entrenas y la IA arma tu semana según tu objetivo y tus lesiones.</p>
        </Link>
      )}

      {hoy && hoy.gyms.length === 0 && (
        <Link to="/gyms" className="card stack" style={{ gap: 8, textDecoration: 'none', color: 'inherit' }}>
          <div className="fila"><IconCamera style={{ color: 'var(--primary-dark)' }} /><h2 style={{ fontSize: 17 }}>Registra tu gym</h2></div>
          <p className="muted" style={{ fontSize: 14 }}>Toma fotos de las máquinas y adaptamos cada sesión a lo que realmente tienes.</p>
        </Link>
      )}

      {/* PG-28: elegir el gym (el último usado, primero y preseleccionado) */}
      {hoy && eligiendo && (
        <section className="card stack" aria-labelledby="donde">
          <h2 id="donde" style={{ fontSize: 17 }}>¿En qué gym estás hoy?</h2>
          <div className="opciones">
            {hoy.gyms.map(g => (
              <button key={g.id} type="button" className="opcion fila" style={{ justifyContent: 'space-between' }}
                aria-pressed={seleccion === g.id} onClick={() => setSeleccion(g.id)}>
                <span>{g.nombre}<br /><span className="muted" style={{ fontSize: 12.5, fontWeight: 500 }}>{g.maquinas} máquinas</span></span>
                {g.es_ultimo_usado && <Insignia tono="ok">Último usado</Insignia>}
              </button>
            ))}
          </div>
          <button className="btn" disabled={seleccion == null || cargando} onClick={elegirGym}>{cargando ? 'Adaptando tu sesión…' : 'Continuar'}</button>
        </section>
      )}

      {/* Hoy no toca: ofrecer adelantar */}
      {hoy && hoy.plan_existe && !sesion && !eligiendo && hoy.siguiente_dia && (
        <section className="card stack" style={{ gap: 10 }}>
          <h2 style={{ fontSize: 17 }}>Hoy, {hoy.dia_nombre.toLowerCase()}, descansas</h2>
          <p className="muted" style={{ fontSize: 14 }}>
            Descansar también es parte del plan. Tu próximo día es el {hoy.siguiente_dia.dia_nombre.toLowerCase()}: {hoy.siguiente_dia.enfoque.toLowerCase()}.
          </p>
          <button className="btn btn-claro btn-auto" disabled={cargando} onClick={() => adelantar(hoy.siguiente_dia!.dia)}>
            Adelantar el {hoy.siguiente_dia.dia_nombre.toLowerCase()}
          </button>
        </section>
      )}

      {sesion && !eligiendo && (
        <section className="hero-hoy stack" aria-labelledby="sesion-hoy">
          <div className="fila" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <span className="etiqueta-neon">{sesion.dia === hoy!.dia ? 'HOY' : 'ADELANTADO'} · {sesion.dia_nombre.toUpperCase()}</span>
            {sesion.gym_nombre && (
              <button className="pill-gym" disabled={!variosGyms || cargando} onClick={() => setEligiendo(true)}>
                <IconMapPin width={15} height={15} /> {sesion.gym_nombre}{variosGyms ? ' · Cambiar' : ''}
              </button>
            )}
          </div>
          <h2 id="sesion-hoy" style={{ fontSize: 22, color: 'var(--ink)' }}>{sesion.enfoque}</h2>
          <p style={{ fontSize: 13.5, color: 'var(--muted)' }}>
            {sesion.ejercicios.length} ejercicios · ~{sesion.minutos_estimados} min
            {sesion.cambios > 0
              ? ` · ${sesion.origen === 'ia' ? 'La IA adaptó' : 'Adaptamos'} ${sesion.cambios} ${sesion.cambios === 1 ? 'ejercicio' : 'ejercicios'} a este gym`
              : ' · Todo disponible en este gym'}
          </p>
          {cargando && <p className="pulse-latido" style={{ fontSize: 13, color: 'var(--neon)' }}>Adaptando…</p>}
          {enCurso == null && sesion.ejercicios.length > 0 && (
            <button className="btn btn-neon" disabled={cargando || iniciando} onClick={() => void iniciar()}>
              {iniciando ? 'Preparando tu rutina…' : <><IconPlay width={16} height={16} aria-hidden="true" /> Iniciar rutina de hoy</>}
            </button>
          )}
        </section>
      )}

      {sesion && !eligiendo && (
        <>
          {sesion.ejercicios.some(e => e.peso_sugerido?.tipo === 'retorno') && (
            <Aviso tipo="info">
              <IconRefresh width={16} height={16} className="icono-en-texto" aria-hidden="true" />{' '}
              Volviste después de un tiempo: hoy bajamos un 10 % los pesos de los ejercicios que no hacías hace 2 semanas o más, para cuidar tus articulaciones.
            </Aviso>
          )}
          {sesion.avisos.map(a => <Aviso key={a} tipo="info">{a}</Aviso>)}
          {sesion.sugerir_fotos && sesion.gym_id && (
            <Link to={`/gyms/${sesion.gym_id}/agregar`} className="btn btn-claro btn-auto"><IconCamera width={18} height={18} /> Tomar fotos de las máquinas</Link>
          )}
          <div className="grilla-ejercicios">
            {sesion.ejercicios.map(e => (
              <article key={e.orden} className="card ejercicio" style={e.cambio ? { borderColor: 'var(--warning-tint)' } : undefined}>
                <span className="ejercicio-orden">{e.orden}</span>
                <div className="stack" style={{ gap: 4, minWidth: 0 }}>
                  <div className="fila" style={{ gap: 8, flexWrap: 'wrap' }}>
                    <b style={{ fontSize: 15 }}>{e.ejercicio.nombre}</b>
                    {e.cambio && <Insignia tono="aviso">Cambiado</Insignia>}
                    {e.precaucion && <Insignia tono="peligro">Con precaución</Insignia>}
                  </div>
                  <span className="muted" style={{ fontSize: 12.5 }}>
                    {e.ejercicio.musculo_principal} · {e.ejercicio.maquinas.length ? e.ejercicio.maquinas.join(' o ') : EQUIPO[e.ejercicio.categoria_equipo]}
                  </span>
                  <span style={{ fontSize: 14, fontWeight: 700 }}>{e.series} × {repeticiones(e.reps_min, e.reps_max)} reps · descanso {descanso(e.descanso_seg)}</span>
                  <LineaPeso s={e.peso_sugerido} />
                  {e.cambio && e.original && (
                    <p className="cambio-nota">
                      En tu plan: <b>{e.original.nombre}</b>. {e.motivo_cambio} {e.por_que_reemplazo}
                    </p>
                  )}
                </div>
              </article>
            ))}
            {sesion.cardio && <BloqueCardio cardio={sesion.cardio} />}
            {sesion.omitidos.map(o => <Aviso key={o.nombre} tipo="info"><b>{o.nombre}:</b> {o.motivo}</Aviso>)}
          </div>
        </>
      )}

      {/* N5 + N4: horario del día (gym, trote, comidas) con los platos de la dieta sugerida */}
      {hoy && !eligiendo && (
        <TuDia dia={hoy.dia} diaNombre={hoy.dia_nombre} esDiaEntreno={hoy.es_dia_de_entreno}
          sesion={sesion && sesion.dia === hoy.dia ? { enfoque: sesion.enfoque, minutos: sesion.minutos_estimados } : null} />
      )}

      {/* PG-38: racha y asistencia; PG-39: registrar lo que no se anotó */}
      {constancia && (
        <div className="grid-3 kpis-hoy">
          <Link to="/progreso" className="card kpi"><b>{constancia.racha_actual} <IconFlame width={18} height={18} className="icono-en-texto" aria-hidden="true" /></b><span>Racha (días)</span></Link>
          <Link to="/progreso" className="card kpi"><b>{constancia.sesiones_semana}</b><span>Esta semana</span></Link>
          <Link to="/progreso" className="card kpi"><b>{constancia.sesiones_mes}</b><span>Este mes</span></Link>
        </div>
      )}
      {hoy?.plan_existe && enCurso == null && (
        <p className="muted" style={{ fontSize: 13.5, textAlign: 'center' }}>
          ¿Entrenaste y olvidaste anotarlo? <Link to="/registrar-pasado">Registrar entrenamiento pasado</Link>
        </p>
      )}

      {hoy?.plan_existe && (
        <Link to="/plan" className="card fila" style={{ textDecoration: 'none', color: 'inherit', gap: 12 }}>
          <IconDumbbell style={{ color: 'var(--primary-dark)', flexShrink: 0 }} />
          <span className="stack" style={{ gap: 2 }}>
            <b style={{ fontSize: 15 }}>Ver mi plan semanal</b>
            <span className="muted" style={{ fontSize: 13 }}>La semana completa y por qué te tocó cada ejercicio.</span>
          </span>
        </Link>
      )}
    </div>
  );
}
