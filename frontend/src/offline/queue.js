// Offline write queue (IndexedDB via idb).
//
// Every field write (report, acknowledge, resolve, checklist) is saved here FIRST,
// then sent. If the network is down it simply waits. On the browser "online"
// event, on app start, and every 10s, we send pending items in their original
// order. Each item carries a client UUID, so a retry the server has already
// seen is ignored there: sending twice is always safe.
import { openDB } from 'idb'

const dbPromise = openDB('samanvay', 1, {
  upgrade(db) {
    db.createObjectStore('outbox', { keyPath: 'seq', autoIncrement: true })
  },
})

const listeners = new Set()
let flushing = false

export function subscribe(fn) {
  listeners.add(fn)
  allItems().then(fn)
  return () => listeners.delete(fn)
}

async function emit() {
  const items = await allItems()
  listeners.forEach((fn) => fn(items))
}

export async function allItems() {
  return (await dbPromise).getAll('outbox')
}

/** Save a write locally, then try to send it. */
export async function enqueue({ kind, label, url, body, ref }) {
  const db = await dbPromise
  const item = {
    kind, // report | acknowledge | resolve | checklist
    label, // human-readable text for the Outbox list
    url,
    body,
    ref, // incident or checklist id this item is about
    status: 'pending', // pending -> synced | failed
    created_at: new Date().toISOString(),
    error: null,
  }
  item.seq = await db.add('outbox', item)
  await emit()
  flush()
  return item
}

/** Send pending items in order. Stops at the first network/server error to keep order. */
export async function flush() {
  if (flushing) return
  flushing = true
  try {
    const db = await dbPromise
    const pending = (await db.getAll('outbox')).filter((i) => i.status === 'pending').sort((a, b) => a.seq - b.seq)
    for (const item of pending) {
      let res
      try {
        res = await fetch(item.url, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(item.body),
        })
      } catch {
        break // offline: try again later, order preserved
      }
      if (res.ok) {
        item.status = 'synced'
        item.synced_at = new Date().toISOString()
      } else if (res.status >= 500 || res.status === 408 || res.status === 429) {
        break // server trouble: retry later
      } else {
        const data = await res.json().catch(() => ({}))
        item.status = 'failed' // a 4xx will never succeed; don't block the rest of the queue
        item.error = data.detail ? String(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail)) : res.statusText
      }
      await db.put('outbox', item)
      await emit()
    }
  } finally {
    flushing = false
  }
}

export async function clearDone() {
  const db = await dbPromise
  const tx = db.transaction('outbox', 'readwrite')
  for (const item of await tx.store.getAll()) {
    if (item.status !== 'pending') await tx.store.delete(item.seq)
  }
  await tx.done
  await emit()
}

let started = false
export function startAutoSync() {
  if (started) return
  started = true
  window.addEventListener('online', flush)
  flush()
  setInterval(flush, 10000)
}
