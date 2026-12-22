import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api, type Bike, type Me } from '@/lib/api'

const selectCls = 'h-9 rounded-md border bg-transparent px-2 text-sm'

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <Label className="grid gap-1 font-normal">{label}{children}</Label>
}

export default function ProfilePage() {
  const qc = useQueryClient()
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<Me>('/me') })
  const [msg, setMsg] = useState('')
  const [bikeMsg, setBikeMsg] = useState('')
  const [editingBike, setEditingBike] = useState<number | null>(null)
  const [accountMsg, setAccountMsg] = useState('')
  const [passwordMsg, setPasswordMsg] = useState('')
  const refresh = () => qc.invalidateQueries({ queryKey: ['me'] })

  const saveAccount = useMutation({
    mutationFn: (f: FormData) => api.put('/me/account', { alias: f.get('alias') }),
    onSuccess: () => { setAccountMsg('Alias guardado'); refresh() },
    onError: (e) => setAccountMsg(e.message),
  })
  const changePassword = async (form: HTMLFormElement) => {
    const f = new FormData(form)
    if (f.get('password') !== f.get('repeat')) return setPasswordMsg('Las contraseñas no coinciden')
    try {
      await api.post('/me/password', { current: f.get('current'), password: f.get('password') })
      form.reset()
      setPasswordMsg('Contraseña cambiada. Cerramos tus otras sesiones.')
    } catch (e) {
      setPasswordMsg((e as Error).message)
    }
  }
  const saveProfile = useMutation({
    mutationFn: (f: FormData) => api.put('/me/profile', {
      max_km_day: Number(f.get('max_km_day')),
      max_hours_day: Number(f.get('max_hours_day')),
      gravel_tolerance: f.get('gravel_tolerance'),
      night_riding: f.get('night_riding') === 'on',
      lodging_pref: f.get('lodging_pref'),
      daily_budget: f.get('daily_budget') ? Number(f.get('daily_budget')) : null,
    }),
    onSuccess: () => { setMsg('Perfil guardado'); refresh() },
    onError: (e) => setMsg(e.message),
  })
  const addBike = useMutation({
    mutationFn: (f: FormData) => api.post('/me/bikes', {
      model: f.get('model'), tank_l: Number(f.get('tank_l')), declared_kml: Number(f.get('declared_kml')),
      gravel_ok: f.get('gravel_ok') === 'on', is_primary: f.get('is_primary') === 'on',
    }),
    onSuccess: refresh,
  })
  const updateBike = useMutation({
    mutationFn: ({ id, form }: { id: number; form: FormData }) => api.put(`/me/bikes/${id}`, {
      model: form.get('model'), tank_l: Number(form.get('tank_l')), declared_kml: Number(form.get('declared_kml')),
      gravel_ok: form.get('gravel_ok') === 'on', is_primary: form.get('is_primary') === 'on',
    }),
    onSuccess: () => { setBikeMsg('Moto actualizada'); setEditingBike(null); refresh() },
    onError: (e) => setBikeMsg(e.message),
  })
  const setPrimary = (b: Bike) => api.put(`/me/bikes/${b.id}`, { ...b, is_primary: true }).then(refresh)
  const delBike = (b: Bike) => api.del(`/me/bikes/${b.id}`).then(refresh)

  if (!me.data) return null
  const p = me.data.profile
  return (
    <main className="mx-auto grid max-w-3xl gap-4 p-4">
      <Card>
        <CardHeader><CardTitle>Mi cuenta</CardTitle></CardHeader>
        <CardContent className="grid gap-6">
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); saveAccount.mutate(new FormData(e.currentTarget)) }}>
            <Field label="Alias (lo que ve la comunidad)"><Input name="alias" required minLength={2} maxLength={40} defaultValue={me.data.alias} /></Field>
            <Field label="Email"><Input value={me.data.email} autoComplete="username" disabled /></Field>
            <div className="flex items-center gap-3 sm:col-span-2">
              <Button type="submit">Guardar alias</Button>
              {accountMsg && <span className="text-sm text-muted-foreground" role="status">{accountMsg}</span>}
            </div>
          </form>
          <form className="grid gap-3 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); changePassword(e.currentTarget) }}>
            <Field label="Contraseña actual"><Input name="current" type="password" required autoComplete="current-password" /></Field>
            <Field label="Nueva (10 o más)"><Input name="password" type="password" required minLength={10} maxLength={200} autoComplete="new-password" /></Field>
            <Field label="Repetí la nueva"><Input name="repeat" type="password" required autoComplete="new-password" /></Field>
            <div className="flex items-center gap-3 sm:col-span-3">
              <Button type="submit">Cambiar contraseña</Button>
              {passwordMsg && <span className="text-sm text-muted-foreground" role="status">{passwordMsg}</span>}
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Cómo viajás</CardTitle></CardHeader>
        <CardContent>
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); saveProfile.mutate(new FormData(e.currentTarget)) }}>
            <Field label="Km por día cómodos"><Input name="max_km_day" type="number" min={50} max={2000} defaultValue={p?.max_km_day} required /></Field>
            <Field label="Horas máximas de manejo"><Input name="max_hours_day" type="number" step="0.5" min={1} max={24} defaultValue={p?.max_hours_day} required /></Field>
            <Field label="Tolerancia al ripio">
              <select name="gravel_tolerance" className={selectCls} defaultValue={p?.gravel_tolerance}>
                <option value="ninguna">Ninguna</option>
                <option value="tramos_cortos">Tramos cortos</option>
                <option value="sin_problema">Sin problema</option>
              </select>
            </Field>
            <Field label="Alojamiento preferido">
              <select name="lodging_pref" className={selectCls} defaultValue={p?.lodging_pref}>
                <option value="camping">Camping</option>
                <option value="hostel">Hostel</option>
                <option value="hotel">Hotel</option>
              </select>
            </Field>
            <Field label="Presupuesto diario (ARS, opcional)"><Input name="daily_budget" type="number" min={0} defaultValue={p?.daily_budget ?? ''} /></Field>
            <Label className="flex items-center gap-2 font-normal"><input type="checkbox" name="night_riding" defaultChecked={p?.night_riding} /> Ruedo de noche si hace falta</Label>
            <div className="flex items-center gap-3 sm:col-span-2">
              <Button type="submit">Guardar</Button>
              {msg && <span className="text-sm text-muted-foreground" role="status">{msg}</span>}
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Mis motos</CardTitle></CardHeader>
        <CardContent className="grid gap-3">
          {me.data.bikes.map((b) => (
            <div key={b.id} className="grid gap-3 rounded-md border p-3 text-sm">
              {editingBike === b.id ? (
                <form className="grid gap-3 sm:grid-cols-3" onSubmit={(e) => {
                  e.preventDefault()
                  setBikeMsg('')
                  updateBike.mutate({ id: b.id, form: new FormData(e.currentTarget) })
                }}>
                  <Field label="Marca y modelo"><Input name="model" required maxLength={100} defaultValue={b.model} /></Field>
                  <Field label="Tanque (L)"><Input name="tank_l" type="number" step="0.1" min={0.1} max={60} required defaultValue={b.tank_l} /></Field>
                  <Field label="Consumo declarado (km/L)"><Input name="declared_kml" type="number" step="0.1" min={0.1} max={80} required defaultValue={b.declared_kml} /></Field>
                  <Label className="flex items-center gap-2 font-normal"><input type="checkbox" name="gravel_ok" defaultChecked={b.gravel_ok} /> Apta ripio</Label>
                  <Label className="flex items-center gap-2 font-normal"><input type="checkbox" name="is_primary" defaultChecked={b.is_primary} /> Moto principal</Label>
                  <div className="flex gap-2 sm:justify-end">
                    <Button type="button" size="sm" variant="ghost" onClick={() => { setEditingBike(null); setBikeMsg('') }}>Cancelar</Button>
                    <Button type="submit" size="sm" disabled={updateBike.isPending}>{updateBike.isPending ? 'Guardando…' : 'Guardar cambios'}</Button>
                  </div>
                </form>
              ) : (
                <div className="flex flex-wrap items-center gap-2">
                  <strong>{b.model}</strong>
                  {b.is_primary && <Badge>Principal</Badge>}
                  <span className="text-muted-foreground">
                    {b.tank_l} L · {b.declared_kml} km/L{b.real_kml && b.fuel_logs >= 3 ? ` (real ${b.real_kml})` : ''}
                    {!b.gravel_ok && ' · no apta ripio'}
                  </span>
                  <span className="ml-auto flex gap-2">
                    <Button size="sm" variant="outline" onClick={() => { setBikeMsg(''); setEditingBike(b.id) }}>Editar</Button>
                    {!b.is_primary && <Button size="sm" variant="outline" onClick={() => setPrimary(b)}>Hacer principal</Button>}
                    <Button size="sm" variant="ghost" onClick={() => delBike(b)}>Borrar</Button>
                  </span>
                </div>
              )}
            </div>
          ))}
          <form className="grid gap-2 sm:grid-cols-3" onSubmit={(e) => { e.preventDefault(); addBike.mutate(new FormData(e.currentTarget)); e.currentTarget.reset() }}>
            <Field label="Marca y modelo"><Input name="model" required placeholder="Yamaha Tenere 700" /></Field>
            <Field label="Tanque (L)"><Input name="tank_l" type="number" step="0.1" min={1} max={60} required /></Field>
            <Field label="Consumo (km/L)"><Input name="declared_kml" type="number" step="0.1" min={1} max={80} required /></Field>
            <Label className="flex items-center gap-2 font-normal"><input type="checkbox" name="gravel_ok" defaultChecked /> Apta ripio</Label>
            <Label className="flex items-center gap-2 font-normal"><input type="checkbox" name="is_primary" /> Principal</Label>
            <Button type="submit" variant="outline">Agregar moto</Button>
          </form>
          {bikeMsg && <p className="text-sm text-muted-foreground" role="status">{bikeMsg}</p>}
        </CardContent>
      </Card>
    </main>
  )
}
