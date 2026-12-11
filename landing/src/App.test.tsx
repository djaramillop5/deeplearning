import { render, screen, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import App from './App'
import { TERMINOS_FIJOS, encontrarProhibidos } from '../scripts/anonimato'

beforeAll(() => {
  // jsdom no trae ResizeObserver ni IntersectionObserver (los usan Recharts y las animaciones).
  class Nada {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver ??= Nada as unknown as typeof ResizeObserver
  globalThis.IntersectionObserver ??= Nada as unknown as typeof IntersectionObserver
})

describe('App', () => {
  it('cuenta la idea central en la portada', () => {
    render(<App />)
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Un pronóstico para todas las plantas')
    const portada = document.getElementById('inicio')!
    expect(within(portada).getAllByText(/13,8 %/).length).toBeGreaterThan(0)
    expect(within(portada).getAllByText(/15,7 %/).length).toBeGreaterThan(0)
  })

  it('muestra los once pasos', () => {
    render(<App />)
    const pasos = document.getElementById('pasos')!
    expect(within(pasos).getAllByRole('listitem', { name: /^Paso \d+/ })).toHaveLength(11)
  })

  it('presenta el 15,7 % como modelo de referencia', () => {
    render(<App />)
    expect(screen.getAllByText(/modelo de referencia/i).length).toBeGreaterThan(0)
    expect(screen.queryAllByText(/modelo anterior/i)).toHaveLength(0)
  })

  it('no nombra plataformas internas ni minigranjas', () => {
    const { container } = render(<App />)
    // Lista local de nombres y códigos reales, fuera del repositorio (la escribe scripts/exportar_datos.py).
    const lista = resolve(__dirname, '../../../anonimato/terminos_prohibidos.txt')
    const terminos = [...TERMINOS_FIJOS, ...(existsSync(lista) ? readFileSync(lista, 'utf8').split(/\r?\n/).filter(Boolean) : [])]
    expect(encontrarProhibidos(container.textContent ?? '', terminos)).toEqual([])
  })
})
