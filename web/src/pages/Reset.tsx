import { useState } from 'react'
import { Link, useLocation } from 'react-router'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'

/** Link del correo de recuperación: el token viene en el # (ADR-0024). */
export default function Reset() {
  const token = useLocation().hash.slice(1)
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)

  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError('')
    const f = new FormData(e.currentTarget)
    if (f.get('password') !== f.get('repeat')) return setError('Las contraseñas no coinciden')
    try {
      await api.post('/auth/reset', { token, password: f.get('password') })
      setDone(true)
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <main className="grid min-h-svh place-items-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader><CardTitle>Elegí una contraseña nueva</CardTitle></CardHeader>
        <CardContent>
          {done ? <p role="status">Listo, ya la cambiamos. <Link className="underline" to="/">Entrar</Link></p> : (
            <form onSubmit={submit} className="grid gap-3">
              <Label className="grid gap-1">Contraseña nueva (10 caracteres o más)
                <Input name="password" type="password" required minLength={10} maxLength={200} autoComplete="new-password" />
              </Label>
              <Label className="grid gap-1">Repetila
                <Input name="repeat" type="password" required autoComplete="new-password" />
              </Label>
              {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
              <Button type="submit">Guardar</Button>
              <Link className="text-center text-sm underline" to="/">Volver</Link>
            </form>
          )}
        </CardContent>
      </Card>
    </main>
  )
}
