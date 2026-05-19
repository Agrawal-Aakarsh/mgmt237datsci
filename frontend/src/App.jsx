import { useState, useEffect } from 'react'
import Map from './components/Map.jsx'
import PolicyPanel from './components/PolicyPanel.jsx'
import LayerControls from './components/LayerControls.jsx'
import Header from './components/Header.jsx'

export default function App() {
  const [layers, setLayers] = useState({
    businesses: true,
    incidents: true,
    transit: true,
  })
  const [meta, setMeta] = useState(null)
  const [activeNeighborhood, setActiveNeighborhood] = useState(null)

  useEffect(() => {
    fetch('/data/meta.json')
      .then(r => r.json())
      .then(setMeta)
      .catch(() => {})
  }, [])

  const toggleLayer = (key) =>
    setLayers(prev => ({ ...prev, [key]: !prev[key] }))

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      <Header meta={meta} />
      <div style={{ display: 'flex', flex: 1, overflow: 'hidden', position: 'relative' }}>
        <Map
          layers={layers}
          activeNeighborhood={activeNeighborhood}
        />
        {/* Floating controls (top-right, over map) */}
        <div style={{
          position: 'absolute', top: 16, right: 16, zIndex: 1000,
          display: 'flex', flexDirection: 'column', gap: 12,
        }}>
          <LayerControls
            layers={layers}
            onToggle={toggleLayer}
            activeNeighborhood={activeNeighborhood}
            onNeighborhoodChange={setActiveNeighborhood}
          />
        </div>
        {/* Policy Panel (left side, over map) */}
        <PolicyPanel meta={meta} activeNeighborhood={activeNeighborhood} />
      </div>
    </div>
  )
}
