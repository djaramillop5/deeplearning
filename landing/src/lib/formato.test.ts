import { describe, expect, it } from 'vitest'
import { num, pct } from './formato'

describe('formato', () => {
  it('pct usa coma decimal y espacio antes de %', () => {
    expect(pct(13.8)).toBe('13,8 %')
    expect(pct(3.545)).toBe('3,5 %')
    expect(pct(77, 0)).toBe('77 %')
  })
  it('pct marca los valores faltantes', () => {
    expect(pct(null)).toBe('—')
    expect(pct(undefined)).toBe('—')
    expect(pct(NaN)).toBe('—')
  })
  it('num agrupa miles con punto', () => {
    expect(num(62404, 0)).toBe('62.404')
    expect(num(14.55)).toBe('14,6')
  })
})
