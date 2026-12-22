export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const r = await fetch(`/api${path}`, {
    method,
    credentials: 'same-origin',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) {
    const data = await r.json().catch(() => ({}))
    const detail = typeof data.detail === 'string' ? data.detail : 'Revisá los datos ingresados'
    throw new ApiError(r.status, detail)
  }
  return r.status === 204 ? (undefined as T) : r.json()
}

export const api = {
  get: <T>(p: string) => request<T>('GET', p),
  post: <T>(p: string, b?: unknown) => request<T>('POST', p, b),
  put: <T>(p: string, b?: unknown) => request<T>('PUT', p, b),
  del: (p: string) => request<void>('DELETE', p),
}

/** POST que devuelve SSE: llama a onEvent por cada evento hasta que termina el stream. */
export async function streamPost(path: string, body: unknown, onEvent: (event: string, data: any) => void) {
  const r = await fetch(`/api${path}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok || !r.body) {
    const data = await r.json().catch(() => ({}))
    throw new ApiError(r.status, data.detail ?? 'Error')
  }
  const reader = r.body.pipeThrough(new TextDecoderStream()).getReader()
  let buf = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buf += value
    const parts = buf.split('\n\n')
    buf = parts.pop() ?? ''
    for (const part of parts) {
      const ev = part.match(/^event: (.*)$/m)?.[1]
      const data = part.match(/^data: (.*)$/m)?.[1]
      if (ev && data) onEvent(ev, JSON.parse(data))
    }
  }
}

// ------------------------------------------------------------ tipos

export type Profile = {
  max_km_day: number
  max_hours_day: number
  gravel_tolerance: 'ninguna' | 'tramos_cortos' | 'sin_problema'
  night_riding: boolean
  lodging_pref: 'camping' | 'hostel' | 'hotel'
  daily_budget: number | null
}
export type Bike = {
  id: number
  model: string
  tank_l: number
  declared_kml: number
  real_kml: number | null
  fuel_logs: number
  gravel_ok: boolean
  is_primary: boolean
}
export type Me = { id: number; email: string; alias: string; is_admin: boolean; profile: Profile | null; bikes: Bike[] }

export type Alert = {
  type: string
  severity: 'info' | 'warning' | 'critical'
  stage_index: number | null
  explanation: string
  evidence: string
  options: string[]
}
export type RecommendationCategory = 'comida' | 'alojamiento' | 'camping' | 'turistico'
export type Recommendation = {
  name: string
  type: string | null
  km: number
  off_route_km: number
  lat: number
  lon: number
  source: string
}
export type Stage = {
  index: number
  from_name: string
  to_name: string
  from_km?: number
  to_km?: number
  km: number
  hours: number
  date: string | null
  departure: string | null
  sunset: string | null
  gravel_km: number
  fuel_stops_km: number[]
  fuel_stop_names?: string[]
  recommendations?: Partial<Record<RecommendationCategory, Recommendation[]>>
  weather: Record<string, number | string | boolean> | null
}
export type FuelStation = { km: number; name: string; lat: number; lon: number }
export type PlanTip = { texto: string; consenso?: number; autor?: string; fecha?: string; km?: number }
export type Draft = {
  plan: { origin: string; destination: string; start_date: string | null; total_km: number; stages: Stage[]; alerts: Alert[]; jerrycan_l: number }
  costs?: { total: number; fuel_l: number; personas?: number; stages: { stage_index: number; total: number }[] }
  violations?: { rule: string; stage_index: number | null; detail: string }[]
  geometry?: [number, number][]
  phones?: Phones
  fuel_stations?: FuelStation[]
  tips?: PlanTip[]
}
export type ChatMsg = { role: 'user' | 'assistant' | 'tool'; text?: string; name?: string }
export type Trip = {
  id: number
  title: string
  status: string
  origin: string | null
  destination: string | null
  start_date: string | null
  days: number | null
  current_plan_version: number | null
  total_km?: number | null
  plan: Draft | null
  messages?: ChatMsg[]
  pending_decision?: { kind: string; draft: Draft } | null
  live?: { messages: ChatMsg[]; pending_decision: { kind: string; draft: Draft } | null }
  members?: { user_id: number; alias: string; role: 'owner' | 'member'; bike_id: number | null }[]
  plan_to_review?: boolean
}

export const STATUS_LABEL: Record<string, string> = {
  borrador: 'Borrador',
  planificando: 'Planificando',
  esperando_aprobacion: 'Esperando aprobación',
  aprobado: 'Aprobado',
  en_curso: 'En curso',
  realizado: 'Realizado',
}

export type PhoneEntry = { nombre: string; telefono: string; detalle?: string | null }
export type Phones = {
  nacionales: PhoneEntry[]
  provincias: ({ provincia: string; emergencias: string[] } & Partial<Record<'hospitales' | 'policia_salud' | 'rutas' | 'auxilio', PhoneEntry[]>>)[]
}
