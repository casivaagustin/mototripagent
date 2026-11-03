import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { api, streamPost, type ChatMsg, type Trip } from '@/lib/api'
import { LABEL, STATE_LABEL } from '@/lib/catalog'

type Entry = { id: string; tipo: 'observacion' | 'tip' | 'carga_nafta'; category?: string; name?: string; estado?: string; text?: string; km?: number; liters?: number; km_since_last?: number; kml?: number; max_speed?: number }
type LogbookData = { entries: { stage_index: number | null; text: string }[]; messages: ChatMsg[]; pending_decision: { kind: string; entries: Entry[] } | null }
type Choice = { action: 'confirm' | 'discard' | 'edit'; data?: Partial<Entry> }

export default function Logbook({ trip }: { trip: Trip }) {
  const qc = useQueryClient()
  const key = ['logbook', trip.id]
  const log = useQuery({ queryKey: key, queryFn: () => api.get<LogbookData>(`/trips/${trip.id}/logbook`) })
  const [stage, setStage] = useState<string>('')
  const [text, setText] = useState('')
  const [live, setLive] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [choices, setChoices] = useState<Record<string, Choice>>({})
  const stages = trip.plan?.plan.stages ?? []

  const run = async (path: string, body: unknown) => {
    setBusy(true); setError(''); setLive('')
    try {
      await streamPost(path, body, (ev, d) => {
        if (ev === 'token') setLive((t) => t + d.text)
        else if (ev === 'error') setError(d.message)
      })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLive(''); setBusy(false); setChoices({})
      qc.invalidateQueries({ queryKey: key })
    }
  }
  const send = (e: React.FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    run(`/trips/${trip.id}/logbook/messages`, { text, stage_index: stage === '' ? null : Number(stage) })
    setText('')
  }
  const pending = log.data?.pending_decision?.entries ?? []
  const choose = (id: string, c: Choice) => setChoices((s) => ({ ...s, [id]: c }))
  const decide = () => run(`/trips/${trip.id}/entries/decision`, {
    decisions: pending.map((e) => ({ id: e.id, ...(choices[e.id] ?? { action: 'confirm' }) })),
  })

  return (
    <Card>
      <CardHeader><CardTitle>Bitácora del viaje</CardTitle></CardHeader>
      <CardContent className="grid gap-3 text-sm">
        <p className="text-muted-foreground">Contá cómo te fue: el agente pregunta lo que falta y propone datos para la comunidad. Nada se guarda sin tu confirmación.</p>
        <div className="grid max-h-80 gap-2 overflow-y-auto" aria-live="polite">
          {log.data?.messages.filter((m) => m.role !== 'tool').map((m, i) => (
            <div key={i} className={`max-w-[90%] whitespace-pre-wrap rounded-lg px-3 py-2 ${m.role === 'user' ? 'ml-auto bg-primary text-primary-foreground' : 'bg-muted'}`}>{m.text}</div>
          ))}
          {live && <div className="max-w-[90%] whitespace-pre-wrap rounded-lg bg-muted px-3 py-2">{live}</div>}
          {busy && <p className="text-xs text-muted-foreground">El agente está pensando…</p>}
        </div>
        {error && <p role="alert" className="text-destructive">{error}</p>}

        {pending.length > 0 ? (
          <div className="grid gap-2 rounded-md border border-primary p-2">
            <p className="font-medium">Revisá lo que propone el agente</p>
            {pending.map((e) => {
              const c = choices[e.id]?.action ?? 'confirm'
              return (
                <div key={e.id} className={`grid gap-1 rounded border p-2 ${c === 'discard' ? 'opacity-50' : ''}`}>
                  <span>
                    {e.tipo === 'observacion' && <>📍 {LABEL[e.category!] ?? e.category}{e.estado ? ` · ${STATE_LABEL[e.estado]}` : ''}{e.max_speed ? ` · ${e.max_speed} km/h` : ''} · km {Math.round(e.km!)}</>}
                    {e.tipo === 'tip' && <>💡 Consejo{e.km != null ? ` · km ${Math.round(e.km)}` : ''}</>}
                    {e.tipo === 'carga_nafta' && <>⛽ Carga privada: {e.liters} L con {e.km_since_last} km ({e.kml} km/L)</>}
                  </span>
                  {e.tipo === 'observacion' && <Input defaultValue={e.name ?? ''} aria-label="Nombre" placeholder="Nombre" onChange={(ev) => choose(e.id, { action: 'edit', data: { name: ev.target.value } })} />}
                  {e.tipo === 'tip' && <Textarea defaultValue={e.text} aria-label="Texto del consejo" rows={2} onChange={(ev) => choose(e.id, { action: 'edit', data: { text: ev.target.value } })} />}
                  <div className="flex gap-2">
                    <Button size="sm" variant={c !== 'discard' ? 'default' : 'outline'} onClick={() => choose(e.id, { action: 'confirm' })}>Confirmar</Button>
                    <Button size="sm" variant={c === 'discard' ? 'destructive' : 'outline'} onClick={() => choose(e.id, { action: 'discard' })}>Descartar</Button>
                  </div>
                </div>
              )
            })}
            <Button onClick={decide} disabled={busy}>Guardar decisiones</Button>
          </div>
        ) : (
          <form onSubmit={send} className="grid gap-2">
            <select value={stage} onChange={(e) => setStage(e.target.value)} className="h-9 rounded-md border bg-transparent px-2" aria-label="Etapa">
              <option value="">Relato completo del viaje</option>
              {stages.map((s) => <option key={s.index} value={s.index}>Día {s.index + 1}: {s.from_name} → {s.to_name}</option>)}
            </select>
            <Textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} aria-label="Relato" placeholder="Ej: En Tres Lagos no había súper, cargué 14 L con 290 km…" disabled={busy} />
            <Button type="submit" disabled={busy || !text.trim()}>Enviar</Button>
          </form>
        )}
      </CardContent>
    </Card>
  )
}
