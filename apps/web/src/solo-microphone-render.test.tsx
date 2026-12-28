import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { SoloMicrophone } from './SoloMicrophone';
import { initialMicrophoneView, type MicrophoneView } from './solo-microphone';

it.each([
  ['idle', 'Microfone desligado.', 'Ligar microfone'],
  ['requesting', 'Aguardando acesso ao microfone', 'Cancelar solicitação'],
  ['active', 'Microfone ativo. Retorno de voz desligado.', 'Desligar microfone'],
  ['denied', 'Permissão de microfone negada.', 'Ligar microfone'],
  ['unavailable', 'O microfone selecionado não está disponível.', 'Ligar microfone'],
  ['disconnected', 'Microfone desconectado.', 'Ligar microfone'],
] satisfies [MicrophoneView['status'], string, string][])('reports %s and displays the appropriate action', (status, notice, action) => {
  const html = renderToStaticMarkup(<SoloMicrophone view={{ ...initialMicrophoneView, status }}
    select={() => {}} start={() => {}} stop={() => {}} />);
  expect(html).toContain(`role="status">${notice}`);
  expect(html).toContain(`>${action}</button>`);
});
