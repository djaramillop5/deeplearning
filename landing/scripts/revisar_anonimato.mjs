// Revisa que nada en el repositorio identifique una minigranja de Solé.
//  - Nombres y códigos reales (lista local fuera del repo: ../anonimato/terminos_prohibidos.txt):
//    se buscan en TODO el repositorio (código, documentos, datos, imágenes SVG y el build).
//  - Términos fijos de sistemas internos (TERMINOS_FIJOS): se buscan en lo que ve el público
//    (dist/, src/ y public/), salvo en las pruebas.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs'
import { extname, join, relative, resolve } from 'node:path'
import { TERMINOS_FIJOS, encontrarProhibidos } from './anonimato.ts'

const raiz = resolve(import.meta.dirname, '..')
const lista = resolve(raiz, '..', '..', 'anonimato', 'terminos_prohibidos.txt')
let reales = []
if (existsSync(lista)) {
  reales = readFileSync(lista, 'utf8').split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
} else {
  console.warn(`Aviso: no existe ${lista}; solo se revisan los términos fijos.`)
}

const TEXTO = new Set(['.html', '.js', '.mjs', '.css', '.json', '.ts', '.tsx', '.svg', '.txt', '.md', '.py', '.map', '.yml', '.yaml'])
const OMITIR = new Set(['node_modules', '.git', '.vercel'])
function archivos(dir) {
  if (!existsSync(dir)) return []
  return readdirSync(dir).flatMap((n) => {
    if (OMITIR.has(n)) return []
    const p = join(dir, n)
    if (statSync(p).isDirectory()) return archivos(p)
    return TEXTO.has(extname(n)) && n !== 'package-lock.json' ? [p] : []
  })
}

const publico = (rel) => /^(dist|src|public)[\\/]/.test(rel) && !/\.test\.tsx?$/.test(rel)
let fallas = 0
for (const f of archivos(raiz)) {
  const rel = relative(raiz, f)
  const terminos = publico(rel) ? [...TERMINOS_FIJOS, ...reales] : reales
  const hallados = encontrarProhibidos(readFileSync(f, 'utf8'), terminos)
  if (hallados.length) {
    fallas++
    // No se imprimen los términos: la lista es privada.
    console.error(`${rel}: ${hallados.length} término(s) prohibido(s)`)
  }
}
if (fallas) {
  console.error(`\nRevisión de anonimato: ${fallas} archivo(s) con términos prohibidos.`)
  process.exit(1)
}
console.log(`Revisión de anonimato: sin términos prohibidos (${reales.length} nombres y códigos, ${TERMINOS_FIJOS.length} fijos).`)
