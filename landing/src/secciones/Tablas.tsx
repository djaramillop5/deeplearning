import { datos } from '../data/datos'
import { pct } from '../lib/formato'

export function TablaRegiones() {
  return (
    <div className="tabla-caja">
      <table aria-label="Resto del país por región">
        <thead>
          <tr><th>Región</th><th className="num">Plantas</th><th className="num">Modelo final</th><th className="num">Climatología</th><th className="num">Rango acierta</th></tr>
        </thead>
        <tbody>
          {datos.regiones.map((r) => (
            <tr key={r.region} className={r.region === 'Todas' ? 'destacada' : undefined}>
              <td>{r.region}</td>
              <td className="num">{r.plantas}</td>
              <td className="num">{pct(r.modelo)}</td>
              <td className="num">{pct(r.clim)}</td>
              <td className="num">{pct(r.cobertura * 100, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function TablaTecho() {
  return (
    <div className="tabla-caja">
      <table aria-label="Techo de diseño frente a techo calibrado con datos">
        <thead>
          <tr><th>Cómo se calcula el techo</th><th className="num">Día siguiente</th><th className="num">1 a 6 h</th><th className="num">Rango acierta</th></tr>
        </thead>
        <tbody>
          {datos.techo.map((t, i) => (
            <tr key={t.techo} className={i === 0 ? 'destacada' : undefined}>
              <td>{t.techo}</td>
              <td className="num">{pct(t.dia)}</td>
              <td className="num">{pct(t.intradia)}</td>
              <td className="num">{pct(t.cobertura * 100, 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function TablaDepartamentos() {
  return (
    <div className="tabla-caja">
      <table aria-label="Plantas de Solé por departamento">
        <thead>
          <tr><th>Departamento</th><th className="num">Plantas</th><th className="num">Hora, solo sol</th><th className="num">Hora, 24 h</th><th className="num">Energía de la semana</th></tr>
        </thead>
        <tbody>
          {datos.departamentos.map((d) => (
            <tr key={d.depto}>
              <td>{d.depto}</td>
              <td className="num">{d.plantas}</td>
              <td className="num">{pct(d.horaSol)}</td>
              <td className="num">{pct(d.hora24)}</td>
              <td className="num">{pct(d.semana)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
