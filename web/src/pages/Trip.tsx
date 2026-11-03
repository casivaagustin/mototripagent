import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import Logbook from '@/components/Logbook'
import PlanView from '@/components/PlanView'
import RouteMap from '@/components/RouteMap'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Textarea } from '@/components/ui/textarea'
import { api, STATUS_LABEL, streamPost, type ChatMsg, type Trip } from '@/lib/api'

const TOOL_LABEL: Record<string, string> = {
  get_rider_profile: 'Leyendo tu perfil',
  geocode: 'Buscando el lugar',
  get_route: 'Calculando la ruta',
  split_stages: 'Cortando etapas',
  find_along_route: 'Buscando sobre la ruta',
  check_fuel_gaps: 'Revisando la autonomía',
  get_weather: 'Mirando el clima',
  build_plan: 'Armando y validando el plan',
  propose_plan: 'Presentando el plan',
}

export default function TripPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const trip = useQuery({ queryKey: ['trip', id], queryFn: () => api.get<Trip>(`/trips/${id}`) })
  const [live, setLive] = useState<ChatMsg[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [text, setText] = useState('')
  const [comment, setComment] = useState('')
  const bottom = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)

  const messages = [...(trip.data?.messages ?? []), ...live]
  // Llaves: en Chrome reciente scrollIntoView devuelve una Promise y React la trataría como cleanup.
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages.length])
  // cuando el agente termina de contestar, el foco vuelve al input (deshabilitado mientras piensa)
  useEffect(() => { if (!busy) input.current?.focus() }, [busy, trip.data?.pending_decision])

  const run = async (path: string, body: unknown, userText?: string) => {
    setBusy(true)
    setError('')
    setLive(userText ? [{ role: 'user', text: userText }] : [])
    try {
      await streamPost(path, body, (ev, data) => {
        if (ev === 'token') {
          setLive((m) => {
            const last = m[m.length - 1]
            return last?.role === 'assistant'
              ? [...m.slice(0, -1), { ...last, text: (last.text ?? '') + data.text }]
              : [...m, { role: 'assistant', text: data.text }]
          })
        } else if (ev === 'tool_call') setLive((m) => [...m, { role: 'tool', name: data.name }])
        else if (ev === 'error') setError(data.message)
      })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      await qc.invalidateQueries({ queryKey: ['trip', id] })
      qc.invalidateQueries({ queryKey: ['trips'] })
      setLive([])
      setBusy(false)
    }
  }

  const send = (e: React.FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    run(`/trips/${id}/messages`, { text }, text)
    setText('')
  }
  const decide = (action: 'approve' | 'edit' | 'reject', extra: object = {}) => {
    run(`/trips/${id}/decision`, { action, comment: comment || null, ...extra })
    setComment('')
  }

  if (trip.isPending) return <p className="p-8 text-muted-foreground">Cargando…</p>
  if (trip.isError) return <p className="p-8">Viaje no encontrado.</p>
  const t = trip.data
  const pending = t.pending_decision?.draft
  const shown = pending ?? t.plan
  // chat y mapa con el mismo alto en desktop
  const panelH = 'lg:h-[calc(100svh-6rem)]'

  return (
    <main className="grid gap-4 p-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
      <Card className={`flex max-h-[calc(100svh-6rem)] flex-col ${panelH}`}>
        <CardHeader className="flex flex-row items-center gap-2">
          <CardTitle>{t.origin && t.destination ? `${t.origin} → ${t.destination}` : t.title}</CardTitle>
          <Badge variant="secondary">{STATUS_LABEL[t.status] ?? t.status}</Badge>
        </CardHeader>
        <CardContent className="flex min-h-0 flex-1 flex-col gap-3">
          <div className="grid flex-1 content-start gap-2 overflow-y-auto" aria-live="polite">
            {messages.length === 0 && (
              <p className="text-sm text-muted-foreground">
                Contale al agente tu viaje. Ej: “Quiero ir de Córdoba a El Chaltén, salgo el 5 de diciembre y tengo 6 días”.
              </p>
            )}
            {messages.map((m, i) =>
              m.role === 'tool' ? (
                <p key={i} className="text-xs text-muted-foreground">🔧 {TOOL_LABEL[m.name!] ?? m.name}…</p>
              ) : (
                <div key={i} className={`max-w-[90%] whitespace-pre-wrap rounded-lg px-3 py-2 text-sm ${m.role === 'user' ? 'ml-auto bg-primary text-primary-foreground' : 'bg-muted'}`}>
                  {m.text}
                </div>
              ),
            )}
            {busy && <p className="text-xs text-muted-foreground">El agente está pensando…</p>}
            <div ref={bottom} />
          </div>
          {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
          {!pending && (
            <form onSubmit={send} className="flex gap-2">
              <Textarea ref={input} value={text} onChange={(e) => setText(e.target.value)} placeholder="Escribí tu mensaje…" rows={2}
                aria-label="Mensaje para el agente"
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) send(e) }} disabled={busy} />
              <Button type="submit" disabled={busy || !text.trim()}>Enviar</Button>
            </form>
          )}
        </CardContent>
      </Card>

      <div className="grid content-start gap-4">
        <RouteMap geometry={shown?.geometry} className={`h-72 ${panelH}`} />
        {pending && (
          <Card className="border-primary">
            <CardHeader><CardTitle>Revisá el plan propuesto</CardTitle></CardHeader>
            <CardContent className="grid gap-3">
              <PlanView draft={pending} onOption={(o) => decide('edit', { option_id: o })} />
              <Textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={2}
                placeholder="¿Querés cambiar algo? Escribilo acá y tocá “Pedir cambios”" aria-label="Cambios al plan" />
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => decide('approve')} disabled={busy}>Aprobar</Button>
                <Button variant="outline" onClick={() => decide('edit')} disabled={busy || !comment.trim()}>Pedir cambios</Button>
                <Button variant="destructive" onClick={() => decide('reject')} disabled={busy}>Rechazar</Button>
              </div>
            </CardContent>
          </Card>
        )}
        {!pending && t.plan && (
          <Card>
            <CardHeader className="flex flex-row items-center gap-2">
              <CardTitle>Plan vigente (v{t.current_plan_version})</CardTitle>
              <TripActions trip={t} />
            </CardHeader>
            <CardContent><PlanView draft={t.plan} /></CardContent>
          </Card>
        )}
        {(t.status === 'en_curso' || t.status === 'realizado') && <Logbook trip={t} />}
      </div>
    </main>
  )
}

function TripActions({ trip }: { trip: Trip }) {
  const qc = useQueryClient()
  const [link, setLink] = useState('')
  const act = async (path: string) => {
    await api.post(`/trips/${trip.id}/${path}`)
    qc.invalidateQueries({ queryKey: ['trip', trip.id] })
  }
  const share = async () => {
    const s = await api.post<{ token: string }>(`/trips/${trip.id}/shares`)
    setLink(`${location.origin}/shared/${s.token}`)
  }
  return (
    <div className="ml-auto flex flex-wrap items-center gap-2">
      {trip.status === 'aprobado' && <Button size="sm" onClick={() => act('start')}>Arranco el viaje</Button>}
      {trip.status === 'en_curso' && <Button size="sm" render={<Link to={`/viajes/${trip.id}/en-viaje`} />}>📍 En viaje</Button>}
      {trip.status === 'en_curso' && <Button size="sm" variant="outline" onClick={() => act('finish')}>Terminar viaje</Button>}
      <Button size="sm" variant="outline" onClick={share}>Compartir</Button>
      {link && <input readOnly value={link} className="w-56 rounded border px-1 text-xs" aria-label="Link para compartir" onFocus={(e) => e.target.select()} />}
    </div>
  )
}
