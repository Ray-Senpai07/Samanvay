import { useEffect, useRef, useState } from 'react'
import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { STATUS_COLORS, TYPE_ICONS } from '../lib/format.js'

// MapLibre with OSM raster tiles (URL comes from .env via /api/config).
// Sectors = coloured circles (density level). Incidents = pins coloured by status.
export default function MapView({ config, sectors = [], incidents = [], selectedId, onSelect }) {
  const box = useRef(null)
  const map = useRef(null)
  const pins = useRef(new Map())
  const labels = useRef([])
  const [ready, setReady] = useState(false)

  useEffect(() => {
    const m = new maplibregl.Map({
      container: box.current,
      style: {
        version: 8,
        sources: {
          osm: { type: 'raster', tiles: [config.map_tile_url], tileSize: 256, maxzoom: 19, attribution: config.map_attribution },
        },
        layers: [{ id: 'osm', type: 'raster', source: 'osm' }],
      },
      center: [85.8265, 19.809],
      zoom: 15,
    })
    m.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    m.on('load', () => {
      m.addSource('sectors', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } })
      m.addLayer({
        id: 'sector-circles',
        type: 'circle',
        source: 'sectors',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['zoom'], 13, 8, 15, 22, 17, 60],
          'circle-color': ['get', 'color'],
          'circle-opacity': 0.35,
          'circle-stroke-color': ['get', 'color'],
          'circle-stroke-width': 3,
        },
      })
      setReady(true)
    })
    map.current = m
    return () => {
      m.remove()
      map.current = null
      pins.current.clear()
      labels.current = []
    }
  }, [config.map_tile_url, config.map_attribution])

  // Sector circles + name labels
  useEffect(() => {
    const m = map.current
    if (!ready || !m) return
    m.getSource('sectors').setData({
      type: 'FeatureCollection',
      features: sectors.map((s) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [s.lng, s.lat] },
        properties: { id: s.id, color: s.color || '#2e7d32' },
      })),
    })
    if (labels.current.length !== sectors.length) {
      labels.current.forEach((l) => l.remove())
      labels.current = sectors.map((s) => {
        const el = document.createElement('div')
        el.className = 'sector-label'
        return new maplibregl.Marker({ element: el, anchor: 'top', offset: [0, 14] }).setLngLat([s.lng, s.lat]).addTo(m)
      })
      if (sectors.length) {
        const b = new maplibregl.LngLatBounds()
        sectors.forEach((s) => b.extend([s.lng, s.lat]))
        m.fitBounds(b, { padding: { top: 60, bottom: 60, left: 130, right: 130 }, maxZoom: 16, duration: 0 })
      }
    }
    sectors.forEach((s, idx) => {
      labels.current[idx].getElement().textContent = `${s.name} · ${Number(s.density).toFixed(1)}`
    })
  }, [ready, sectors])

  // Incident pins
  useEffect(() => {
    const m = map.current
    if (!ready || !m) return
    const seen = new Set()
    incidents.forEach((i) => {
      seen.add(i.id)
      let pin = pins.current.get(i.id)
      if (!pin) {
        const el = document.createElement('button')
        el.className = 'pin'
        el.addEventListener('click', (e) => {
          e.stopPropagation()
          onSelect?.(el.dataset.id)
        })
        pin = new maplibregl.Marker({ element: el, anchor: 'bottom' }).setLngLat([i.lng, i.lat]).addTo(m)
        pins.current.set(i.id, pin)
      }
      const el = pin.getElement()
      el.dataset.id = i.id
      el.textContent = TYPE_ICONS[i.type] || '❗'
      el.title = `${i.type} · ${i.status} · ${i.sector_name}`
      el.style.background = STATUS_COLORS[i.status]
      el.classList.toggle('selected', i.id === selectedId)
      el.classList.toggle('pulse', i.status === 'REPORTED' || i.status === 'ASSIGNED')
    })
    for (const [id, pin] of pins.current) {
      if (!seen.has(id)) {
        pin.remove()
        pins.current.delete(id)
      }
    }
  }, [ready, incidents, selectedId, onSelect])

  return <div ref={box} className="map" />
}
