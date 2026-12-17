/**
 * N5 + N4: arma la línea de "Tu día" en Hoy a partir del horario guardado, la sesión de hoy y la dieta sugerida.
 * Funciones puras (sin React) para poder probarlas sin navegador: node --experimental-strip-types --test tests/lineaDelDia.test.ts
 */
import type { Dieta, HorarioItem, Momento, TipoActividad } from '../../lib/tipos';

export const NOMBRE_MOMENTO: Record<Momento, string> = {
  desayuno: 'Desayuno', media_manana: 'Media mañana', almuerzo: 'Almuerzo', merienda: 'Merienda', cena: 'Cena',
};
export const MOMENTOS = Object.keys(NOMBRE_MOMENTO) as Momento[];

export interface EntradaDia {
  clave: string;
  hora: string | null; // null: una comida de la dieta que todavía no tiene hora en el horario
  tipo: TipoActividad;
  titulo: string;
  detalle: string | null;
  porciones: string[];
}

export interface DatosDelDia {
  /** La sesión que toca hoy según el plan (null si hoy se descansa o no hay plan). */
  sesion: { enfoque: string; minutos: number } | null;
  esDiaEntreno: boolean;
  dieta: Dieta | null;
}

/** "18:30" → 1110. Las horas vienen validadas del backend (HH:MM). */
export const minutosDelDia = (hora: string) => Number(hora.slice(0, 2)) * 60 + Number(hora.slice(3, 5));

function entradaDe(item: HorarioItem, datos: DatosDelDia, comidasDieta: Map<Momento, Dieta['dias'][number]['comidas'][number]>): EntradaDia {
  const base = { clave: `h${item.id}`, hora: item.hora, tipo: item.tipo, detalle: null, porciones: [] as string[] };
  switch (item.tipo) {
    case 'gym':
      return {
        ...base,
        titulo: datos.sesion ? `Gym · ${datos.sesion.enfoque}` : 'Gym',
        detalle: datos.sesion ? `unos ${datos.sesion.minutos} min` : datos.esDiaEntreno ? null : 'Hoy descansas según tu plan',
      };
    case 'cardio':
      return { ...base, titulo: item.titulo ?? 'Cardio', detalle: item.minutos ? `${item.minutos} min` : null };
    case 'comida': {
      const comida = item.comida ? comidasDieta.get(item.comida) : undefined;
      return {
        ...base,
        titulo: item.comida ? NOMBRE_MOMENTO[item.comida] : 'Comida',
        detalle: comida?.plato ?? null,
        porciones: comida?.items.map(i => i.texto) ?? [],
      };
    }
    default:
      return { ...base, titulo: item.titulo ?? 'Actividad', detalle: item.minutos ? `${item.minutos} min` : null };
  }
}

/**
 * Ordena las actividades por hora. Las comidas de la dieta que no están en el horario se agregan al final, sin hora,
 * para que igual se vean. Usa el menú de día de entrenamiento o de descanso según toque hoy.
 */
export function lineaDelDia(items: HorarioItem[], datos: DatosDelDia): EntradaDia[] {
  const dia = datos.dieta?.dias.find(d => d.tipo === (datos.esDiaEntreno ? 'entreno' : 'descanso'));
  const comidasDieta = new Map((dia?.comidas ?? []).map(c => [c.momento, c]));
  const conHora = [...items]
    .sort((a, b) => minutosDelDia(a.hora) - minutosDelDia(b.hora) || a.id - b.id)
    .map(i => entradaDe(i, datos, comidasDieta));
  const yaEstan = new Set(items.filter(i => i.tipo === 'comida').map(i => i.comida));
  const sinHora: EntradaDia[] = (dia?.comidas ?? [])
    .filter(c => !yaEstan.has(c.momento))
    .map(c => ({
      clave: `d-${c.momento}`, hora: null, tipo: 'comida', titulo: NOMBRE_MOMENTO[c.momento] ?? c.momento_nombre,
      detalle: c.plato, porciones: c.items.map(i => i.texto),
    }));
  return [...conHora, ...sinHora];
}

/** La próxima actividad (para resaltarla): la primera con hora que todavía no pasó. */
export function proxima(entradas: EntradaDia[], ahora: Date): string | null {
  const minutos = ahora.getHours() * 60 + ahora.getMinutes();
  return entradas.find(e => e.hora !== null && minutosDelDia(e.hora) >= minutos)?.clave ?? null;
}
