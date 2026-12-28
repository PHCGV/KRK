// One connection per guest. Identities come from the connection, never from guest JSON.
export class Peer {
  pc: RTCPeerConnection;
  data: RTCDataChannel;
  audio = new Audio();
  channel: RTCRtpTransceiver;
  constructor(
    readonly id: string,
    receive: (value: unknown) => void,
    opened: () => void,
    lost: () => void,
    iceServers: RTCIceServer[] = [],
  ) {
    this.audio.muted = true;
    const pc = (this.pc = new RTCPeerConnection({ iceServers }));
    this.channel = pc.addTransceiver('audio', { direction: 'sendrecv' });
    this.data = pc.createDataChannel('krk.room/v1', { negotiated: true, id: 0 });
    this.data.onopen = opened;
    this.data.onmessage = (e) => {
      if (typeof e.data !== 'string' || e.data.length > 65536) return;
      try {
        receive(JSON.parse(e.data));
      } catch {
        this.close();
        lost();
      }
    };
    this.data.onclose = lost;
    pc.ontrack = (e) => {
      this.audio.srcObject = new MediaStream([e.track]);
      this.audio.play().catch(() => {});
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === 'failed') lost();
    };
  }
  send(data: unknown) {
    if (this.data.readyState === 'open' && this.data.bufferedAmount < 1024 * 1024)
      this.data.send(JSON.stringify(data));
  }
  async offer(remote?: string) {
    if (remote) {
      await this.accept(remote, 'offer');
      // Chromium can allocate a new transceiver for the incoming audio offer.
      const negotiated = this.pc
        .getTransceivers()
        .find((t) => t.mid !== null && t.receiver.track.kind === 'audio');
      if (!negotiated) throw Error('Convite sem canal de áudio');
      if (negotiated !== this.channel) this.channel.stop();
      this.channel = negotiated;
      this.channel.direction = 'sendrecv';
    }
    await this.pc.setLocalDescription();
    if (this.pc.iceGatheringState !== 'complete')
      await new Promise<void>((resolve) => {
        const timer = setTimeout(resolve, 5000);
        this.pc.onicegatheringstatechange = () => {
          if (this.pc.iceGatheringState === 'complete') {
            clearTimeout(timer);
            resolve();
          }
        };
      });
    return btoa(JSON.stringify(this.pc.localDescription));
  }
  async accept(text: string, type: 'offer' | 'answer') {
    if (text.length > 32768) throw Error('Convite inválido');
    const d = JSON.parse(atob(text.trim()));
    if (d.type !== type || typeof d.sdp !== 'string') throw Error('Convite incompatível');
    await this.pc.setRemoteDescription(d);
  }
  close() {
    this.data.onclose = null;
    this.pc.onconnectionstatechange = null;
    this.pc.close();
    this.audio.pause();
    this.audio.srcObject = null;
  }
}
