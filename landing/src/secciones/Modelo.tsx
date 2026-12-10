import { Seccion } from '../componentes/Seccion'
import { controlesEvaluacion } from '../data/proyecto'

const ENTRADAS = [
  { t: 'Historia de la planta', d: 'Últimas 48 horas', forma: '48 × 10' },
  { t: 'Clima de la víspera', d: 'ECMWF y GFS, y cuánto difieren', forma: '24 × 28' },
  { t: 'Satélite GOES', d: 'Nubes a 5, 15 y 40 km', forma: 'fracción nublada' },
  { t: 'Plantas vecinas (grafo)', d: '8 vecinas a menos de 150 km', forma: '8 × 12 × 4' },
]

export function Modelo() {
  return (
    <Seccion
      id="modelo"
      ceja="Pasos 5 a 8 · El modelo terminado"
      titulo="Así quedó el modelo final"
      intro="El codificador lee el pasado; el decodificador recorre las 24 horas futuras con el clima, el satélite y las vecinas. La red no pronostica energía: pronostica k, y la física la convierte en energía."
    >
      <div className="diagrama" role="img" aria-label="Entradas: historia, clima, satélite y vecinas; LSTM codificador–decodificador; k por techo físico; salida P10, P50 y P90">
        <div className="diag-entradas">
          {ENTRADAS.map((e) => (
            <div key={e.t} className="diag-caja">
              <strong>{e.t}</strong>
              <span>{e.d}</span>
              <code>{e.forma}</code>
            </div>
          ))}
        </div>
        <Flecha />
        <div className="diag-caja nucleo">
          <strong>LSTM codificador–decodificador</strong>
          <span>64 unidades · atención sobre las vecinas</span>
          <span>calcula k para las próximas 24 horas</span>
        </div>
        <Flecha />
        <div className="diag-caja fisica">
          <strong>× techo físico</strong>
          <span>k entre 0 y 1,2</span>
          <code>energía = techo × k</code>
        </div>
        <Flecha />
        <div className="diag-caja salida">
          <strong>P10 · P50 · P90</strong>
          <span>energía de cada hora, con su rango</span>
        </div>
      </div>
      <div className="rejilla tres datos-modelo">
        <div className="tarjeta">
          <p className="etiqueta">Cuantiles que nunca se cruzan</p>
          <pre className="formula">{`k50 = 1,2 · σ(a)
k10 = k50 · σ(b)
k90 = k50 + (1,2 − k50) · σ(c)`}</pre>
        </div>
        <div className="tarjeta">
          <p className="etiqueta">Cómo aprende el rango</p>
          <p>Con la pérdida <em>pinball</em>, que castiga distinto quedarse corto que pasarse: así P10 aprende a quedar abajo y P90 arriba.</p>
        </div>
        <div className="tarjeta">
          <p className="etiqueta">Tamaño</p>
          <p><span className="grande">62.404</span> parámetros. Entrenado hasta 80 épocas, deteniéndose si dejaba de mejorar.</p>
        </div>
      </div>
    </Seccion>
  )
}

function Flecha() {
  return (
    <svg className="diag-flecha" viewBox="0 0 40 24" aria-hidden="true">
      <path d="M2 12h30M24 4l10 8-10 8" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

export function Evaluacion() {
  return (
    <Seccion
      id="evaluacion"
      tono="claro2"
      ceja="Paso 9 · Evaluar sin trampa"
      titulo="Seis controles para que el error medido sea el real"
    >
      <div className="linea-tiempo">
        <div className="lt-aprender"><strong>Aprender</strong> 2024 a junio de 2026 · 239 plantas</div>
        <div className="lt-ajustar"><strong>Ajustar</strong> jul–ago</div>
        <div className="lt-probar"><strong>Probar</strong> 1 sep – 8 nov 2026</div>
      </div>
      <p className="nota">Las barras no están a escala. Las 32 minigranjas de Solé con diseño PVsyst quedan fuera del aprendizaje.</p>
      <div className="tabla-caja">
        <table aria-label="Controles de la evaluación">
          <thead><tr><th>Riesgo</th><th>Control</th></tr></thead>
          <tbody>
            {controlesEvaluacion.map((c) => (
              <tr key={c.riesgo}><td>{c.riesgo}</td><td>{c.control}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </Seccion>
  )
}
