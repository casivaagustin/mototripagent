import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router'
import { api } from '@/lib/api'

/** Link del correo al administrador: aprueba la cuenta al abrirlo (ADR-0023). */
export default function Approve() {
  const { token } = useParams()
  const [message, setMessage] = useState('Aprobando la cuenta…')
  const done = useRef(false)
  useEffect(() => {
    if (done.current) return
    done.current = true
    api.post<{ email: string; alias: string }>(`/auth/approve/${token}`)
      .then((u) => setMessage(`✅ Cuenta aprobada: ${u.alias} (${u.email}). Le avisamos por email.`))
      .catch((e) => setMessage(`No se pudo aprobar: ${e.message}.`))
  }, [token])
  return <main className="p-8"><p role="status">{message}</p></main>
}
