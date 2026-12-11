import { useEffect, useState, type ReactElement } from 'react'
import {
  Bar, BarChart, CartesianGrid, ComposedChart, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Ampliable } from '../componentes/Ampliable'
import { visuales as V } from '../data/visuales'
import { num } from '../lib/formato'
import { COLOR, TooltipPct, ejeTexto } from './Tooltip'

const kwh = (v: number) => `${num(v, 0)} kWh`
const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
const fechaCorta = (f: string) => `${Number(f.slice(8, 10))} de ${MESES[Number(f.slice(5, 7)) - 1]}`

function Clave({ color, linea, punteada, children }: { color: string; linea?: boolean; punteada?: boolean; children: string }) {
  const estilo = linea
    ? { background: punteada ? `repeating-linear-gradient(90deg, ${color} 0 5px, transparent 5px 8px)` : color, height: 3 }
    : { background: color }
  return <span><i style={estilo} />{children}</span>
}

/* ---------- Paso 3 · el informe PVsyst ---------- */
const PAGINAS = [
  { src: '/img/pvsyst/resultados.webp', titulo: 'Resultados principales', texto: 'Energía esperada al año (P50) y mes a mes. La columna E_Grid, la energía que llega a la red, es la que comparamos con XM.' },
  { src: '/img/pvsyst/perdidas.webp', titulo: 'Diagrama de pérdidas', texto: 'De la radiación que llega a la energía que sale: temperatura, suciedad, inversor y cables. De aquí salen la potencia y la eficiencia del techo.' },
  { src: '/img/pvsyst/p50p90.webp', titulo: 'Incertidumbre P50–P90', texto: 'Cuánto puede variar la energía de un año a otro. El modelo del mes compara contra este P50.' },
]

