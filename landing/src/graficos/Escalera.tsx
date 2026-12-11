import { Bar, BarChart, CartesianGrid, Cell, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { datos, type FilaEscalera } from '../data/datos'
import { pct } from '../lib/formato'
import { COLOR, TooltipPct, ejeTexto } from './Tooltip'

function color(modelo: string) {
  if (modelo === 'Modelo final') return COLOR.final
  if (modelo === 'Referencia: entrenada con cada planta') return COLOR.principal
  return COLOR.referencia
}

function Panel({ titulo, clave, todas }: { titulo: string; clave: 'dia' | 'intradia'; todas: FilaEscalera[] }) {
  const filas = todas.filter((f) => Number.isFinite(f[clave]))
  return (
    <div>
      <p className="etiqueta">{titulo}</p>
      <div className="grafico-lienzo alto">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={filas} layout="vertical" margin={{ top: 4, right: 56, bottom: 4, left: 8 }} barCategoryGap={6}>
            <CartesianGrid horizontal={false} stroke={COLOR.rejilla} />
            <XAxis type="number" domain={[0, 24]} ticks={[0, 5, 10, 15, 20]} tick={ejeTexto} tickFormatter={(v) => `${v} %`} axisLine={false} tickLine={false} />
            <YAxis type="category" dataKey="modelo" width={150} tick={ejeTexto} axisLine={false} tickLine={false} />
            <Tooltip cursor={{ fill: 'rgb(31 111 209 / 0.06)' }} content={(p) => <TooltipPct {...p} />} />
            <Bar dataKey={clave} name={titulo} radius={[0, 4, 4, 0]} isAnimationActive={false}>
              {filas.map((f: FilaEscalera) => <Cell key={f.modelo} fill={color(f.modelo)} />)}
              <LabelList dataKey={clave} position="right" formatter={(v: unknown) => pct(v as number)} style={{ fill: COLOR.real, fontSize: 13, fontWeight: 600 }} />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

/** Cada pieza baja el error: de la persistencia al modelo final, en las 29 minigranjas nunca vistas. */
export function Escalera({ filas = datos.escalera }: { filas?: FilaEscalera[] }) {
  return (
    <div className="grafico">
      <h3>Cada pieza baja el error</h3>
      <p className="que-mirar">
        Error medio por hora de sol, en % de la potencia AC, en las 29 minigranjas que el modelo nunca vio. Más bajo es
        mejor. En <span style={{ color: COLOR.final, fontWeight: 600 }}>azul</span> el modelo final; en{' '}
        <span style={{ color: '#9a6b00', fontWeight: 600 }}>ámbar</span> el modelo de referencia, entrenado con la historia de cada planta.
      </p>
      <div className="rejilla dos">
        <Panel titulo="Día siguiente" clave="dia" todas={filas} />
        <Panel titulo="Próximas 1 a 6 horas" clave="intradia" todas={filas} />
      </div>
      <details className="numeros">
        <summary>Ver los números</summary>
        <div className="tabla-caja">
          <table aria-label="Escalera de mejoras">
            <thead><tr><th>Modelo</th><th className="num">Día siguiente</th><th className="num">1 a 6 horas</th></tr></thead>
            <tbody>
              {filas.map((f) => (
                <tr key={f.modelo} className={f.modelo === 'Modelo final' ? 'destacada' : undefined}>
                  <td>{f.modelo}</td><td className="num">{pct(f.dia)}</td><td className="num">{pct(f.intradia)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}
