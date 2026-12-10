/** Formato de números en español de Colombia: coma decimal, punto de miles. */
export function num(v: number, dec = 1): string {
  return new Intl.NumberFormat('es-CO', {
    minimumFractionDigits: dec,
    maximumFractionDigits: dec,
    useGrouping: true,
  }).format(v)
}

/** Porcentaje con espacio antes de %, o «—» si falta el valor. */
export function pct(v: number | null | undefined, dec = 1): string {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return `${num(v, dec)} %`
}
