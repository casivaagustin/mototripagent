import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'

export default function Login() {
  const qc = useQueryClient()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [error, setError] = useState('')

  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError('')
    const f = Object.fromEntries(new FormData(e.currentTarget))
    try {
      await api.post(mode === 'login' ? '/auth/login' : '/auth/register', f)
      qc.invalidateQueries({ queryKey: ['me'] })
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <div className="grid min-h-svh place-items-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>🏍️ MotoTripAgent</CardTitle>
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
            <div className="grid gap-1">
              <Label htmlFor="password">Contraseña</Label>
              <Input id="password" name="password" type="password" required minLength={mode === 'register' ? 10 : 1}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'} />
            </div>
            {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
            <Button type="submit">{mode === 'login' ? 'Entrar' : 'Crear cuenta'}</Button>
            <Button type="button" variant="link" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
              {mode === 'login' ? '¿No tenés cuenta? Registrate' : 'Ya tengo cuenta'}
            </Button>
            {mode === 'login' && <p className="text-xs text-muted-foreground">Demo: demo@mototripagent.local / demo-moto-2026</p>}
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
