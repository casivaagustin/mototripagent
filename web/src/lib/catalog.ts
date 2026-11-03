/** Catálogo de F-10 (mismas claves que app/community.py). */
export type Cat = { key: string; label: string; icon: string; kind: 'lugar' | 'peligro' | 'tramo' | 'nota' }

export const CATALOG: Cat[] = [
  { key: 'nafta', label: 'Estación', icon: '⛽', kind: 'lugar' },
  { key: 'hotel', label: 'Hotel / hostel', icon: '🏨', kind: 'lugar' },
  { key: 'camping', label: 'Camping', icon: '⛺', kind: 'lugar' },
  { key: 'parada_motera', label: 'Parada motera', icon: '🏍️', kind: 'lugar' },
  { key: 'comida', label: 'Comida', icon: '🍽️', kind: 'lugar' },
  { key: 'gomeria', label: 'Gomería', icon: '🔧', kind: 'lugar' },
  { key: 'turistico', label: 'Mirador', icon: '📸', kind: 'lugar' },
  { key: 'radar', label: 'Radar', icon: '📷', kind: 'lugar' },
  { key: 'lomo', label: 'Lomo de burro', icon: '〰️', kind: 'lugar' },
  { key: 'bache', label: 'Bache', icon: '🕳️', kind: 'peligro' },
  { key: 'control', label: 'Control', icon: '🚓', kind: 'peligro' },
  { key: 'peligro', label: 'Peligro', icon: '⚠️', kind: 'peligro' },
  { key: 'ripio', label: 'Ripio', icon: '🪨', kind: 'tramo' },
  { key: 'obra', label: 'Obra / desvío', icon: '🚧', kind: 'tramo' },
  { key: 'peligroso', label: 'Tramo peligroso', icon: '🌬️', kind: 'tramo' },
  { key: 'nota', label: 'Nota', icon: '📝', kind: 'nota' },
]

export const ICON: Record<string, string> = Object.fromEntries([
  ...CATALOG.map((c) => [c.key, c.icon]),
  ['radar_fijo', '📷'],
  ['radar_movil', '📷'],
])
export const LABEL: Record<string, string> = Object.fromEntries([
  ...CATALOG.map((c) => [c.key, c.label]),
  ['radar_fijo', 'Radar fijo'],
  ['radar_movil', 'Radar móvil'],
])
export const STATE_LABEL: Record<string, string> = {
  sin_nafta: 'Sin nafta',
  solo_super: 'Solo súper',
  sin_super: 'Sin súper',
  solo_diesel: 'Solo diésel',
  cerrado: 'Cerrado',
  cerrado_noche: 'Cerrado de noche',
  abierto: 'Abierto',
}
