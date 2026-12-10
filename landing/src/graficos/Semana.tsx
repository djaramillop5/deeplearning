import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { datos } from '../data/datos'
import { num } from '../lib/formato'
import { COLOR, TooltipPct, ejeTexto } from './Tooltip'

const DIAS = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb']

function fecha(t: string) {
  const d = new Date(`${t}:00`)
  return `${DIAS[d.getDay()]} ${d.getDate()} oct · ${String(d.getHours()).padStart(2, '0')}:00`
}

export function Semana() {
  const filas = datos.semana.map((p) => ({ ...p, rango: [p.p10, p.p90] as [number, number] }))
  const mediodias = filas.filter((p) => p.t.endsWith('T12:00')).map((p) => p.t)
  return (
    <div className="grafico">
      <h3>Una semana de pronóstico en una minigranja que el modelo nunca vio</h3>
      <p className="que-mirar">
        Pronóstico del día siguiente, del 5 al 11 de octubre de 2026, ya calibrado, en kWh por kW AC de la planta. En los días despejados el rango es
        angosto; en los nublados (8 y 9 de octubre) se abre: el modelo sabe cuándo no está seguro.
      </p>
      <div className="grafico-lienzo">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={filas} margin={{ top: 12, right: 16, bottom: 8, left: 0 }}>
            <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
            <XAxis dataKey="t" ticks={mediodias} tickFormatter={(t: string) => `${Number(t.slice(8, 10))} oct`} tick={ejeTexto} axisLine={{ stroke: COLOR.rejilla }} tickLine={false} />
            <YAxis tick={ejeTexto} tickFormatter={(v) => num(v, 1)} axisLine={false} tickLine={false} width={40} />
            <Tooltip content={(p) => {
              const fila = p.payload?.[0]?.payload as (typeof filas)[number] | undefined
              const banda = 'rgb(31 111 209 / 0.35)'
              return (
                <TooltipPct active={p.active} label={p.label} titulo={(l) => fecha(String(l))} formato={(v) => `${num(v, 2)} kWh/kW`}
                  payload={fila ? [
                    { name: 'P90', value: fila.p90, color: banda },
                    { name: 'P50', value: fila.p50, color: COLOR.final },
                    { name: 'P10', value: fila.p10, color: banda },
                    { name: 'Real', value: fila.real, color: COLOR.real },
                  ] : []} />
              )
            }} />
            <Area dataKey="rango" name="Rango P10–P90" stroke="none" fill={COLOR.final} fillOpacity={0.18} isAnimationActive={false} />
            <Line dataKey="p50" name="P50" stroke={COLOR.final} strokeWidth={2} dot={false} isAnimationActive={false} />
            <Line dataKey="real" name="Real" stroke={COLOR.real} strokeWidth={2} dot={false} isAnimationActive={false} connectNulls={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <div className="leyenda">
        <span><i style={{ background: 'rgb(31 111 209 / 0.25)' }} />Rango P10–P90</span>
        <span><i style={{ background: COLOR.final, height: 3 }} />Pronóstico P50</span>
        <span><i style={{ background: COLOR.real, height: 3 }} />Generación real</span>
      </div>
    </div>
  )
}
