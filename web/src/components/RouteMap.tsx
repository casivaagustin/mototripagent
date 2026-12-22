import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { Maximize2, Minimize2 } from 'lucide-react'
import { CircleMarker, LayerGroup, LayersControl, MapContainer, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'
import CommunityItem, { type Item } from '@/components/CommunityItem'
import { api, type FuelStation, type Recommendation, type RecommendationCategory, type Stage } from '@/lib/api'

const ARGENTINA: [number, number] = [-38.5, -64]
const STAGE_COLORS = ['#f59e0b', '#38bdf8', '#a78bfa', '#34d399', '#fb7185', '#f97316']
const INTEREST_COLORS: Record<RecommendationCategory, string> = { comida: '#ef4444', alojamiento: '#8b5cf6', camping: '#16a34a', turistico: '#0891b2' }
const INTEREST_LABELS: Record<RecommendationCategory, string> = { comida: 'Comida', alojamiento: 'Alojamiento', camping: 'Camping', turistico: 'Turismo' }
// ponytail: radio fijo para todo; si los miradores quedan cortos, un radio por categoría
const NEAR_KM = 5
const BOX_DEG2 = 50 // /community/map rechaza recuadros de más de 400°²
const COMMUNITY_LAYERS: [Item['kind'], string][] = [
  ['lugar', 'Lugares de la comunidad'], ['tramo', 'Ripio, obras y sin señal'], ['peligro', 'Peligros'], ['nota', 'Notas de la comunidad'],
]

/** El mapa vive en un contenedor de alto flexible: recalcula su tamaño y vuelve a encuadrar la ruta al cambiar. */
function FitRoute({ geometry }: { geometry?: [number, number][] }) {
  const map = useMap()
  useEffect(() => {
    const fit = () => {
      map.invalidateSize()
      if (geometry?.length) map.fitBounds(geometry, { padding: [24, 24] })
    }
    fit()
    const ro = new ResizeObserver(fit)
    ro.observe(map.getContainer())
    return () => ro.disconnect()
  }, [map, geometry])
  return null
}

export default function RouteMap({ geometry, stages = [], fuelStations = [], community = false, className = 'h-72' }: {
  geometry?: [number, number][]
  stages?: Pick<Stage, 'km' | 'fuel_stops_km' | 'fuel_stop_names' | 'recommendations'>[]
  fuelStations?: FuelStation[]
  /** Muestra los datos de la comunidad cercanos a la ruta (requiere sesión). */
  community?: boolean
  className?: string
}) {
  const [isFullscreen, setIsFullscreen] = useState(false)
  const nearby = useQuery({
    queryKey: ['community-route', geometry?.length, geometry?.[0], geometry?.at(-1)],
    queryFn: () => communityNearRoute(geometry!),
    enabled: community && !!geometry?.length,
    retry: false,
    staleTime: 5 * 60_000,
  })
  const segments = geometry?.length && stages.length ? splitIntoStages(geometry, stages) : []
  const mapStations: (FuelStation & { approximate?: boolean })[] = fuelStations.length ? fuelStations : estimatedStationsOnRoute(geometry, stages)
  const interests = stages.flatMap((stage) => Object.entries(stage.recommendations ?? {}).flatMap(([category, items]) =>
    (items ?? []).map((item) => ({ ...item, category: category as RecommendationCategory }))))
  const presentCategories = [...new Set(interests.map((item) => item.category))]
  useEffect(() => {
    if (!isFullscreen) return
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setIsFullscreen(false)
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [isFullscreen])
  return (
    <div className={isFullscreen
      ? 'fixed inset-0 z-[2000] h-dvh w-screen bg-background p-2'
      : `relative ${className}`}>
      <MapContainer className="h-full w-full rounded-lg border" center={ARGENTINA} zoom={4} scrollWheelZoom>
        <LayersControl position="topright">
          <LayersControl.BaseLayer checked name="Rutas">
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />
          </LayersControl.BaseLayer>
          <LayersControl.BaseLayer name="Satélite">
            <TileLayer
              attribution='Tiles &copy; Esri'
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
              maxZoom={19}
            />
          </LayersControl.BaseLayer>
          <LayersControl.Overlay checked name="Nombres de rutas">
            <TileLayer
              attribution='Labels &copy; Esri'
              url="https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Transportation/MapServer/tile/{z}/{y}/{x}"
              maxZoom={19}
            />
          </LayersControl.Overlay>
          {community && COMMUNITY_LAYERS.map(([kind, name]) => <LayersControl.Overlay key={kind} checked name={name}>
            <LayerGroup>{nearby.data?.filter((i) => i.kind === kind).map((i) => <CommunityItem key={`${i.kind}${i.id}`} i={i} />)}</LayerGroup>
          </LayersControl.Overlay>)}
        </LayersControl>
        {segments.length ? segments.map((segment, i) => <RouteLine key={i} positions={segment} color={STAGE_COLORS[i % STAGE_COLORS.length]} />)
          : !!geometry?.length && <RouteLine positions={geometry} color="#f59e0b" />}
        {mapStations.map((station, i) => <CircleMarker key={`${station.km}-${i}`} center={[station.lat, station.lon]}
          radius={7} pathOptions={{ color: '#fff7ed', weight: 2, fillColor: '#f59e0b', fillOpacity: 1 }}>
          <Popup><strong>{station.name}</strong><br />Carga de nafta · km {Math.round(station.km)}{station.approximate && <><br />Ubicación aproximada sobre la ruta</>}</Popup>
        </CircleMarker>)}
        {interests.map((place, i) => <InterestMarker key={`${place.category}-${place.km}-${i}`} place={place} />)}
        <FitRoute geometry={geometry} />
      </MapContainer>
      <button
        type="button"
        onClick={() => setIsFullscreen((fullscreen) => !fullscreen)}
        aria-label={isFullscreen ? 'Salir de pantalla completa' : 'Ver mapa en pantalla completa'}
        title={isFullscreen ? 'Salir de pantalla completa' : 'Ver mapa en pantalla completa'}
        className="absolute left-14 top-3 z-[1000] inline-flex size-8 items-center justify-center rounded border bg-background text-foreground shadow-sm hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {isFullscreen ? <Minimize2 aria-hidden="true" className="size-4" /> : <Maximize2 aria-hidden="true" className="size-4" />}
      </button>
      {(stages.length > 0 || mapStations.length > 0) && <div className="absolute bottom-3 left-3 z-[1000] flex max-w-[calc(100%-1.5rem)] flex-wrap gap-x-3 gap-y-1 rounded-md border bg-background/95 px-2.5 py-1.5 text-xs shadow-sm">
        {stages.map((_, i) => <span key={i} className="inline-flex items-center gap-1.5 whitespace-nowrap">
          <span className="size-2.5 rounded-full" style={{ backgroundColor: STAGE_COLORS[i % STAGE_COLORS.length] }} />Etapa {i + 1}
        </span>)}
        {mapStations.length > 0 && <span className="inline-flex items-center gap-1.5 whitespace-nowrap"><span className="size-2.5 rounded-full bg-amber-500" />Nafta</span>}
        {presentCategories.map((category) => <span key={category} className="inline-flex items-center gap-1.5 whitespace-nowrap">
          <span className="size-2.5 rounded-full" style={{ backgroundColor: INTEREST_COLORS[category] }} />{INTEREST_LABELS[category]}
        </span>)}
      </div>}
    </div>
  )
}

function RouteLine({ positions, color }: { positions: [number, number][]; color: string }) {
  return <>
    <Polyline positions={positions} pathOptions={{ color: '#ffffff', weight: 9, opacity: 0.9 }} />
    <Polyline positions={positions} pathOptions={{ color, weight: 5, opacity: 1 }} />
  </>
}

function splitIntoStages(geometry: [number, number][], stages: Pick<Stage, 'km'>[]) {
  const cumulative = [0]
  for (let i = 1; i < geometry.length; i++) cumulative.push(cumulative[i - 1] + distanceKm(geometry[i - 1], geometry[i]))
  const routeLength = cumulative.at(-1) ?? 0
  const stageDistance = stages.reduce((sum, stage) => sum + stage.km, 0)
  if (!routeLength || !stageDistance) return []
  let coveredKm = 0
  return stages.map((stage) => {
    const start = routeLength * coveredKm / stageDistance
    coveredKm += stage.km
    const end = routeLength * coveredKm / stageDistance
    const points: [number, number][] = [pointAtDistance(geometry, cumulative, start)]
    for (let i = 1; i < geometry.length - 1; i++) {
      if (cumulative[i] > start && cumulative[i] < end) points.push(geometry[i])
    }
    points.push(pointAtDistance(geometry, cumulative, end))
    return points
  })
}

function InterestMarker({ place }: { place: Recommendation & { category: RecommendationCategory } }) {
  return <CircleMarker center={[place.lat, place.lon]} radius={6} pathOptions={{
    color: '#f8fafc', weight: 2, fillColor: INTEREST_COLORS[place.category], fillOpacity: 1,
  }}>
    <Popup><strong>{place.name}</strong><br />{INTEREST_LABELS[place.category]} · km {Math.round(place.km)}<br />A {place.off_route_km.toFixed(1)} km de la ruta</Popup>
  </CircleMarker>
}

/** Datos de la comunidad a menos de NEAR_KM de la ruta. Consulta por recuadros que siguen el trazado:
 * uno solo sería enorme en rutas diagonales (y traería medio país). */
async function communityNearRoute(geometry: [number, number][]): Promise<Item[]> {
  const pad = NEAR_KM / 100
  const boxes: string[] = []
  let [s, w, n, e] = [geometry[0][0], geometry[0][1], geometry[0][0], geometry[0][1]]
  const close = () => boxes.push([w - pad, s - pad, e + pad, n + pad].map((x) => x.toFixed(4)).join(','))
  for (const [lat, lon] of geometry) {
    const [s2, w2, n2, e2] = [Math.min(s, lat), Math.min(w, lon), Math.max(n, lat), Math.max(e, lon)]
    if ((n2 - s2) * (e2 - w2) > BOX_DEG2) {
      close();
      [s, w, n, e] = [lat, lon, lat, lon]
    } else [s, w, n, e] = [s2, w2, n2, e2]
  }
  close()
  const results = await Promise.all(boxes.map((bbox) => api.get<Item[]>(`/community/map?bbox=${bbox}`)))
  // con hasta ~5000 puntos de la ruta alcanza para medir cercanía con un radio de varios km
  const route = geometry.filter((_, i) => i === 0 || i % Math.max(1, Math.floor(geometry.length / 5000)) === 0)
  const near = ([lat, lon]: [number, number]) => route.some((p) => Math.abs(p[0] - lat) < pad && distanceKm(p, [lat, lon]) < NEAR_KM)
  const unique = new Map(results.flat().map((i) => [`${i.kind}${i.id}`, i]))
  return [...unique.values()].filter((i) => i.coords ? i.coords.some(near) : near([i.lat!, i.lon!]))
}

function estimatedStationsOnRoute(geometry: [number, number][] | undefined, stages: Pick<Stage, 'km' | 'fuel_stops_km' | 'fuel_stop_names'>[]): (FuelStation & { approximate: true })[] {
  if (!geometry?.length) return []
  const cumulative = [0]
  for (let i = 1; i < geometry.length; i++) cumulative.push(cumulative[i - 1] + distanceKm(geometry[i - 1], geometry[i]))
  const routeLength = cumulative.at(-1) ?? 0
  const planLength = stages.reduce((sum, stage) => sum + stage.km, 0)
  if (!routeLength || !planLength) return []
  return stages.flatMap((stage) => stage.fuel_stops_km.map((km, index) => {
    const [lat, lon] = pointAtDistance(geometry, cumulative, routeLength * km / planLength)
    return { km, lat, lon, name: stage.fuel_stop_names?.[index] || 'Estación de servicio', approximate: true as const }
  }))
}

function pointAtDistance(points: [number, number][], cumulative: number[], distance: number): [number, number] {
  const end = cumulative.findIndex((km) => km >= distance)
  if (end <= 0) return points[Math.max(end, 0)]
  const span = cumulative[end] - cumulative[end - 1]
  const fraction = span ? (distance - cumulative[end - 1]) / span : 0
  return [
    points[end - 1][0] + (points[end][0] - points[end - 1][0]) * fraction,
    points[end - 1][1] + (points[end][1] - points[end - 1][1]) * fraction,
  ]
}

function distanceKm(a: [number, number], b: [number, number]) {
  const radians = (degrees: number) => degrees * Math.PI / 180
  const dLat = radians(b[0] - a[0])
  const dLon = radians(b[1] - a[1])
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(radians(a[0])) * Math.cos(radians(b[0])) * Math.sin(dLon / 2) ** 2
  return 6371 * 2 * Math.asin(Math.sqrt(h))
}
