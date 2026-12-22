import L from 'leaflet'
import { CircleMarker, Marker, Polyline, Popup } from 'react-leaflet'
import { Badge } from '@/components/ui/badge'
import { ICON, LABEL, STATE_LABEL } from '@/lib/catalog'

/** Un dato de /community/map (lugar, peligro, tramo o nota). */
export type Item = {
  kind: 'lugar' | 'peligro' | 'tramo' | 'nota'
  id: number
  category: string
  name?: string
  note?: string
  lat?: number
  lon?: number
  coords?: [number, number][]
  confidence?: number
  reports?: number
  confirmations?: number
  state?: string | null
  attrs?: Record<string, unknown>
  author: string | null
  last_report: string
}

const icon = (cat: string) => L.divIcon({ html: `<span style="font-size:22px">${ICON[cat] ?? '📍'}</span>`, className: '', iconSize: [24, 24], iconAnchor: [12, 12] })
const date = (s: string) => new Date(s).toLocaleDateString('es-AR')

export default function CommunityItem({ i }: { i: Item }) {
  return i.kind === 'tramo' ? (
    <Polyline positions={i.coords!} pathOptions={{
      color: i.category === 'ripio' ? '#a16207' : i.category === 'sin_senal' ? '#7c3aed' : '#dc2626',
      weight: 6,
      opacity: 0.85,
      dashArray: i.category === 'sin_senal' ? '8 6' : undefined,
    }}>
      <Popup><Info i={i} /></Popup>
    </Polyline>
  ) : i.kind === 'nota' ? (
    <CircleMarker center={[i.lat!, i.lon!]} radius={6} pathOptions={{ color: '#2563eb' }}>
      <Popup><Info i={i} /></Popup>
    </CircleMarker>
  ) : (
    <Marker position={[i.lat!, i.lon!]} icon={icon(i.category)}>
      <Popup><Info i={i} /></Popup>
    </Marker>
  )
}

function Info({ i }: { i: Item }) {
  return (
    <div className="grid gap-1 text-sm">
      <strong>{ICON[i.category]} {i.name ?? LABEL[i.category] ?? i.category}</strong>
      {i.state && <Badge variant="destructive">{STATE_LABEL[i.state] ?? i.state}</Badge>}
      {i.note && <span>“{i.note}”</span>}
      {i.attrs && Object.entries(i.attrs).map(([k, v]) => <span key={k}>{k}: {String(v)}</span>)}
      {i.confidence !== undefined && <span>Confianza: {Math.round(i.confidence * 100)}% · {i.reports} reporte(s)</span>}
      {i.confirmations !== undefined && <span>Confirmaciones: {i.confirmations}</span>}
      <span className="text-muted-foreground">{i.author ?? 'anónimo'} · {date(i.last_report)}</span>
    </div>
  )
}
