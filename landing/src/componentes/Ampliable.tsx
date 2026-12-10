import { useEffect, useRef, useState } from 'react'

/** Imagen que se abre a pantalla completa con un clic; Escape o clic la cierran y el foco vuelve a la miniatura. */
export function Ampliable({ src, alt }: { src: string; alt: string }) {
  const [abierta, setAbierta] = useState(false)
  const disparador = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!abierta) return
    const cerrar = (e: KeyboardEvent) => e.key === 'Escape' && setAbierta(false)
    window.addEventListener('keydown', cerrar)
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', cerrar)
      document.body.style.overflow = ''
      disparador.current?.focus()
    }
  }, [abierta])

  return (
    <>
      <button ref={disparador} type="button" className="ampliable" onClick={() => setAbierta(true)} aria-label={`Ampliar: ${alt}`}>
        <img src={src} alt={alt} loading="lazy" />
      </button>
      {abierta && (
        <div className="visor" role="dialog" aria-modal="true" aria-label={alt} onClick={() => setAbierta(false)}>
          <button type="button" className="visor-cerrar" onClick={() => setAbierta(false)} autoFocus>
            Cerrar ✕
          </button>
          <img src={src} alt={alt} />
        </div>
      )}
    </>
  )
}
