import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Route, Routes } from 'react-router'
import { Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api, type Me } from '@/lib/api'
import Approve from '@/pages/Approve'
import Community from '@/pages/Community'
import Join from '@/pages/Join'
import Login from '@/pages/Login'
import OnTrip from '@/pages/OnTrip'
import ProfilePage from '@/pages/Profile'
import Reset from '@/pages/Reset'
import Shared from '@/pages/Shared'
import TripPage from '@/pages/Trip'
import Trips from '@/pages/Trips'

export default function App() {
  const [dark, setDark] = useState(() => {
    try {
      return window.localStorage.getItem('mototrip-theme') !== 'light'
    } catch {
      return true
    }
  })

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    document.documentElement.style.colorScheme = dark ? 'dark' : 'light'
    try {
      window.localStorage.setItem('mototrip-theme', dark ? 'dark' : 'light')
    } catch {
      // The theme still works for this session when storage is unavailable.
    }
  }, [dark])

  return (
    <div className="min-h-svh bg-background text-foreground transition-colors duration-300">
      <Routes>
        <Route path="/shared/:token" element={<Shared />} />
        <Route path="/aprobar/:token" element={<Approve />} />
        <Route path="/restablecer" element={<Reset />} />
        <Route path="*" element={<Authed dark={dark} onToggleTheme={() => setDark((value) => !value)} />} />
      </Routes>
    </div>
  )
}

function Authed({ dark, onToggleTheme }: { dark: boolean; onToggleTheme: () => void }) {
  const qc = useQueryClient()
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<Me>('/me') })
  if (me.isPending) return <p className="p-8 text-muted-foreground">Cargando…</p>
  if (me.isError) return <Login dark={dark} onToggleTheme={onToggleTheme} />

  const logout = async () => {
    await api.post('/auth/logout')
    qc.clear()
  }
  return (
    <div className="min-h-svh bg-background">
      <header className="sticky top-0 z-40 border-b border-border/70 bg-background/90 px-4 backdrop-blur-xl">
        <div className="mx-auto flex min-h-16 max-w-6xl items-center gap-5">
        <Link to="/" className="flex shrink-0 items-center gap-2.5 font-semibold tracking-tight">
          <span className="grid size-9 place-items-center rounded-xl bg-primary"><img src="/favicon.svg?v=3" alt="" className="size-6" /></span>
          <span className="brand-name">MotoTrip<span className="text-primary">Agent</span></span>
        </Link>
        <nav className="flex items-center gap-1 text-sm">
          <Link className="nav-link" to="/">Mis viajes</Link>
          <Link className="nav-link" to="/comunidad">Comunidad</Link>
          <Link className="nav-link" to="/perfil">Perfil y motos</Link>
        </nav>
        <span className="ml-auto hidden text-sm text-muted-foreground sm:inline">{me.data.alias}{me.data.is_admin && ' · Administrador'}</span>
        <Button variant="ghost" size="icon" aria-label={dark ? 'Activar modo claro' : 'Activar modo oscuro'} title={dark ? 'Modo claro' : 'Modo oscuro'} onClick={onToggleTheme}>
          {dark ? <Sun /> : <Moon />}
        </Button>
        <Button variant="outline" size="sm" onClick={logout}>Salir</Button>
        </div>
      </header>
      <Routes>
        <Route path="/" element={<Trips />} />
        <Route path="/perfil" element={<ProfilePage />} />
        <Route path="/viajes/:id" element={<TripPage />} />
        <Route path="/viajes/:id/en-viaje" element={<OnTrip />} />
        <Route path="/comunidad" element={<Community />} />
        <Route path="/unirse/:token" element={<Join />} />
      </Routes>
    </div>
  )
}
