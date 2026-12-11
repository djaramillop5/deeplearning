/** Datos generales del proyecto. */
export const titulo = 'Un pronóstico para todas las plantas'
export const curso = 'Deep Learning · Universidad Nacional de Colombia · 2026-2'
export const grupo = 'Grupo 14'
export const integrantes: string[] = [
  'Maria del Pilar Mira',
  'Brahian Serna',
  'Daniel Jaramillo',
  'Mariana Osorio Mejía',
  'Cristian Josue Espinal Maya',
]

export const glosario: { termino: string; def: string }[] = [
  { termino: 'XM', def: 'La empresa que opera el mercado eléctrico de Colombia. Publica, gratis, la energía que entrega cada planta cada hora.' },
  { termino: 'Solé', def: 'Empresa que opera minigranjas solares en Colombia. Sus medidores registran la energía de cada una de sus plantas.' },
  { termino: 'Minigranja', def: 'Planta solar pequeña, de cerca de 1 MW. Aquí se usan las 32 minigranjas de Solé que tienen su informe de diseño PVsyst.' },
  { termino: 'PVsyst', def: 'El programa con el que se diseña una planta solar. Su informe dice cuánta potencia tiene y cuánto debería generar.' },
  { termino: 'kWp y kWac', def: 'La potencia de los paneles y la potencia máxima que el inversor entrega a la red. Los errores se miden en % de kWac.' },
  { termino: 'P10 · P50 · P90', def: 'La energía más probable (P50) y un rango: la realidad debería quedar debajo de P10 o encima de P90 solo 10 % de las veces cada uno.' },
  { termino: 'Techo de cielo despejado', def: 'Lo máximo que daría la planta en una hora sin una sola nube. Se calcula con física.' },
  { termino: 'k', def: 'Qué fracción del techo se alcanza. Con cielo despejado k ≈ 1; muy nublado, cerca de 0.' },
  { termino: 'Planta nunca vista', def: 'Una planta que el modelo no usó para aprender. Así se simula una planta nueva.' },
  { termino: 'Persistencia y climatología', def: 'Pronósticos simples para comparar: repetir lo de ayer, o el promedio histórico de esa hora.' },
]

export const conclusiones: { titulo: string; texto: string }[] = [
  { titulo: 'Un modelo para todas las plantas', texto: 'Pronostica las minigranjas nunca vistas mejor que un modelo de referencia entrenado con ellas: 13,8 % frente a 15,7 %. Agregar los datos de Solé al entrenamiento no lo mejora.' },
  { titulo: 'El diseño basta para una planta nueva', texto: 'El techo calculado con el informe PVsyst da casi lo mismo que calibrarlo con datos: 14,6 % frente a 14,4 %.' },
  { titulo: 'Cada pieza aporta donde debe', texto: 'El clima ayuda sobre todo al día siguiente; el satélite y las vecinas, dentro del día; todo junto da lo mejor.' },
  { titulo: 'La física hace falta', texto: 'Sin el techo físico el error sube de 14,5 % a 14,8 % y antes de recalibrar el rango acierta menos (69 % frente a 75 %).' },
  { titulo: 'El deep learning también', texto: 'Con las mismas variables, la LSTM gana a XGBoost: 14,5 % frente a 15,0 %.' },
  { titulo: 'La escala lo cambia todo', texto: '13,8 % por planta y hora; 3,5 % para el portafolio por hora (convención de 24 h); 5,6 % para la energía del mes.' },
]

export const limites: string[] = [
  'Una sola temporada de prueba: unos 70 días de lluvias, con El Niño fuerte.',
  'El pronóstico de la víspera llega en celdas de ~28 km: no ve nubes pequeñas.',
  'Las vecinas suponen telemetría en tiempo real. Solé la tiene; para el resto del país es un supuesto.',
  'Las fallas no se pronostican: XM publica las paradas totales como días sin datos.',
  'El satélite entra como fracciones nubladas, no como imagen completa.',
]

export const futuro: string[] = [
  'Imágenes de satélite completas en una red convolucional.',
  'Telemetría en tiempo real de los medidores de Solé para las vecinas.',
  'Usar el P50 como energía esperada para detectar fallas.',
  'Pronóstico estacional de ECMWF para el pronóstico mensual.',
  'Probar en una segunda temporada: la seca, de diciembre a marzo.',
]

export const controlesEvaluacion: { riesgo: string; control: string }[] = [
  { riesgo: 'Ver el futuro en el techo', control: 'El techo se ajusta solo con datos de aprendizaje; en las minigranjas, solo con el diseño.' },
  { riesgo: 'Ver el clima que realmente hizo', control: 'Solo se usa el pronóstico emitido la víspera.' },
  { riesgo: 'Ver nubes posteriores a la emisión', control: 'Satélite y vecinas, solo hasta la hora en que se emite el pronóstico.' },
  { riesgo: 'Conocer las plantas de prueba', control: 'Las 32 minigranjas de Solé con diseño PVsyst no se usan para aprender.' },
  { riesgo: 'Ajustar mirando la prueba', control: 'Las decisiones se toman con julio y agosto, nunca con la prueba.' },
  { riesgo: 'Comparar en horas distintas', control: 'Todos los modelos se evalúan exactamente en las mismas horas.' },
]

export const fuentes: string[] = [
  'XM · generación horaria y registro de plantas (PARATEC)',
  'Open-Meteo · pronósticos ECMWF y GFS emitidos la víspera',
  'NOAA · satélites GOES-16 y GOES-19 (máscara de nubes)',
  'Informes PVsyst de 32 minigranjas de Solé',
  'Natural Earth · límites de departamentos',
  'pvlib · cálculo del techo de cielo despejado',
]
