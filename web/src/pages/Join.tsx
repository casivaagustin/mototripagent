import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { api } from '@/lib/api'

export default function Join() {
  const { token } = useParams()
  const nav = useNavigate()
  const [error, setError] = useState('')
  const done = useRef(false)
  useEffect(() => {
    if (done.current) return
    done.current = true
    api.post<{ trip_id: number }>(`/join/${token}`)
      .then((r) => nav(`/viajes/${r.trip_id}`, { replace: true }))
      .catch((e) => setError(e.message))
  }, [token, nav])
  return <main className="p-8">{error ? <p role="alert">{error}</p> : <p>Sumándote al viaje…</p>}</main>
}
