import { Badge } from '@/components/ui/badge'
import type { Draft } from '@/lib/api'

const ars = (n: number) => n.toLocaleString('es-AR', { style: 'currency', currency: 'ARS', maximumFractionDigits: 0 })
const SEVERITY = { info: 'secondary', warning: 'outline', critical: 'destructive' } as const

export default function PlanView({ draft, onOption }: { draft: Draft; onOption?: (option: string) => void }) {
  const { plan, costs } = draft
  // el ripio con alerta en su etapa no es un error: lo acepta (o no) el motero al aprobar
  const gravelAlerts = new Set(plan.alerts.filter((a) => a.type === 'ripio').map((a) => a.stage_index))
  const violations = (draft.violations ?? []).filter((v) => !(v.rule === 'ripio' && gravelAlerts.has(v.stage_index)))
  return (
    <div className="grid gap-3 text-sm">
      <div className="flex flex-wrap gap-x-4 gap-y-1">
        <strong>{plan.origin} → {plan.destination}</strong>
        <span>{Math.round(plan.total_km)} km</span>
        <span>{plan.stages.length} etapas</span>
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
          return (
            <li key={s.index} className="rounded-md border p-2">
              <p className="font-medium">Día {s.index + 1}{s.date ? ` · ${s.date}` : ''}: {s.from_name} → {s.to_name}</p>
              <p className="text-muted-foreground">
                {Math.round(s.km)} km · {s.hours.toFixed(1)} h
                {s.departure && ` · sale ${s.departure.slice(0, 5)}`}
                {s.sunset && ` · atardece ${s.sunset.slice(0, 5)}`}
                {s.gravel_km > 0 && ` · ${Math.round(s.gravel_km)} km de ripio`}
                {s.fuel_stops_km.length > 0 && ` · cargas en ${s.fuel_stops_km.map((k, i) => s.fuel_stop_names?.[i] && s.fuel_stop_names[i] !== '?' ? `${s.fuel_stop_names[i]} (km ${Math.round(k)})` : `km ${Math.round(k)}`).join(', ')}`}
              </p>
              {w && (w.sin_pronostico ? <p className="text-muted-foreground">Clima: sin pronóstico aún</p> : (
                <p className="text-muted-foreground">
                  Clima: viento {w.max_wind_kmh} km/h, ráfagas {w.max_gusts_kmh} km/h, lluvia {w.rain_mm} mm, mín {w.min_temp_c} °C
                </p>
              ))}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
