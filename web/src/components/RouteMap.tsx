import { useEffect } from 'react'
import { MapContainer, Polyline, TileLayer, useMap } from 'react-leaflet'

const ARGENTINA: [number, number] = [-38.5, -64]

/** El mapa vive en un contenedor de alto flexible: recalcula su tamaño y vuelve a encuadrar la ruta al cambiar. */
function FitRoute({ geometry }: { geometry?: [number, number][] }) {
  const map = useMap()
  useEffect(() => {
    const fit = () => {
      map.invalidateSize()
      if (geometry?.length) map.fitBounds(geometry, { padding: [16, 16] })
    }
    fit()
    const ro = new ResizeObserver(fit)
    ro.observe(map.getContainer())
    return () => ro.disconnect()
  }, [map, geometry])
  return null
}

export default function RouteMap({ geometry, className = 'h-72' }: { geometry?: [number, number][]; className?: string }) {
  return (
    <MapContainer className={`w-full rounded-lg border ${className}`} center={ARGENTINA} zoom={4} scrollWheelZoom={false}>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {!!geometry?.length && <Polyline positions={geometry} pathOptions={{ color: '#ea580c', weight: 4 }} />}
      <FitRoute geometry={geometry} />
    </MapContainer>
  )
}
