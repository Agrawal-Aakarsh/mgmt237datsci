const NEIGHBORHOODS = {
  Mission:      [37.757, -122.415, 13],
  SoMa:         [37.781, -122.402, 13],
  'Hayes Valley': [37.775, -122.424, 14],
}

const LAYER_CONFIG = [
  {
    key: 'businesses',
    label: 'Worker Density',
    description: 'Service-industry businesses (restaurants, bars, retail)',
    color: '#f97316',
  },
  {
    key: 'incidents',
    label: 'Safety Incidents',
    description: 'SFPD reports near transit, 8pm–2am',
    color: '#ef4444',
  },
  {
    key: 'transit',
    label: 'Transit Stops',
    description: 'Muni & BART stops, colored by incident count',
    color: '#22d3ee',
  },
]

export default function LayerControls({ layers, onToggle, activeNeighborhood, onNeighborhoodChange }) {
  return (
    <div style={{
      background: 'rgba(19, 21, 31, 0.92)',
      backdropFilter: 'blur(12px)',
      border: '1px solid #1e2130',
      borderRadius: 10,
      padding: 16,
      minWidth: 220,
      boxShadow: '0 4px 24px rgba(0,0,0,0.5)',
    }}>
      <div style={{ fontSize: 11, fontWeight: 600, color: '#475569', letterSpacing: '0.08em', marginBottom: 12 }}>
        MAP LAYERS
      </div>

      {LAYER_CONFIG.map(({ key, label, description, color }) => (
        <div
          key={key}
          onClick={() => onToggle(key)}
          style={{
            display: 'flex', alignItems: 'flex-start', gap: 10,
            padding: '8px 0', cursor: 'pointer',
            borderBottom: '1px solid #1a1d27',
          }}
        >
          <div style={{
            width: 16, height: 16, borderRadius: 4, marginTop: 1, flexShrink: 0,
            background: layers[key] ? color : '#1e2130',
            border: `2px solid ${color}`,
            transition: 'background 0.15s',
          }} />
          <div>
            <div style={{ fontSize: 13, fontWeight: 500, color: layers[key] ? '#f1f5f9' : '#475569' }}>
              {label}
            </div>
            <div style={{ fontSize: 11, color: '#334155', marginTop: 1 }}>
              {description}
            </div>
          </div>
        </div>
      ))}

      <div style={{ fontSize: 11, fontWeight: 600, color: '#475569', letterSpacing: '0.08em', marginTop: 14, marginBottom: 8 }}>
        JUMP TO
      </div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {Object.keys(NEIGHBORHOODS).map(name => (
          <button
            key={name}
            onClick={() => onNeighborhoodChange(name === activeNeighborhood ? null : name)}
            style={{
              background: activeNeighborhood === name ? '#1e3a5f' : '#1e2130',
              border: `1px solid ${activeNeighborhood === name ? '#3b82f6' : '#2e3350'}`,
              borderRadius: 6,
              color: activeNeighborhood === name ? '#93c5fd' : '#8892b0',
              fontSize: 12,
              padding: '5px 10px',
              cursor: 'pointer',
              textAlign: 'left',
              transition: 'all 0.15s',
            }}
          >
            {name}
          </button>
        ))}
      </div>

      {/* Legend */}
      <div style={{ marginTop: 14, paddingTop: 12, borderTop: '1px solid #1a1d27' }}>
        <div style={{ fontSize: 11, fontWeight: 600, color: '#475569', letterSpacing: '0.08em', marginBottom: 8 }}>
          STOP RISK LEVEL
        </div>
        {[['#22c55e', 'Low (0–5 incidents)'], ['#eab308', 'Medium (6–20)'], ['#ef4444', 'High (21+)']].map(([c, label]) => (
          <div key={label} style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
            <div style={{ width: 10, height: 10, borderRadius: '50%', background: c, flexShrink: 0 }} />
            <span style={{ fontSize: 11, color: '#64748b' }}>{label}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
