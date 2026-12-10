import { useEffect, useState } from 'react'

/** true cuando la pantalla mide menos de `ancho` px (celular). */
export function useAngosto(ancho = 600): boolean {
  const consulta = `(max-width: ${ancho - 1}px)`
  const [angosto, setAngosto] = useState(() => typeof window !== 'undefined' && !!window.matchMedia?.(consulta).matches)
  useEffect(() => {
    const m = window.matchMedia?.(consulta)
    if (!m) return
    const cambio = () => setAngosto(m.matches)
    m.addEventListener('change', cambio)
    return () => m.removeEventListener('change', cambio)
  }, [consulta])
  return angosto
}
