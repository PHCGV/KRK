import type { MicrophoneView } from './solo-microphone';
import type { CalibrationView } from './solo-calibration';

const messages: Record<MicrophoneView['status'], string> = {
  idle: 'Microfone desligado.',
  requesting: 'Aguardando acesso ao microfone…',
  active: 'Microfone ativo. Retorno de voz desligado.',
  denied: 'Permissão de microfone negada. Confira as permissões do navegador.',
  unavailable: 'O microfone selecionado não está disponível.',
  disconnected: 'Microfone desconectado. Selecione um dispositivo disponível e ligue o microfone.',
  failed: 'Não foi possível acessar o microfone.',
  unsupported: 'A captura de microfone não está disponível neste navegador.',
};

function calibrationMessage(view: CalibrationView) {
  switch (view.status) {
    case 'running': return 'Instrumental pausado. Aguarde os cinco pulsos de calibração.';
    case 'success': return `Latência de ida e volta: ${Math.round(view.seconds * 1000)} ms. Dispersão: ${Math.round(view.spreadMs)} ms.`;
    case 'missing-pulses': return 'A calibração não detectou pulsos suficientes.';
    case 'unstable': return 'Calibração instável. Reduza o ruído e tente novamente.';
    case 'cancelled': return 'Calibração cancelada.';
    case 'failed': return 'Não foi possível iniciar a calibração.';
    default: return undefined;
  }
}

export function SoloMicrophone({ monitor, view, select, start, stop, calibration }: {
  monitor?:boolean; view: MicrophoneView; select: (deviceId: string) => void; start: () => void; stop: () => void;
  calibration?: { view: CalibrationView; start: () => void; cancel: () => void };
}) {
  const { status, selectedId, devices } = view;
  const selectedMissing = selectedId && !devices.some(device => device.id === selectedId);
  const busy = status === 'requesting' || status === 'active';
  const calibrationNotice = calibration && calibrationMessage(calibration.view);
  return <fieldset>
    <legend>Microfone</legend>
    <label>Dispositivo de captura
      <select value={selectedId} onChange={event => select(event.target.value)} disabled={status === 'unsupported'}>
        <option value="">Padrão do sistema</option>
        {selectedMissing && <option value={selectedId}>Microfone selecionado (indisponível)</option>}
        {devices.map(device => <option key={device.id} value={device.id}>{device.label}</option>)}
      </select>
    </label>
    <p role="status">{monitor&&status==='active'?'Microfone ativo. Retorno de voz ligado.':messages[status]}</p>
    {busy
      ? <button type="button" onClick={stop}>{status === 'requesting' ? 'Cancelar solicitação' : 'Desligar microfone'}</button>
      : <button type="button" onClick={start} disabled={status === 'unsupported'}>Ligar microfone</button>}
    {status === 'active' && calibration && <div>
      {calibration.view.status === 'running'
        ? <button type="button" onClick={calibration.cancel}>Cancelar calibração</button>
        : <button type="button" onClick={calibration.start}>Calibrar latência</button>}
      {calibrationNotice && <p role="status">{calibrationNotice}</p>}
    </div>}
  </fieldset>;
}
