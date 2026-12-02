/* Offline-first field reporting: reports are stored in IndexedDB and pushed to the API when
   the network is back. `client_id` makes the upload idempotent on the server. */
import { useEffect, useState } from 'react';

const DB_NAME = 'ner-offline';
const STORE = 'reports';
const EVENT = 'ner-queue-changed';

function openDb() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'client_id' });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

async function run(mode, action) {
  const db = await openDb();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE, mode);
    const request = action(tx.objectStore(STORE));
    tx.oncomplete = () => {
      db.close();
      resolve(request ? request.result : undefined);
    };
    tx.onerror = () => {
      db.close();
      reject(tx.error);
    };
    tx.onabort = () => {
      db.close();
      reject(tx.error);
    };
  });
}

function notify() {
  window.dispatchEvent(new Event(EVENT));
}

export const queue = {
  async add(report) {
    await run('readwrite', (s) => s.put(report));
    notify();
  },
  async all() {
    const items = await run('readonly', (s) => s.getAll());
    return (items || []).sort((a, b) => (a.reported_at || '').localeCompare(b.reported_at || ''));
  },
  async update(report) {
    await run('readwrite', (s) => s.put(report));
    notify();
  },
  async remove(clientId) {
    await run('readwrite', (s) => s.delete(clientId));
    notify();
  },
};

export function newClientId() {
  if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID();
  return `r-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export function buildForm(report) {
  const form = new FormData();
  form.append('client_id', report.client_id);
  form.append('lat', String(report.lat));
  form.append('lng', String(report.lng));
  form.append('description', report.description || '');
  form.append('type', report.type || 'auto');
  form.append('severity', String(report.severity || 3));
  form.append('reporter', report.reporter || '');
  form.append('reported_at', report.reported_at);
  if (report.photo) form.append('photo', report.photo, report.photo_name || 'photo.jpg');
  return form;
}

/* Errors with an HTTP status are answers from the server (rejected); anything else is a
   network failure that should be retried later. */
export function isNetworkFailure(error) {
  return !(error && typeof error.status === 'number');
}

export async function syncQueue(send) {
  const items = await queue.all();
  let sent = 0;
  for (const item of items) {
    if (item.error) continue;
    try {
      await send(buildForm(item));
      await queue.remove(item.client_id);
      sent += 1;
    } catch (error) {
      if (isNetworkFailure(error) || error.status >= 500 || error.status === 408 || error.status === 429) break;
      await queue.update({ ...item, error: error.message || 'Rejected by server' });
    }
  }
  return sent;
}

export function usePendingReports() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    let alive = true;
    const refresh = () => {
      queue
        .all()
        .then((rows) => alive && setItems(rows))
        .catch(() => alive && setItems([]));
    };
    refresh();
    window.addEventListener(EVENT, refresh);
    return () => {
      alive = false;
      window.removeEventListener(EVENT, refresh);
    };
  }, []);
  return items;
}

export function compressImage(file, maxSide = 1280, quality = 0.72) {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      try {
        const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
        const canvas = document.createElement('canvas');
        canvas.width = Math.max(1, Math.round(img.width * scale));
        canvas.height = Math.max(1, Math.round(img.height * scale));
        canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
        canvas.toBlob((blob) => resolve(blob || file), 'image/jpeg', quality);
      } catch (e) {
        resolve(file);
      } finally {
        URL.revokeObjectURL(url);
      }
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(file);
    };
    img.src = url;
  });
}
