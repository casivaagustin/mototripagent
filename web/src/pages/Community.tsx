import { useQuery } from '@tanstack/react-query'
import L from 'leaflet'
import { useEffect, useState } from 'react'
import { Maximize2, Minimize2 } from 'lucide-react'
import { CircleMarker, LayersControl, MapContainer, Marker, Polyline, Popup, TileLayer, useMapEvents } from 'react-leaflet'
import { Badge } from '@/components/ui/badge'
import { api } from '@/lib/api'
import { CATALOG, ICON, LABEL, STATE_LABEL } from '@/lib/catalog'

type Item = {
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
const FILTERS = [...CATALOG.filter((c) => c.key !== 'radar'), { key: 'sin_senal', label: 'Sin señal', icon: '📵' }, { key: 'radar_fijo', label: 'Radar fijo', icon: '📷' }, { key: 'radar_movil', label: 'Radar móvil', icon: '📷' }]

function Bounds({ onChange }: { onChange: (bbox: string) => void }) {
  const map = useMapEvents({ moveend: () => onChange(map.getBounds().toBBoxString()) })
  return null
}

export default function Community() {
  const [bbox, setBbox] = useState('-73.5,-52,-63,-44') // Patagonia
  const [off, setOff] = useState<Set<string>>(new Set())
  const [isFullscreen, setIsFullscreen] = useState(false)
  const items = useQuery({
    queryKey: ['community', bbox],
    queryFn: () => api.get<Item[]>(`/community/map?bbox=${bbox}`),
    retry: false,
  })
  const shown = (items.data ?? []).filter((i) => !off.has(i.category))
  const toggle = (k: string) => setOff((s) => { const n = new Set(s); n.has(k) ? n.delete(k) : n.add(k); return n })
  const allOff = FILTERS.every(({ key }) => off.has(key))
  useEffect(() => {
    if (!isFullscreen) return
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setIsFullscreen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [isFullscreen])

  return (
    <main className="grid gap-3 p-4">
      <h1 className="text-xl font-semibold">Mapa de la comunidad</h1>
      <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Filtrar categorías">
        <button type="button" onClick={() => setOff(allOff ? new Set() : new Set(FILTERS.map(({ key }) => key)))}
          className="rounded-full border bg-secondary px-2.5 py-1 text-sm font-medium hover:bg-accent">
          {allOff ? 'Poner todos' : 'Quitar todos'}
        </button>
        {FILTERS.map((c) => (
          <button key={c.key} type="button" onClick={() => toggle(c.key)} aria-pressed={!off.has(c.key)}
            className={`rounded-full border px-2 py-0.5 text-sm ${off.has(c.key) ? 'opacity-40' : ''}`}>
            {c.icon} {c.label}
          </button>
        ))}
      </div>
      {items.isError && <p role="alert" className="text-sm text-destructive">Acercate más al mapa: el área es muy grande.</p>}
      <div className={isFullscreen ? 'fixed inset-0 z-[2000] bg-background p-2' : 'relative h-[70svh]'}>
      <MapContainer className="h-full w-full rounded-lg border" center={[-48, -68]} zoom={5} scrollWheelZoom>
        <LayersControl position="topright">
          <LayersControl.BaseLayer checked name="Rutas">
            <TileLayer attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
          </LayersControl.BaseLayer>
          <LayersControl.BaseLayer name="Satélite">
            <TileLayer attribution="Tiles &copy; Esri" url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}" maxZoom={19} />
          </LayersControl.BaseLayer>
          <LayersControl.Overlay checked name="Nombres de rutas">
            <TileLayer attribution="Labels &copy; Esri" url="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}" maxZoom={19} />
          </LayersControl.Overlay>
        </LayersControl>
        <Bounds onChange={setBbox} />
        {shown.map((i) =>
          i.kind === 'tramo' ? (
            <Polyline key={`t${i.id}`} positions={i.coords!} pathOptions={{
              color: i.category === 'ripio' ? '#a16207' : i.category === 'sin_senal' ? '#7c3aed' : '#dc2626',
              weight: 6,
              opacity: 0.85,
              dashArray: i.category === 'sin_senal' ? '8 6' : undefined,
            }}>
              <Popup><Info i={i} /></Popup>
            </Polyline>
          ) : i.kind === 'nota' ? (
            <CircleMarker key={`n${i.id}`} center={[i.lat!, i.lon!]} radius={6} pathOptions={{ color: '#2563eb' }}>
              <Popup><Info i={i} /></Popup>
            </CircleMarker>
          ) : (
            <Marker key={`${i.kind}${i.id}`} position={[i.lat!, i.lon!]} icon={icon(i.category)}>
              <Popup><Info i={i} /></Popup>
            </Marker>
          ),
        )}
      </MapContainer>
      <button type="button" onClick={() => setIsFullscreen((fullscreen) => !fullscreen)}
        aria-label={isFullscreen ? 'Salir de pantalla completa' : 'Ver mapa en pantalla completa'}
        title={isFullscreen ? 'Salir de pantalla completa' : 'Ver mapa en pantalla completa'}
        className="absolute left-14 top-3 z-[1000] inline-flex size-8 items-center justify-center rounded border bg-background text-foreground shadow-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        {isFullscreen ? <Minimize2 aria-hidden="true" className="size-4" /> : <Maximize2 aria-hidden="true" className="size-4" />}
      </button>
      </div>
      <p className="text-xs text-muted-foreground">{shown.length} datos vigentes en esta zona. Los vencidos no se muestran.</p>
    </main>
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
