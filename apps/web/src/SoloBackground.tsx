import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';
import { artifactUrl } from './api';

export interface BackgroundAsset {
  kind: 'image' | 'video';
  src: string;
}

export function openLocalBackground(file: File, show: (asset: BackgroundAsset) => void, fail: () => void) {
  if (file.type.startsWith('video/')) {
    const src = URL.createObjectURL(file);
    show({ kind: 'video', src });
    return () => URL.revokeObjectURL(src);
  }
  if (file.type.startsWith('image/')) {
    // Images use a data URL allowed by the local service's content security policy.
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') show({ kind: 'image', src: reader.result });
      else fail();
    };
    reader.onerror = fail;
    reader.readAsDataURL(file);
    return () => {
      reader.onload = null;
      reader.onerror = null;
      if (reader.readyState === FileReader.LOADING) reader.abort();
    };
  }
  fail();
}

type BackgroundVideo = Pick<HTMLVideoElement, 'readyState' | 'duration' | 'paused' | 'muted' | 'currentTime' | 'pause' | 'play'>;
const driftTolerance = 0.2;

export async function syncBackgroundVideo(video: BackgroundVideo, time: number, playing: boolean, forceSeek = false) {
  video.muted = true;
  if (video.readyState < 1) return;
  if (!Number.isFinite(video.duration) || video.duration <= 0) throw new Error('Duração do vídeo indisponível.');

  const position = Math.min(time, video.duration);
  const shouldPlay = playing && time < video.duration;
  if (!shouldPlay && !video.paused) video.pause();
  if (video.currentTime !== position &&
      (forceSeek || !shouldPlay || video.paused || Math.abs(video.currentTime - position) > driftTolerance)) {
    video.currentTime = position;
  }
  if (shouldPlay && video.paused) await video.play();
}

function SilentBackgroundVideo({ src, time, playing, seekRevision, fail }: {
  src: string; time: number; playing: boolean; seekRevision: number; fail: () => void;
}) {
  const ref = useRef<HTMLVideoElement>(null);
  const previousSeek = useRef(seekRevision);

  function synchronize(video: HTMLVideoElement, forceSeek: boolean) {
    void syncBackgroundVideo(video, time, playing, forceSeek).catch(error => {
      if (!(error instanceof DOMException && error.name === 'AbortError')) fail();
    });
  }

  useLayoutEffect(() => {
    const video = ref.current;
    if (!video) return;
    video.src = src;
    return () => {
      video.pause();
      video.removeAttribute('src');
      video.load();
    };
  }, [src]);

  useLayoutEffect(() => {
    if (ref.current) synchronize(ref.current, previousSeek.current !== seekRevision);
    previousSeek.current = seekRevision;
  }, [time, playing, seekRevision]);

  return <video ref={ref} className="solo-background-media" muted playsInline aria-hidden="true"
    preload="auto" disablePictureInPicture disableRemotePlayback
    onLoadedMetadata={event => synchronize(event.currentTarget, true)} onError={fail} />;
}

type BackgroundChoice = { kind: 'local'; file: File } | { kind: 'imported'; id: string };
type Selection = { choice?: BackgroundChoice; asset?: BackgroundAsset; failed?: boolean };

export function SoloBackground({ time, playing, seekRevision, importedVideoId, children }: {
  time: number; playing: boolean; seekRevision: number; importedVideoId?: string; children: ReactNode;
}) {
  const [selection, setSelection] = useState<Selection>({});
  const { choice, failed } = selection;
  const asset: BackgroundAsset | undefined = choice?.kind === 'imported'
    ? { kind: 'video', src: artifactUrl(choice.id) } : selection.asset;

  function fail() {
    setSelection(current => current.choice === choice ? { failed: true } : current);
  }

  useLayoutEffect(() => {
    if (choice?.kind !== 'local') return;
    try {
      return openLocalBackground(choice.file, next => {
        setSelection(current => current.choice === choice ? { choice, asset: next } : current);
      }, fail);
    } catch {
      fail();
    }
  }, [choice]);

  return <>
    <fieldset className="solo-background-controls">
      <legend>Fundo do canto</legend>
      <label>Imagem ou vídeo local
        <input type="file" accept="image/*,video/*" onChange={event => {
          const [file] = Array.from(event.currentTarget.files ?? []);
          event.currentTarget.value = '';
          if (file) setSelection({ choice: { kind: 'local', file } });
        }} />
      </label>
      {importedVideoId && <button type="button" aria-pressed={choice?.kind === 'imported'}
        onClick={() => setSelection({ choice: { kind: 'imported', id: importedVideoId } })}>Vídeo da gravação</button>}
      <button type="button" aria-pressed={!choice} onClick={() => setSelection({})}>Fundo neutro</button>
    </fieldset>
    {failed && <p role="status">Não foi possível abrir o fundo. O fundo neutro está ativo.</p>}
    <div className="solo-stage">
      {asset?.kind === 'image' && <img className="solo-background-media" src={asset.src} alt="" onError={fail} />}
      {asset?.kind === 'video' && <SilentBackgroundVideo key={asset.src} src={asset.src} time={time}
        playing={playing} seekRevision={seekRevision} fail={fail} />}
      <div className="solo-stage-content">{children}</div>
    </div>
  </>;
}
