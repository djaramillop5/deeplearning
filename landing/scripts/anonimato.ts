/** Términos que nunca deben verse en la página publicada (sistemas internos). */
export const TERMINOS_FIJOS = ['GAIA']

function escapar(s: string): string {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

/** Términos que aparecen en el texto como palabra o frase completa (sin importar mayúsculas). */
export function encontrarProhibidos(texto: string, terminos: string[]): string[] {
  return terminos.filter((t) => {
    const frase = escapar(t.trim()).replace(/\s+/g, '\\s+')
    return frase.length > 0 && new RegExp(`(?<![\\p{L}\\p{N}])${frase}(?![\\p{L}\\p{N}])`, 'iu').test(texto)
  })
}
