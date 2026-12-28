# Repasse · Interface e canto

## Estado em 05/12/2026

Triagem da interface iniciada e concluída nesta rodada. O mapa foi conferido no código e nos contratos. Dois testes existentes foram executados. A implementação da sessão solo e da participação pela LAN aguarda divisão de arquivos pelo coordenador.

A busca nativa do OpenBot confirmou que a memória essencial está efetivada e aponta para `LEIA-PRIMEIRO.md`. As skills `prototype`, `codebase-design`, `tdd` e `diagnosing-bugs` foram consultadas no checkout em `.agents/skills/`.

Adendo conferido após a triagem em [Preferências permanentes do usuário a preservar](../LEIA-PRIMEIRO.md#preferências-permanentes-do-usuário-a-preservar). Aplicam-se as duas revisões privadas, o relato por estado operacional verificável, a comunicação em português, o fuso America/Bahia e o fechamento com Status e Melhorias/vulnerabilidades.

## Fontes consultadas

- [AGENTS.md](../../../AGENTS.md), [LEIA-PRIMEIRO.md](../LEIA-PRIMEIRO.md) e [EQUIPE.md](../EQUIPE.md) para escopo e responsabilidades.
- [README.md](../../../README.md), [Todo.md](../../../Todo.md) e [plan-phase1.md](../../../plan-phase1.md) para RF, CA, sequência de etapas e metas de áudio.
- [Spec da etapa 2](../../../.scratch/stage-2/spec.md), [ticket da interface](../../../.scratch/stage-2/issues/04-interface.md), [spec da timeline v2](../../../.scratch/timeline-v2/spec.md) e [ADR 0003](../../adr/0003-timeline-v2.md) para prévia, leitura e melodia.
- [OpenAPI](../../openapi.yaml), [rotas do serviço](../../../apps/service/src/main.cpp), [catálogo](../../../apps/service/src/catalog.cpp), [App](../../../apps/web/src/App.tsx), [API do frontend](../../../apps/web/src/api.ts), [useCatalog](../../../apps/web/src/useCatalog.ts), [domínio](../../../apps/web/src/domain.ts), [Preview](../../../apps/web/src/Preview.tsx) e [regras de prévia](../../../apps/web/src/preview-data.ts) para o fluxo implementado.
- [Etapa 1, relatório](../../../experiments/stage-1/VALIDATION.md), [captura/calibração](../../../experiments/stage-1/web/src/audio.ts), [AudioWorklet](../../../experiments/stage-1/web/src/pitch-worklet.js) e [avaliação experimental](../../../experiments/stage-1/web/src/scoring.ts) para a evidência de laboratório.

## Três decisões vigentes

1. A etapa 2 foi autorizada com homologação musical pendente. A prévia experimental continua disponível. A faixa só fica Pronta após aprovação dos artefatos. `krk.prediction/v2` separa texto, tempos, leitura e qualidade. Notas exigem melodia aprovada e eventos elegíveis `krk.melody/v1` da provável voz principal.
2. O PC em `localhost` captura e avalia um cantor por vez com Web Audio/AudioWorklet. Instrumental, letra, notas, voz detectada e fundo compartilham o relógio da sessão. A avaliação mede afinação com tolerância de oitava e ritmo. Troca de dispositivo invalida calibração e o retorno de voz começa desligado. A preparação pesada deve liberar recursos antes do canto.
3. A participação é local por QR/PIN. Celulares escolhem perfil, buscam e adicionam músicas à fila. O serviço verifica permissões administrativas. Histórico e resultados ficam locais. Áudio da performance só é persistido se a gravação estiver habilitada.

## Fluxo observado

| Passo | Código e contrato |
| --- | --- |
| Importação | `App.tsx` envia arquivo multipart a `/api/imports/file` ou link a `/api/imports/link`. A tela de Processamento exibe candidatos do YouTube, permite mudar a busca, cancelar ou confirmar a gravação e optar pelo vídeo. Os detalhes mostram link solicitado e fonte efetiva. |
| Preparação | `useCatalog` consulta faixas, trabalhos e saúde do serviço. Um aviso WebSocket dispara recuperação por sequência em `/api/events`, com consulta periódica de reserva. O frontend mostra estado, etapa disponível, motivo e ações de cancelamento/repetição. O catálogo verifica artefatos e preserva uma publicação aprovada quando uma nova tentativa é experimental. |
| Prévia | Na Biblioteca há busca local por título/artista e filtro de idioma. `Preview` abre o original e, quando presentes na publicação principal, instrumental, vocal e predição por `/api/artifacts/{id}`. O elemento de áudio fornece a posição para letras e notas. O vídeo opcional tem controles próprios. Há avisos de qualidade, bloqueio das dimensões de tempos e melodia e acesso ao texto disponível. |
| Canto e LAN | A navegação do produto termina na prévia. O protótipo separado da etapa 1 contém captura, calibração por pulsos e pontuação experimental. O OpenAPI reserva perfil, sessão, item da fila e resultado em `FutureEntities`. O serviço de catálogo escuta em `127.0.0.1`. A reconexão do catálogo cobre trabalhos de preparação. |

## Lacunas até RF/CA

| Área | Lacuna ou evidência a obter |
| --- | --- |
| RF-01–11 · CA-03–07, CA-18–20 | Conferir em integração erro específico de aquisição e nova tentativa, confirmação/troca de candidato, recuperação com mídia íntegra e fallback de letra. A prévia orienta a adicionar referência. O OpenAPI descreve rotas de referências, mas a busca estática em `apps/web/src` e `apps/service/src` não encontrou ação na interface nem registro dessas rotas. Validar com Serviço antes de expor o fluxo. |
| RF-14–16, RF-18 · CA-02, CA-10–11, CA-15, CA-21 | Falta sessão solo com instrumental de faixa pronta, relógio comum, pausa/retomada, troca de fundo sincronizada, demonstração offline e coordenação com o serviço para liberar e posteriormente retomar o trabalho pesado. A prévia calcula `available.reading`, mas renderiza `<ruby>` sem consultar esse valor. Falta verificar a exibição PT/EN/JA, especialmente furigana e Vocaloid, contra referências independentes. |
| RF-17–20 · CA-08–09 | Falta integrar captura e estado do microfone, escolha de dispositivo, permissão negada, perda de captura, calibração/recalibração e monitoramento opcional. Falta ligar a altura ao relógio compartilhado, avaliar afinação/ritmo com eventos aprovados e distinguir silêncio, falha e ausência de referência. O protótipo avalia frames do contrato de laboratório. As medições físicas de latência/acústica, troca de dispositivo, desconexão, clipping e continuidade ficam pendentes. |
| RF-12–14, RF-16, RF-21–22 · CA-01–02, CA-12–14 | Faltam telas e contratos operacionais de QR/PIN, perfil, sessão, fila, histórico, resultados por trecho e gravação opcional. A fila precisa de identificador de requisição, recuperação na reconexão e permissão verificada pelo serviço. Validar múltiplos celulares, associação da pontuação versionada a música/perfil, persistência após reinício e ausência de áudio persistido com gravação desligada. |
| RNF-01–05 · CA-16–17 | Distribuição com Qualidade. Medir atraso visual, erro de sincronização, interrupções, resposta da fila e consumo do conjunto em Windows/Linux x86-64, CPU e 8 GB, quando houver sessão integrada. |

## Primeiro teste e próximo incremento

- Executado em `apps/web`: `npm test -- src/preview.test.ts` — 6/6 passaram. Cobre regras de qualidade, elegibilidade de notas e janelas de letra. O teste atual da regra de leitura verifica o valor calculado, sem verificar sua aplicação na tela.
- Executado em `experiments/stage-1/web`: `npm test -- src/audio.test.ts` — 22/22 passaram. Cobre sinais conhecidos, oitavas, atraso, silêncio, referência ausente, captura perdida simulada e pulsos sintéticos. Os testes atualizaram o cache local do Vitest em `node_modules/.vite` nos dois diretórios.
- Primeiro teste de regressão proposto após a designação dos arquivos: renderizar a prévia de uma faixa japonesa com texto e alinhamento aprovados, leitura não verificada e tokens com `reading`. A linha japonesa deve ficar visível sem `<rt>`. Ao aprovar a leitura, o furigana deve aparecer. Cobrir também a apresentação de palavras sincronizadas. É uma fatia de RF-18/CA-15 que pode avançar sem microfone, LAN ou faixa homologada. Coordenador decide a prioridade e a atribuição.
- Esta rodada verificou código e testes determinísticos. Microfone físico, navegador com a sessão integrada, qualidade musical e participação real na LAN seguem sem verificação. Nenhum build, servidor ou inferência foi iniciado.

## Revisão da proposta de sessão solo local

Plano de integração por leitura, com foco em RF-14/RF-16 e CA-11. O aceite de reprodução em CA-02 é demonstrável com a internet desconectada e o serviço local funcionando. A proposta abaixo foi comparada com o contrato de Serviço e os pontos de entrada atuais. O código de sessão e os testes descritos ainda serão implementados. O achado anterior do furigana já foi corrigido nos dois caminhos da prévia e verificado em testes de renderização sintéticos. [Contrato proposto](servico.md#proposta-de-contrato-da-sessão-solo-local), [App](../../../apps/web/src/App.tsx), [cliente HTTP](../../../apps/web/src/api.ts), [prévia](../../../apps/web/src/Preview.tsx)

### Fluxo e sequência de implementação

1. **Abertura e mídia fixada.** Oferecer «Cantar» nos detalhes da faixa `ready` com publicação aprovada. Um clique gera o UUID de abertura e desabilita novas partidas enquanto aguarda. `PUT` em `draining` mostra espera pelo worker ou pela trava. Consultar a sessão enquanto aguarda, renovar mesmo em `draining` e manter o áudio indisponível até `ready` confirmado pelo Serviço. Só preparar mídia com os IDs fixados pelo Serviço. Validar a predição e tratar falta de mídia, inclusive falha de leitura depois de começar. Atualizações de `useCatalog` não trocam a publicação durante a sessão. O usuário inicia ou retoma por controle explícito, com concessão válida. Em `api.ts`, manter status e `error.code`, passar sinais de cancelamento, evitar cache nas consultas de sessão e enviar `X-KRK-Client: web` nas mutações.
2. **Renovação e corte local.** Concentrar estado da sessão, temporizadores e controle de reprodução em um único módulo. Renovar a cada 5 s com uma requisição de renovação por vez. Tratar consulta `GET` como observação. Calcular o corte local a partir do instante do envio de `PUT` inicial ou `POST renew` bem-sucedido mais `lease_remaining_ms`, com margem anterior ao vencimento. Retentativa de `PUT` e `GET` podem informar estado, mas não prolongam o corte. Descartar respostas vencidas ou de tentativa anterior e limitar requisições que não respondem. Em falha ou tempo limite de renovação, pausar imediatamente. Se novo `renew` confirmar `ready` antes do corte anterior, permitir retomada explícita. Ao ocultar ou suspender a aba, pausar, suspender as renovações e invalidar a permissão local de tocar. Ao voltar, exigir renovação em primeiro plano e novo comando de reprodução. Se a confirmação anterior já tiver vencido, fechar a tentativa e emitir outro UUID somente quando o usuário pedir para iniciar de novo. Usar o resultado do loopback como sinal de conexão, pois o navegador pode informar `offline` quando só a internet externa caiu.
3. **Limpeza e estados terminais.** Em sair, voltar à Biblioteca, trocar de faixa, desmontar, terminar a música ou receber falha de artefato, parar e descarregar a mídia antes de enviar `DELETE`. Cancelar consultas/carregamentos e impedir que respostas tardias iniciem a reprodução. Enviar `DELETE` uma vez como melhor esforço em `pagehide`, inclusive se estiver `draining`. A expiração cobre a ausência do navegador ou a falha dessa chamada. Se a abertura ainda estiver em trânsito, tentar `DELETE` novamente caso a criação responda depois da saída. Em `ended`, `aborted`, `410` ou `404` após sessão conhecida, limpar a tentativa com seu próprio UUID e mostrar o motivo disponível. Em `409 track-not-ready`, atualizar a faixa. Em `solo-busy`, preservar a sessão em curso e oferecer nova tentativa ao usuário. Em `request-conflict`, fechar a tentativa e relatar conflito, sem emitir uma mutação para outro UUID.

### Teste com transporte simulado

Usar relógio monotônico controlado, promessas HTTP liberadas pelo teste e um reprodutor simulado que registre `play`, pausa e descarregamento. Acionar as mesmas operações que a tela oferece e conferir as requisições e a ordem das ações observáveis.

| Cenário | Resultado esperado |
| --- | --- |
| Faixa pronta, `draining` → `ready`, catálogo atualizado no meio | Nenhum `play` ou carregamento da mídia antes de `ready`. O cliente renova mesmo em `draining`. Em `ready`, carrega somente instrumental e predição fixados. A troca da publicação no catálogo mantém a mesma mídia. Faixa bloqueada ou `409 track-not-ready` permanece fora do canto. |
| Renovação, consulta tardia e loopback indisponível | `renew` no mesmo UUID estende o corte com base no envio. `GET` e `PUT` repetido não o estendem. Simular erro e requisição pendurada, avançar até a margem e verificar pausa antes do prazo do Serviço. Uma resposta atrasada não reativa a tentativa encerrada. |
| Aba oculta, retorno e saída com requisição em trânsito | Ocultar pausa. Mostrar a aba mantém o áudio parado até novo `renew` e comando explícito. Simular `pagehide`, saída durante `draining` e `DELETE` perdido. Pausar e descarregar antes de `DELETE`; `ready` atrasado não volta a tocar. Em nova sessão, ignorar resposta tardia do UUID anterior. |
| Artefato ausente ou estado terminal | Falha no instrumental ou na predição interrompe a sessão, com aviso e `DELETE` da própria sessão. Exercitar `ended`, `aborted/drain-timeout`, `aborted/client-timeout`, `aborted/service-restarted`, `410` e `404`. Conferir mensagem, áudio parado e ausência de novas renovações. |

O teste simulado comprova as decisões do cliente quando o JavaScript executa. Para CA-11, testar também corte audível com mídia já em buffer, aba suspensa e resposta HTTP pendurada. Temporizador e eventos de ciclo de vida no JavaScript, sozinhos, não garantem que um elemento de áudio pare se a execução for congelada. Se a exigência cobrir essa condição, validar corte delegado ao relógio de áudio antes do prazo, por exemplo com ganho agendado na cadeia de reprodução, além de pausar o elemento assim que o código voltar a executar.

### Pontos a fechar com Serviço

- Confirmar o JSON e a nulabilidade de `id`, `track_id`, `publication_id`, `config_version`, IDs fixados, `state`, `reason` e `lease_remaining_ms`. Definir em que instante do servidor se calcula o restante e quais motivos chegam no `410`. Até isso ser fechado, o cliente pode usar `GET` para detalhar o motivo após interromper a mídia.
- Confirmar se uma leitura posterior deve trazer os campos fixados completos e se os sinais durante `draining` usam o mesmo campo de motivo terminal. Documentar que o cliente não usa `GET`, resposta repetida a `PUT` ou `active_job` vazio como autorização para estender o prazo.
- Acordar margem e política de suspensão antes do teste integrado. A proposta fixa renovação a cada 5 s, mas ainda não fixa limite da chamada e margem local. Se `DELETE` chegar antes de um `PUT` que deixou o navegador, a resposta pode ser `404` e a criação tardia ocupar a sessão até o prazo. A limpeza posterior cobre respostas recebidas; o TTL cobre cliente desaparecido. Testar esse ordenamento e confirmar que a janela é aceitável.

## RF-21 — Histórico de múltiplos trechos

A sessão atual guarda um único trecho final. `endSegment()` calcula os limites a partir do primeiro e do último quadro aceitos. `startSegment()` e `clear()` apagam essa medida, e uma lacuna de captura maior que 150 ms substitui o acumulador aberto. Busca, troca de microfone e calibração já interrompem a observação, mas alguns ramos chamam `clear()` antes de a voz encerrar. Para preservar medidas anteriores, concentrar o fechamento em uma operação que consome o trecho aberto uma única vez e acrescenta somente seus agregados à lista da sessão. [Pontuação](../../../apps/web/src/solo-score.ts#L90) · [Eventos da sessão](../../../apps/web/src/SoloSession.tsx#L209) · [Observação da voz](../../../apps/web/src/solo-voice.ts#L83)

### Critérios de interface

- **Limites.** Fechar antes de reiniciar nos eventos de pausa, busca (antes de limpar o relógio e mover o cursor), troca voluntária de entrada, início de calibração, espera de mídia, ocultação da aba e lacuna de quadros maior que 150 ms. Na lacuna, fechar com o último quadro anterior e começar com o primeiro quadro novo. Fechamentos repetidos vindos de pausa, busca e `ended` produzem uma única entrada. Quadros tardios do observador anterior ficam fora dos dois trechos. A faixa continua no relógio atual e não se aplica compensação acústica.
- **Validade.** Aceitar intervalo finito de duração positiva, dentro da referência fixada, com sobreposição elegível e medida de afinação obtida de voz comparável. Excluir silêncio, espera, captura inexistente, intervalos sem referência elegível e o trecho aberto invalidado por perda de captura. Manter trechos válidos já fechados em memória depois de uma perda intermediária. Afinação zero é medida válida. Ritmo nulo aparece como «Sem medida».
- **Ordem.** Acrescentar pela ordem em que os trechos foram executados. Uma busca para trás pode produzir intervalos sobrepostos ou idênticos. Manter todas as ocorrências, inclusive com métricas idênticas. O ordinal na lista, dentro do UUID da sessão, distingue ocorrências no contrato e na tela. Congelar a lista para o PUT e preservar seu conteúdo e ordem em cada retentativa.
- **Persistência.** Priorizar fim natural com perfil e concessão ativos. Preservar o bloqueio atual se a captura estiver perdida no fim, mesmo com medidas anteriores. Proposta para alinhar com Serviço: se o fim for silencioso com captura válida, salvar os trechos válidos já fechados. Saída antecipada, perda da concessão, sessão anônima ou lista vazia seguem pelo encerramento sem resultado. Parar áudio e captura antes do PUT e manter as retentativas de idempotência sem DELETE concorrente. [Conclusão atual](../../../apps/web/src/solo-session.ts#L221)
- **Exibição.** Manter uma entrada por sessão no histórico do perfil escolhido, com faixa, publicação, versões e data. Dentro da entrada, listar trechos experimentais em ordem de execução, numerados e com intervalo, afinação e ritmo por linha. Adaptar resultado legado a uma linha com os valores que foram gravados. Sem média ou nota da faixa nesta extensão, pois trechos repetidos e lacunas alterariam a cobertura. [Histórico atual](../../../apps/web/src/SoloHistory.tsx#L12)

### Testes de aceite propostos

| Cenário sintético | Evidência esperada |
| --- | --- |
| Pausa, busca para trás e troca de entrada | Cantar 12–13 s, pausar e cantar 6–7 s duas vezes com os mesmos valores, então trocar de dispositivo e cantar 20–21 s. Confirmar quatro linhas na ordem executada e limites iguais nas duas ocorrências repetidas. Disparar fechamento em duplicidade e quadros tardios para conferir a ausência de entradas extras ou contaminação. |
| Silêncio, lacuna, perda e fim | Alternar trechos válidos com silêncio, lacuna superior a 150 ms, referência inelegível e perda de captura. Conferir corte no último quadro válido anterior à lacuna e exclusão dos trechos inelegíveis. Cobrir ritmo nulo e afinação zero. Conferir os ramos de recuperação da captura, perda no fim e fim silencioso com medidas anteriores segundo a política aprovada. Fim sem medidas, saída antecipada e concessão vencida não enviam resultado. |
| Contrato e apresentação | Confirmar mídia e captura paradas antes do primeiro PUT. Simular resposta perdida e repetir a lista integral na mesma ordem, sem DELETE concorrente. Alterar/reordenar a lista para comprovar conflito segundo o contrato. Consultar perfis homônimos por ID, trocar seleção com resposta em trânsito e renderizar registros novos e legados sem agregado. Em ensaio integrado, conferir que o histórico mantém os trechos e suas versões após reiniciar Serviço. |

**A alinhar no OpenAPI** — Forma retrocompatível do pedido e da resposta, limites explícitos de itens e bytes, e comportamento se o limite for atingido. A Interface deve informar perda de cobertura ou impossibilidade de salvar, sem truncar silenciosamente. Confirmar também que a ordem faz parte da comparação de idempotência e que o contrato aceita intervalos repetidos e sobrepostos. [OpenAPI atual](../../openapi.yaml#L126)

**Status** — Revisão estática concluída. Critérios e cenários propostos para RF-21, com persistência após reinício a verificar no CA-14. Nenhum código, teste ou build executado nesta rodada.

**Melhorias/vulnerabilidades** — A lista perderia trechos nas transições que hoje limpam ou substituem o acumulador. O fechamento único antes da limpeza e a validação da ordem no contrato são os pontos principais a proteger.
