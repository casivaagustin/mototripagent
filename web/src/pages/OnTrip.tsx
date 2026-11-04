import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router'
import Phones from '@/components/Phones'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { api, type Phones as PhonesData, type Trip } from '@/lib/api'
import { CATALOG, LABEL, type Cat } from '@/lib/catalog'
import { queue, sync, uuid, type Capture } from '@/lib/queue'

type Near = { id: number; name: string; distance_m: number; author: string | null; own: boolean }
type Step =
  | { s: 'home' }
  | { s: 'grid' }
  | { s: 'radar'; pos: GeolocationCoordinates }
  | { s: 'near'; cat: Cat; pos: GeolocationCoordinates; near: Near[] }
  | { s: 'saved'; id: string; label: string }

type OpenSegs = Record<string, { id: string; since: string }>

function position(): Promise<GeolocationCoordinates> {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) return reject(new Error('Este navegador no tiene GPS'))
    navigator.geolocation.getCurrentPosition((p) => resolve(p.coords), () => reject(new Error('No pude leer el GPS. Revisá el permiso de ubicación.')), {
      enableHighAccuracy: true,
      timeout: 15000,
      maximumAge: 60000,
    })
  })
}

const big = 'h-24 flex-col gap-1 text-base whitespace-normal'

export default function OnTrip() {
  const tripId = Number(useParams().id)
  const segKey = `segs:${tripId}`
  const [step, setStep] = useState<Step>({ s: 'home' })
  const [pending, setPending] = useState(0)
  const [online, setOnline] = useState(navigator.onLine)
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [segs, setSegs] = useState<OpenSegs>(() => {
    try {
      return JSON.parse(localStorage.getItem(segKey) ?? '{}')
    } catch {
      return {}
    }
  })

  // teléfonos útiles del plan: se guardan en el celular para tenerlos sin señal
  const phonesKey = `phones:${tripId}`
  const [phones, setPhones] = useState<PhonesData | null>(() => {
    try {
      return JSON.parse(localStorage.getItem(phonesKey) ?? 'null')
    } catch {
      return null
    }
  })
  useEffect(() => {
    api.get<Trip>(`/trips/${tripId}`).then((t) => {
      if (!t.plan?.phones) return
      setPhones(t.plan.phones)
      try { localStorage.setItem(phonesKey, JSON.stringify(t.plan.phones)) } catch { /* sin storage: se ven solo con señal */ }
    }).catch(() => { /* sin señal: quedan los guardados */ })
  }, [tripId, phonesKey])

  const refresh = useCallback(async () => setPending((await queue.all()).filter((c) => c.trip_id === tripId).length), [tripId])
  const doSync = useCallback(async () => {
    try {
      const res = await sync(tripId)
      const bad = res.filter((r) => r.status === 'rechazada')
      if (res.length) setMsg(bad.length ? `Sincronizado, con ${bad.length} rechazada(s): ${bad[0].error}` : `Sincronizadas ${res.length} carga(s)`)
    } catch {
      /* sin señal o servidor caído: se reintenta solo */
    }
    refresh()
  }, [tripId, refresh])

  useEffect(() => {
    const on = () => { setOnline(true); doSync() }
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    const t = setInterval(doSync, 20000)
    doSync()
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); clearInterval(t) }
  }, [doSync])

  const saveSegs = (next: OpenSegs) => {
    setSegs(next)
    try { localStorage.setItem(segKey, JSON.stringify(next)) } catch { /* sin storage: el tramo queda solo en memoria */ }
  }

  const save = async (c: Omit<Capture, 'id' | 'trip_id' | 'captured_at'>, label: string) => {
    const capture: Capture = { id: uuid(), trip_id: tripId, captured_at: new Date().toISOString(), ...c }
    await queue.put(capture)
    await refresh()
    setStep({ s: 'saved', id: capture.id, label })
    setTimeout(doSync, 15000) // deja unos segundos para agregar nombre o nota
    return capture
  }

  const pick = async (cat: Cat) => {
    setMsg('')
    setBusy(true)
    try {
      const pos = await position()
      const at = { lat: pos.latitude, lon: pos.longitude }
      if (cat.key === 'radar') return setStep({ s: 'radar', pos })
      if (cat.kind === 'tramo') {
        const open = segs[cat.key]
        if (open) {
          await save({ ...at, category: cat.key, segment: 'end', segment_start_id: open.id }, `Fin de ${cat.label.toLowerCase()}`)
          const { [cat.key]: _done, ...rest } = segs
          return saveSegs(rest)
        }
        const c = await save({ ...at, category: cat.key, segment: 'start' }, `Empieza ${cat.label.toLowerCase()}`)
        return saveSegs({ ...segs, [cat.key]: { id: c.id, since: c.captured_at } })
      }
      if (cat.kind === 'lugar' && navigator.onLine) {
        const near = await api.get<Near[]>(`/community/nearby?lat=${at.lat}&lon=${at.lon}&category=${cat.key}`).catch(() => [])
        const others = near.filter((n) => !n.own)
        if (others.length) return setStep({ s: 'near', cat, pos, near: others })
      }
      await save({ ...at, category: cat.key }, cat.label)
    } catch (e) {
      setMsg((e as Error).message)
      setStep({ s: 'home' })
    } finally {
      setBusy(false)
    }
  }

  const editLast = async (id: string, field: 'name' | 'note', value: string) => {
    const c = (await queue.all()).find((x) => x.id === id)
    if (c) await queue.put({ ...c, [field]: value || null })
  }

  return (
    <main className="mx-auto grid max-w-md gap-4 p-4">
      <div className="flex items-center gap-2 text-sm">
        <Link to={`/viajes/${tripId}`} className="underline">← Viaje</Link>
        <span className={`ml-auto rounded-full px-2 py-0.5 ${online ? 'bg-green-100 text-green-800' : 'bg-amber-100 text-amber-800'}`}>
          {online ? 'Con señal' : 'Sin señal'}
        </span>
        <span role="status">{pending ? `${pending} pendiente(s)` : 'Todo sincronizado'}</span>
      </div>
      <p className="text-xs text-muted-foreground">Cargá siempre detenido, nunca manejando.</p>

      {Object.entries(segs).map(([key, s]) => (
        <button key={key} type="button" onClick={() => pick(CATALOG.find((c) => c.key === key)!)}
          className="rounded-lg border-2 border-amber-500 bg-amber-50 p-3 text-left text-amber-900">
          {LABEL[key]} en curso desde las {new Date(s.since).toLocaleTimeString('es-AR', { hour: '2-digit', minute: '2-digit' })} · <strong>tocar para terminar</strong>
        </button>
      ))}

      {msg && <p role="alert" className="text-sm">{msg}</p>}

      {step.s === 'home' && (
        <Button className="h-32 text-5xl" onClick={() => setStep({ s: 'grid' })} aria-label="Cargar algo">＋</Button>
      )}

      {step.s === 'grid' && (
        <div className="grid grid-cols-3 gap-2">
          {CATALOG.map((c) => (
            <Button key={c.key} variant="outline" className={big} disabled={busy} onClick={() => pick(c)}>
              <span className="text-3xl" aria-hidden>{c.icon}</span>
              <span className="text-xs">{c.kind === 'tramo' ? (segs[c.key] ? `Termina ${c.label.toLowerCase()}` : `Empieza ${c.label.toLowerCase()}`) : c.label}</span>
            </Button>
          ))}
          <Button variant="ghost" className="col-span-3" onClick={() => setStep({ s: 'home' })}>Cancelar</Button>
        </div>
      )}

      {step.s === 'radar' && <RadarForm onSave={(fixed, speed) => save({ lat: step.pos.latitude, lon: step.pos.longitude, category: fixed ? 'radar_fijo' : 'radar_movil', attrs: { max_speed: speed } }, `Radar ${fixed ? 'fijo' : 'móvil'} a ${speed}`)} onCancel={() => setStep({ s: 'home' })} />}

      {step.s === 'near' && (
        <div className="grid gap-2">
          <p className="text-lg">¿Es <strong>{step.near[0].name}</strong>? <span className="text-sm text-muted-foreground">(a {step.near[0].distance_m} m)</span></p>
          {(() => {
            const base = { lat: step.pos.latitude, lon: step.pos.longitude, category: step.cat.key, place_id: step.near[0].id }
            return (
              <>
                <Button className="h-14" onClick={() => save(base, `Confirmaste ${step.near[0].name}`)}>Sí, confirmar</Button>
                {step.cat.key === 'nafta' && <Button variant="outline" className="h-14" onClick={() => save({ ...base, state: 'sin_nafta' }, 'Sin nafta')}>Sí, pero hoy sin nafta</Button>}
                {step.cat.key === 'nafta' && <Button variant="outline" className="h-14" onClick={() => save({ ...base, state: 'solo_super' }, 'Solo súper')}>Sí, solo súper</Button>}
                <Button variant="outline" className="h-14" onClick={() => save({ ...base, state: 'cerrado' }, 'Cerrado')}>Sí, pero está cerrado</Button>
                <Button variant="ghost" className="h-14" onClick={() => save({ lat: base.lat, lon: base.lon, category: base.category }, step.cat.label)}>No, es otro</Button>
              </>
            )
          })()}
        </div>
      )}

      {step.s === 'saved' && (
        <div className="grid gap-2 rounded-lg border p-3">
          <p>✅ Guardado: <strong>{step.label}</strong>{online ? '' : ' (se sincroniza cuando vuelva la señal)'}</p>
          <Input placeholder="Nombre (opcional)" aria-label="Nombre" onChange={(e) => editLast(step.id, 'name', e.target.value)} />
          <Input placeholder="Nota corta (opcional)" aria-label="Nota" onChange={(e) => editLast(step.id, 'note', e.target.value)} />
          <Button onClick={() => { setStep({ s: 'home' }); doSync() }}>Listo</Button>
        </div>
      )}
      {phones && <Phones phones={phones} />}
    </main>
  )
}

