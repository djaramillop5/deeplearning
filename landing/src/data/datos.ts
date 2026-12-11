import generado from './generado.json'

export interface FilaEscalera { modelo: string; dia: number | null; intradia: number | null }
export interface FilaEscala { clave: string; escala: string; convencion: string; valor: number }
export interface FilaControl { clave: string; texto: string; con: number; sin: number; etiquetaCon: string; etiquetaSin: string }
export interface FilaRegion { region: string; plantas: number; modelo: number; clim: number; cobertura: number }
export interface FilaTecho { techo: string; dia: number; intradia: number; cobertura: number }
export interface FilaDepto { depto: string; plantas: number; horaSol: number; hora24: number; semana: number }
export interface FilaMensual { clave: string; planta: number; portafolio: number | null }
export interface FilaMapa { region: string; dia: number; mes: number }
export interface PuntoHorizonte { h: number; clima?: number; satelite?: number; grafos?: number; final?: number }
export interface PuntoSemana { t: string; p10: number; p50: number; p90: number; real: number | null }

export interface Datos {
  escalera: FilaEscalera[]
  cobertura: { antes: number; despues: number; sin_fisica: number; con_fisica: number }
  controles: FilaControl[]
  escalas: FilaEscala[]
  regiones: FilaRegion[]
  techo: FilaTecho[]
  departamentos: FilaDepto[]
  resumenGaia: { plantas: number; bajo10_24h: number; bajo10_semana: number }
  mensual: FilaMensual[]
  mensualCobertura: { coberturaMin: number; coberturaMax: number }
  mapaRegiones: FilaMapa[]
  diaMapa: { fecha: string; dentro: number; total: number }
  horizonte: PuntoHorizonte[]
  semana: PuntoSemana[]
}

/** Cifras exportadas por scripts/exportar_datos.py (no editar a mano). */
export const datos = generado as Datos
