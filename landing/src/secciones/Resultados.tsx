import { Seccion } from '../componentes/Seccion'
import { datos } from '../data/datos'
import { Escalera } from '../graficos/Escalera'
import { Horizonte } from '../graficos/Horizonte'
import { Mensual } from '../graficos/Mensual'
import { Semana } from '../graficos/Semana'
import { pct } from '../lib/formato'
import { TablaDepartamentos, TablaRegiones, TablaTecho } from './Tablas'

function Escalas() {
  return (
    <div className="grafico">
      <h3>El error depende de la escala que se mire</h3>
      <p className="que-mirar">
        Las nubes no tapan todas las plantas a la vez, así que los errores se compensan al sumar. «24 horas» promedia
        también las horas de noche, cuando el error es cero: por eso da la mitad.
      </p>
      <div className="escalas">
        {datos.escalas.map((e) => (
          <div key={e.clave} className={`escala ${e.clave.startsWith('portafolio') ? 'portafolio' : ''}`}>
            <div className="valor">{pct(e.valor)}</div>
            <div className="que">{e.escala}</div>
            <div className="conv">{e.convencion}</div>
          </div>
        ))}
      </div>
    </div>
  )
}

const PREGUNTAS: Record<string, string> = {
  fisica: '¿Hace falta la física?',
  xgboost: '¿Hace falta el deep learning?',
  datos_sole: '¿Ayuda entrenar con las minigranjas?',
}
const RESPUESTAS: Record<string, string> = {
  fisica: `Con clima, con y sin techo físico. Sin física el error sube, y antes de recalibrar el rango acierta ${pct(datos.cobertura.sin_fisica * 100, 0)} de las veces frente a ${pct(datos.cobertura.con_fisica * 100, 0)}.`,
  xgboost: 'LSTM frente a XGBoost con las mismas variables: historia, física y clima.',
  datos_sole: 'El modelo final con y sin las minigranjas en el entrenamiento: no cambia. El modelo ya generaliza.',
}

function Controles() {
  return (
    <div className="bloque">
      <h3>Tres preguntas de control</h3>
      <div className="controles">
        {datos.controles.map((c) => (
          <article key={c.clave} className="tarjeta control">
            <p className="etiqueta">{PREGUNTAS[c.clave]}</p>
            <div className="par">
              <span className="gana">{pct(c.con)}<small>{c.etiquetaCon}</small></span>
              <span className="pierde">{pct(c.sin)}<small>{c.etiquetaSin}</small></span>
            </div>
            <p>{RESPUESTAS[c.clave]}</p>
          </article>
        ))}
      </div>
      <p className="nota">Error del día siguiente por hora de sol en las 29 minigranjas nunca vistas.</p>
    </div>
  )
}

export function Resultados() {
  const g = datos.resumenGaia
  return (
    <Seccion
      id="resultados"
      ceja="Resultados"
      titulo="13,8 % en plantas que nunca vio, frente a 15,7 % de un modelo entrenado con ellas"
      intro="Salvo que se diga otra cosa, los resultados son de las minigranjas de Solé que el modelo nunca vio, entre el 1 de septiembre y el 8 de noviembre de 2026. De las 32 con diseño PVsyst, 29 tienen también pronóstico del modelo de referencia, así que las comparaciones usan esas 29 para medir a todos en las mismas horas. En las 32, el error promedio por planta del modelo final es el mismo: 13,8 %."
    >
      <div className="como-leer">
        <div><strong>Más bajo es mejor</strong>Son errores: cuánto se equivocó el pronóstico, en promedio, frente a lo que generó la planta.</div>
        <div><strong>En % de la potencia</strong>13,8 % en una planta de 1 MW son unos 138 kWh por hora de sol. Así se comparan plantas de distinto tamaño.</div>
        <div><strong>«Solo sol» o «24 horas»</strong>Promediamos solo las horas de sol. Muchos artículos promedian las 24, incluida la noche, y su número sale la mitad.</div>
      </div>
      <Escalera />
      <Escalas />
      <div className="rejilla dos bloque">
        <Horizonte />
        <div className="grafico">
          <h3>El diseño basta para una planta nueva</h3>
          <p className="que-mirar">
            El techo calculado solo con el informe PVsyst da casi lo mismo que calibrarlo con datos de la planta. El que
            parece mejor (calibrado con entrenamiento) acierta el rango apenas el 59 % de las veces.
          </p>
          <TablaTecho />
        </div>
      </div>
      <Semana />
      <Controles />
      <div className="rejilla dos bloque">
        <div className="grafico">
          <h3>El resto del país: mejor que la climatología en todas las regiones</h3>
          <p className="que-mirar">Plantas de XM (sin las de Solé) en las mismas fechas de prueba. Error del día siguiente por hora de sol.</p>
          <TablaRegiones />
        </div>
        <div className="grafico">
          <h3>Las {g.plantas} plantas con medidores de Solé, por departamento</h3>
          <p className="que-mirar">
            Las 32 minigranjas con diseño PVsyst, que el modelo nunca vio, y 13 plantas más que también registran los medidores de Solé y que sí estuvieron entre las 239 del entrenamiento. Medianas por departamento. Bajo 10 %: {g.bajo10_24h} de {g.plantas} hora a
            hora (24 h) y {g.bajo10_semana} de {g.plantas} en la energía de la semana.
          </p>
          <TablaDepartamentos />
        </div>
      </div>
    </Seccion>
  )
}

export function SeccionMensual() {
  return (
    <Seccion
      id="mes"
      tono="claro2"
      ceja="Paso 11 · La energía del mes"
      titulo="5,6 % por planta y 2,3 % para el portafolio"
      intro="Un segundo modelo, XGBoost de cuantiles, pronostica cuánta energía dará cada planta en el mes. Se validó mes a mes, reentrenando cada vez solo con el pasado."
    >
      <Mensual />
    </Seccion>
  )
}
