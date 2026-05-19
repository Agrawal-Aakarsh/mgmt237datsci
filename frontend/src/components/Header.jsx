export default function Header({ meta }) {
  const updated = meta?.generated_at
    ? new Date(meta.generated_at).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
    : null

  return (
    <div style={{
      background: '#13151f',
      borderBottom: '1px solid #1e2130',
      padding: '10px 20px',
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'space-between',
      flexShrink: 0,
      zIndex: 1001,
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div style={{
          width: 8, height: 8, borderRadius: '50%',
          background: '#f97316', boxShadow: '0 0 6px #f97316',
        }} />
        <span style={{ fontWeight: 700, fontSize: 15, letterSpacing: '0.02em', color: '#f1f5f9' }}>
          SF After Hours
        </span>
        <span style={{
          fontSize: 12, color: '#64748b',
          borderLeft: '1px solid #1e2130', paddingLeft: 12,
        }}>
          Late-Night Worker Safety — Policymaker Dashboard
        </span>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
        {meta && (
          <span style={{ fontSize: 11, color: '#475569' }}>
            {meta.stats?.total_incidents?.toLocaleString()} incidents · {meta.stats?.total_businesses?.toLocaleString()} businesses · {meta.stats?.total_stops} stops
          </span>
        )}
        {updated && (
          <span style={{
            fontSize: 11, color: '#334155',
            background: '#1e2130', padding: '3px 8px', borderRadius: 4,
          }}>
            Updated {updated}
          </span>
        )}
      </div>
    </div>
  )
}
