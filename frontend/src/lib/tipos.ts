export type EstadoConsentimiento = 'pendiente' | 'aceptado' | 'rechazado';

export interface Usuario {
  id: number; nombre: string; email: string;
  consentimiento_estado: EstadoConsentimiento; perfil_completo: boolean; created_at: string;
}
export interface Sesion { access_token: string; token_type: string; expira_en_dias: number; usuario: Usuario }

export interface Medicion { fecha: string; peso_kg: number | null; grasa_pct: number | null; masa_muscular_kg: number | null }
export interface ConsentimientoEstado {
  estado: EstadoConsentimiento; version_aceptada: string | null; aceptado_at: string | null; version_vigente: string;
}
export interface Perfil {
  nombre: string; email: string; edad: number | null; sexo: string | null; altura_cm: number | null;
  descanso_default_seg: number; objetivo: string | null; nivel: string | null;
  dias_por_semana: number | null; minutos_por_sesion: number | null;
  ultima_medicion: Medicion | null; imc: number | null; imc_categoria: string | null;
  faltan: string[]; puede_generar_plan: boolean; plan_requiere_regenerar: boolean; consentimiento: ConsentimientoEstado;
}
export interface PerfilEnvio {
  edad?: number; sexo?: string; peso_kg?: number; altura_cm?: number; grasa_pct?: number; masa_muscular_kg?: number;
  objetivo?: string; nivel?: string; dias_por_semana?: number; minutos_por_sesion?: number; descanso_default_seg?: number;
}
export interface TextoConsentimiento { version: string; titulo: string; secciones: { titulo: string; texto: string }[] }

export interface Zona { codigo: string; nombre: string }
export interface Lesion {
  id: number; zona: Zona; tipo: 'aguda' | 'cronica'; duele_con_carga: boolean; descripcion: string | null;
  estado: 'activa' | 'reintroduccion' | 'recuperada'; created_at: string; recuperada_at: string | null;
}
export interface LesionesRespuesta { aviso: string; lesiones: Lesion[] }

// ---------------- Sprint 2: mis gyms y fotos ----------------
export type EstadoMaquina = 'disponible' | 'malograda' | 'retirada';

export interface MaquinaOpcion { codigo: string; nombre: string; tipo: string; foto_ref: string | null; musculo_principal: string | null }
export interface MaquinaCatalogo {
  id: number; codigo: string; nombre: string; otros_nombres: string[]; tipo: string; fotos: string[]; ejercicios: number;
  musculo_principal: string | null;
}
export interface GrupoMuscular { codigo: string; nombre: string }

export interface MaquinaResumen { codigo: string; nombre: string }
export interface Contraindicacion { zona: string; zona_nombre: string; nivel: 'evitar' | 'precaucion' }
export interface EjercicioResumen {
  id: number; codigo: string; nombre: string; musculo_principal: string | null;
  dificultad: string; categoria_equipo: string; maquinas: MaquinaResumen[];
}
export interface EjercicioFicha extends EjercicioResumen {
  musculos_secundarios: string[]; multiarticular: boolean; instrucciones: string;
  contraindicaciones: Contraindicacion[]; contraindicaciones_revisadas: boolean;
}

export interface GymMaquina {
  id: number; maquina: MaquinaOpcion; estado: EstadoMaquina; estado_at: string; foto_url: string | null; agregada_at: string;
  historial_estados: { estado: EstadoMaquina; fecha: string }[];
}
export interface Implemento { codigo: string; nombre: string; marcado: boolean }
export interface GymResumen {
  id: number; nombre: string; ubicacion: string | null; maquinas: number; implementos: number;
  ultimo_uso_at: string | null; es_ultimo_usado: boolean; created_at: string;
}
export interface GymDetalle extends GymResumen { inventario: GymMaquina[]; lista_implementos: Implemento[]; mancuernas_max_kg: number | null }
export interface GymsRespuesta { gyms: GymResumen[]; maximo: number }

export interface Foto { id: number; gym_id: number; estado: string; url: string; tomada_at: string }
export interface Sugerencia { puesto: number; confianza: number; maquina: MaquinaOpcion; ya_en_inventario: boolean }
export interface Reconocimiento {
  foto: Foto; es_maquina_de_gym: boolean; confianza_alta: boolean; umbral_alta: number;
  sugerencias: Sugerencia[]; modelo: string; duracion_ms: number;
}
export interface Confirmacion { accion: 'agregada' | 'foto_actualizada'; gym_maquina: GymMaquina }

// ---------------- Sprint 3: plan semanal y sesión de hoy ----------------
export type DiaSemana = 'lunes' | 'martes' | 'miercoles' | 'jueves' | 'viernes' | 'sabado' | 'domingo';

