export interface MicrophoneDevices extends Pick<MediaDevices, 'getUserMedia' | 'enumerateDevices'> {
  addEventListener(type: 'devicechange', listener: () => void): void;
  removeEventListener(type: 'devicechange', listener: () => void): void;
}

type CaptureStatus = 'idle' | 'requesting' | 'active' | 'denied' | 'unavailable' | 'disconnected' | 'failed' | 'unsupported';

export interface MicrophoneView {
  status: CaptureStatus;
  selectedId: string;
  devices: { id: string; label: string }[];
}

export interface ActiveMicrophone {
  stream: MediaStream;
  deviceId: string;
}

export const initialMicrophoneView: MicrophoneView = { status: 'idle', selectedId: '', devices: [] };

function errorStatus(error: unknown): CaptureStatus {
  const name = error instanceof Error ? error.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'denied';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'unavailable';
  return 'failed';
}

function stopTracks(stream: MediaStream) {
  stream.getTracks().forEach(track => track.stop());
}

export class SoloMicrophoneCapture {
  private state = initialMicrophoneView;
  private ready = false;
  private captureAttempt = 0;
  private enumerationAttempt = 0;
  private source?: ActiveMicrophone & { audio: MediaStreamTrack[]; lost: () => void };
  private readonly deviceChange = () => { void this.refreshDevices(true); };

  constructor(private readonly devices: MicrophoneDevices | undefined, private readonly onChange: (view: MicrophoneView) => void) {}

  view() { return this.state; }

  activeInput(): ActiveMicrophone | undefined { return this.source; }

  setReady(ready: boolean) {
    if (this.ready === ready) return;
    this.ready = ready;
    if (!ready) {
      this.devices?.removeEventListener('devicechange', this.deviceChange);
      this.enumerationAttempt++;
      this.stop();
    } else if (this.devices?.getUserMedia) {
      this.devices.addEventListener('devicechange', this.deviceChange);
      void this.refreshDevices();
    } else {
      this.update({ status: 'unsupported' });
    }
  }

  select(deviceId: string) {
    if (!this.ready || this.state.selectedId === deviceId) return;
    this.release();
    this.update({ selectedId: deviceId, status: this.devices?.getUserMedia ? 'idle' : 'unsupported' });
  }

  async start() {
    if (!this.ready || !this.devices?.getUserMedia ||
        this.state.status === 'requesting' || this.state.status === 'active') return;
    const attempt = ++this.captureAttempt;
    const { selectedId } = this.state;
    this.update({ status: 'requesting' });
    try {
      const stream = await this.devices.getUserMedia({
        video: false,
        audio: selectedId ? { deviceId: { exact: selectedId } } : true,
      });

      if (!this.ready || attempt !== this.captureAttempt) {
        stopTracks(stream);
        return;
      }
      const audio = stream.getAudioTracks();
      const live = audio.find(track => track.readyState === 'live');
      if (!live) {
        stopTracks(stream);
        this.update({ status: audio.length ? 'disconnected' : 'unavailable' });
        return;
      }
      const lost = () => {
        if (this.source?.stream !== stream) return;
        this.release();
        this.update({ status: 'disconnected' });
      };
      this.source = { stream, audio, deviceId: live.getSettings().deviceId ?? selectedId, lost };
      audio.forEach(track => track.addEventListener('ended', lost));
      this.update({ status: 'active' });
      void this.refreshDevices();
    } catch (error) {
      if (this.ready && attempt === this.captureAttempt) this.update({ status: errorStatus(error) });
    }
  }

  stop() {
    this.release();
    this.update({ status: 'idle' });
  }

  private release() {
    this.captureAttempt++;
    const source = this.source;
    this.source = undefined;
    if (!source) return;
    source.audio.forEach(track => track.removeEventListener('ended', source.lost));
    stopTracks(source.stream);
  }

  private async refreshDevices(checkDisconnect = false) {
    if (!this.devices) return;
    const attempt = ++this.enumerationAttempt;
    try {
      const available = await this.devices.enumerateDevices();
      if (!this.ready || attempt !== this.enumerationAttempt) return;
      const inputs = available.filter(device => device.kind === 'audioinput' &&
        device.deviceId && device.deviceId !== 'default');
      const devices = inputs.map((device, index) => ({
        id: device.deviceId, label: device.label || `Microfone ${index + 1}`,
      }));
      const currentId = this.source?.deviceId ??
        (this.state.status === 'requesting' ? this.state.selectedId : '');
      if (checkDisconnect && currentId && this.state.devices.some(device => device.id === currentId) &&
          !devices.some(device => device.id === currentId)) {
        this.release();
        this.update({ devices, status: 'disconnected' });
      } else {
        this.update({ devices });
      }
    } catch { /* The system default can still be requested if listing inputs fails. */ }
  }

  private update(change: Partial<MicrophoneView>) {
    this.state = { ...this.state, ...change };
    this.onChange(this.state);
  }
}
