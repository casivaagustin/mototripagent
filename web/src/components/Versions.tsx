import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import PlanView from '@/components/PlanView'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { api, type Draft } from '@/lib/api'

type Version = { version: number; reason: string | null; approved_at: string | null; plan: Draft }

/** Historial de versiones del plan (F-07, F-11): qué cambió en cada una. */
export default function Versions({ tripId, current }: { tripId: number; current: number | null }) {
  const versions = useQuery({ queryKey: ['versions', tripId, current], queryFn: () => api.get<Version[]>(`/trips/${tripId}/versions`) })
  const [open, setOpen] = useState<number | null>(null)
  if (!versions.data || versions.data.length < 2) return null
  const shown = versions.data.find((v) => v.version === open)
  return (
    <Card>
      <CardHeader><CardTitle>Versiones del plan</CardTitle></CardHeader>
      <CardContent className="grid gap-2 text-sm">
        {versions.data.map((v, i) => {
          const prev = versions.data[i - 1]?.plan.plan
          const changed = prev ? v.plan.plan.stages.filter((s, j) => prev.stages[j]?.to_name !== s.to_name || prev.stages[j]?.km !== s.km).length : 0
          return (
            <button key={v.version} type="button" onClick={() => setOpen(open === v.version ? null : v.version)}
              className={`rounded border p-2 text-left hover:bg-muted ${open === v.version ? 'border-primary' : ''}`}>
              <strong>v{v.version}</strong>{v.version === current && ' (vigente)'} · {v.reason ?? ''}
              {v.approved_at && ` · ${new Date(v.approved_at).toLocaleString('es-AR')}`}
              {prev && ` · ${changed} etapa(s) distintas`}
            </button>
          )
        })}
        {shown && <PlanView draft={shown.plan} />}
      </CardContent>
    </Card>
  )
}
