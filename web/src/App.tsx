import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, Route, Routes } from 'react-router'
import { Button } from '@/components/ui/button'
import { api, type Me } from '@/lib/api'
import Community from '@/pages/Community'
import Join from '@/pages/Join'
import Login from '@/pages/Login'
import OnTrip from '@/pages/OnTrip'
import ProfilePage from '@/pages/Profile'
import Shared from '@/pages/Shared'
import TripPage from '@/pages/Trip'
import Trips from '@/pages/Trips'

export default function App() {
  return (
    <Routes>
      <Route path="/shared/:token" element={<Shared />} />
      <Route path="*" element={<Authed />} />
    </Routes>
  )
}

function Authed() {
  const qc = useQueryClient()
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.get<Me>('/me') })
  if (me.isPending) return <p className="p-8 text-muted-foreground">Cargando…</p>
  if (me.isError) return <Login />

  const logout = async () => {
    await api.post('/auth/logout')
    qc.clear()
  }
  return (
    <div className="min-h-svh bg-background">
      <header className="flex h-12 items-center gap-4 border-b px-4">
        <Link to="/" className="font-semibold">🏍️ MotoTripAgent</Link>
        <nav className="flex gap-3 text-sm">
          <Link to="/">Mis viajes</Link>
          <Link to="/comunidad">Comunidad</Link>
          <Link to="/perfil">Perfil y motos</Link>
        </nav>
        <span className="ml-auto text-sm text-muted-foreground">{me.data.alias}</span>
        <Button variant="outline" size="sm" onClick={logout}>Salir</Button>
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
