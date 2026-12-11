import { Seccion } from '../componentes/Seccion'
import { pasos } from '../data/pasos'
import { VISUALES } from '../graficos/Visuales'

export function Pasos() {
  return (
    <Seccion
      id="pasos"
      tono="oscuro"
      ceja="Lo que hicimos"
      titulo="El proyecto en once pasos"
      intro="Cada paso parte de lo que había, dice qué hicimos y qué obtuvimos. Los pasos 5 a 8 construyen el modelo pieza por pieza; cada pieza se agrega solo si baja el error. Los pasos 3, 4, 6, 7 y 8 muestran los datos reales de una misma minigranja de Solé: su informe de diseño, su techo físico, el clima, el satélite y sus vecinas."
    >
      <ol className="pasos">
        {pasos.map((p) => (
          <li key={p.n} className="paso" aria-label={`Paso ${p.n}: ${p.ceja}`}>
            <div className="paso-cabeza">
              <span className="paso-n">{String(p.n).padStart(2, '0')}</span>
              <div>
                <p className="paso-ceja">{p.ceja}</p>
                <h3>{p.titulo}</h3>
              </div>
              {p.cifra && (
                <p className="paso-cifra">
                  <span>{p.cifra.valor}</span>
                  {p.cifra.texto}
                </p>
              )}
            </div>
            <div className="paso-cols">
              <div><p className="col-tit">Qué había</p><p>{p.habia}</p></div>
              <div><p className="col-tit">Qué hicimos</p><p>{p.hicimos}</p></div>
              <div className="obtuvimos"><p className="col-tit">Qué obtuvimos</p><p>{p.obtuvimos}</p></div>
            </div>
            {p.nota && <p className="paso-nota">{p.nota}</p>}
            {VISUALES[p.n] && (() => { const Visual = VISUALES[p.n]; return <Visual /> })()}
          </li>
        ))}
      </ol>
    </Seccion>
  )
}
