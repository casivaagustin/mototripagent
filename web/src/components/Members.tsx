import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type Me, type Trip } from '@/lib/api'

type Invite = { id: number; email: string; status: string; email_status: string }
const INVITE_LABEL: Record<string, string> = { pending: 'pendiente', accepted: 'aceptada', declined: 'rechazada', expired: 'vencida' }
const MAIL_LABEL: Record<string, string> = { queued: 'enviando', sent: 'enviada', failed: 'envío fallido' }

export default function Members({ trip, me }: { trip: Trip; me: Me }) {
  const qc = useQueryClient()
  const isOwner = trip.members?.find((m) => m.user_id === me.id)?.role === 'owner'
  const mine = trip.members?.find((m) => m.user_id === me.id)
  const invites = useQuery({ queryKey: ['invites', trip.id], queryFn: () => api.get<Invite[]>(`/trips/${trip.id}/invites`), enabled: isOwner })
  const [email, setEmail] = useState('')
  const [msg, setMsg] = useState('')

  const invite = async (e: React.FormEvent) => {
    e.preventDefault()
    try {
      const r = await api.post<{ status: string }>(`/trips/${trip.id}/invites`, { email })
      setMsg(r.status)
      setEmail('')
      setTimeout(() => qc.invalidateQueries({ queryKey: ['invites', trip.id] }), 1500)
    } catch (err) {
      setMsg((err as Error).message)
    }
  }
  const resend = async (id: number) => {
    await api.post(`/trips/${trip.id}/invites/${id}/resend`)
    setTimeout(() => qc.invalidateQueries({ queryKey: ['invites', trip.id] }), 1500)
  }
  const chooseBike = async (bike_id: number | null) => {
    await api.put(`/trips/${trip.id}/me/bike`, { bike_id })
    qc.invalidateQueries({ queryKey: ['trip', trip.id] })
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-center gap-2">
        <CardTitle>Grupo</CardTitle>
        {trip.plan_to_review && <Badge variant="destructive">Plan a revisar: alguien cambió de moto</Badge>}
      </CardHeader>
      <CardContent className="grid gap-3 text-sm">
        <ul className="grid gap-1">
          {trip.members?.map((m) => (
            <li key={m.user_id}>{m.alias} {m.role === 'owner' && <Badge variant="secondary">organizador</Badge>}</li>
          ))}
        </ul>
        <label className="grid gap-1">
          Voy con
          <select className="h-9 rounded-md border bg-transparent px-2" value={mine?.bike_id ?? ''} onChange={(e) => chooseBike(e.target.value ? Number(e.target.value) : null)}>
            <option value="">mi moto principal</option>
            {me.bikes.map((b) => <option key={b.id} value={b.id}>{b.model}</option>)}
          </select>
        </label>
        {isOwner ? (
          <>
            <form onSubmit={invite} className="flex gap-2">
              <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="email del motero" aria-label="Email a invitar" />
              <Button type="submit" variant="outline">Invitar</Button>
            </form>
            {msg && <p role="status" className="text-muted-foreground">{msg}</p>}
            {invites.data?.map((i) => (
              <div key={i.id} className="flex items-center gap-2">
                <span className="truncate">{i.email}</span>
                <Badge variant="outline">{INVITE_LABEL[i.status] ?? i.status}</Badge>
                {i.status === 'pending' && <span className={i.email_status === 'failed' ? 'text-destructive' : 'text-muted-foreground'}>{MAIL_LABEL[i.email_status]}</span>}
                {i.status === 'pending' && <Button size="sm" variant="ghost" className="ml-auto" onClick={() => resend(i.id)}>Reenviar</Button>}
              </div>
            ))}
          </>
        ) : (
          <p className="text-muted-foreground">El organizador planifica y aprueba. Vos ves el plan y el chat, y cargás tus puntos y tu bitácora en el viaje.</p>
        )}
      </CardContent>
    </Card>
  )
}
