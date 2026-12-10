import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { datos } from '../data/datos'
import { pct } from '../lib/formato'
import { useAngosto } from '../lib/useAngosto'
import { COLOR, TooltipPct, ejeTexto } from './Tooltip'

const NOMBRES: Record<string, string> = {
  existente_0: 'Existente, al empezar el mes',
  existente_1: 'Existente, un mes antes',
  nueva_0: 'Nueva, al empezar el mes',
  nueva_1: 'Nueva, un mes antes',
  pvsyst: 'PVsyst P50 (diseño)',
  clim_region: 'Climatología regional',
}
const CORTO: Record<string, string> = {
  existente_0: 'Existente · inicio', existente_1: 'Existente · mes antes', nueva_0: 'Nueva · inicio',
  nueva_1: 'Nueva · mes antes', pvsyst: 'PVsyst P50', clim_region: 'Climatología',
}

export function Mensual() {
  const filas = datos.mensual.map((f) => ({ ...f, nombre: CORTO[f.clave], largo: NOMBRES[f.clave] }))
  const c = datos.mensualCobertura
  const angosto = useAngosto()
  return (
    <div className="grafico">
      <h3>Mejor que el diseño PVsyst y que la climatología</h3>
      <p className="que-mirar">
        Error mediano de la energía del mes en las minigranjas de Solé, por planta y para el portafolio completo.
        «Nueva» es una planta sin historia, pronosticada solo con su diseño.
      </p>
      <div className="grafico-lienzo">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={filas} margin={{ top: 24, right: 8, bottom: 8, left: angosto ? 28 : 0 }} barGap={2} barCategoryGap="22%">
            <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
            <XAxis dataKey="nombre" tick={{ ...ejeTexto, fontSize: 12 }} interval={0} axisLine={{ stroke: COLOR.rejilla }} tickLine={false}
              angle={angosto ? -40 : 0} textAnchor={angosto ? 'end' : 'middle'} height={angosto ? 90 : 30} />
            <YAxis tick={ejeTexto} tickFormatter={(v) => `${v} %`} axisLine={false} tickLine={false} width={44} domain={[0, 10]} ticks={[0, 2, 4, 6, 8, 10]} />
            <Tooltip cursor={{ fill: 'rgb(31 111 209 / 0.06)' }}
              content={(p) => <TooltipPct {...p} titulo={() => (p.payload?.[0]?.payload as { largo?: string } | undefined)?.largo ?? ''} />} />
            <Bar dataKey="planta" name="Por planta" fill={COLOR.final} radius={[4, 4, 0, 0]} isAnimationActive={false}>
              {!angosto && <LabelList dataKey="planta" position="top" formatter={(v: unknown) => pct(v as number)} style={{ fill: COLOR.real, fontSize: 12, fontWeight: 600 }} />}
            </Bar>
            <Bar dataKey="portafolio" name="Portafolio" fill={COLOR.grafos} radius={[4, 4, 0, 0]} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="leyenda">
        <span><i style={{ background: COLOR.final }} />Por planta</span>
        <span><i style={{ background: COLOR.grafos }} />Portafolio</span>
      </div>
      <p className="nota">
        74 % de los meses-planta quedan bajo 10 % de error y el rango acierta entre el {pct(c.coberturaMin * 100, 0)} y
        el {pct(c.coberturaMax * 100, 0)} de las veces. Noviembre es el mes más difícil (11–12 %), por el paso de
        lluvias a sequía.
      </p>
      <details className="numeros">
        <summary>Ver los números</summary>
        <div className="tabla-caja">
          <table aria-label="Error de la energía del mes">
            <thead><tr><th>Escenario</th><th className="num">Por planta</th><th className="num">Portafolio</th></tr></thead>
            <tbody>
              {filas.map((f) => (
                <tr key={f.clave}><td>{f.largo}</td><td className="num">{pct(f.planta)}</td><td className="num">{pct(f.portafolio)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  )
}
