export interface Paso {
  n: number
  ceja: string
  titulo: string
  habia: string
  hicimos: string
  obtuvimos: string
  nota?: string
  cifra?: { valor: string; texto: string }
}

/** Los 11 pasos, de la guía del equipo. Sin nombres de minigranjas ni de sistemas internos. */
export const pasos: Paso[] = [
  {
    n: 1, ceja: 'Verificar los datos', titulo: 'Los datos públicos de XM son los mismos que miden las plantas',
    habia: 'Dos fuentes de la misma energía: XM, pública, con todas las plantas del país; y los medidores de Solé, privados, solo con sus minigranjas. Si no coincidían, no se podían mezclar.',
    hicimos: 'Cruzamos los puntos de medida de Solé con los códigos de XM y comparamos, en 29 minigranjas, la energía hora a hora en las dos fuentes. La consulta fue solo de lectura.',
    obtuvimos: 'Correlación de 1,000 y la misma energía. Podemos usar XM para todo el país con la confianza de que es lo que se mide en la planta.',
    nota: 'En XM la hora h es la energía entre h y h+1, en kWh; las horas en cero no se publican.',
    cifra: { valor: '1,000', texto: 'correlación horaria' },
  },
  {
    n: 2, ceja: 'Corregir errores', titulo: 'Tres problemas que encontramos y cómo los resolvimos',
    habia: 'Si cada planta se calibra con toda su historia, incluidas las fechas de prueba, el error se ve mejor de lo que es: como estudiar con el examen resuelto. Además, una minigranja figuraba en XM con 50 MW, y dos de estructura fija se trataban como si tuvieran seguidor.',
    hicimos: 'Calibrar solo con datos anteriores a la prueba (en las minigranjas, solo con el diseño). Usar la potencia del diseño PVsyst para la minigranja mal registrada. Calcular como fijas, inclinadas 8,9°, las dos que no tienen seguidor.',
    obtuvimos: 'Errores que miden lo que pasaría de verdad, sin ventaja escondida, y techos que ya no exageran la mañana ni la tarde.',
    cifra: { valor: '3', texto: 'errores corregidos' },
  },
  {
    n: 3, ceja: 'Reunir más datos', titulo: '271 plantas de todo el país y el diseño real de 32 minigranjas',
    habia: 'Un solo modelo para todo el país necesita muchas plantas para aprender. Y de las minigranjas solo teníamos su historia de generación, no su diseño.',
    hicimos: 'Descargamos la generación horaria de las 271 plantas solares de XM, de 2024 a 2026, con su ubicación y potencia. De 32 informes PVsyst sacamos la potencia, si tiene seguidor o es fija y la energía esperada.',
    obtuvimos: '4,6 millones de horas para entrenar, y el diseño de 32 minigranjas para pronosticarlas como si fueran nuevas, sin usar su historia.',
    nota: 'De PVsyst usamos E_Grid (la energía que llega a la red, la que mide XM) de la simulación del año 1.',
    cifra: { valor: '4,6 M', texto: 'horas de datos' },
  },
  {
    n: 4, ceja: 'El techo físico', titulo: 'Lo máximo que puede generar cada planta en cada hora',
    habia: 'Una red que aprende todo de cero tendría que descubrir sola la posición del sol y el tamaño de cada planta. Con plantas nuevas, eso no se puede.',
    hicimos: 'Con pvlib calculamos, para cada hora, la radiación sin nubes sobre los paneles, según el seguidor o la estructura fija, limitada por la potencia del inversor.',
    obtuvimos: 'El techo de cada planta, cada hora. La red solo aprende k, cuánto lo bajan las nubes, y la energía es techo × k.',
    nota: 'En las minigranjas el techo sale del diseño multiplicado por 1,076, un factor estimado dejando una planta fuera cada vez.',
    cifra: { valor: 'techo × k', texto: 'energía de cada hora' },
  },
  {
    n: 5, ceja: 'La red base', titulo: 'Una LSTM con física, entrenada con 239 plantas de todo el país',
    habia: 'Un modelo de referencia entrenado con la historia de las 29 minigranjas llega a 15,7 % de error, pero porque conoce cada planta.',
    hicimos: 'Una LSTM, una red que lee secuencias: mira las últimas 48 horas de la planta y escribe k para las 24 siguientes. Da P10, P50 y P90, que nunca se cruzan.',
    obtuvimos: '15,7 % en minigranjas que nunca vio: igual que el modelo de referencia, que sí las conocía. La misma red sin física da 16,8 %.',
    nota: 'El rango se aprende con la pérdida pinball, que castiga distinto quedarse corto que pasarse.',
    cifra: { valor: '15,7 %', texto: 'sin conocer la planta' },
  },
  {
    n: 6, ceja: 'El clima', titulo: 'El pronóstico del clima que existía la víspera',
    habia: 'La red base solo ve el pasado de la planta. No sabe si mañana viene un día nublado.',
    hicimos: 'De Open-Meteo tomamos el pronóstico emitido el día anterior: radiación, nubosidad, temperatura, humedad y lluvia de cada hora, en celdas de ~28 km.',
    obtuvimos: 'De 15,7 % a 14,5 % en el día siguiente y de 14,4 % a 13,6 % dentro del día. Fue la pieza que más ayudó.',
    nota: 'Usar el clima que de verdad hizo daría un error irrealmente bajo: mañana solo se conoce el pronóstico.',
    cifra: { valor: '−1,2', texto: 'puntos de error' },
  },
  {
    n: 7, ceja: 'El satélite', titulo: 'Dónde hay nubes en este momento, vistas desde el espacio',
    habia: 'El pronóstico de la víspera dice cómo será el día en una zona de ~28 km. No dice dónde está la nube ahora ni hacia dónde va.',
    hicimos: 'De los satélites GOES-16 y GOES-19 tomamos el mapa de nubes de cada hora de luz, unas 13.000 imágenes, y calculamos qué fracción del cielo está nublada a 5, 15 y 40 km de cada planta.',
    obtuvimos: 'Día siguiente: de 14,5 % a 14,3 %. Dentro del día: de 13,6 % a 13,5 %. Ayuda más en las próximas horas, como era de esperar.',
    nota: 'Solo se usan imágenes anteriores a la hora de emisión del pronóstico.',
    cifra: { valor: '13.000', texto: 'imágenes de satélite' },
  },
  {
    n: 8, ceja: 'Las plantas vecinas', titulo: 'Cada planta mira a sus vecinas y a dos modelos del clima',
    habia: 'Cada planta se pronosticaba sola, aunque a pocos kilómetros otra ya estuviera viendo la nube que viene.',
    hicimos: 'Una red de grafos: cada planta se conecta con sus 8 vecinas a menos de 150 km y aprende cuánto creerle a cada una. Además separamos los pronósticos europeo (ECMWF) y estadounidense (GFS) y medimos cuánto difieren.',
    obtuvimos: 'Dentro del día, de 13,5 % a 13,2 %. Con los dos modelos del clima llegamos al modelo final: 13,8 % el día siguiente y 12,9 % dentro del día.',
    nota: 'Supone que la generación de las vecinas hasta la hora de emisión está disponible.',
    cifra: { valor: '8', texto: 'vecinas por planta' },
  },
  {
    n: 9, ceja: 'Evaluar sin trampa', titulo: 'Fechas futuras y plantas que el modelo nunca vio',
    habia: 'Un error medido con fechas o plantas que el modelo ya vio se ve mejor de lo que es.',
    hicimos: 'Aprender con 2024 a junio de 2026; ajustar con julio y agosto; probar del 1 de septiembre al 8 de noviembre de 2026. Las minigranjas con diseño PVsyst quedan fuera del aprendizaje.',
    obtuvimos: 'Un error que es el que tendría una planta nueva en operación. Día siguiente: a medianoche, las 24 horas. Dentro del día: cada hora de 6 a 15, las siguientes 1 a 6 horas.',
    nota: 'En una planta de 1 MW, 13,8 % son unos 138 kWh por hora de sol.',
    cifra: { valor: '32', texto: 'minigranjas fuera del aprendizaje' },
  },
  {
    n: 10, ceja: 'Calibrar el rango', titulo: 'Que el rango P10–P90 acierte el 80 % de las veces',
    habia: 'El rango del modelo contenía la energía real el 74 % de las horas: un poco angosto, demasiado confiado.',
    hicimos: 'Recalibración conforme adaptativa: con los errores de los últimos 30 días se ensancha o se angosta el rango. El P50 no cambia.',
    obtuvimos: 'El rango acierta el 79 % de las veces en las minigranjas nunca vistas. La física también ayuda aquí: antes de recalibrar, la red con clima pero sin física acertaba el 69 %, y con física el 75 %.',
    cifra: { valor: '74 → 79 %', texto: 'cobertura del rango' },
  },
  {
    n: 11, ceja: 'La energía del mes', titulo: 'Un segundo modelo para la energía de cada planta en el mes',
    habia: 'La referencia del mes es el P50 del diseño PVsyst, que no sabe si el año viene lluvioso o seco: 9,3 % de error.',
    hicimos: 'XGBoost de cuantiles, porque solo hay unos 5.400 meses-planta: pocos para una red. Usa la historia de la planta, el clima de su región, su diseño y el índice de El Niño.',
    obtuvimos: '5,6 % de error por planta y 2,3 % para el portafolio, pronosticando al empezar el mes. Una planta nueva, solo con su diseño: 6,8 %.',
    nota: 'Validado mes a mes de julio de 2025 a noviembre de 2026; cada mes se reentrena solo con el pasado.',
    cifra: { valor: '5,6 %', texto: 'error del mes' },
  },
]
