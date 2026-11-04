import { Phone } from 'lucide-react'
import type { PhoneEntry, Phones as PhonesData } from '@/lib/api'

const GROUPS = [
  { key: 'hospitales', title: 'Hospitales y salud' },
  { key: 'policia_salud', title: 'Policía y emergencias' },
  { key: 'rutas', title: 'Estado de rutas' },
  { key: 'auxilio', title: 'Auxilio mecánico' },
] as const

function callLink(phone: string) {
  return `tel:${phone.split('·')[0].replace(/[^\d*+]/g, '')}`
}

function Contact({ contact, emoji = '📍' }: { contact: PhoneEntry; emoji?: string }) {
  return (
    <li className="flex items-center justify-between gap-3 rounded-md border bg-card px-3 py-2.5">
      <span className="flex min-w-0 items-start gap-2">
        <span aria-hidden="true" className="mt-0.5">{emoji}</span>
        <span className="min-w-0">
          <span className="block font-medium">{contact.nombre}</span>
          {contact.detalle && <span className="mt-0.5 block text-xs text-muted-foreground">{contact.detalle}</span>}
        </span>
      </span>
      <a href={callLink(contact.telefono)} className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-secondary px-2.5 py-1.5 font-semibold tabular-nums text-secondary-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label={`Llamar a ${contact.nombre}: ${contact.telefono}`}>
        <Phone aria-hidden="true" className="size-3.5" />{contact.telefono}
      </a>
    </li>
  )
}

/** Contactos nacionales y provinciales del plan, con accesos directos para llamar. */
export default function Phones({ phones }: { phones: PhonesData }) {
  const provincesWithContacts = phones.provincias.filter((province) =>
    province.emergencias.length || GROUPS.some(({ key }) => province[key]?.length),
  )

  return (
    <section aria-labelledby="phones-title" className="overflow-hidden rounded-lg border bg-card">
      <header className="border-b bg-muted/40 px-4 py-3">
        <h2 id="phones-title" className="font-semibold">Teléfonos útiles en el camino</h2>
        <p className="mt-0.5 text-xs text-muted-foreground">Contactos para las provincias del recorrido. Tocá un número para llamar.</p>
      </header>
      <div className="grid gap-4 p-4">
        <a href="tel:911" className="flex items-center justify-between gap-3 rounded-md border border-destructive/30 bg-destructive/5 px-3 py-2.5 hover:bg-destructive/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
          <span><span className="block text-xs font-medium text-muted-foreground">Emergencias</span><span className="font-semibold">Policía, bomberos y ambulancia</span></span>
          <span className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-destructive px-3 py-2 font-bold tabular-nums text-destructive-foreground"><Phone aria-hidden="true" className="size-4" />911</span>
        </a>

        {phones.nacionales.length > 0 && <div className="grid gap-2">
          <h3 className="text-sm font-semibold">Líneas nacionales</h3>
          <ul className="grid gap-2 sm:grid-cols-2">{phones.nacionales.map((contact) => <Contact key={`${contact.telefono}-${contact.nombre}`} contact={contact} />)}</ul>
        </div>}

        {provincesWithContacts.length > 0 && <div className="grid gap-2">
          <h3 className="text-sm font-semibold">Por provincia</h3>
          <div className="grid gap-2">
            {provincesWithContacts.map((province) => <details key={province.provincia} className="rounded-md border px-3 py-2">
              <summary className="cursor-pointer font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">{province.provincia}<span className="ml-2 text-xs font-normal text-muted-foreground">Ver contactos</span></summary>
              <div className="mt-3 grid gap-3">
                {province.emergencias.length > 0 && <div>
                  <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Emergencias provinciales</h4>
                  <ul className="grid gap-2">{province.emergencias.map((phone) => <li key={phone} className="flex items-center justify-between gap-3 rounded-md border bg-card px-3 py-2.5"><span className="font-medium">🚨 Emergencias</span><a href={callLink(phone)} className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-secondary px-2.5 py-1.5 font-semibold tabular-nums text-secondary-foreground hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" aria-label={`Llamar a emergencias: ${phone}`}><Phone aria-hidden="true" className="size-3.5" />{phone}</a></li>)}</ul>
                </div>}
                {GROUPS.map(({ key, title }) => province[key]?.length ? <div key={key}>
                  <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{title}</h4>
                  <ul className="grid gap-2">{province[key]!.map((contact, index) => <Contact key={`${contact.telefono}-${index}`} contact={contact} emoji={key === 'hospitales' ? '🏥' : key === 'policia_salud' ? '🚓' : key === 'rutas' ? '🛣️' : '🔧'} />)}</ul>
                </div> : null)}
              </div>
            </details>)}
          </div>
        </div>}
      </div>
    </section>
  )
}
