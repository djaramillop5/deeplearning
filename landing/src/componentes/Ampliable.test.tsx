import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Ampliable } from './Ampliable'

describe('Ampliable', () => {
  it('abre un diálogo modal, bloquea el scroll y al cerrar con Escape devuelve el foco', () => {
    render(<Ampliable src="/x.png" alt="Mapa" />)
    const boton = screen.getByRole('button', { name: /Ampliar: Mapa/ })
    boton.focus()
    fireEvent.click(boton)
    const dialogo = screen.getByRole('dialog')
    expect(dialogo).toHaveAttribute('aria-modal', 'true')
    expect(document.body.style.overflow).toBe('hidden')
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(document.body.style.overflow).toBe('')
    expect(document.activeElement).toBe(boton)
  })
})
