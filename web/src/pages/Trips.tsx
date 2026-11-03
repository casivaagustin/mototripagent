import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { api, STATUS_LABEL, type Me, type Trip } from '@/lib/api'

export default function Trips() {
  const nav = useNavigate()
  const trips = useQuery({ queryKey: ['trips'], queryFn: () => api.get<Trip[]>('/trips') })
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<Me>('/me') })
  const invites = useQuery({ queryKey: ['my-invites'], queryFn: () => api.get<{ id: number; title: string; origin: string | null; destination: string | null; owner: string }[]>('/me/invites') })
  const answer = async (id: number, accept: boolean, bike: string) => {
    if (accept) {
      const r = await api.post<{ trip_id: number }>(`/invites/${id}/accept`, { bike_id: bike ? Number(bike) : null })
      nav(`/viajes/${r.trip_id}`)
    } else {
      await api.post(`/invites/${id}/decline`)
      invites.refetch()
    }
  }
  const create = useMutation({
    mutationFn: () => api.post<Trip>('/trips', {}),
    onSuccess: (t) => nav(`/viajes/${t.id}`),
  })

  return (
    <main className="mx-auto grid max-w-3xl gap-4 p-4">
      <div className="flex items-center">
        <h1 className="text-xl font-semibold">Mis viajes</h1>
        <Button className="ml-auto" onClick={() => create.mutate()} disabled={create.isPending}>Planificar un viaje</Button>
      </div>
      {invites.data?.map((i) => (
        <Card key={i.id} className="border-primary">
          <CardContent className="flex flex-wrap items-center gap-2">
            <p><strong>{i.owner}</strong> te invitó a {i.origin && i.destination ? `${i.origin} → ${i.destination}` : i.title}</p>
            <select id={`bike-${i.id}`} className="ml-auto h-9 rounded-md border bg-transparent px-2 text-sm" aria-label="Moto">
              <option value="">Mi moto principal</option>
              {me.data?.bikes.map((b) => <option key={b.id} value={b.id}>{b.model}</option>)}
            </select>
            <Button size="sm" onClick={() => answer(i.id, true, (document.getElementById(`bike-${i.id}`) as HTMLSelectElement).value)}>Aceptar</Button>
            <Button size="sm" variant="outline" onClick={() => answer(i.id, false, '')}>Rechazar</Button>
          </CardContent>
        </Card>
      ))}
      {trips.data?.length === 0 && <p className="text-muted-foreground">Todavía no tenés viajes. ¡Arrancá uno!</p>}
      {trips.data?.map((t) => (
        <Link key={t.id} to={`/viajes/${t.id}`}>
          <Card className="hover:bg-muted/50">
            <CardContent className="flex items-center gap-3">
              <div>
                <p className="font-medium">{t.origin && t.destination ? `${t.origin} → ${t.destination}` : t.title}</p>
                <p className="text-sm text-muted-foreground">
                  {t.start_date ?? 'sin fecha'}{t.days ? ` · ${t.days} días` : ''}{t.total_km ? ` · ${Math.round(t.total_km)} km` : ''}
                </p>
              </div>
              <Badge variant="secondary" className="ml-auto">{STATUS_LABEL[t.status] ?? t.status}</Badge>
            </CardContent>
          </Card>
        </Link>
      ))}
    </main>
  )
}
