import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router'
import PlanView from '@/components/PlanView'
import RouteMap from '@/components/RouteMap'
import { api, type Trip } from '@/lib/api'

export default function Shared() {
  const { token } = useParams()
  const trip = useQuery({ queryKey: ['shared', token], queryFn: () => api.get<Trip>(`/shared/${token}`) })
  if (trip.isPending) return <p className="p-8 text-muted-foreground">Cargando…</p>
  if (trip.isError) return <p className="p-8">Este link no existe o fue revocado.</p>
  const t = trip.data
  return (
    <main className="mx-auto grid max-w-3xl gap-4 p-4">
      <h1 className="text-xl font-semibold">🏍️ {t.origin} → {t.destination}</h1>
      <RouteMap geometry={t.plan?.geometry} stages={t.plan?.plan.stages} fuelStations={t.plan?.fuel_stations} />
      {t.plan ? <PlanView draft={t.plan} /> : <p>Este viaje todavía no tiene plan aprobado.</p>}
    </main>
  )
}
