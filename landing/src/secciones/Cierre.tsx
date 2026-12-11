import { Fragment } from 'react'
import { Seccion } from '../componentes/Seccion'
import { conclusiones, curso, fuentes, futuro, grupo, integrantes, limites, titulo } from '../data/proyecto'

export function Conclusiones() {
  return (
    <Seccion id="conclusiones" tono="oscuro" ceja="Conclusiones" titulo="Qué aprendimos">
      <div className="rejilla tres">
        {conclusiones.map((c, i) => (
          <article key={c.titulo} className="conclusion">
            <span className="conclusion-n">{i + 1}</span>
            <h3>{c.titulo}</h3>
            <p>{c.texto}</p>
          </article>
        ))}
      </div>
    </Seccion>
  )
}

export function Limites() {
  return (
    <Seccion id="limites" ceja="Límites y trabajo futuro" titulo="Qué no resolvimos y qué seguiría">
      <div className="rejilla dos">
        <div>
          <h3>Limitaciones</h3>
          <ul className="lista">{limites.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
        <div>
          <h3>Trabajo futuro</h3>
          <ul className="lista futuro">{futuro.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      </div>
    </Seccion>
  )
}

export function Pie() {
  return (
    <footer className="pie oscuro">
      <div className="contenedor pie-rejilla">
        <div>
          <p className="pie-titulo">{titulo}</p>
          <p>{curso}</p>
          <p>{grupo}{integrantes.map((n) => <Fragment key={n}>{' · '}<span className="nombre">{n}</span></Fragment>)}</p>
        </div>
        <div>
          <p className="etiqueta">Fuentes de datos y herramientas</p>
          <ul>{fuentes.map((f) => <li key={f}>{f}</li>)}</ul>
        </div>
      </div>
    </footer>
  )
}
