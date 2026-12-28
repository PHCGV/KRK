import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { SoloMicrophone } from './SoloMicrophone';
import { initialMicrophoneView } from './solo-microphone';
import type { CalibrationView } from './solo-calibration';

function render(view: CalibrationView, active = true) {
  return renderToStaticMarkup(<SoloMicrophone view={{ ...initialMicrophoneView, status: active ? 'active' : 'idle' }}
    select={() => {}} start={() => {}} stop={() => {}}
    calibration={{ view, start: () => {}, cancel: () => {} }} />);
}

it.each([
  [{ status: 'success', seconds: .052, spreadMs: 12, deviceId: 'simulated' }, 'Latência de ida e volta: 52 ms. Dispersão: 12 ms.'],
  [{ status: 'unstable' }, 'Calibração instável.'],
  [{ status: 'missing-pulses' }, 'A calibração não detectou pulsos suficientes.'],
] satisfies [CalibrationView, string][])('shows the result for $0.status', (result, message) => {
  expect(render(result)).toContain(message);
});

it('requires active capture and exposes cancellation while measuring', () => {
  expect(render({ status: 'idle' }, false)).not.toContain('Calibrar latência');
  const running = render({ status: 'running' });
  expect(running).toContain('Cancelar calibração');
  expect(running).not.toContain('Calibrar latência');
});
