import { useEffect, useState } from 'react'

/** Imagen que se abre a pantalla completa con un clic; Escape o clic la cierran. */
export function Ampliable({ src, alt }: { src: string; alt: string }) {
  const [abierta, setAbierta] = useState(false)
  useEffect(() => {
    if (!abierta) return
    const cerrar = (e: KeyboardEvent) => e.key === 'Escape' && setAbierta(false)
    window.addEventListener('keydown', cerrar)
    return () => window.removeEventListener('keydown', cerrar)
  }, [abierta])
  return (
    <>
      <button type="button" className="ampliable" onClick={() => setAbierta(true)} aria-label={`Ampliar: ${alt}`}>
        <img src={src} alt={alt} loading="lazy" />
      </button>
      {abierta && (
        <button type="button" className="visor" onClick={() => setAbierta(false)} aria-label="Cerrar imagen ampliada" autoFocus>
          <img src={src} alt={alt} />
        </button>
      )}
    </>
  )
}
