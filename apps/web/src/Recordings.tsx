import { useEffect, useState } from 'react';

interface Take {
  id: string;
  title: string;
  profile?: string;
  recorded: number;
  audio: Blob;
}

async function database() {
  return new Promise<IDBDatabase>((resolve, reject) => {
    const request = indexedDB.open('krk-takes', 1);
    request.onupgradeneeded = () => request.result.createObjectStore('takes', { keyPath: 'id' });
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
  });
}

async function access<T>(work: (store: IDBObjectStore) => IDBRequest<T>) {
  const db = await database();
  try {
    return await new Promise<T>((resolve, reject) => {
      const tx = db.transaction('takes', 'readwrite');
      const request = work(tx.objectStore('takes'));
      tx.onabort = () => reject(tx.error);
      tx.oncomplete = () => resolve(request.result);
    });
  } finally {
    db.close();
  }
}

export function recordVoice(stream: MediaStream, title: string, profile?: string) {
  const recorder = new MediaRecorder(stream);
  const chunks: Blob[] = [];
  const recorded = Date.now();
  recorder.ondataavailable = (e) => {
    if (e.data.size) chunks.push(e.data);
  };
  recorder.onstop = () => {
    if (!chunks.length) return;
    const take: Take = {
      id: crypto.randomUUID(),
      title,
      profile,
      recorded,
      audio: new Blob(chunks, { type: recorder.mimeType }),
    };
    void access((store) => store.put(take))
      .then(() => window.dispatchEvent(new Event('takes-updated')))
      .catch(() => window.alert('Não foi possível salvar a gravação. Confira o espaço local.'));
  };
  recorder.start(1000);
  return recorder;
}

function Playback({ take }: { take: Take }) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    const src = URL.createObjectURL(take.audio);
    setUrl(src);
    return () => URL.revokeObjectURL(src);
  }, [take]);
  return <audio controls preload="none" src={url || undefined} />;
}

export function Recordings() {
  const [takes, setTakes] = useState<Take[]>([]);
  const [error, setError] = useState('');
  useEffect(() => {
    const refresh = () =>
      void access<Take[]>((s) => s.getAll())
        .then((items) => setTakes(items.sort((a, b) => b.recorded - a.recorded)))
        .catch(() => setError('Armazenamento do navegador indisponível.'));
    refresh();
    window.addEventListener('takes-updated', refresh);
    return () => window.removeEventListener('takes-updated', refresh);
  }, []);
  return (
    <section className="takes">
      <h2>Gravações de voz</h2>
      <p>Salvas apenas neste navegador, neste endereço do KRK. Limpar os dados do site apaga as gravações.</p>
      {error && <p role="alert">{error}</p>}
      {!takes.length && <p>Nenhuma gravação salva.</p>}
      {takes.map((t) => (
        <article key={t.id}>
          <strong>
            {t.title} · {t.profile || 'Convidado'}
          </strong>
          <p>{new Date(t.recorded).toLocaleString('pt-BR')}</p>
          <Playback take={t} />
          <button
            onClick={async () => {
              if (!confirm('Excluir esta gravação de voz?')) return;
              try {
                await access((s) => s.delete(t.id));
                setTakes((all) => all.filter((item) => item.id !== t.id));
              } catch {
                setError('Não foi possível excluir a gravação.');
              }
            }}
          >
            Excluir gravação
          </button>
        </article>
      ))}
    </section>
  );
}
