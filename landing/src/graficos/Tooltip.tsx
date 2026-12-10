import type { ReactNode } from 'react'
import { pct } from '../lib/formato'

/** Colores de los gráficos (validados con el script de la paleta: claro, CVD y contraste con leyenda). */
export const COLOR = {
  final: '#1F6FD1',
  principal: '#F2A900',
  referencia: '#A3ADBB',
  grafos: '#0E9F8E',
  satelite: '#8A63D2',
  clima: '#D9822B',
  real: '#14213D',
  rejilla: '#E4E8EF',
  eje: '#4A5568',
}

interface Item { name?: ReactNode; value?: number | string | null | readonly (number | string)[]; color?: string; dataKey?: unknown; payload?: unknown }

interface Props {
  active?: boolean
  label?: ReactNode
  payload?: readonly Item[]
  /** Formato del título (por ejemplo, la fecha y hora). */
  titulo?: (label: ReactNode) => ReactNode
  /** Formato de cada valor; por defecto, porcentaje con un decimal. */
  formato?: (v: number) => string
}

/** Tooltip común: título y una fila por serie, con el formato de la página; omite valores vacíos. */
export function TooltipPct({ active, label, payload, titulo, formato = (v) => pct(v) }: Props) {
  if (!active || !payload?.length) return null
  const filas = payload.filter((p) => typeof p.value === 'number' && !Number.isNaN(p.value))
  if (!filas.length) return null
  return (
    <div className="tooltip">
      <p className="tt-titulo">{titulo ? titulo(label) : label}</p>
      {filas.map((p, i) => (
        <p key={i} className="tt-fila">
          <span><i style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 2, background: p.color, marginRight: 6 }} />{p.name}</span>
          <b>{formato(p.value as number)}</b>
        </p>
      ))}
    </div>
  )
}

export const ejeTexto = { fill: COLOR.eje, fontSize: 13 }
