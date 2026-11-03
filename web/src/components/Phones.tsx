import type { Phones as PhonesData } from '@/lib/api'

const GROUPS = [
  { key: 'hospitales', title: '🏥 Hospitales sobre la ruta' },
  { key: 'policia_salud', title: '🚓 Policía y salud' },
  { key: 'rutas', title: '🛣️ Estado de rutas' },
  { key: 'auxilio', title: '🔧 Auxilio mecánico' },
] as const

/** Teléfonos útiles: los nacionales y los de cada provincia que cruza el plan. Links tel: para llamar con un toque. */
export default function Phones({ phones }: { phones: PhonesData }) {
  const tel = (t: string) => `tel:${t.split('·')[0].replace(/[^\d*+]/g, '')}`
  return (
    <details className="rounded-lg border p-3 text-sm">
      <summary className="cursor-pointer font-medium">📞 Teléfonos útiles en el camino</summary>
      <div className="mt-3 grid gap-3">
        <div className="flex flex-wrap gap-2">
          {phones.nacionales.map((p) => (
            <a key={p.telefono} href={tel(p.telefono)} className="rounded-md border px-2 py-1 hover:bg-muted">
              <strong>{p.telefono}</strong> <span className="text-muted-foreground">{p.nombre}</span>
            </a>
          ))}
        </div>
        {phones.provincias.map((prov) => (
          <div key={prov.provincia} className="grid gap-1">
            <p className="font-medium">{prov.provincia}{prov.emergencias.length ? <span className="ml-2 text-xs text-muted-foreground">emergencias: {prov.emergencias.join(' · ')}</span> : null}</p>
            {GROUPS.map(({ key, title }) => prov[key]?.length ? (
              <div key={key}>
                <p className="text-xs text-muted-foreground">{title}</p>
                <ul className="grid gap-0.5">
                  {prov[key]!.map((e, i) => (
                    <li key={i}>
                      {e.nombre} · <a href={tel(e.telefono)} className="underline">{e.telefono}</a>
                      {e.detalle && <span className="text-xs text-muted-foreground"> ({e.detalle})</span>}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null)}
          </div>
        ))}
        <p className="text-xs text-muted-foreground">Ante una emergencia, llamá siempre al 911.</p>
      </div>
    </details>
  )
}