export interface EjercicioBreve {
  id: number; codigo: string; nombre: string; musculo_principal: string | null; categoria_equipo: string; maquinas: string[];
}
// Sprint 5 (PG-41/PG-42): el peso que conviene usar (estimado la primera vez; después, según tu historial).
export interface PesoSugerido {
  peso_kg: number; reps: number; tipo: 'inicial' | 'subir' | 'mantener' | 'bajar' | 'retorno';
  origen: 'historial' | 'ia' | 'reglas'; texto: string;
  unidad?: 'total' | 'por_mancuerna'; // F2: con mancuernas, el peso es el de cada una
}
export interface RutinaEjercicio {
  id: number; orden: number; ejercicio: EjercicioBreve; series: number; reps_min: number; reps_max: number;
  descanso_seg: number; motivo: string; precaucion: boolean; peso_sugerido?: PesoSugerido | null;
}
export interface RutinaDia {
  id: number; dia: DiaSemana; dia_nombre: string; enfoque: string; grupos: string[]; explicacion: string;
  minutos_estimados: number; ejercicios: RutinaEjercicio[];
}
export interface Plan {
  id: number; version: number; origen: 'ia' | 'mixto' | 'reglas'; modelo: string | null; motivo: string; esquema: string;
  esquema_texto: string; objetivo_tipo: string; explicacion: string; avisos: string[];
  lesiones: { zona: string; nombre: string; estado: 'activa' | 'reintroduccion' }[]; ejercicios_excluidos: number;
  creada_at: string; duracion_ms: number; dias: RutinaDia[];
  lugar?: LugarPlan | null; cardio?: Cardio | null; maquinas_fuera?: MaquinaFuera[];
}
// F4: dónde se entrena con el plan. Al generarlo, la app siempre lo pregunta.
export type LugarEnvio = { tipo: 'gym'; gym_id: number } | { tipo: 'casa' };
export interface LugarPlan { tipo: 'gym' | 'casa'; gym_id: number | null; nombre: string }
// F6: bloque de cardio al final de cada día (la primera opción es la recomendada).
export interface Cardio { minutos: number; opciones: { codigo: string; nombre: string; precaucion: boolean }[]; texto: string }
// F5: máquina del gym que el plan no usa, con su motivo.
export interface MaquinaFuera { nombre: string; motivo: string }
export interface PlanEstado {
  plan: Plan | null; puede_generar: boolean; faltan: string[]; dias_sugeridos: DiaSemana[];
  regeneraciones_restantes: number; regeneraciones_max: number; perfil_cambio: boolean;
}

export interface EjercicioHoy {
  orden: number; ejercicio: EjercicioBreve; original: EjercicioBreve | null; cambio: boolean;
  motivo_cambio: string | null; por_que_reemplazo: string | null; precaucion: boolean;
  series: number; reps_min: number; reps_max: number; descanso_seg: number; rutina_ejercicio_id?: number | null;
  peso_sugerido?: PesoSugerido | null;
}
export interface SesionHoy {
  dia: DiaSemana; dia_nombre: string; enfoque: string; gym_id: number | null; gym_nombre: string | null;
  origen: 'ia' | 'reglas'; modelo: string | null; ejercicios: EjercicioHoy[]; cambios: number;
  omitidos: { nombre: string; motivo: string }[]; avisos: string[]; sugerir_fotos: boolean; minutos_estimados: number;
  duracion_ms: number; cardio?: Cardio | null;
}
export interface Hoy {
  fecha: string; dia: DiaSemana; dia_nombre: string; plan_existe: boolean; es_dia_de_entreno: boolean;
  siguiente_dia: { dia: DiaSemana; dia_nombre: string; enfoque: string } | null;
  gyms: { id: number; nombre: string; es_ultimo_usado: boolean; maquinas: number }[];
  requiere_elegir_gym: boolean; sesion: SesionHoy | null; sesion_en_curso_id: number | null;
}

// ---------------- Sprint 4: sesión en vivo ----------------
export type MotivoReemplazo = 'maquina_ocupada' | 'molestia_dolor';
export interface SerieHecha { numero: number; peso_kg: number; repeticiones: number; es_record: boolean; completada_at: string }
export interface SesionEjercicio {
  id: number; orden: number; ejercicio: EjercicioBreve; reemplaza: EjercicioBreve | null; motivo: string; nota: string | null;
  precaucion: boolean; series: number; reps_min: number; reps_max: number; descanso_seg: number; cerrado: boolean;
  hechas: SerieHecha[]; anterior: { numero: number; peso_kg: number; repeticiones: number }[];
  mejor: { peso_kg: number; repeticiones: number } | null; sugerencia?: PesoSugerido | null;
}
export type EstadoTerminada = 'completa' | 'parcial' | 'manual';
export interface ResumenSesion {
  estado: EstadoTerminada; cuenta_asistencia: boolean; duracion_seg: number; duracion_estimada_seg: number;
  series_hechas: number; series_planeadas: number; porcentaje: number; volumen_kg: number;
  records: { ejercicio: string; peso_kg: number; repeticiones: number }[]; mensaje: string;
}
export interface SesionVivo {
  id: number; estado: 'en_curso' | EstadoTerminada; fecha: string; dia: DiaSemana; enfoque: string;
  gym_id: number | null; gym_nombre: string | null; inicio_at: string; fin_at: string | null; ahora: string;
  duracion_estimada_seg: number; series_hechas: number; series_planeadas: number; volumen_kg: number;
  cerrada_auto: boolean; ejercicios: SesionEjercicio[]; resumen: ResumenSesion | null;
}
export interface Alternativa extends EjercicioResumen { nivel_busqueda: number; precaucion: boolean }
export interface OpcionesReemplazo {
  motivo: MotivoReemplazo; zona: string | null; opciones: Alternativa[]; puede_guardar_lesion: boolean; aviso: string | null;
}

