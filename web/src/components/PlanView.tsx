import Phones from '@/components/Phones'
import { Badge } from '@/components/ui/badge'
import { ArrowRight, Clock3, CloudSun, Fuel, Lightbulb, MapPin, Mountain, Users, Sunset } from 'lucide-react'
import type { Draft, RecommendationCategory } from '@/lib/api'

const ars = (n: number) => n.toLocaleString('es-AR', { style: 'currency', currency: 'ARS', maximumFractionDigits: 0 })
const SEVERITY = { info: 'secondary', warning: 'outline', critical: 'destructive' } as const
const RECOMMENDATION_GROUPS: { key: RecommendationCategory; title: string }[] = [
  { key: 'comida', title: 'Para comer' },
  { key: 'alojamiento', title: 'Para dormir' },
  { key: 'camping', title: 'Campings' },
  { key: 'turistico', title: 'Lugares para conocer' },
]

export default function PlanView({ draft, onOption }: { draft: Draft; onOption?: (option: string) => void }) {
  const { plan, costs } = draft
  const ridingHours = plan.stages.reduce((total, stage) => total + stage.hours, 0)
  const fuelStopCount = plan.stages.reduce((total, stage) => total + stage.fuel_stops_km.length, 0)
  // El ripio con alerta en su etapa no es un error: lo acepta (o no) el motero al aprobar.
  const gravelAlerts = new Set(plan.alerts.filter((a) => a.type === 'ripio').map((a) => a.stage_index))
  const violations = (draft.violations ?? []).filter((v) => !(v.rule === 'ripio' && gravelAlerts.has(v.stage_index)))
  return (
    <div className="grid gap-3 text-sm">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Summary label="Distancia total" value={`${Math.round(plan.total_km).toLocaleString('es-AR')} km`} />
        <Summary label="Sobre la moto" value={`${ridingHours.toFixed(1)} h`} />
        <Summary label="Cargas de nafta" value={`${fuelStopCount} ${fuelStopCount === 1 ? 'parada' : 'paradas'}`} />
        <Summary label="Etapas" value={String(plan.stages.length)} />
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-muted-foreground">
        <strong className="text-foreground">{plan.origin} → {plan.destination}</strong>
        {costs && <span>{costs.fuel_l} L de nafta</span>}
        {costs && <span>Total estimado: {ars(costs.total)}{costs.personas && costs.personas > 1 ? ` por persona · ${ars(costs.total * costs.personas)} el grupo (${costs.personas})` : ''}</span>}
        {plan.jerrycan_l > 0 && <span>Bidón: {plan.jerrycan_l} L</span>}
      </div>

      {violations.length > 0 && (
        <div className="rounded-md border border-destructive/50 p-2 text-destructive">
          <p className="font-medium">El plan no cumple algunas reglas:</p>
          <ul className="list-disc pl-5">{violations.map((v, i) => <li key={i}>{v.detail}</li>)}</ul>
        </div>
      )}

      {plan.alerts.length > 0 && (
        <div className="grid gap-2">
          {plan.alerts.map((a, i) => (
            <div key={i} className="rounded-md border p-2">
              <div className="flex items-center gap-2">
                <Badge variant={SEVERITY[a.severity]}>{a.type}</Badge>
                {a.stage_index !== null && <span className="text-muted-foreground">Etapa {a.stage_index + 1}</span>}
                <span className="ml-auto text-xs text-muted-foreground">fuente: {a.evidence}</span>
              </div>
              <p className="mt-1">{a.explanation}</p>
              {a.options.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-2">
                  {a.options.map((o) => (
                    <button key={o} type="button" disabled={!onOption} onClick={() => onOption?.(o)}
                      className="rounded-md border px-2 py-1 text-left enabled:hover:bg-muted">{o}</button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <ol className="grid gap-2">
        {plan.stages.map((s) => {
          const w = s.weather
          const arrival = s.departure ? estimatedArrival(s.departure, s.hours) : null
          const hasRecommendations = RECOMMENDATION_GROUPS.some(({ key }) => (s.recommendations?.[key]?.length ?? 0) > 0)
          return (
            <li key={s.index} className="overflow-hidden rounded-lg border bg-card shadow-sm">
              <header className="border-b bg-muted/30 px-4 py-3 sm:px-5">
                <div className="flex items-start gap-3">
                  <span className="flex size-10 shrink-0 flex-col items-center justify-center rounded-md bg-primary text-primary-foreground">
                    <span className="text-[9px] font-semibold uppercase leading-none tracking-wide">Día</span>
                    <span className="mt-0.5 text-base font-bold leading-none">{s.index + 1}</span>
                  </span>
                  <div className="min-w-0 flex-1">
                    {s.date && <p className="mb-1 text-xs font-medium text-muted-foreground">{s.date}</p>}
                    <h3 className="flex flex-wrap items-center gap-x-2 gap-y-1 text-base font-semibold leading-snug">
                      <span>{s.from_name}</span><ArrowRight aria-hidden="true" className="size-4 shrink-0 text-primary" /><span>{s.to_name}</span>
                    </h3>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-2 text-xs">
                  <span className="rounded-md border bg-background px-2.5 py-1 font-semibold tabular-nums">{Math.round(s.km)} km</span>
                  <span className="inline-flex items-center gap-1 rounded-md border bg-background px-2.5 py-1 text-muted-foreground"><Clock3 aria-hidden="true" className="size-3.5" />{s.hours.toFixed(1)} h de manejo</span>
                  {s.departure && <span className="rounded-md border bg-background px-2.5 py-1 text-muted-foreground">Salida <strong className="text-foreground">{s.departure.slice(0, 5)}</strong></span>}
                  {arrival && <span className="rounded-md border border-primary/20 bg-primary/10 px-2.5 py-1 font-semibold text-primary">Llegada aprox. {arrival}</span>}
                  {s.sunset && <span className="inline-flex items-center gap-1 rounded-md border bg-background px-2.5 py-1 text-muted-foreground"><Sunset aria-hidden="true" className="size-3.5" />Atardecer {s.sunset.slice(0, 5)}</span>}
                  {s.gravel_km > 0 && <span className="inline-flex items-center gap-1 rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 font-medium text-amber-800 dark:text-amber-200"><Mountain aria-hidden="true" className="size-3.5" />{Math.round(s.gravel_km)} km de ripio</span>}
                </div>
              </header>
              <div className="grid gap-4 p-4 sm:p-5">
                <section className="grid gap-2" aria-label={`Combustible para la etapa ${s.index + 1}`}>
                  <h4 className="flex items-center gap-2 font-semibold"><Fuel aria-hidden="true" className="size-4 text-primary" />Combustible <span className="text-xs font-normal text-muted-foreground">{s.fuel_stops_km.length} {s.fuel_stops_km.length === 1 ? 'parada' : 'paradas'}</span></h4>
                  {s.fuel_stops_km.length > 0 ? <ol className="grid gap-2 sm:grid-cols-2">
                    {s.fuel_stops_km.map((k, i) => <li key={`${k}-${i}`} className="flex items-center justify-between gap-3 rounded-md border px-3 py-2">
                      <span className="min-w-0 truncate">{s.fuel_stop_names?.[i] && s.fuel_stop_names[i] !== '?' ? s.fuel_stop_names[i] : 'Estación de servicio'}</span>
                      <span className="shrink-0 rounded bg-muted px-2 py-0.5 text-xs font-medium tabular-nums text-muted-foreground">km {Math.round(k)}</span>
                    </li>)}
                  </ol> : <p className="rounded-md border border-dashed px-3 py-2 text-xs text-muted-foreground">No hay paradas de combustible previstas en esta etapa.</p>}
                </section>
                <section className="grid gap-2" aria-label={`Recomendaciones para la etapa ${s.index + 1}`}>
                  <div>
                    <h4 className="font-semibold">Lugares recomendados</h4>
                    <p className="text-xs text-muted-foreground">Cerca de la ruta; confirmá horarios y servicios antes de ir.</p>
                  </div>
                {hasRecommendations ? <div className="grid gap-2 sm:grid-cols-2">
                  {RECOMMENDATION_GROUPS.map(({ key, title }) => {
                    const places = s.recommendations?.[key] ?? []
                    if (!places.length) return null
                    return <div key={key} className="rounded-md border bg-muted/20 p-3">
                      <p className="mb-2 font-medium">{title}</p>
                      <ul className="grid gap-1.5">
                        {places.map((place, i) => <li key={`${place.km}-${i}`}>
                          <span className="block font-medium">{place.name}</span>
                          <span className="text-xs text-muted-foreground">km {Math.round(place.km)} · desvío {place.off_route_km.toFixed(1)} km</span>
                        </li>)}
                      </ul>
                    </div>
                  })}
                </div> : <p className="rounded-md border border-dashed p-3 text-muted-foreground">No encontramos opciones cercanas en los datos disponibles para esta etapa.</p>}
                </section>
                {w && <div className="flex items-start gap-2 rounded-md border bg-sky-500/5 px-3 py-2.5 text-xs">
                  <CloudSun aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-sky-700 dark:text-sky-300" />
                  {w.sin_pronostico ? <p><strong>Clima</strong><span className="ml-1 text-muted-foreground">Sin pronóstico todavía.</span></p> : <p><strong>Clima en ruta</strong><span className="ml-2 text-muted-foreground">Viento {w.max_wind_kmh} km/h · ráfagas {w.max_gusts_kmh} km/h · lluvia {w.rain_mm} mm · mínima {w.min_temp_c} °C</span></p>}
                </div>}
              </div>
            </li>
          )
        })}
      </ol>
      {!!draft.tips?.length && <section aria-labelledby="community-tips-title" className="overflow-hidden rounded-lg border bg-card">
        <header className="flex items-start gap-3 border-b bg-amber-500/10 px-4 py-3 sm:px-5">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-md bg-amber-500/15 text-amber-700 dark:text-amber-300"><Lightbulb aria-hidden="true" className="size-5" /></span>
          <div>
            <h2 id="community-tips-title" className="font-semibold">Consejos de la comunidad</h2>
            <p className="text-xs text-muted-foreground">Experiencias compartidas por motociclistas en esta ruta.</p>
          </div>
        </header>
        <ul className="grid gap-2 p-3 sm:grid-cols-2 sm:p-4">
          {draft.tips.map((tip, index) => <li key={`${tip.texto}-${index}`} className="flex flex-col justify-between gap-3 rounded-md border bg-background p-3">
            <blockquote className="text-sm leading-relaxed">“{tip.texto}”</blockquote>
            <footer className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t pt-2 text-xs text-muted-foreground">
              {tip.consenso !== undefined && <span className="inline-flex items-center gap-1"><Users aria-hidden="true" className="size-3.5" />{tip.consenso} {tip.consenso === 1 ? 'motero' : 'moteros'}</span>}
              {tip.km !== undefined && <span className="inline-flex items-center gap-1"><MapPin aria-hidden="true" className="size-3.5" />km {Math.round(tip.km)}</span>}
              {(tip.autor || tip.fecha) && <span className="ml-auto">{[tip.autor, tip.fecha].filter(Boolean).join(' · ')}</span>}
            </footer>
          </li>)}
        </ul>
      </section>}
      {draft.phones && <Phones phones={draft.phones} />}
    </div>
  )
}

function Summary({ label, value }: { label: string; value: string }) {
  return <div className="rounded-lg border bg-muted/40 p-3"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-1 text-lg font-semibold">{value}</p></div>
}

function estimatedArrival(departure: string, ridingHours: number) {
  const [hours, minutes] = departure.split(':').map(Number)
  // El cálculo de ruta contempla una hora de pausas cada tres horas de manejo.
  const total = hours * 60 + minutes + Math.round(ridingHours * 80)
  const dayOffset = Math.floor(total / (24 * 60))
  const time = `${String(Math.floor(total / 60) % 24).padStart(2, '0')}:${String(total % 60).padStart(2, '0')}`
  return dayOffset ? `${time} (+${dayOffset} ${dayOffset === 1 ? 'día' : 'días'})` : time
}
