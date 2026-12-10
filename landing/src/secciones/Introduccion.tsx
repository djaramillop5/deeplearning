import { Seccion } from '../componentes/Seccion'
import { glosario } from '../data/proyecto'

export function Problema() {
  return (
    <Seccion
      id="problema"
      ceja="El contexto"
      titulo="¿Cuánta energía va a generar mañana una planta solar?"
      intro={
        <>
          Una planta solar genera según el sol y las nubes, y sin baterías esa energía no se puede guardar. Quien la
          opera necesita saber antes cuánta va a generar: mañana, hora por hora, y en las próximas horas. Eso es un{' '}
          <strong>pronóstico de generación</strong>.
        </>
      }
    >
      <div className="rejilla tres">
        <article className="tarjeta">
          <h3>¿Para qué sirve?</h3>
          <p>Para planear la operación, vender la energía en el mercado eléctrico con anticipación y notar una falla cuando la planta genera menos de lo esperado.</p>
        </article>
        <article className="tarjeta">
          <h3>¿Qué lo hace difícil?</h3>
          <p>Las nubes. Cambian de una hora a otra, sobre todo en el Caribe, y los pronósticos del clima no dicen a qué hora exacta pasa cada nube.</p>
        </article>
        <article className="tarjeta">
          <h3>¿Y si la planta es nueva?</h3>
          <p>Un modelo que aprende de la historia de cada planta no sirve para una que acaba de entrar en operación: todavía no tiene historia.</p>
        </article>
      </div>
      <div className="entrega">
        <p className="entrega-titulo">Lo que entrega el modelo, para cada hora</p>
        <div className="entrega-fila">
          <div><span className="mono">P50</span> la energía más probable</div>
          <div><span className="mono">P10 – P90</span> un rango: casi seguro no menos que P10 y casi seguro no más que P90</div>
        </div>
      </div>
    </Seccion>
  )
}

export function Pregunta() {
  return (
    <Seccion
      id="objetivo"
      tono="claro2"
      ceja="El objetivo"
      titulo="Un solo modelo para cualquier planta solar de Colombia, incluso una que nunca vio"
      intro="Que con solo el diseño y la ubicación de una planta, el modelo pronostique la energía de cada hora con su rango P10–P90. Y medir cuánto aporta cada fuente de información."
    >
      <ol className="exitos">
        <li><span className="exito-n">Éxito 1</span>En plantas nunca vistas, igualar o superar a un modelo que sí conocía cada planta (15,7 % de error).</li>
        <li><span className="exito-n">Éxito 2</span>Que el rango P10–P90 contenga la energía real cerca del 80 % de las veces.</li>
        <li><span className="exito-n">Éxito 3</span>Saber qué pieza ayuda y cuánto: física, clima, satélite, plantas vecinas, deep learning.</li>
      </ol>
    </Seccion>
  )
}

export function QueHabia() {
  return (
    <Seccion
      id="punto-de-partida"
      ceja="El punto de partida"
      titulo="Dos trabajos del grupo, cada uno con una parte de la solución"
    >
      <div className="rejilla dos">
        <article className="tarjeta borde-ambar">
          <p className="etiqueta">Proyecto principal</p>
          <h3>29 minigranjas de Solé</h3>
          <ul className="lista">
            <li>Datos de los medidores de 29 minigranjas.</li>
            <li>Una red LSTM con la física dentro de su estructura: un método sólido.</li>
            <li>Error del día siguiente: <strong>15,7 %</strong>, pero el modelo ya conocía cada planta.</li>
            <li className="limite">Límite: con solo 29 plantas, una planta nueva quedaba peor (15,9 %).</li>
          </ul>
        </article>
        <article className="tarjeta borde-azul">
          <p className="etiqueta">Trabajo de Cristian</p>
          <h3>Datos públicos de XM</h3>
          <ul className="lista">
            <li>168 plantas solares de todo el país.</li>
            <li>Clima y un techo físico por planta.</li>
            <li className="limite">Límite: calibraba cada planta con toda su historia, incluidas las fechas de prueba. Sus errores se veían mejores de lo que eran.</li>
          </ul>
        </article>
      </div>
      <p className="idea">
        <strong>La idea:</strong> unir el método del primero con la escala del segundo. Si un modelo aprende de cientos de
        plantas, debería poder pronosticar una que nunca vio.
      </p>
    </Seccion>
  )
}

export function Glosario() {
  return (
    <Seccion id="glosario" tono="claro2" ceja="Antes de seguir" titulo="Diez términos que aparecen en toda la página">
      <dl className="glosario">
        {glosario.map((g) => (
          <div key={g.termino}>
            <dt>{g.termino}</dt>
            <dd>{g.def}</dd>
          </div>
        ))}
      </dl>
    </Seccion>
  )
}
