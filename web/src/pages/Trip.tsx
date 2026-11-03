import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router'
import Logbook from '@/components/Logbook'
import Members from '@/components/Members'
import Versions from '@/components/Versions'
import PlanView from '@/components/PlanView'
import RouteMap from '@/components/RouteMap'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Textarea } from '@/components/ui/textarea'
import { api, STATUS_LABEL, streamPost, type ChatMsg, type Me, type Trip } from '@/lib/api'

const TOOL_LABEL: Record<string, string> = {
  get_rider_profile: 'Leyendo tu perfil',
  geocode: 'Buscando el lugar',
  get_route: 'Calculando la ruta',
  split_stages: 'Cortando etapas',
  find_along_route: 'Buscando sobre la ruta',
  check_fuel_gaps: 'Revisando la autonomía',
  get_community_knowledge: 'Consultando a la comunidad',
  search_tips: 'Buscando consejos de otros moteros',
  get_trip: 'Leyendo el plan vigente',
  get_trip_progress: 'Viendo en qué etapa estás',
  get_weather: 'Mirando el clima',
  build_plan: 'Armando y validando el plan',
  propose_plan: 'Presentando el plan',
}

export default function TripPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const trip = useQuery({ queryKey: ['trip', id], queryFn: () => api.get<Trip>(`/trips/${id}`) })
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<Me>('/me') })
  const [live, setLive] = useState<ChatMsg[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [text, setText] = useState('')
  const [comment, setComment] = useState('')
  const bottom = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)

  const onTrip = trip.data?.status === 'en_curso'
  const messages = [...((onTrip ? trip.data?.live?.messages : trip.data?.messages) ?? []), ...live]
  const [useGps, setUseGps] = useState(true)
  // Llaves: en Chrome reciente scrollIntoView devuelve una Promise y React la trataría como cleanup.
  // Solo el contenedor del chat: scrollIntoView movía toda la página.
  useEffect(() => {
    const box = bottom.current?.parentElement
    box?.scrollTo({ top: box.scrollHeight, behavior: 'smooth' })
  }, [messages.length])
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

  const send = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    const msg = text
    setText('')
    if (!onTrip) return run(`/trips/${id}/messages`, { text: msg }, msg)
    // en viaje: replanificación con la ubicación actual si el motero la comparte
    const pos = useGps ? await new Promise<GeolocationCoordinates | null>((ok) =>
      navigator.geolocation ? navigator.geolocation.getCurrentPosition((p) => ok(p.coords), () => ok(null), { timeout: 10000, maximumAge: 120000 }) : ok(null)) : null
    run(`/trips/${id}/live/messages`, { text: msg, lat: pos?.latitude ?? null, lon: pos?.longitude ?? null }, msg)
  }
  const decide = (action: 'approve' | 'edit' | 'reject', extra: object = {}) => {
    run(`/trips/${id}/decision`, { action, comment: comment || null, ...extra })
    setComment('')
  }

  if (trip.isPending) return <p className="p-8 text-muted-foreground">Cargando…</p>
  if (trip.isError) return <p className="p-8">Viaje no encontrado.</p>
  const t = trip.data
  const pending = t.pending_decision?.draft ?? t.live?.pending_decision?.draft
  const isOwner = t.members?.find((m) => m.user_id === me.data?.id)?.role !== 'member'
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
                {onTrip
                  ? 'Viaje en curso. Si algo cambia (perdiste un día, no había nafta, llueve), contáselo al agente y replanifica lo que falta.'
                  : 'Contale al agente tu viaje. Ej: “Quiero ir de Córdoba a El Chaltén, salgo el 5 de diciembre y tengo 6 días”.'}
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
          {!isOwner && <p className="text-xs text-muted-foreground">Solo el organizador conversa con el agente.</p>}
          {!pending && isOwner && (
            <form onSubmit={send} className="flex gap-2">
              <Textarea ref={input} value={text} onChange={(e) => setText(e.target.value)} placeholder="Escribí tu mensaje…" rows={2}
                aria-label="Mensaje para el agente"
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) send(e) }} disabled={busy} />
              <Button type="submit" disabled={busy || !text.trim()}>Enviar</Button>
            </form>
          )}
          {onTrip && !pending && (
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <input type="checkbox" checked={useGps} onChange={(e) => setUseGps(e.target.checked)} /> Mandar mi ubicación para replanificar
            </label>
          )}
        </CardContent>
      </Card>

      <div className="grid content-start gap-4">
        <RouteMap geometry={shown?.geometry} className={`h-72 ${panelH}`} />
        {pending && (
          <Card className="border-primary">
            <CardHeader><CardTitle>{onTrip ? 'Revisá el plan replanificado' : 'Revisá el plan propuesto'}</CardTitle></CardHeader>
            <CardContent className="grid gap-3">
              <PlanView draft={pending} onOption={(o) => decide('edit', { option_id: o })} />
              <Textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={2}
                placeholder="¿Querés cambiar algo? Escribilo acá y tocá “Pedir cambios”" aria-label="Cambios al plan" />
              <div className={`flex flex-wrap gap-2 ${isOwner ? '' : 'hidden'}`}>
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
        <Versions tripId={t.id} current={t.current_plan_version} />
        {me.data && <Members trip={t} me={me.data} />}
      </div>
    </main>
  )
}

function TripActions({ trip }: { trip: Trip }) {
  const qc = useQueryClient()
  const [link, setLink] = useState('')
  const [stage, setStage] = useState(0)
  const [note, setNote] = useState('')
  const progress = async (event: 'start_day' | 'end_stage') => {
    await api.post(`/trips/${trip.id}/progress`, { event, stage_index: stage })
    setNote(event === 'start_day' ? `Arrancaste el día ${stage + 1}` : `Terminaste la etapa ${stage + 1}`)
    if (event === 'end_stage') setStage((s) => Math.min(s + 1, (trip.plan?.plan.stages.length ?? 1) - 1))
  }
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
      {trip.status === 'en_curso' && (
        <span className="flex items-center gap-1">
          <select value={stage} onChange={(e) => setStage(Number(e.target.value))} className="h-8 rounded border bg-transparent px-1 text-xs" aria-label="Etapa">
            {trip.plan?.plan.stages.map((s) => <option key={s.index} value={s.index}>Día {s.index + 1}</option>)}
          </select>
          <Button size="sm" variant="outline" onClick={() => progress('start_day')}>Arranco el día</Button>
          <Button size="sm" variant="outline" onClick={() => progress('end_stage')}>Terminé la etapa</Button>
          {note && <span className="text-xs text-muted-foreground" role="status">{note}</span>}
        </span>
      )}
      {trip.status === 'en_curso' && <Button size="sm" variant="outline" onClick={() => act('finish')}>Terminar viaje</Button>}
      <Button size="sm" variant="outline" onClick={share}>Compartir</Button>
      {link && <input readOnly value={link} className="w-56 rounded border px-1 text-xs" aria-label="Link para compartir" onFocus={(e) => e.target.select()} />}
    </div>
  )
}
