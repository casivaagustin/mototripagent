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
  save_rider_data: 'Guardando tus datos',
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

type Tab = 'plan' | 'bitacora' | 'versiones' | 'grupo'

export default function TripPage() {
  const id = Number(useParams().id)
  const qc = useQueryClient()
  const trip = useQuery({ queryKey: ['trip', id], queryFn: () => api.get<Trip>(`/trips/${id}`) })
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<Me>('/me') })
  const [live, setLive] = useState<ChatMsg[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [text, setText] = useState('')
  const [tab, setTab] = useState<Tab>('plan')
  const bottom = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)

  const onTrip = trip.data?.status === 'en_curso'
  // en viaje se ve la planificación y, debajo, la conversación de replanificación
  const history: ChatMsg[] = onTrip
    ? [...(trip.data?.messages ?? []), { role: 'tool', name: '__en_curso__' }, ...(trip.data?.live?.messages ?? [])]
    : trip.data?.messages ?? []
  const messages = [...history, ...live]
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
      qc.invalidateQueries({ queryKey: ['me'] }) // el agente puede haber completado el perfil
      setLive([])
      setBusy(false)
    }
  }

  const send = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    const msg = text
    setText('')
    // con un plan propuesto, lo que escribís en el chat es un pedido de cambios
    if (pending) return decide('edit', msg)
    if (!onTrip) return run(`/trips/${id}/messages`, { text: msg }, msg)
    // en viaje: replanificación con la ubicación actual si el motero la comparte
    const pos = useGps ? await new Promise<GeolocationCoordinates | null>((ok) =>
      navigator.geolocation ? navigator.geolocation.getCurrentPosition((p) => ok(p.coords), () => ok(null), { timeout: 10000, maximumAge: 120000 }) : ok(null)) : null
    run(`/trips/${id}/live/messages`, { text: msg, lat: pos?.latitude ?? null, lon: pos?.longitude ?? null }, msg)
  }
  const decide = (action: 'approve' | 'edit' | 'reject', comment = '', extra: { option_id?: string } = {}) => {
    // mismo texto que guarda el backend (ask_approval) para el historial
    const shown = action === 'approve' ? 'Apruebo el plan.'
      : action === 'reject' ? `Rechazo el plan. ${comment}`.trim()
      : [extra.option_id, comment].filter(Boolean).join(' — ')
    setText('')
    run(`/trips/${id}/decision`, { action, comment: comment || null, ...extra }, shown)
  }

  if (trip.isPending) return <p className="p-8 text-muted-foreground">Cargando…</p>
  if (trip.isError) return <p className="p-8">Viaje no encontrado.</p>
  const t = trip.data
  const pending = t.pending_decision?.draft ?? t.live?.pending_decision?.draft
  const isOwner = t.members?.find((m) => m.user_id === me.data?.id)?.role !== 'member'
  const shown = pending ?? t.plan
  const tabs: { key: Tab; label: string }[] = [
    { key: 'plan', label: pending ? 'Plan propuesto' : 'Plan' },
    ...(t.status === 'en_curso' || t.status === 'realizado' ? [{ key: 'bitacora' as Tab, label: 'Bitácora' }] : []),
    ...((t.current_plan_version ?? 0) > 1 ? [{ key: 'versiones' as Tab, label: 'Versiones' }] : []),
    { key: 'grupo', label: 'Grupo' },
  ]
  // con un plan para decidir, la pestaña del plan manda
  const active: Tab = pending ? 'plan' : tabs.some((x) => x.key === tab) ? tab : 'plan'

  return (
    // Desktop: todo entra en una pantalla (chat | mapa + panel con pestañas), cada parte scrollea adentro.
    // Mobile: una columna con scroll normal.
    <main className="grid gap-3 p-3 lg:h-[calc(100svh-3rem)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)] lg:grid-rows-1">
      <Card className="flex h-[70svh] min-h-0 flex-col gap-2 py-3 lg:h-full">
        <CardHeader className="flex flex-row items-center gap-2 px-4">
          <CardTitle className="truncate">{t.origin && t.destination ? `${t.origin} → ${t.destination}` : t.title}</CardTitle>
          <Badge variant="secondary">{STATUS_LABEL[t.status] ?? t.status}</Badge>
        </CardHeader>
        <CardContent className="flex min-h-0 flex-1 flex-col gap-2 px-4">
          <div className="grid flex-1 content-start gap-2 overflow-y-auto pr-1" aria-live="polite">
            {messages.filter((m) => m.name !== '__en_curso__').length === 0 && (
              <p className="text-sm text-muted-foreground">
                {onTrip
                  ? 'Viaje en curso. Si algo cambia (perdiste un día, no había nafta, llueve), contáselo al agente y replanifica lo que falta.'
                  : 'Contale al agente tu viaje. Ej: “Quiero ir de Córdoba a El Chaltén, salgo el 5 de diciembre y tengo 6 días”.'}
              </p>
            )}
            {messages.map((m, i) =>
              m.role === 'tool' && m.name === '__en_curso__' ? (
                <p key={i} className="my-1 border-t pt-2 text-center text-xs font-medium text-muted-foreground">Viaje en curso · replanificación</p>
              ) : m.role === 'tool' ? (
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
          {pending && isOwner && <p className="text-xs text-muted-foreground">Hay un plan propuesto: aprobalo a la derecha o escribí acá qué querés cambiar.</p>}
          {isOwner && (
            <form onSubmit={send} className="flex gap-2">
              <Textarea ref={input} value={text} onChange={(e) => setText(e.target.value)} rows={2}
                placeholder={pending ? '¿Qué querés cambiar del plan?' : 'Escribí tu mensaje…'}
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

      <div className="flex min-h-0 flex-col gap-3">
        <RouteMap geometry={shown?.geometry} stages={shown?.plan.stages} fuelStations={shown?.fuel_stations} community className="h-64 shrink-0 lg:h-[38%]" />
        <Card className="flex min-h-0 flex-1 flex-col gap-0 py-0">
          <div role="tablist" aria-label="Detalle del viaje" className="flex shrink-0 items-center gap-1 border-b px-2 pt-2">
            {tabs.map((x) => (
              <button key={x.key} type="button" role="tab" aria-selected={active === x.key} onClick={() => setTab(x.key)}
                disabled={!!pending && x.key !== 'plan'}
                className={`rounded-t-md border-b-2 px-3 py-1.5 text-sm disabled:opacity-40 ${active === x.key ? 'border-primary font-medium' : 'border-transparent text-muted-foreground hover:text-foreground'}`}>
                {x.label}
              </button>
            ))}
            {!pending && t.plan && active === 'plan' && <TripActions trip={t} />}
          </div>
          <div role="tabpanel" className="min-h-0 flex-1 overflow-y-auto p-3">
            {active === 'plan' && (pending
              ? <PlanView draft={pending} onOption={isOwner ? (o) => decide('edit', '', { option_id: o }) : undefined} />
              : t.plan
                ? <PlanView draft={t.plan} />
                : <p className="text-sm text-muted-foreground">Todavía no hay plan. Contale el viaje al agente en el chat.</p>)}
            {active === 'bitacora' && <Logbook trip={t} />}
            {active === 'versiones' && <Versions tripId={t.id} current={t.current_plan_version} />}
            {active === 'grupo' && me.data && <Members trip={t} me={me.data} />}
          </div>
          {pending && isOwner && (
            // decisión siempre a la vista, aunque el plan sea largo
            <div className="flex shrink-0 flex-wrap items-center gap-2 border-t bg-background p-3">
              <Button onClick={() => decide('approve')} disabled={busy}>Aprobar</Button>
              {/* rechazar usa como motivo lo que haya escrito en el chat */}
              <Button variant="destructive" onClick={() => decide('reject', text.trim())} disabled={busy}>Rechazar</Button>
              <p className="text-xs text-muted-foreground">Para ajustarlo, escribí en el chat o elegí una opción de una alerta.</p>
            </div>
          )}
        </Card>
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
