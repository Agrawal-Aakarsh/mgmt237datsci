import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Load leaflet.heat dynamically (no npm package — import via script)
async function loadLeafletHeat() {
  if (window.L && window.L.heatLayer) return
  await new Promise((resolve, reject) => {
    const s = document.createElement('script')
    s.src = 'https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js'
    s.onload = resolve
    s.onerror = reject
    document.head.appendChild(s)
  })
}

const NEIGHBORHOOD_VIEWS = {
  Mission:        { center: [37.757, -122.415], zoom: 14 },
  SoMa:           { center: [37.781, -122.402], zoom: 14 },
  'Hayes Valley': { center: [37.775, -122.424], zoom: 15 },
}

const RISK_COLORS = {
  low:    '#22c55e',
  medium: '#eab308',
  high:   '#ef4444',
}

function stopIcon(risk, type) {
  const color = RISK_COLORS[risk] || '#94a3b8'
  const size  = type === 'BART' ? 14 : 10
  const html  = `<div style="
    width:${size}px;height:${size}px;border-radius:50%;
    background:${color};border:2px solid #0f1117;
    box-shadow:0 0 6px ${color}88;
  "></div>`
  return L.divIcon({ html, className: '', iconSize: [size, size], iconAnchor: [size/2, size/2] })
}

export default function Map({ layers, activeNeighborhood }) {
  const mapRef     = useRef(null)
  const mapObj     = useRef(null)
  const heatBizRef = useRef(null)
  const heatIncRef = useRef(null)
  const stopLayRef = useRef(null)

  // Initialize map once
  useEffect(() => {
    if (mapObj.current) return
    const map = L.map(mapRef.current, {
      center: [37.773, -122.410],
      zoom: 13,
      zoomControl: false,
    })

    L.tileLayer(
      'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
      {
        attribution: '&copy; <a href="https://carto.com/">CARTO</a>',
        subdomains: 'abcd',
        maxZoom: 19,
      }
    ).addTo(map)

    L.control.zoom({ position: 'bottomright' }).addTo(map)
    mapObj.current = map

    // Load data after map is ready
    loadLeafletHeat().then(() => loadAllLayers(map))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Jump to neighborhood
  useEffect(() => {
    if (!mapObj.current || !activeNeighborhood) return
    const view = NEIGHBORHOOD_VIEWS[activeNeighborhood]
    if (view) mapObj.current.flyTo(view.center, view.zoom, { duration: 1 })
  }, [activeNeighborhood])

  // Toggle layer visibility
  useEffect(() => {
    if (!mapObj.current) return
    if (heatBizRef.current) {
      layers.businesses
        ? mapObj.current.addLayer(heatBizRef.current)
        : mapObj.current.removeLayer(heatBizRef.current)
    }
    if (heatIncRef.current) {
      layers.incidents
        ? mapObj.current.addLayer(heatIncRef.current)
        : mapObj.current.removeLayer(heatIncRef.current)
    }
    if (stopLayRef.current) {
      layers.transit
        ? mapObj.current.addLayer(stopLayRef.current)
        : mapObj.current.removeLayer(stopLayRef.current)
    }
  }, [layers])

  async function loadAllLayers(map) {
    try {
      const [bizGeo, incGeo, stopGeo] = await Promise.all([
        fetch('/data/service_businesses.geojson').then(r => r.json()),
        fetch('/data/safety_incidents.geojson').then(r => r.json()),
        fetch('/data/transit_stops.geojson').then(r => r.json()),
      ])

      // Layer 1 — Business worker density heatmap (orange/amber)
      const bizPoints = bizGeo.features.map(f => [
        f.geometry.coordinates[1],
        f.geometry.coordinates[0],
        f.properties.intensity || 0.6,
      ])
      heatBizRef.current = window.L.heatLayer(bizPoints, {
        radius: 25,
        blur: 20,
        maxZoom: 17,
        gradient: { 0.0: 'transparent', 0.3: '#7c3aed', 0.6: '#f97316', 1.0: '#fbbf24' },
      }).addTo(map)

      // Layer 2 — Safety incident heatmap (red)
      const incPoints = incGeo.features.map(f => [
        f.geometry.coordinates[1],
        f.geometry.coordinates[0],
        f.properties.intensity || 0.8,
      ])
      heatIncRef.current = window.L.heatLayer(incPoints, {
        radius: 22,
        blur: 18,
        maxZoom: 17,
        gradient: { 0.0: 'transparent', 0.2: '#7f1d1d55', 0.5: '#dc262688', 1.0: '#ef4444' },
      }).addTo(map)

      // Layer 3 — Transit stop markers
      stopLayRef.current = L.layerGroup()
      stopGeo.features.forEach(f => {
        const { name, risk, type, incident_count, neighborhood } = f.properties
        const [lon, lat] = f.geometry.coordinates
        const marker = L.marker([lat, lon], { icon: stopIcon(risk, type) })
        marker.bindPopup(`
          <div style="min-width:160px">
            <div style="font-weight:700;font-size:13px;margin-bottom:6px">${name}</div>
            <div style="font-size:11px;color:#94a3b8;margin-bottom:4px">${type} · ${neighborhood}</div>
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-top:6px">
              <span>Nighttime incidents</span>
              <strong style="color:${RISK_COLORS[risk]}">${incident_count}</strong>
            </div>
            <div style="display:flex;justify-content:space-between;font-size:12px;margin-top:4px">
              <span>Risk level</span>
              <strong style="color:${RISK_COLORS[risk]};text-transform:uppercase">${risk}</strong>
            </div>
          </div>
        `)
        stopLayRef.current.addLayer(marker)
      })
      stopLayRef.current.addTo(map)

    } catch (err) {
      console.error('Failed to load map layers:', err)
    }
  }

  return (
    <div
      ref={mapRef}
      style={{ flex: 1, width: '100%', height: '100%', zIndex: 0 }}
    />
  )
}
