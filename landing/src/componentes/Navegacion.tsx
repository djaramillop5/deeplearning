const ENLACES = [
  ['problema', 'Problema'],
  ['pasos', 'Los 11 pasos'],
  ['modelo', 'Modelo'],
  ['resultados', 'Resultados'],
  ['mapas', 'Mapas'],
  ['mes', 'El mes'],
  ['conclusiones', 'Conclusiones'],
] as const

export function Navegacion() {
  return (
    <header className="nav">
      <a className="marca" href="#inicio" aria-label="Inicio">
        <span className="sol" aria-hidden="true" />
        Grupo 14
      </a>
      <nav aria-label="Secciones">
        <ul>
          {ENLACES.map(([id, texto]) => (
            <li key={id}>
              <a href={`#${id}`}>{texto}</a>
            </li>
          ))}
        </ul>
      </nav>
    </header>
  )
}
