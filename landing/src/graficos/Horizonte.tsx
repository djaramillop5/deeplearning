import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { datos } from '../data/datos'
import { COLOR, TooltipPct, ejeTexto } from './Tooltip'

const SERIES = [
  { clave: 'clima', nombre: '+ clima', color: COLOR.clima },
  { clave: 'satelite', nombre: '+ satélite', color: COLOR.satelite },
  { clave: 'grafos', nombre: '+ grafos (vecinas)', color: COLOR.grafos },
  { clave: 'final', nombre: 'Modelo final', color: COLOR.final },
] as const

export function Horizonte() {
  return (
    <div className="grafico">
      <h3>Dentro del día, la primera hora es la más fácil</h3>
      <p className="que-mirar">
        Error por hora de sol según cuántas horas adelante se pronostica (emisiones de 6 a 15 h). Las vecinas y el
        satélite bajan el error en todos los horizontes.
      </p>
      <div className="grafico-lienzo">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={datos.horizonte} margin={{ top: 12, right: 24, bottom: 8, left: 0 }}>
            <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
            <XAxis dataKey="h" tick={ejeTexto} tickFormatter={(h) => `+${h} h`} axisLine={{ stroke: COLOR.rejilla }} tickLine={false} />
            <YAxis tick={ejeTexto} domain={[8, 16]} ticks={[8, 10, 12, 14, 16]} tickFormatter={(v) => `${v} %`} axisLine={false} tickLine={false} width={52} />
            <Tooltip content={(p) => <TooltipPct {...p} titulo={(l) => `${l} ${l === 1 ? 'hora' : 'horas'} adelante`} />} />
            {SERIES.map((s) => (
              <Line key={s.clave} dataKey={s.clave} name={s.nombre} stroke={s.color} strokeWidth={s.clave === 'final' ? 3 : 2}
                dot={{ r: 4, strokeWidth: 2, stroke: '#fff', fill: s.color }} activeDot={{ r: 6 }} isAnimationActive={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="leyenda">
        {SERIES.map((s) => <span key={s.clave}><i style={{ background: s.color }} />{s.nombre}</span>)}
      </div>
    </div>
  )
}
