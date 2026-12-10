import { render, screen, within } from '@testing-library/react'
import { beforeAll, describe, expect, it } from 'vitest'
import { Escalera } from './Escalera'
import { TablaDepartamentos, TablaRegiones } from '../secciones/Tablas'
import { Mensual } from './Mensual'
import { TooltipPct } from './Tooltip'

beforeAll(() => {
  class Nada { observe() {} unobserve() {} disconnect() {} }
  globalThis.ResizeObserver ??= Nada as unknown as typeof ResizeObserver
})

describe('tablas', () => {
  it('departamentos: 10 filas y Cesar con 13,9 %', () => {
    render(<TablaDepartamentos />)
    const filas = screen.getAllByRole('row').slice(1)
    expect(filas).toHaveLength(10)
    const cesar = filas.find((f) => f.textContent?.includes('Cesar'))!
    expect(within(cesar).getByText('13,9 %')).toBeInTheDocument()
  })
  it('regiones: Todas con 238 plantas', () => {
    render(<TablaRegiones />)
    const todas = screen.getAllByRole('row').find((f) => f.textContent?.startsWith('Todas'))!
    expect(todas).toHaveTextContent('238')
    expect(todas).toHaveTextContent('11,7 %')
  })
})

describe('escalera', () => {
  it('nombra los 8 modelos en la tabla accesible', () => {
    render(<Escalera />)
    const tabla = screen.getByRole('table', { name: /escalera/i })
    expect(within(tabla).getAllByRole('row')).toHaveLength(9)
    expect(tabla).toHaveTextContent('Modelo final')
    expect(tabla).toHaveTextContent('13,8 %')
  })
})

describe('escalera con datos incompletos', () => {
  it('omite la barra sin valor y no muestra NaN', () => {
    const filas = [
      { modelo: 'Modelo final', dia: 13.8, intradia: null },
      { modelo: 'Persistencia', dia: Number.NaN, intradia: 21.4 },
    ]
    const { container } = render(<Escalera filas={filas} />)
    expect(container.textContent).not.toContain('NaN')
    expect(screen.getByRole('table', { name: /escalera/i })).toHaveTextContent('—')
  })
})

describe('mensual', () => {
  it('muestra «—» y no NaN cuando no hay valor de portafolio', () => {
    render(<Mensual />)
    const tabla = screen.getByRole('table', { name: /mes/i })
    expect(tabla.textContent).not.toContain('NaN')
    expect(within(tabla).getAllByText('—').length).toBe(2)
  })
})

describe('tooltip', () => {
  it('formatea valores y omite los vacíos', () => {
    render(
      <TooltipPct
        active
        label="Modelo final"
        payload={[
          { name: 'Día siguiente', value: 13.81, color: '#1F6FD1' },
          { name: '1–6 h', value: null, color: '#999' },
        ]}
      />,
    )
    expect(screen.getByText('13,8 %')).toBeInTheDocument()
    expect(screen.queryByText(/NaN/)).toBeNull()
    expect(screen.queryByText('1–6 h')).toBeNull()
  })
})