function RadarForm({ onSave, onCancel }: { onSave: (fixed: boolean, speed: number) => void; onCancel: () => void }) {
  const [fixed, setFixed] = useState<boolean | null>(null)
  const [speed, setSpeed] = useState('')
  const ok = fixed !== null && Number(speed) >= 10 && Number(speed) <= 130
  return (
    <div className="grid gap-2">
      <p className="text-lg">📷 Radar</p>
      <div className="grid grid-cols-2 gap-2">
        <Button variant={fixed === true ? 'default' : 'outline'} className="h-14" onClick={() => setFixed(true)}>Fijo</Button>
        <Button variant={fixed === false ? 'default' : 'outline'} className="h-14" onClick={() => setFixed(false)}>Móvil</Button>
      </div>
      <div className="flex flex-wrap gap-2">
        {[40, 60, 80, 100, 110].map((v) => (
          <Button key={v} variant={speed === String(v) ? 'default' : 'outline'} onClick={() => setSpeed(String(v))}>{v}</Button>
        ))}
        <Input type="number" inputMode="numeric" className="w-24" placeholder="otra" aria-label="Velocidad máxima" value={speed} onChange={(e) => setSpeed(e.target.value)} />
      </div>
      <Button className="h-14" disabled={!ok} onClick={() => onSave(fixed!, Number(speed))}>Guardar</Button>
      <Button variant="ghost" onClick={onCancel}>Cancelar</Button>
    </div>
  )
}
