import type { ReactNode } from 'react'

interface Props {
  id: string
  tono?: 'claro' | 'oscuro' | 'claro2'
  ceja: string
  titulo: ReactNode
  intro?: ReactNode
  children?: ReactNode
}

/** Bloque de la página con su ceja (etiqueta superior), título y contenido. */
export function Seccion({ id, tono = 'claro', ceja, titulo, intro, children }: Props) {
  return (
    <section id={id} className={`seccion ${tono}`} aria-labelledby={`${id}-titulo`}>
      <div className="contenedor">
        <p className="ceja">{ceja}</p>
        <h2 id={`${id}-titulo`}>{titulo}</h2>
        {intro && <p className="intro">{intro}</p>}
        {children}
      </div>
    </section>
  )
}
