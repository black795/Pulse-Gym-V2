// Ejecutar desde frontend/: node --experimental-strip-types --test tests/lineaDelDia.test.ts
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { lineaDelDia, proxima } from '../src/features/nutricion/lineaDelDia.ts';
import type { Dieta, HorarioItem } from '../src/lib/tipos.ts';

const item = (id: number, hora: string, tipo: HorarioItem['tipo'], extra: Partial<HorarioItem> = {}): HorarioItem =>
  ({ id, hora, tipo, comida: null, titulo: null, minutos: null, ...extra });

const comida = (momento: 'desayuno' | 'almuerzo' | 'cena', plato: string) =>
  ({ momento, momento_nombre: momento, plato, items: [{ codigo: 'X', texto: `porción de ${plato}`, kcal: 100, proteina_g: 10 }], kcal: 100, proteina_g: 10 });

const dieta: Dieta = {
  version: 1, origen: 'reglas', creada_at: '2026-12-17T00:00:00', explicacion: '', avisos: [], calorias_entreno: 2400,
  calorias_descanso: 2100, proteina_g: 140, desactualizada: false,
  dias: [
    { tipo: 'entreno', meta_kcal: 2400, kcal: 2400, proteina_g: 140, comidas: [comida('desayuno', 'Huevos'), comida('almuerzo', 'Pollo'), comida('cena', 'Carne')] },
    { tipo: 'descanso', meta_kcal: 2100, kcal: 2100, proteina_g: 140, comidas: [comida('desayuno', 'Yogur'), comida('almuerzo', 'Cerdo'), comida('cena', 'Trucha')] },
  ],
};

test('ordena por hora y muestra la sesión de hoy en la hora del gym', () => {
  const linea = lineaDelDia(
    [item(1, '18:30', 'gym'), item(2, '06:00', 'cardio', { titulo: 'Trote', minutos: 20 })],
    { sesion: { enfoque: 'Pierna', minutos: 45 }, esDiaEntreno: true, dieta: null },
  );
  assert.deepEqual(linea.map(e => e.hora), ['06:00', '18:30']);
  assert.equal(linea[0].titulo, 'Trote');
  assert.equal(linea[0].detalle, '20 min');
  assert.equal(linea[1].titulo, 'Gym · Pierna');
  assert.equal(linea[1].detalle, 'unos 45 min');
});

test('las comidas toman el plato del día de entrenamiento o de descanso', () => {
  const horario = [item(1, '07:30', 'comida', { comida: 'desayuno' })];
  const entreno = lineaDelDia(horario, { sesion: null, esDiaEntreno: true, dieta });
  const descanso = lineaDelDia(horario, { sesion: null, esDiaEntreno: false, dieta });
  assert.equal(entreno[0].detalle, 'Huevos');
  assert.equal(descanso[0].detalle, 'Yogur');
  assert.deepEqual(descanso[0].porciones, ['porción de Yogur']);
});

test('las comidas de la dieta sin hora van al final y no se duplican', () => {
  const linea = lineaDelDia([item(1, '13:00', 'comida', { comida: 'almuerzo' })], { sesion: null, esDiaEntreno: true, dieta });
  assert.deepEqual(linea.map(e => [e.hora, e.titulo]), [['13:00', 'Almuerzo'], [null, 'Desayuno'], [null, 'Cena']]);
});

test('una hora de gym en un día de descanso lo dice', () => {
  const [gym] = lineaDelDia([item(1, '18:00', 'gym')], { sesion: null, esDiaEntreno: false, dieta: null });
  assert.equal(gym.detalle, 'Hoy descansas según tu plan');
});

test('la próxima actividad es la primera que todavía no pasó', () => {
  const linea = lineaDelDia([item(1, '07:00', 'cardio'), item(2, '18:00', 'gym')], { sesion: null, esDiaEntreno: true, dieta: null });
  assert.equal(proxima(linea, new Date(2026, 11, 17, 12, 0)), 'h2');
  assert.equal(proxima(linea, new Date(2026, 11, 17, 19, 0)), null);
});
