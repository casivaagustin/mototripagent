/** Cola local de cargas en viaje (ADR-0016): IndexedDB + sincronización al volver la señal. */
import { api } from '@/lib/api'

export type Capture = {
  id: string
  trip_id: number
  captured_at: string
  lat: number
  lon: number
  category: string
  name?: string | null
  note?: string | null
  attrs?: Record<string, unknown> | null
  state?: string | null
  place_id?: number | null
  segment?: 'start' | 'end' | null
  segment_start_id?: string | null
}
export type SyncResult = { id: string; status: string; error?: string }

const DB = 'mototripagent'
const STORE = 'captures'

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1)
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'id' })
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

async function tx<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open()
  return new Promise((resolve, reject) => {
    const req = fn(db.transaction(STORE, mode).objectStore(STORE))
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

export const queue = {
  put: (c: Capture) => tx('readwrite', (s) => s.put(c)),
  all: () => tx<Capture[]>('readonly', (s) => s.getAll()),
  remove: (id: string) => tx('readwrite', (s) => s.delete(id)),
}

/** Manda las cargas pendientes de un viaje. Las que el servidor procesó (o rechazó) salen de la cola. */
export async function sync(tripId: number): Promise<SyncResult[]> {
  const pending = (await queue.all()).filter((c) => c.trip_id === tripId)
  if (!pending.length || !navigator.onLine) return []
  const { results } = await api.post<{ results: SyncResult[] }>(`/trips/${tripId}/captures`, {
    captures: pending.map(({ trip_id: _t, ...c }) => c),
  })
  for (const r of results) await queue.remove(r.id)
  return results
}

/** UUID v4. crypto.randomUUID solo existe en contexto seguro; getRandomValues anda también por http. */
export function uuid() {
  const b = crypto.getRandomValues(new Uint8Array(16))
  b[6] = (b[6] & 0x0f) | 0x40
  b[8] = (b[8] & 0x3f) | 0x80
  const h = [...b].map((x) => x.toString(16).padStart(2, '0')).join('')
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`
}
