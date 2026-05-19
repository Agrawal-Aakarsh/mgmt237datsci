const CORRIDORS = [
  {
    name: 'Civic Center / SoMa',
    neighborhood: 'SoMa',
    demand: 'High',
    risk: 'High',
    workers: '~3,800',
    intervention: 'Late-night ambassador program + BART station lighting',
    priority: 1,
    color: '#ef4444',
  },
  {
    name: 'Mission / 16th St BART',
    neighborhood: 'Mission',
    demand: 'High',
    risk: 'High',
    workers: '~2,900',
    intervention: 'Transit buddy matching + street lighting audit',
    priority: 2,
    color: '#f97316',
  },
  {
    name: 'Hayes Valley / Market St',
    neighborhood: 'Hayes Valley',
    demand: 'Medium',
    risk: 'Medium',
    workers: '~1,100',
    intervention: 'Designated safe meetup points near Muni stops',
    priority: 3,
    color: '#eab308',
  },
]

const badge = (label, color) => (
  <span style={{
    background: color + '22', color, border: `1px solid ${color}44`,
    borderRadius: 4, fontSize: 10, padding: '2px 6px', fontWeight: 600,
  }}>
    {label}
  </span>
)

export default function PolicyPanel({ meta, activeNeighborhood }) {
  const corridors = activeNeighborhood
    ? CORRIDORS.filter(c => c.neighborhood === activeNeighborhood)
    : CORRIDORS

  return (
    <div style={{
      position: 'absolute', left: 16, top: 16, zIndex: 1000,
      width: 280,
      background: 'rgba(19, 21, 31, 0.92)',
      backdropFilter: 'blur(12px)',
      border: '1px solid #1e2130',
      borderRadius: 10,
      padding: 16,
      boxShadow: '0 4px 24px rgba(0,0,0,0.5)',
      maxHeight: 'calc(100vh - 100px)',
      overflowY: 'auto',
    }}>
      <div style={{ fontSize: 11, fontWeight: 600, color: '#475569', letterSpacing: '0.08em', marginBottom: 4 }}>
        POLICY BRIEF
      </div>
      <div style={{ fontSize: 13, color: '#94a3b8', marginBottom: 14, lineHeight: 1.5 }}>
        Corridors where late-night safety improvements would unlock extended business hours.
      </div>

      {meta && (
        <div style={{
          display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 14,
        }}>
          {[
            ['Nighttime Incidents', meta.stats?.total_incidents?.toLocaleString()],
            ['High-Risk Stops', meta.stats?.high_risk_stops],
            ['Service Businesses', meta.stats?.total_businesses?.toLocaleString()],
            ['Neighborhoods', meta.neighborhoods?.length],
          ].map(([label, val]) => (
            <div key={label} style={{
              background: '#1e2130', borderRadius: 6, padding: '8px 10px',
              border: '1px solid #2e3350',
            }}>
              <div style={{ fontSize: 18, fontWeight: 700, color: '#f1f5f9' }}>{val}</div>
              <div style={{ fontSize: 10, color: '#475569', marginTop: 2 }}>{label}</div>
            </div>
          ))}
        </div>
      )}

      <div style={{ fontSize: 11, fontWeight: 600, color: '#475569', letterSpacing: '0.08em', marginBottom: 10 }}>
        TOP PILOT CORRIDORS
      </div>

      {corridors.map(c => (
        <div key={c.name} style={{
          background: '#1a1d27',
          border: `1px solid ${c.color}33`,
          borderLeft: `3px solid ${c.color}`,
          borderRadius: 8,
          padding: 12,
          marginBottom: 10,
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 6 }}>
            <span style={{ fontSize: 13, fontWeight: 600, color: '#f1f5f9' }}>{c.name}</span>
            <span style={{ fontSize: 10, color: '#64748b' }}>#{c.priority}</span>
          </div>
          <div style={{ display: 'flex', gap: 6, marginBottom: 8, flexWrap: 'wrap' }}>
            {badge(`Demand: ${c.demand}`, '#f97316')}
            {badge(`Risk: ${c.risk}`, '#ef4444')}
          </div>
          <div style={{ fontSize: 11, color: '#64748b', marginBottom: 4 }}>
            Est. workers leaving after 10pm: <strong style={{ color: '#94a3b8' }}>{c.workers}</strong>
          </div>
          <div style={{ fontSize: 11, color: '#94a3b8', lineHeight: 1.5 }}>
            <span style={{ color: '#475569' }}>Recommended: </span>{c.intervention}
          </div>
        </div>
      ))}

      <div style={{
        marginTop: 14, padding: 12,
        background: '#0f172a', border: '1px solid #1e3a5f', borderRadius: 8,
      }}>
        <div style={{ fontSize: 11, fontWeight: 600, color: '#3b82f6', marginBottom: 6 }}>
          PROPOSED POLICY TEST
        </div>
        <div style={{ fontSize: 11, color: '#64748b', lineHeight: 1.6 }}>
          6-month Late-Night Safe Commute Pilot in top 2 corridors. Evaluate via difference-in-differences: compare change in business closing times vs. matched control corridors.
        </div>
      </div>
    </div>
  )
}
