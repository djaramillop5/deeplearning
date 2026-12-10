import { Navegacion } from './componentes/Navegacion'
import { Conclusiones, Limites, Pie } from './secciones/Cierre'
import { Glosario, Pregunta, Problema, QueHabia } from './secciones/Introduccion'
import { Evaluacion, Modelo } from './secciones/Modelo'
import { Mapas } from './secciones/Mapas'
import { Pasos } from './secciones/Pasos'
import { Portada } from './secciones/Portada'
import { Resultados, SeccionMensual } from './secciones/Resultados'

export default function App() {
  return (
    <>
      <Navegacion />
      <main>
        <Portada />
        <Problema />
        <Pregunta />
        <QueHabia />
        <Glosario />
        <Pasos />
        <Modelo />
        <Evaluacion />
        <Resultados />
        <Mapas />
        <SeccionMensual />
        <Conclusiones />
        <Limites />
      </main>
      <Pie />
    </>
  )
}
