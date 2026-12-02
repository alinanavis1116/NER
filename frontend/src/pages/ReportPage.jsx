import { useEffect, useRef, useState } from 'react';
import PinMap from '../components/PinMap';
import { Chip, Empty, Icon } from '../components/ui';
import { api } from '../lib/api';
import { timeAgo } from '../lib/format';
import { INCIDENT_TYPES, makeT } from '../lib/i18n';
import { buildForm, compressImage, isNetworkFailure, newClientId, queue, syncQueue, usePendingReports } from '../lib/offline';

function readReporter() {
  try {
    return window.localStorage.getItem('ner_reporter') || '';
  } catch (e) {
    return '';
  }
}

export default function ReportPage({ live, lang }) {
  const { t, typeName, severityName } = makeT(lang);
  const pending = usePendingReports();
  const [description, setDescription] = useState('');
  const [type, setType] = useState('auto');
  const [severity, setSeverity] = useState(3);
  const [reporter, setReporter] = useState(readReporter);
  const [location, setLocation] = useState(null);
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState(null);
  const [detected, setDetected] = useState(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [locating, setLocating] = useState(false);
  const fileRef = useRef(null);

  useEffect(() => {
    if (type !== 'auto' || description.trim().length < 8 || !live.online) {
      setDetected(null);
      return undefined;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      api
        .classify(description)
        .then((res) => !cancelled && setDetected(res))
        .catch(() => !cancelled && setDetected(null));
    }, 600);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [description, type, live.online]);

  useEffect(() => {
    if (!photo) {
      setPreview(null);
      return undefined;
    }
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  const locate = () => {
    if (!navigator.geolocation) {
      setMessage({ tone: 'error', text: 'Location is not available on this device. Tap the map instead.' });
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocation({ lat: pos.coords.latitude, lng: pos.coords.longitude });
        setLocating(false);
      },
      () => {
        setLocating(false);
        setMessage({ tone: 'error', text: 'Could not read your location. Tap the map to place the pin.' });
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 30000 },
    );
  };

  const onPhoto = async (e) => {
    const file = e.target.files && e.target.files[0];
    if (!file) return;
    setPhoto(await compressImage(file));
  };

  const reset = () => {
    setDescription('');
    setType('auto');
    setSeverity(3);
    setLocation(null);
    setPhoto(null);
    setDetected(null);
    if (fileRef.current) fileRef.current.value = '';
  };

  const submit = async (e) => {
    e.preventDefault();
    setMessage(null);
    if (!location) {
      setMessage({ tone: 'error', text: t('noLocation') });
      return;
    }
    if (type === 'auto' && !description.trim()) {
      setMessage({ tone: 'error', text: `${t('description')} / ${t('type')}` });
      return;
    }
    try {
      window.localStorage.setItem('ner_reporter', reporter);
    } catch (err) {
      /* storage unavailable */
    }
    const report = {
      client_id: newClientId(),
      lat: location.lat,
      lng: location.lng,
      description: description.trim(),
      type,
      severity,
      reporter: reporter.trim(),
      reported_at: new Date().toISOString(),
      photo,
      photo_name: 'photo.jpg',
    };
    setBusy(true);
    try {
      if (!navigator.onLine) throw new TypeError('offline');
      await api.postIncident(buildForm(report));
      setMessage({ tone: 'ok', text: t('sent') });
      reset();
      live.reload();
    } catch (err) {
      if (isNetworkFailure(err)) {
        try {
          await queue.add(report);
          setMessage({ tone: 'ok', text: t('queued') });
          reset();
        } catch (storeErr) {
          setMessage({ tone: 'error', text: 'Could not save the report on this device.' });
        }
      } else {
        setMessage({ tone: 'error', text: err.message });
      }
    } finally {
      setBusy(false);
    }
  };

  const syncNow = async () => {
    const sent = await syncQueue(api.postIncident);
    if (sent) live.reload();
  };

  return (
    <div className="mx-auto max-w-5xl space-y-4 p-3 lg:p-5">
      <div>
        <h1 className="text-2xl font-semibold">{t('reportTitle')}</h1>
        <p className="text-sm text-bark-500">{t('reportSub')}</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <form onSubmit={submit} className="card space-y-4 p-4">
          <div>
            <label className="label" htmlFor="r-desc">{t('description')}</label>
            <textarea id="r-desc" rows={3} className="field" value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t('descriptionHint')} maxLength={1000} />
            {detected ? (
              <p className="mt-1 text-xs text-moss-700">
                {t('detected')}: <strong>{typeName(detected.type)}</strong> ({Math.round(detected.confidence * 100)}%)
              </p>
            ) : null}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="r-type">{t('type')}</label>
              <select id="r-type" className="field" value={type} onChange={(e) => setType(e.target.value)}>
                <option value="auto">{t('auto')}</option>
                {INCIDENT_TYPES.map((key) => (
                  <option key={key} value={key}>{typeName(key)}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="r-sev">{t('severity')}: {severity} - {severityName(severity)}</label>
              <input id="r-sev" type="range" min={1} max={5} step={1} value={severity} onChange={(e) => setSeverity(Number(e.target.value))} className="w-full accent-moss-600" />
            </div>
          </div>

          <div>
            <label className="label" htmlFor="r-name">{t('reporter')}</label>
            <input id="r-name" className="field" value={reporter} onChange={(e) => setReporter(e.target.value)} maxLength={80} />
          </div>

          <div>
            <span className="label">{t('photo')}</span>
            <div className="flex items-center gap-3">
              <label className="btn-ghost cursor-pointer">
                <Icon name="camera" /> {t('photo')}
                <input ref={fileRef} type="file" accept="image/*" capture="environment" className="sr-only" onChange={onPhoto} />
              </label>
              {preview ? <img src={preview} alt="Selected" className="h-14 w-14 rounded-lg object-cover" /> : null}
            </div>
          </div>

          {message ? (
            <p className={`rounded-xl p-3 text-sm ${message.tone === 'ok' ? 'bg-moss-100 text-moss-800' : 'bg-clay-500/10 text-clay-700'}`} role="status">{message.text}</p>
          ) : null}

          <button className="btn-primary w-full" disabled={busy}>{busy ? t('sending') : t('submit')}</button>
        </form>

        <div className="space-y-4">
          <div className="card space-y-3 p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="label mb-0">{t('location')}</span>
              <button type="button" className="btn-ghost" onClick={locate} disabled={locating}>
                <Icon name="target" /> {t('useGps')}
              </button>
            </div>
            <PinMap value={location} onChange={setLocation} />
            <p className="text-xs text-bark-500">
              {location ? `${location.lat.toFixed(4)}, ${location.lng.toFixed(4)}` : t('tapMap')}
            </p>
          </div>

          {pending.length > 0 ? (
            <div className="card space-y-2 p-4">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">{t('pending')} ({pending.length})</h2>
                <button type="button" className="btn-ghost" onClick={syncNow} disabled={!live.online}>{t('syncNow')}</button>
              </div>
              <ul className="space-y-2">
                {pending.map((item) => (
                  <li key={item.client_id} className="rounded-xl bg-sand-100 p-2 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium">{item.type === 'auto' ? item.description.slice(0, 40) || '-' : typeName(item.type)}</span>
                      <span className="text-xs text-bark-400">{timeAgo(item.reported_at)}</span>
                    </div>
                    {item.error ? (
                      <div className="mt-1 flex items-center justify-between gap-2 text-xs text-clay-700">
                        <span>{t('failed')}: {item.error}</span>
                        <button type="button" className="font-semibold underline" onClick={() => queue.remove(item.client_id)}>{t('remove')}</button>
                      </div>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <div className="card space-y-2 p-4">
            <h2 className="text-base font-semibold">{t('recent')}</h2>
            {live.incidents.length === 0 ? <Empty>-</Empty> : null}
            <ul className="space-y-1.5">
              {live.incidents.slice(0, 5).map((inc) => (
                <li key={inc.id} className="flex items-center justify-between gap-2 text-sm">
                  <span>
                    <Chip className={inc.severity >= 4 ? 'bg-clay-500/15 text-clay-700' : 'bg-sun-400/25 text-sun-600'}>{inc.severity}</Chip>{' '}
                    {typeName(inc.type)}
                    {inc.corridor_name ? <span className="text-bark-400"> - {inc.corridor_name}</span> : null}
                  </span>
                  <span className="whitespace-nowrap text-xs text-bark-400">{timeAgo(inc.reported_at)}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
