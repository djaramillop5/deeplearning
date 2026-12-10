import { Ampliable } from '../componentes/Ampliable'
import { Seccion } from '../componentes/Seccion'
import { datos } from '../data/datos'
import { pct } from '../lib/formato'

export function Mapas() {
  const d = datos.diaMapa
  return (
    <Seccion
      id="mapas"
      tono="claro2"
      ceja="Resultados · Mapas"
      titulo="El Caribe y la Orinoquía, lo más difícil; la región Andina, lo más fácil"
      intro="Coordenadas públicas de XM (PARATEC). Las minigranjas de Solé van marcadas con un círculo negro y su ubicación está redondeada a 0,1°. Haz clic en un mapa para ampliarlo."
    >
      <figure className="mapa">
        <Ampliable src="/img/mapa_calidad.png" alt="Mapas de Colombia con el error del día siguiente, el ancho del rango P10–P90 y el error mensual de 268 plantas solares" />
        <figcaption>
          Cada punto es una planta: error del pronóstico del día siguiente, ancho del rango P10–P90 y error de la energía del mes.
        </figcaption>
      </figure>
      <div className="regiones-mapa">
        {datos.mapaRegiones.map((r) => (
          <div key={r.region}>
            <strong>{r.region}</strong>
            {pct(r.dia)} el día · {pct(r.mes)} el mes
          </div>
        ))}
      </div>
      <p className="nota">Mediana por planta en cada región.</p>
      <figure className="mapa">
        <Ampliable src="/img/mapa_dia.png" alt={`Pronóstico del 26 de septiembre de 2026 para ${d.total} plantas: P50, generación real y si la realidad cayó dentro del rango`} />
        <figcaption>
          <strong>Un día real, el 26 de septiembre de 2026:</strong> la generación cayó dentro del rango P10–P90 en{' '}
          {d.dentro} de {d.total} plantas. A la izquierda, lo que se pronosticó la víspera; en el centro, lo que pasó.
        </figcaption>
      </figure>
    </Seccion>
  )
}
