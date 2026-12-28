import { useCallback, useEffect, useRef, useState } from 'react';
import { get } from './api';
import type { Job, Track } from './domain';

interface Health { version?:string; engine?:string; paused: boolean; processing_enabled: boolean }
export function useCatalog() {
  const [tracks, setTracks] = useState<Track[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [health, setHealth] = useState<Health>();
  const [connected, setConnected] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState('');
  const running = useRef<Promise<void> | null>(null);
  const refresh = useCallback(() => {
    if (running.current) return running.current;
    const work = Promise.all([get<{ tracks: Track[] }>('/api/tracks'),
      get<{ jobs: Job[] }>('/api/jobs'), get<Health>('/api/health')])
      .then(([catalog, queue, state]) => {
        setTracks(catalog.tracks); setJobs(queue.jobs); setHealth(state);
        setConnected(true); setLoaded(true); setError('');
      }).catch(() => {
        setConnected(false); setLoaded(true);
        setError('Serviço local indisponível. Inicie o KRK; a conexão será retomada automaticamente.');
      }).finally(() => { running.current = null; });
    running.current = work;
    return work;
  }, []);
  useEffect(() => {
    let stopped = false;
    let socket: WebSocket;
    let retry: ReturnType<typeof setTimeout>;
    let sequence = 0;
    let catchingUp = false;
    async function recover() {
      if (catchingUp || stopped) return;
      catchingUp = true;
      try {
        let page;
        do {
          page = await get<{ sequence: number; events: unknown[] }>(`/api/events?after=${sequence}`);
          sequence = page.sequence;
        } while (page.events.length === 500 && !stopped);
        if (!stopped) await refresh();
      } catch { if (!stopped) void refresh(); }
      finally { catchingUp = false; }
    }
    function connect() {
      if (stopped) return;
      socket = new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/api/events/ws`);
      socket.onopen = () => void recover();
      socket.onmessage = event => {
        try {
          const value = JSON.parse(event.data);
          if (value.schema === 'krk.events/v1' && value.sequence > sequence) void recover();
        } catch { /* Unknown protocol messages never mutate the catalog. */ }
      };
      socket.onclose = () => { if (!stopped) retry = setTimeout(connect, 2000); };
    }
    void refresh(); connect();
    const polling = setInterval(recover, 5000); // Also recovers a missed hint or unavailable WebSocket.
    return () => { stopped = true; clearTimeout(retry); clearInterval(polling); socket?.close(); };
  }, [refresh]);
  return { tracks, jobs, health, connected, loaded, error, refresh };
}