export function VisualPvsyst() {
  const p = V.pvsyst
  return (
    <div className="visual">
      <p className="visual-tit">Así es un informe PVsyst · una minigranja de Solé</p>
      <p className="visual-texto">
        Cada minigranja tiene un informe de diseño de 11 páginas. Estas son tres de ellas, sin el encabezado que nombra el proyecto.
        Haz clic en una página para verla completa.
      </p>
      <div className="pvsyst-paginas">
        {PAGINAS.map((g) => (
          <figure key={g.src}>
            <Ampliable src={g.src} alt={`Informe PVsyst de una minigranja de Solé: ${g.titulo.toLowerCase()}`} />
            <figcaption><strong>{g.titulo}.</strong> {g.texto}</figcaption>
          </figure>
        ))}
      </div>
      <div className="pvsyst-datos">
        <div><span>{num(p.kwp, 0)} kWp</span>potencia de los paneles</div>
        <div><span>{num(p.kwac, 0)} kWac</span>potencia de los inversores</div>
        <div><span>{num(p.dcac, 2)}</span>relación DC/AC</div>
        <div><span>{p.seguidor ? 'Seguidor' : 'Fija'}</span>{p.seguidor ? 'de un eje, este–oeste' : 'estructura fija'}</div>
        <div><span>{num(p.especifica, 0)}</span>kWh por kWp al año</div>
        <div><span>{num(p.p50, 0)} MWh</span>energía P50 del año 1</div>
      </div>
      <div className="grafico">
        <h3>Lo que prometía el diseño frente a lo que generó</h3>
        <p className="que-mirar">
          Energía diaria promedio de cada mes, en kWh por kWp, entre {fechaCorta(p.desde)} de {p.desde.slice(0, 4)} y {fechaCorta(p.hasta)} de {p.hasta.slice(0, 4)}.
          El diseño es un promedio de muchos años: da el tamaño y la forma del año, pero no sabe si este mes viene más nublado o más
          despejado. Esa diferencia, mes a mes y hora a hora, es lo que el pronóstico tiene que adivinar.
        </p>
        <div className="grafico-lienzo bajo">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={p.mensual} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barGap={2}>
              <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
              <XAxis dataKey="mes" tick={ejeTexto} axisLine={{ stroke: COLOR.rejilla }} tickLine={false} interval={0} />
              <YAxis tick={ejeTexto} tickFormatter={(v) => num(v, 0)} axisLine={false} tickLine={false} width={32} />
              <Tooltip cursor={{ fill: 'rgb(20 33 61 / 0.05)' }} content={(t) => (
                <TooltipPct active={t.active} label={t.label} payload={t.payload} formato={(v) => `${num(v, 2)} kWh/kWp`} />
              )} />
              <Bar dataKey="diseno" name="Diseño PVsyst" fill={COLOR.principal} radius={[4, 4, 0, 0]} isAnimationActive={false} />
              <Bar dataKey="real" name="Real (XM)" fill={COLOR.final} radius={[4, 4, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="leyenda">
          <Clave color={COLOR.principal}>Diseño PVsyst (año 1)</Clave>
          <Clave color={COLOR.final}>Real, según XM</Clave>
        </div>
      </div>
    </div>
  )
}

/* ---------- Paso 4 · el techo físico ---------- */
function DiaTecho({ clave, titulo }: { clave: 'despejado' | 'nublado'; titulo: string }) {
  const d = V.techo[clave]
  return (
    <div className="grafico">
      <h3>{titulo}</h3>
      <p className="que-mirar">{fechaCorta(d.fecha)} de {d.fecha.slice(0, 4)}, kWh en cada hora</p>
      <div className="grafico-lienzo bajo">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={d.horas} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
            <XAxis dataKey="h" tick={ejeTexto} tickFormatter={(h) => `${h}h`} axisLine={{ stroke: COLOR.rejilla }} tickLine={false} interval={2} />
            <YAxis tick={ejeTexto} tickFormatter={(v) => num(v, 0)} axisLine={false} tickLine={false} width={40} domain={[0, 1200]} ticks={[0, 400, 800, 1200]} />
            <Tooltip content={(t) => <TooltipPct active={t.active} label={t.label} payload={t.payload} titulo={(l) => `${l}:00`} formato={kwh} />} />
            <Line dataKey="techo" name="Techo físico" stroke={COLOR.principal} strokeWidth={2.5} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
            <Line dataKey="real" name="Generación real" stroke={COLOR.real} strokeWidth={2.5} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}

function kDia(clave: 'despejado' | 'nublado') {
  const h = V.techo[clave].horas
  const real = h.reduce((s, x) => s + (x.real ?? 0), 0)
  const techo = h.reduce((s, x) => s + (x.techo ?? 0), 0)
  return real / techo
}

export function VisualTecho() {
  return (
    <div className="visual">
      <p className="visual-tit">El techo de la misma minigranja en dos días de octubre</p>
      <p className="visual-texto">
        La línea punteada es el techo: lo máximo posible según el sol y el diseño, sin una nube. Con cielo despejado la planta lo
        sigue de cerca (k ≈ {num(kDia('despejado'), 2)} en el día). Con cielo cubierto se queda muy abajo (k ≈ {num(kDia('nublado'), 2)}).
        La red solo tiene que aprender cuánto baja.
      </p>
      <div className="rejilla dos">
        <DiaTecho clave="despejado" titulo="Un día despejado" />
        <DiaTecho clave="nublado" titulo="Un día nublado" />
      </div>
      <div className="leyenda claro">
        <Clave color={COLOR.principal} linea punteada>Techo físico</Clave>
        <Clave color={COLOR.real} linea>Generación real</Clave>
      </div>
    </div>
  )
}

/* ---------- Paso 6 · el clima de la víspera ---------- */
const DIAS = ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb']
function etiquetaHora(t: string) {
  const d = new Date(`${t}:00`)
  return `${DIAS[d.getDay()]} ${d.getDate()} oct · ${String(d.getHours()).padStart(2, '0')}:00`
}

export function VisualClima() {
  const filas = V.clima
  const mediodias = filas.filter((p) => p.t.endsWith('T12')).map((p) => p.t)
  const eje = (
    <XAxis dataKey="t" ticks={mediodias} tickFormatter={(t: string) => `${Number(t.slice(8, 10))} oct`} tick={ejeTexto} axisLine={{ stroke: COLOR.rejilla }} tickLine={false} />
  )
  return (
    <div className="visual">
      <p className="visual-tit">Lo que decían la víspera dos modelos del clima, y lo que pasó</p>
      <p className="visual-texto">
        Una semana de prueba, del 10 al 16 de octubre de 2026. Arriba, la radiación que pronosticaban el día anterior el modelo europeo (ECMWF)
        y el estadounidense (GFS) para la celda de la planta. Abajo, lo que generó. Los dos ven venir los días malos, pero no siempre coinciden, y
        ninguno sabe a qué hora exacta pasa la nube. Por eso el modelo final los usa a los dos y mide cuánto difieren.
      </p>
      <div className="grafico">
        <h3>Radiación pronosticada la víspera (W/m²)</h3>
        <div className="grafico-lienzo bajo">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={filas} syncId="clima" margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
              {eje}
              <YAxis tick={ejeTexto} tickFormatter={(v) => num(v, 0)} axisLine={false} tickLine={false} width={40} />
              <Tooltip content={(t) => <TooltipPct active={t.active} label={t.label} payload={t.payload} titulo={(l) => etiquetaHora(String(l))} formato={(v) => `${num(v, 0)} W/m²`} />} />
              <Line dataKey="ecmwf" name="ECMWF" stroke={COLOR.final} strokeWidth={2} dot={false} isAnimationActive={false} />
              <Line dataKey="gfs" name="GFS" stroke={COLOR.clima} strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="leyenda">
          <Clave color={COLOR.final} linea>ECMWF (europeo)</Clave>
          <Clave color={COLOR.clima} linea>GFS (estadounidense)</Clave>
        </div>
        <h3 className="segundo">Generación de la planta (kWh)</h3>
        <div className="grafico-lienzo bajo">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={filas} syncId="clima" margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
              {eje}
              <YAxis tick={ejeTexto} tickFormatter={(v) => num(v, 0)} axisLine={false} tickLine={false} width={40} />
              <Tooltip content={(t) => <TooltipPct active={t.active} label={t.label} payload={t.payload} titulo={(l) => etiquetaHora(String(l))} formato={kwh} />} />
              <Line dataKey="techo" name="Techo físico" stroke={COLOR.principal} strokeWidth={1.5} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
              <Line dataKey="real" name="Generación real" stroke={COLOR.real} strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="leyenda">
          <Clave color={COLOR.principal} linea punteada>Techo físico</Clave>
          <Clave color={COLOR.real} linea>Generación real</Clave>
        </div>
      </div>
    </div>
  )
}

/* ---------- Paso 7 · el satélite ---------- */
export function VisualSatelite() {
  const { fecha, cuadros } = V.satelite
  const [i, setI] = useState(0)
  const [jugando, setJugando] = useState(false)
  const c = cuadros[i]

  useEffect(() => {
    cuadros.forEach((q) => { const im = new Image(); im.src = q.img })
  }, [cuadros])
  useEffect(() => {
    if (!jugando) return
    const id = window.setInterval(() => setI((k) => (k + 1) % cuadros.length), 1100)
    return () => window.clearInterval(id)
  }, [jugando, cuadros.length])

  const anillos = [
    { r: '5 km', v: c.cf5, estilo: 'continua' },
    { r: '15 km', v: c.cf15, estilo: 'rayas' },
    { r: '40 km', v: c.cf40, estilo: 'puntos' },
  ]
  return (
    <div className="visual">
      <p className="visual-tit">Un día visto desde el satélite GOES-19 · {fechaCorta(fecha)} de {fecha.slice(0, 4)}</p>
      <p className="visual-texto">
        Blanco es nube; el punto ámbar es la minigranja (ubicación aproximada) con sus anillos de 5, 15 y 40 km. En la mañana la planta está casi
        despejada y llega cerca de su techo. A las 11:40 el anillo de 40 km ya ve nubes en casi la mitad del cielo; a las 12:40 llegan a la planta y
        desde la 1:40 la cubren: la generación se desploma. El modelo lee estas fracciones de nube para pronosticar las próximas horas.
      </p>
      <div className="satelite">
        <div className="satelite-imagen">
          <img src={c.img} alt={`Máscara de nubes de GOES-19 alrededor de una minigranja de Solé a las ${c.h}:40 del ${fechaCorta(fecha)}`} width={600} height={600} />
          <span className="satelite-hora">{String(c.h).padStart(2, '0')}:40</span>
        </div>
        <div className="satelite-panel">
          <div className="satelite-controles">
            <button type="button" onClick={() => setJugando((j) => !j)}>{jugando ? 'Pausar' : 'Reproducir el día'}</button>
            <input type="range" min={0} max={cuadros.length - 1} value={i} aria-label="Hora del día"
              onChange={(e) => { setJugando(false); setI(Number(e.target.value)) }} />
          </div>
          <p className="satelite-etiqueta">Fracción del cielo con nubes</p>
          {anillos.map((a) => (
            <div key={a.r} className="satelite-barra">
              <span className={`anillo ${a.estilo}`}>{a.r}</span>
              <div className="barra"><div style={{ width: `${(a.v ?? 0) * 100}%` }} /></div>
              <b>{a.v === null ? '—' : `${num(a.v * 100, 0)} %`}</b>
            </div>
          ))}
          <p className="satelite-etiqueta">Generación en esa hora</p>
          <p className="satelite-gen">
            <b>{c.real === null ? '—' : kwh(c.real)}</b> de un techo de {c.techo === null ? '—' : kwh(c.techo)}
          </p>
          <div className="grafico-lienzo mini">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={cuadros} margin={{ top: 6, right: 6, bottom: 0, left: 0 }}
                onClick={(e) => { const k = Number(e?.activeTooltipIndex); if (Number.isInteger(k) && k >= 0) { setJugando(false); setI(k) } }}>
                <CartesianGrid vertical={false} stroke={COLOR.rejilla} />
                <XAxis dataKey="h" tick={ejeTexto} tickFormatter={(h) => `${h}h`} axisLine={{ stroke: COLOR.rejilla }} tickLine={false} interval={1} />
                <YAxis tick={ejeTexto} tickFormatter={(v) => num(v, 0)} axisLine={false} tickLine={false} width={40} domain={[0, 1200]} ticks={[0, 600, 1200]} />
                <ReferenceLine x={c.h} stroke={COLOR.satelite} strokeWidth={2} />
                <Line dataKey="techo" stroke={COLOR.principal} strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
                <Line dataKey="real" stroke={COLOR.real} strokeWidth={2} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="leyenda">
            <Clave color={COLOR.principal} linea punteada>Techo</Clave>
            <Clave color={COLOR.real} linea>Real</Clave>
            <Clave color={COLOR.satelite} linea>Hora de la imagen</Clave>
          </div>
        </div>
      </div>
    </div>
  )
}

/* ---------- Paso 8 · el grafo de vecinas ---------- */
export function VisualGrafo() {
  const g = V.grafo
  return (
    <div className="visual">
      <p className="visual-tit">El grafo del Caribe: cada planta conectada con sus vecinas</p>
      <p className="visual-texto">
        {g.plantas_mapa} plantas de esta zona, {g.sole_mapa} de ellas minigranjas de Solé (en blanco, ubicación redondeada) y el resto plantas
        públicas de XM (en azul). Cada línea une una planta con una de sus 8 vecinas más cercanas a menos de 150 km. En ámbar, las {g.vecinas} vecinas
        de una planta de XM, entre {num(g.dist_min, 0)} y {num(g.dist_max, 0)} km. La red aprende cuánto creerle a cada una según la distancia,
        el rumbo y lo que está generando. Las vecinas de la minigranja de los otros pasos están todas a menos de {num(g.minigranja_max, 0)} km:
        en esa zona hay varias minigranjas juntas.
      </p>
      <figure className="mapa grafo">
        <Ampliable src="/img/grafo.webp" alt="Mapa del Caribe colombiano con las plantas solares y las líneas que unen a cada una con sus vecinas" />
      </figure>
    </div>
  )
}

export const VISUALES: Record<number, () => ReactElement> = {
  3: VisualPvsyst,
  4: VisualTecho,
  6: VisualClima,
  7: VisualSatelite,
  8: VisualGrafo,
}