// ---------------- Sprint 5: progreso ----------------
export interface Constancia {
  racha_actual: number; mejor_racha: number; entreno_hoy: boolean; sesiones_semana: number; sesiones_mes: number;
  ultima_sesion: string | null;
}
export interface SesionHistorial {
  id: number; fecha: string; dia: DiaSemana; enfoque: string; gym_nombre: string | null; estado: EstadoTerminada;
  cuenta_asistencia: boolean; duracion_seg: number; series_hechas: number; series_planeadas: number; volumen_kg: number;
  records: number;
}
export interface HistorialSesiones { total: number; pagina: number; por_pagina: number; sesiones: SesionHistorial[] }
export interface Marca { peso_kg: number; repeticiones: number }
export interface EjercicioUsado {
  ejercicio: EjercicioBreve; veces: number; primera_fecha: string; ultima_fecha: string; ultima: Marca[];
  peso_inicial_kg: number; peso_actual_kg: number; mejor: Marca; sugerencia: PesoSugerido | null;
}
export interface Alerta { tipo: 'retorno' | 'estancamiento'; titulo: string; texto: string; ejercicio_id: number | null }
export interface ReporteSemanalRespuesta {
  mensaje: string; enviado_a: string; desde: string; hasta: string;
  sesiones_semana: number; meta_semanal: number | null; racha_actual: number;
  series_totales: number; volumen_kg: number; minutos_totales: number; records: number;
}
export interface VezEjercicio {
  sesion_id: number; fecha: string; gym_nombre: string | null; peso_max_kg: number; reps_con_peso_max: number;
  volumen_kg: number; record: boolean; series: { numero: number; peso_kg: number; repeticiones: number; es_record: boolean }[];
}
export interface EjercicioDetalle extends EjercicioUsado { historial: VezEjercicio[]; estancamiento: Alerta | null }
export interface SesionPasadaEnvio {
  fecha: string; dia: DiaSemana; gym_id?: number;
  ejercicios: { ejercicio_id: number; series: { peso_kg: number; repeticiones: number }[] }[];
}

// ---------------- N5: horario del día ----------------
export type TipoActividad = 'gym' | 'cardio' | 'comida' | 'otro';
export type Momento = 'desayuno' | 'media_manana' | 'almuerzo' | 'merienda' | 'cena';
export interface HorarioItemEnvio { hora: string; tipo: TipoActividad; comida?: Momento | null; titulo?: string | null; minutos?: number | null }
export interface HorarioItem extends HorarioItemEnvio { id: number; comida: Momento | null; titulo: string | null; minutos: number | null }
export interface Horario { dias: Record<DiaSemana, HorarioItem[]> }

// ---------------- N4: dieta sugerida ----------------
export interface PreferenciasDieta {
  quiere_dieta: boolean; alergias: string[]; no_come: string[]; comidas_por_dia: 3 | 4 | 5;
  presupuesto: 'bajo' | 'medio' | 'alto'; condicion_medica: boolean;
}
export interface PorcionDieta { codigo: string; texto: string; kcal: number; proteina_g: number }
export interface ComidaDieta { momento: Momento; momento_nombre: string; plato: string; items: PorcionDieta[]; kcal: number; proteina_g: number }
export interface DiaDieta { tipo: 'entreno' | 'descanso'; meta_kcal: number; kcal: number; proteina_g: number; comidas: ComidaDieta[] }
export interface Dieta {
  version: number; origen: 'ia' | 'reglas'; creada_at: string; explicacion: string; avisos: string[];
  calorias_entreno: number; calorias_descanso: number; proteina_g: number; dias: DiaDieta[]; desactualizada: boolean;
}
export interface DietaEstado {
  aviso: string; preferencias: PreferenciasDieta | null; dieta: Dieta | null; puede_generar: boolean; motivo: string | null;
  alergenos: { codigo: string; nombre: string }[]; no_come: { codigo: string; nombre: string }[];
}
