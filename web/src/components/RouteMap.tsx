import { MapContainer, Polyline, TileLayer } from 'react-leaflet'

const ARGENTINA: [number, number] = [-38.5, -64]

export default function RouteMap({ geometry, className = 'h-72' }: { geometry?: [number, number][]; className?: string }) {
  const has = !!geometry?.length
  return (
    <MapContainer
      key={has ? geometry!.length : 0}
      className={`w-full rounded-lg border ${className}`}
      center={ARGENTINA}
      zoom={4}
      bounds={has ? geometry : undefined}
      scrollWheelZoom={false}
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {has && <Polyline positions={geometry!} pathOptions={{ color: '#ea580c', weight: 4 }} />}
    </MapContainer>
  )
}
