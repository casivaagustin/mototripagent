import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { api, STATUS_LABEL, type Trip } from '@/lib/api'

export default function Trips() {
  const nav = useNavigate()
  const trips = useQuery({ queryKey: ['trips'], queryFn: () => api.get<Trip[]>('/trips') })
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
      {trips.data?.length === 0 && <p className="text-muted-foreground">Todavía no tenés viajes. ¡Arrancá uno!</p>}
      {trips.data?.map((t) => (
        <Link key={t.id} to={`/viajes/${t.id}`}>
          <Card className="hover:bg-muted/50">
            <CardContent className="flex items-center gap-3">
              <div>
                <p className="font-medium">{t.origin && t.destination ? `${t.origin} → ${t.destination}` : t.title}</p>
                <p className="text-sm text-muted-foreground">
                  {t.start_date ?? 'sin fecha'}{t.days ? ` · ${t.days} días` : ''}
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
