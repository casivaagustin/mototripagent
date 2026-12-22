import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'

export default function Login({ dark, onToggleTheme }: { dark: boolean; onToggleTheme: () => void }) {
  const qc = useQueryClient()
  const [mode, setMode] = useState<'login' | 'register' | 'forgot'>('login')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const go = (m: typeof mode) => { setMode(m); setError(''); setNotice('') }

  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError('')
    setNotice('')
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      await api.post(`/auth/${mode}`, f)
      if (mode === 'register') {
        setMode('login')
        setNotice('Recibimos tu pedido. Cuando aprobemos tu cuenta te avisamos por email y vas a poder entrar.')
      } else if (mode === 'forgot') {
        setMode('login')
        setNotice('Si hay una cuenta con ese email, te mandamos un link para elegir una contraseña nueva. Vence en una hora.')
      } else qc.invalidateQueries({ queryKey: ['me'] })
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <div className="relative grid min-h-svh place-items-center overflow-hidden p-4">
      <div className="login-glow pointer-events-none absolute inset-0" />
      <Button className="absolute right-5 top-5" variant="outline" size="icon" aria-label={dark ? 'Activar modo claro' : 'Activar modo oscuro'} onClick={onToggleTheme}>
        {dark ? <Sun /> : <Moon />}
      </Button>
      <Card className="relative w-full max-w-sm border-border/70 shadow-2xl shadow-black/10">
        <CardHeader>
          <div className="mb-2 grid size-12 place-items-center rounded-2xl bg-primary"><img src="/favicon.svg?v=3" alt="" className="size-8" /></div>
          <CardTitle className="text-xl tracking-tight">MotoTripAgent</CardTitle>
          <p className="text-sm text-muted-foreground">Planificá tu viaje en moto pensando como motero.</p>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="grid gap-3">
            <div className="grid gap-1">
              <Label htmlFor="email">Email</Label>
              <Input id="email" name="email" type="email" required autoComplete="email" />
            </div>
            {mode === 'register' && (
              <div className="grid gap-1">
                <Label htmlFor="alias">Alias (lo que ve la comunidad)</Label>
                <Input id="alias" name="alias" required minLength={2} maxLength={40} />
              </div>
            )}
            {mode !== 'forgot' && <div className="grid gap-1">
              <Label htmlFor="password">Contraseña</Label>
              <Input id="password" name="password" type="password" required minLength={mode === 'register' ? 10 : 1}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
            </div>}
            {notice && <p role="status" className="text-sm">{notice}</p>}
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <Button type="submit">{{ login: 'Entrar', register: 'Pedir cuenta', forgot: 'Mandame el link' }[mode]}</Button>
            {mode === 'login' && <Button type="button" variant="link" onClick={() => go('forgot')}>Olvidé mi contraseña</Button>}
            <Button type="button" variant="link" onClick={() => go(mode === 'login' ? 'register' : 'login')}>
              {{ login: '¿No tenés cuenta? Registrate', register: 'Ya tengo cuenta', forgot: 'Volver' }[mode]}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
