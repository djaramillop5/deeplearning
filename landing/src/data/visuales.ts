import crudo from './visuales.json'

/** Series de la minigranja de ejemplo para las visualizaciones de los pasos (scripts/exportar_visuales.py). */
export interface Visuales {
  pvsyst: {
    kwp: number; kwac: number; dcac: number; seguidor: boolean; bifacial: boolean; suciedad: number
    pr: number; especifica: number; p50: number; p90: number
    mensual: { mes: string; diseno: number | null; real: number | null }[]
    desde: string; hasta: string
  }
  techo: Record<'despejado' | 'nublado', { fecha: string; horas: { h: number; techo: number | null; real: number | null }[] }>
  clima: { t: string; real: number | null; techo: number | null; ecmwf: number | null; gfs: number | null }[]
  grafo: { vecinas: number; dist_min: number; dist_max: number; minigranja_max: number; plantas_mapa: number; sole_mapa: number }
  satelite: {
    fecha: string
    cuadros: { h: number; img: string; cf5: number | null; cf15: number | null; cf40: number | null; real: number | null; techo: number | null }[]
  }
}

export const visuales = crudo as Visuales
