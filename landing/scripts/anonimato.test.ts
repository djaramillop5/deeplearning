import { describe, expect, it } from 'vitest'
import { encontrarProhibidos } from './anonimato'

describe('encontrarProhibidos', () => {
  it('detecta palabras completas', () => {
    expect(encontrarProhibidos('datos de GAIA', ['GAIA'])).toEqual(['GAIA'])
    expect(encontrarProhibidos('GAIANO', ['GAIA'])).toEqual([])
  })
  it('no confunde nombres públicos que contienen el término', () => {
    expect(encontrarProhibidos('LOS GIRASOLES y SOLEDAD', ['SOLE'])).toEqual([])
  })
  it('detecta frases de varias palabras sin importar mayúsculas', () => {
    expect(encontrarProhibidos('la planta piedra azul queda', ['Piedra Azul'])).toEqual(['Piedra Azul'])
  })
  it('detecta códigos y respeta tildes como letras', () => {
    expect(encontrarProhibidos('"id":"ZQ9X"', ['ZQ9X'])).toEqual(['ZQ9X'])
    expect(encontrarProhibidos('Sucrense', ['Sucre'])).toEqual([])
    expect(encontrarProhibidos('Sucreé', ['Sucre'])).toEqual([])
  })
})
