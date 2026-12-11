import { Fragment } from 'react'
import { datos } from '../data/datos'
import { curso, grupo, integrantes, titulo } from '../data/proyecto'
import { pct } from '../lib/formato'

const W = 640
const H = 220

/** La semana de ejemplo dibujada como firma visual: rango P10–P90, P50 y generación real. */
function SemanaFirma() {
  const s = datos.semana
  const max = Math.max(...s.map((p) => Math.max(p.p90, p.real ?? 0)))
  const x = (i: number) => (i / (s.length - 1)) * W
  const y = (v: number) => H - (v / max) * (H - 12)
  const banda =
    s.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.p90).toFixed(1)}`).join('') +
    s.map((p, i) => [i, p] as const).reverse().map(([i, p]) => `L${x(i).toFixed(1)},${y(p.p10).toFixed(1)}`).join('') + 'Z'
  const linea = (f: (i: number) => number | null) => {
    let d = ''
    let abierta = false
    s.forEach((_, i) => {
      const v = f(i)
      if (v === null) { abierta = false; return }
      d += `${abierta ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
      abierta = true
    })
    return d
  }
  const dias = ['5', '6', '7', '8', '9', '10', '11']
  return (
    <figure className="firma" aria-label="Una semana de pronóstico para una minigranja que el modelo nunca vio">
      <svg viewBox={`0 0 ${W} ${H + 26}`} role="img" aria-hidden="true">
        {dias.map((d, k) => (
          <g key={d}>
            <line x1={(k * 24 / 167) * W} x2={(k * 24 / 167) * W} y1={0} y2={H} className="firma-dia" />
            <text x={((k * 24 + 12) / 167) * W} y={H + 18} className="firma-eje">{d} oct</text>
          </g>
        ))}
        <path d={banda} className="firma-banda" />
        <path d={linea((i) => s[i].p50)} className="firma-p50" pathLength={1} />
        <path d={linea((i) => s[i].real)} className="firma-real" pathLength={1} />
      </svg>
      <figcaption>
        <span><i className="clave banda" /> rango P10–P90</span>
        <span><i className="clave p50" /> pronóstico P50</span>
        <span><i className="clave real" /> lo que generó</span>
        <span className="firma-nota">Una minigranja de Solé que el modelo nunca vio · 5 al 11 de octubre de 2026</span>
      </figcaption>
    </figure>
  )
}

export function Portada() {
  const final = datos.escalera.find((f) => f.modelo === 'Modelo final')!
  const principal = datos.escalera.find((f) => f.modelo === 'Referencia: entrenada con cada planta')!
  return (
    <section id="inicio" className="portada oscuro">
      <div className="contenedor portada-rejilla">
        <div className="portada-texto">
          <p className="ceja">Proyecto final · {curso}</p>
          <h1>{titulo}</h1>
          <p className="bajada">
            Un solo modelo de deep learning, entrenado con 239 plantas solares de Colombia, pronostica hora a hora
            la energía de minigranjas que <strong>nunca vio</strong>, usando solo su diseño y su ubicación.
          </p>
          <div className="duelo">
            <div>
              <span className="duelo-cifra azul">{pct(final.dia)}</span>
              <span className="duelo-texto">error del modelo nuevo en plantas que nunca vio</span>
            </div>
            <span className="duelo-vs">vs</span>
            <div>
              <span className="duelo-cifra ambar">{pct(principal.dia)}</span>
              <span className="duelo-texto">modelo de referencia, entrenado con cada planta</span>
            </div>
          </div>
          <p className="autores">
            {grupo}
            {integrantes.map((n) => <Fragment key={n}>{' · '}<span className="nombre">{n}</span></Fragment>)}
          </p>
        </div>
        <SemanaFirma />
      </div>
    </section>
  )
}
