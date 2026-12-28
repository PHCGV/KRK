# Checklist de desenvolvimento — Sistema de karaokê local

Fonte de escopo: [README.md](README.md). Este arquivo transforma o planejamento em tarefas verificáveis; o README continua sendo a referência para requisitos e limites do produto.

Status em 11/09/2026: catálogo local da etapa 2 com importação, fila persistente,
prévia e provedores experimentais de letras. A preparação de MIRROR agora usa
uma referência externa hash-keyed com autorização não presumida. A preparação
permanece experimental; qualidade musical, revisão humana, captura física e alvo
nativo Windows/Linux em 8 GB continuam pendentes. Ainda não há instalador nem
experiência completa de canto.

Evidências mais recentes (11/09/2026):

- A fonte Genius informada pelo usuário foi consultada apenas para este arquivo
  local, ligada ao SHA-256 da gravação; o manifesto mantém `authorized=false` e
  `candidate-mismatch` (`.local/data/lyrics/` e [relatório de pesquisa](docs/research/ado-mirror-lyrics.md)).
- O contrato `krk.prediction/v2` preserva a letra em linhas Unicode e remove o
  rateio proporcional do produto. Na reavaliação do artefato de MIRROR, somente
  20 de 59 linhas tiveram observação acústica (33,9%); o início omitido pelo ASR
  permaneceu sem tempo e a faixa segue `Bloqueada` corretamente.
- pYIN e TorchCrepe agora produzem eventos `krk.melody/v1`; o ensaio controlado
  de 440 Hz gerou um evento com 200 frames e confiança média aproximada de
  0,963. Na execução real de MIRROR, foram gerados 55 eventos, mas 60,56% dos
  frames comparáveis ficaram ambíguos por divergência entre detectores e apenas
  6,86% dos frames foram elegíveis. A faixa continua bloqueada e ainda precisa
  de validação musical independente ([evidência](experiments/stage-1/runs/mirror-melody-v1.md)).
- O modelo D (MelBand Roformer) não apresentou melhora perceptível segundo a
  revisão do proprietário; permanece sem promoção em
  [mirror-instrumental.json](experiments/stage-1/reviews/mirror-instrumental.json).
- Verificações executadas: 63 testes Python do laboratório (3 opcionais
  ignorados), 40 testes de preparação/referências/linha temporal, 8 testes e
  build do frontend, 7 testes HTTP/lifecycle e 1 teste C++ do serviço. O OpenAPI
  3.1 foi carregado e `npm audit --audit-level=high` não encontrou vulnerabilidades.

## Como acompanhar

- Marcar `[x]` somente quando a tarefa estiver implementada ou investigada, conforme o caso, e sua verificação tiver evidência registrada.
- Acrescentar à tarefa concluída um link para código, teste, relatório ou artefato. Nos ensaios, registrar data, versões, configuração e ambiente.
- Registrar tarefas impedidas como `Bloqueada — motivo; condição para retomar`, mantendo a caixa aberta.
- RF, RNF e CA referem-se aos identificadores do README. Os CA estão detalhados na checklist de aceitação ao final.
- Desdobrar trabalho em tickets locais quando necessário, seguindo [as convenções do rastreador](docs/agents/issue-tracker.md). Este arquivo é a visão geral, não um arquivo combinado de tickets.
- Concluir o critério de saída de cada etapa antes de avançar à seguinte. As etapas são entregas internas; a primeira versão disponibilizada deve reunir todo o escopo aprovado.
- Se um experimento reprovar uma capacidade, registrar a reprovação e revisar a solução antes de avançar. Não marcar a capacidade como suportada nem reduzir o escopo automaticamente.

## Etapa 1 — Validar o núcleo técnico

Objetivo: comprovar a viabilidade da preparação local e da captura/avaliação ao vivo antes de construir a experiência completa.

### Corpus e método de avaliação

- [ ] Reunir 30 músicas autorizadas: dez em português, dez em inglês e dez em japonês; registrar origem e autorização de uso.
- [ ] Preparar referências verificadas de texto, tempos, leitura japonesa e melodia para comparação dos ensaios.
- [ ] Incluir no conjunto japonês Vocaloid com trechos rápidos, vozes agudas, coros, vogais prolongadas e mudanças de idioma.
- [ ] Incluir letras de versões incorretas, traduções e romanizações para testar rejeição como texto original da gravação.
- [ ] Separar a revisão humana do corpus de teste do fluxo de importação do produto, que deve continuar automático.
- [ ] Definir como medir erros de texto, alinhamento, cobertura vocal, furigana, referência melódica e qualidade dos stems.
- [ ] Registrar CPU, sistema operacional, RAM, navegador e dispositivos de áudio de cada ambiente de ensaio.

### Experimentos de preparação

Infraestrutura disponível: [instalação verificada dos modelos](experiments/stage-1/setup_models.py),
[checagem prévia](experiments/stage-1/preflight.py), seis workers e
[ensaios técnicos sem aprovação artificial](docs/adr/0001-ensaios-tecnicos-com-revisao-pendente.md).
As caixas abaixo incluem medição de qualidade; não são concluídas somente pelo
sucesso de execução dos modelos.

- [x] Ensaiar FFmpeg/FFprobe para inspeção, decodificação e normalização, verificando duração e preservação da linha temporal. — [Ensaio Linux: dez decodificações, sete normalizações e hashes dos originais preservados](experiments/stage-1/VALIDATION.md#arquivos-reais).
- [ ] Ensaiar `audio-separator` com modelo compatível com ONNX Runtime CPU; medir resíduos vocais, perda de acompanhamento e memória.
- [ ] Ensaiar `faster-whisper` com `small` multilíngue em INT8 nos três idiomas; medir erros e alucinações em canto.
- [ ] Comparar transcrição local com letra conhecida e alinhamento local; avaliar se a letra corresponde à gravação, além da validade dos timestamps.
- [ ] Avaliar alinhadores por idioma, incluindo WhisperX como candidato, sem presumir suporte validado a japonês cantado ou Vocaloid.
- [ ] Ensaiar `librosa.pyin` no vocal separado; medir precisão, cobertura, confiança e comportamento em coros e trechos não avaliáveis.
- [ ] Ensaiar SudachiPy e dicionário japonês; comparar leituras com o canto e identificar palavras desconhecidas ou leituras divergentes.
- [ ] Avaliar, quando necessário, reprocessamento de trechos suspeitos, áudio original versus vocal separado e modelos alternativos, executados sequencialmente.
- [ ] Validar separadamente texto, sincronização, leitura japonesa e referência melódica, inclusive no subconjunto Vocaloid.
- [ ] Calibrar filtros de integridade, duração, ordenação temporal, cobertura vocal e confiança com base no corpus.
- [ ] Medir frequência de bloqueios e de resultados incorretos aprovados pelos filtros; documentar limitações residuais.

### Áudio ao vivo e desempenho

- [ ] Prototipar captura de um microfone no navegador do PC em `localhost`, com Web Audio e AudioWorklet.
- [ ] Validar detecção monofônica ao vivo e comparação com a referência pré-processada usando uma linha temporal comum.
- [x] Testar sinais conhecidos com afinação correta, desafinação e mudanças de oitava. — [Testes YIN/pontuação](experiments/stage-1/web/src/audio.test.ts) e [ensaio AudioWorklet com sinal sintético](experiments/stage-1/VALIDATION.md#software-e-sinais-controlados); não substituem canto real.
- [x] Testar atraso vocal, silêncio, ausência de referência e falha de captura como situações distintas. — [Testes de pontuação com entradas controladas](experiments/stage-1/web/src/audio.test.ts); permissão e desconexão físicas ainda pendentes.
- [ ] Ensaiar compensação de latência e retorno de voz opcional, inicialmente desligado.
- [ ] Medir duração por etapa e pico de memória do conjunto: sistema, serviço experimental, navegador, banco e worker.
- [ ] Ensaiar o caminho por CPU em Windows e Linux x86-64 com 8 GB, sem GPU dedicada, registrando comprovação ou reprovação da meta. (RNF-01, RNF-03, RNF-04)
- [ ] Medir atraso da visualização, erro de sincronização e interrupções de áudio; definir metas numéricas a partir dos resultados. (RNF-02, RNF-05)
- [ ] Verificar liberação de memória ao encerrar cada etapa pesada e interrupção segura da preparação antes do canto.

### Decisões e critério de saída

- [ ] Fixar versões, modelos, hashes e licenças dos candidatos aprovados; registrar alternativas quando um candidato falhar.
- [ ] Documentar critérios de aprovação/bloqueio e os pesos e critérios da pontuação, com versionamento e tratamento de trechos não avaliáveis.
- [ ] Produzir relatório de qualidade por idioma, incluindo Vocaloid, consumo de recursos e limitações observadas.
- [ ] Aprovar a passagem à etapa 2 somente com núcleo técnico validado, critérios documentados e decisões sobre capacidades reprovadas resolvidas.

## Etapa 2 — Importação e catálogo

Dependência: saída da etapa 1 aprovada. Cobertura principal: RF-01 a RF-11; persistência e base do funcionamento offline.

### Estrutura, contratos e persistência

- [ ] Estruturar o serviço C++20 com CMake/Drogon, a interface React/TypeScript e os workers Python isolados.
- [ ] Disponibilizar builds verificáveis do serviço nos sistemas-alvo e um fluxo de desenvolvimento documentado.
- [ ] Definir diretórios de aplicativo, banco, mídia, modelos, temporários e backups, com responsabilidades e ciclo de vida claros.
- [ ] Modelar e versionar o esquema SQLite para músicas, proveniência, trabalhos, artefatos, perfis, sessões, fila e resultados.
- [ ] Reservar o acesso ao SQLite ao serviço C++; workers devem produzir arquivos e manifestos.
- [x] Documentar em OpenAPI as operações de biblioteca, importações, perfis, sessões, fila e resultados antes de implementar as telas consumidoras. — [Contrato](docs/openapi.yaml); perfis/sessões/fila permanecem reservados às etapas seguintes.
- [ ] Identificar nos contratos as operações administrativas e as permitidas a participantes; definir respostas de erro.
- [ ] Definir eventos WebSocket para progresso, estado dos trabalhos e sessão, incluindo recuperação de estado após reconexão.
- [ ] Definir mensagens JSON versionadas dos workers com identificador de trabalho, etapa, entradas, configuração, saída, progresso, resultado e erro.
- [x] Registrar versões de protocolo, configuração, modelos e referência musical em cada tentativa de preparação. — Manifestos `krk.worker/v1`, `adapter_revision` e proveniência hash-keyed.

### Aquisição e proveniência

- [ ] Implementar importação de arquivo local com validação de formato e decodificação antes da preparação. (RF-01)
- [ ] Implementar aquisição autorizada de áudio do YouTube com `yt-dlp` e vídeo opcional por escolha do usuário. (RF-02)
- [ ] Verificar dependências de JavaScript e manutenção do adaptador de aquisição nos sistemas-alvo.
- [ ] Implementar identificação de músicas por links de Spotify e Apple Music e busca de gravação correspondente no YouTube. (RF-03)
- [ ] Exibir o candidato e permitir confirmar, escolher outra versão ou cancelar antes do download. (RF-03)
- [ ] Persistir link solicitado, fonte efetiva, título, artista e duração disponíveis; exibir corretamente a origem do áudio. (RF-04)
- [ ] Distinguir link não suportado, fonte indisponível, falha de rede/download e ausência de correspondência. (RF-05)
- [ ] Verificar espaço disponível antes de aquisição e processamento; preservar a biblioteca existente em caso de falha.

### Letras, leitura e alinhamento

- [x] Definir adaptadores substituíveis de letras com origem, identificação da música/versão, idioma, texto, leitura disponível e condições de armazenamento/exibição. — [workers/lyrics.py](workers/lyrics.py) e [ADR 0002](docs/adr/0002-lyrics-provenance.md).
- [x] Verificar autorização e condições de acesso antes de integrar um provedor; registrar Genius e Uta-Net como candidatos condicionais, não dependências obrigatórias. — [Relatório de pesquisa](docs/research/ado-mirror-lyrics.md); Uta-Net retorna `provider-restricted` sem permissão.
- [ ] Implementar provedores apenas quando houver acesso autorizado compatível com o uso; documentar os que permanecerem indisponíveis.
- [ ] Manter credenciais no serviço local e distinguir ausência de resultado, indisponibilidade e acesso não autorizado.
- [ ] Rejeitar letra de outra gravação/versão, tradução e romanização apresentada como substituta do texto original.
- [x] Preservar texto original, leitura cantada e tempos como dados separados; guardar fonte, versão do texto e configuração de alinhamento. — `lyrics_lines`, `reading`, `alignment` e `lyrics_provenance` em `krk.prediction/v2`.
- [ ] Priorizar leitura da fonte quando compatível com o áudio, usando dicionário como alternativa sem presumir equivalência entre caractere e nota.
- [ ] Acionar transcrição local automaticamente quando não houver letra externa utilizável, inclusive sem internet. (RF-07)
- [x] Implementar alinhamento local conservador e furigana sem exigir edição manual; texto não observado permanece sem tempo. — `workers/timeline.py` e testes de timeline v2; qualidade musical ainda pendente.

### Workers, qualidade e recuperação

- [x] Implementar normalização, separação vocal, obtenção/transcrição de letra, alinhamento, eventos melódicos e furigana japonês. (RF-06, RF-07) — contratos v2 implementados; aprovação de qualidade permanece pendente.
- [x] Implementar os estados Importando, Aguardando confirmação, Na fila, Processando, Pronta, Bloqueada, Falha e Cancelada, com transições persistidas. — API/lifecycle tests do serviço C++.
- [x] Executar somente uma etapa pesada por vez e liberar os modelos/memória ao encerrá-la. — lease do worker e teste de árvore de processos.
- [x] Exibir etapa e progresso quando disponíveis; permitir cancelamento. (RF-10) — estados e tentativa persistidos no catálogo.
- [x] Produzir saídas temporárias, validar manifestos e publicar a faixa somente com todos os artefatos obrigatórios válidos. (RF-08) — hashes/duração/manifestos verificados antes da publicação.
- [x] Bloquear resultados insuficientes com motivos específicos e filtros versionados conforme o corpus. — MIRROR permanece `inconclusive`/`Bloqueada` com quatro dimensões `unverified`.
- [x] Permitir nova tentativa de faixa bloqueada, com falha ou cancelada; registrar configuração e versão de cada tentativa. (RF-09) — retry preserva publicação anterior e invalida cache alterado.
- [x] Após interrupção/reinício, conferir artefatos e retomar da primeira etapa não validada, sem deixar trabalhos presos como ativos. (RF-10) — testes de SIGKILL/reconciliação.
- [x] Preservar originais, artefatos válidos e dados de outras músicas quando houver falha ou cancelamento. — hashes e testes de cancelamento.
- [x] Registrar falhas por trabalho e etapa, sem PINs ou credenciais nos logs. — códigos/diagnósticos por tentativa.

### Biblioteca e critério de saída

- [x] Implementar busca por título, artista e idioma, com estado de preparação e disponibilidade dos arquivos. (RF-11) — API e tela Biblioteca.
- [x] Manter biblioteca utilizável durante importações e falhas de workers. — teste de corrupção não publica faixa parcial.
- [ ] Verificar importação local sem internet com modelos disponíveis e acesso offline às faixas prontas.
- [ ] Testar aquisição, confirmação, fallback de letras, bloqueio, cancelamento e recuperação sem publicação parcial. (CA-03 a CA-07, CA-18 a CA-20)
- [ ] Aprovar a passagem à etapa 3 com importação e recuperação verificadas, proveniência persistida e fallback local funcionando.

## Etapa 3 — Experiência de canto

Dependência: saída da etapa 2 aprovada. Cobertura principal: RF-14 a RF-21 no fluxo solo; RNF-02 e RNF-05.

### Reprodução e interface do PC

- [ ] Construir a interface inicial em português, com identidade visual própria e fluxo de operação pelo PC.
- [ ] Reproduzir o instrumental de uma faixa pronta usando uma linha temporal comum para áudio, letras, notas e vídeo.
- [ ] Exibir letras sincronizadas nos três idiomas e texto japonês original com furigana. (RF-18)
- [ ] Exibir referência melódica e altura vocal detectada ao vivo. (RF-18)
- [ ] Implementar início, pausa e retomada administrativas sem perder sincronização. (RF-14)
- [ ] Oferecer fundo neutro, imagem local, vídeo local e vídeo importado opcional; preservar sincronização na troca. (RF-15)
- [ ] Antes do canto, interromper com segurança o processamento pesado e liberar recursos; permitir continuação posterior do trabalho. (CA-11)

### Captura, calibração e avaliação

- [ ] Permitir selecionar microfone, indicar captura e tratar permissão negada e desconexão. (RF-17)
- [ ] Implementar captura e análise no AudioWorklet do navegador do PC, sem enviar áudio aos workers.
- [ ] Implementar calibração de captura/reprodução e reavaliá-la quando o dispositivo mudar. (RF-20)
- [ ] Implementar retorno de voz opcional, inicialmente desligado, respeitando a calibração. (RF-20)
- [ ] Avaliar afinação e ritmo de um cantor por vez, aceitando mudança de oitava conforme o critério validado. (RF-19)
- [ ] Distinguir silêncio do cantor, falha de captura e trecho sem referência confiável; identificar trechos não avaliáveis.
- [ ] Exibir pontuação final e medidas por trecho; salvar versão do algoritmo e da referência no resultado. (RF-21)

### Verificação e critério de saída

- [ ] Testar afinação correta, desafinação, oitavas e entrada atrasada com sinais conhecidos. (CA-08, CA-09)
- [ ] Verificar pausa, retomada e troca de fundo com sincronização e continuidade do áudio. (CA-10)
- [ ] Medir o fluxo integrado contra as metas definidas na etapa 1 e registrar desvios.
- [ ] Demonstrar canto solo de músicas prontas sem internet. (RF-16, CA-02)
- [ ] Avaliar visualização e canto nos três idiomas, incluindo Vocaloid e furigana. (CA-15, CA-21)
- [ ] Aprovar a passagem à etapa 4 com sessão solo sincronizada, avaliação validada e uso offline demonstrado.

## Etapa 4 — Participantes e histórico

Dependência: saída da etapa 3 aprovada. Cobertura principal: RF-12 a RF-14, RF-21 e RF-22.

### Perfis, sessão e acesso local

- [ ] Implementar perfis locais e histórico individual, disponíveis offline. (RF-12, RF-16)
- [ ] Implementar sessão ativa e associação entre participante, perfil e música na fila. (RF-12)
- [ ] Gerar QR code e PIN para entrada de celulares na mesma rede. (RF-13)
- [ ] Implementar no celular entrada na sessão, escolha de perfil, busca e adição à fila. (RF-13)
- [ ] Distinguir no serviço a autorização administrativa do PC da autorização concedida ao participante pelo PIN.
- [ ] Verificar no serviço as permissões de importação, configurações, início/pausa/retomada e reorganização da fila. (RF-14)
- [ ] Manter o navegador do PC em `localhost` para captura de áudio; validar participação pela rede local sem exigir microfone no celular.
- [ ] Verificar operação local sem conta online obrigatória, exposição pública ou telemetria externa obrigatória.

### Fila compartilhada e reconexão

- [ ] Implementar reorganização administrativa da fila e atualização da sessão via WebSocket.
- [ ] Identificar operações de fila para impedir duplicações ao repetir uma requisição.
- [ ] Recuperar o estado atual da sessão ao reconectar um celular.
- [ ] Testar vários celulares com adições concorrentes, repetição de requisições e reconexões, sem perda ou duplicação. (CA-12)
- [ ] Medir resposta da fila e definir/verificar sua meta numérica com base em evidências. (RNF-05)
- [ ] Testar tentativa de ação administrativa por participante, verificando rejeição no serviço. (CA-13)

### Relatórios e gravação opcional

- [ ] Associar resultados e medidas por trecho à música e ao perfil corretos; contextualizar comparações com as versões do algoritmo e da referência. (RF-21)
- [ ] Implementar consulta ao histórico e aos relatórios individuais após reinício do aplicativo.
- [ ] Permitir ativar gravação local da performance e enviá-la apenas ao serviço local. (RF-22)
- [ ] Verificar que áudio do microfone não é persistido quando a gravação está desativada, mesmo com resultados salvos. (RF-22)
- [ ] Implementar reprodução posterior e exclusão da gravação, mantendo o estado de arquivos e metadados consistente.
- [ ] Verificar resultados e gravações habilitadas após reinício, além da ausência de áudio persistido quando desabilitadas. (CA-14)

### Critério de saída

- [ ] Demonstrar link → confirmação → preparação → fila → canto → relatório com música, proveniência e perfil corretos. (CA-01)
- [ ] Aprovar a passagem à etapa 5 com fluxo PC/celulares, permissões, fila consistente e persistência de histórico e gravações verificados.

## Etapa 5 — Empacotamento e validação completa

Dependência: saída da etapa 4 aprovada. Objetivo: entregar todo o escopo em Windows/Linux x86-64.

### Instalação e inicialização

- [ ] Implementar instalador e inicializador nativos que iniciem o serviço local e abram a interface.
- [ ] Gerenciar runtimes, dependências e modelos conforme suas licenças, sem configuração manual de Python.
- [ ] Verificar integridade dos modelos e dependências usando as versões/hashes definidos e tratar obtenção inicial interrompida ou ausente.
- [ ] Informar necessidade de conexão para aquisições e dependências/modelos ainda ausentes, preservando uso das músicas já prontas.
- [ ] Implementar a opção de executar workers em Docker, mantendo instalação nativa como fluxo padrão.
- [ ] Verificar que reprodução e captura de microfone funcionam sem Docker e que workers conteinerizados respeitam os mesmos contratos de arquivos e mensagens.

### Atualização, backup e manutenção

- [ ] Implementar atualização preservando biblioteca, perfis, histórico e mídia.
- [ ] Executar migrações versionadas do SQLite com backup prévio e testar recuperação diante de falha de migração.
- [ ] Implementar backup consistente do banco e dos arquivos referenciados.
- [ ] Implementar restauração e verificar que dados pessoais e mídia não dependem de novo download; modelos podem ser obtidos novamente.
- [ ] Testar pouco espaço durante operações de armazenamento, preservando dados válidos e evitando publicação parcial.
- [ ] Documentar diretórios efetivos, manutenção de integrações, obtenção de modelos e configuração eventual de credenciais de provedores.
- [ ] Verificar logs por trabalho/etapa sem segredos e funcionamento sem telemetria externa obrigatória.

### Compatibilidade e entrega

- [ ] Testar instalação limpa, primeira inicialização, atualização e restauração em Windows e Linux. (CA-16)
- [ ] Validar navegadores e dispositivos de áudio, incluindo permissão, desconexão e troca de microfone; publicar a matriz realmente testada.
- [ ] Repetir as medições do conjunto em computadores de 8 GB sem GPU nos dois sistemas, agora com a aplicação integrada. (CA-17)
- [ ] Verificar preparação por CPU, reprodução contínua, sincronização, visualização e resposta da fila contra os critérios documentados. (RNF-01 a RNF-05)
- [ ] Executar e registrar todos os cenários CA-01 a CA-21 da checklist abaixo na versão candidata.
- [ ] Acrescentar ao README comandos de build, inicialização, testes e Docker somente depois que existirem e forem verificados.
- [ ] Documentar instalação, fluxo PC/celulares, funcionamento offline, backup/restauração e solução de falhas conhecidas.
- [ ] Publicar limitações verificadas, condições externas das integrações e capacidades ainda não comprovadas sem apresentá-las como suporte garantido.
- [ ] Liberar a primeira versão apenas com todo o escopo aprovado integrado, critérios de saída atendidos e evidências de aceitação registradas.

## Checklist de aceitação da versão

As verificações abaixo consolidam os CA do README. Marcar cada cenário somente após registrar resultado, ambiente, versão e evidência. Uma implementação concluída não substitui a execução do cenário integrado.

- [ ] **CA-01 — Fluxo completo:** link → confirmação → preparação → fila → canto → relatório, com proveniência, música e perfil corretos. Evidência: pendente.
- [ ] **CA-02 — Offline:** preparar arquivo local sem internet com modelos disponíveis; reproduzir música pronta e consultar biblioteca/histórico. Evidência: pendente.
- [ ] **CA-03 — Correspondência incorreta:** trocar ou cancelar candidato de Spotify/Apple Music antes do download, com origem real visível. Evidência: pendente.
- [ ] **CA-04 — Falha de aquisição:** rede interrompida, fonte indisponível e link não suportado produzem erros específicos e nova tentativa, mantendo a biblioteca utilizável. Evidência: pendente.
- [ ] **CA-05 — Falha técnica:** arquivo corrompido, pouco espaço e encerramento do worker não publicam faixa parcial nem danificam dados anteriores; recuperação controlada. Evidência: pendente.
- [ ] **CA-06 — Qualidade insuficiente:** artefato ausente, tempos inválidos e baixa confiança bloqueiam a faixa com motivo e reprocessamento disponível. Evidência: pendente.
- [ ] **CA-07 — Cancelamento/reinício:** trabalhos saem de estados ativos interrompidos e somente etapas concluídas e validadas são reaproveitadas. Evidência: pendente.
- [ ] **CA-08 — Afinação:** sinais conhecidos distinguem afinação/desafinação e aceitam oitavas segundo critérios documentados. Evidência: pendente.
- [ ] **CA-09 — Ritmo e captura:** atraso altera medida de ritmo; silêncio, referência ausente e desconexão do microfone são diferenciados. Evidência: pendente.
- [ ] **CA-10 — Sincronização:** pausa, retomada e troca de fundo mantêm áudio, letras, vídeo e notas sincronizados, sem interrupções audíveis. Evidência: pendente.
- [ ] **CA-11 — Recursos durante o canto:** worker pesado libera recursos antes da sessão e o trabalho pode continuar depois. Evidência: pendente.
- [ ] **CA-12 — Concorrência/reconexão:** vários celulares mantêm fila consistente, sem perdas ou duplicação por repetição de requisição, recuperando estado após reconexão. Evidência: pendente.
- [ ] **CA-13 — Permissões:** serviço rejeita ação administrativa do participante e permite busca/entrada na fila conforme a sessão. Evidência: pendente.
- [ ] **CA-14 — Gravação:** áudio só persiste quando habilitado; reprodução, exclusão e resultados são verificáveis após reinício. Evidência: pendente.
- [ ] **CA-15 — Idiomas:** preparação e visualização avaliadas em português, inglês e japonês, incluindo furigana. Evidência: pendente.
- [ ] **CA-16 — Distribuição:** instalação limpa e atualização funcionam sem configurar Python manualmente; restauração recupera banco e mídia associados. Evidência: pendente.
- [ ] **CA-17 — Hardware-alvo:** medições completas comprovam ou reprovam explicitamente a meta de 8 GB sem GPU em Windows e Linux; reprovações exigem revisão antes de declarar suporte. Evidência: pendente.
- [ ] **CA-18 — Letra autorizada:** texto e origem preservados, leitura e tempos validados separadamente e artefatos permitidos reproduzidos offline. Evidência: pendente.
- [ ] **CA-19 — Fallback de letras:** fonte indisponível, não autorizada ou sem resultado aciona transcrição local, sem dependência obrigatória de Genius/Uta-Net ou edição manual. Evidência: pendente.
- [ ] **CA-20 — Letra incompatível:** outra versão, tradução ou romanização são rejeitadas como original; outra fonte autorizada ou transcrição local é utilizada. Evidência: pendente.
- [ ] **CA-21 — Vocaloid:** canto rápido, coro e leitura divergente são avaliados contra referência; resultados insuficientes são bloqueados com motivo mesmo que o alinhador termine. Evidência: pendente.

## Limites a preservar durante o desenvolvimento

Ficam fora desta checklist: uso comercial, múltiplos estabelecimentos, duetos com avaliação separada, vários microfones avaliados simultaneamente, geração de fundos por IA, equivalência ao algoritmo do DAM ou uso de elementos proprietários, PostgreSQL, servidor público e contas/IA remota obrigatórias.

Downloads dependem de disponibilidade e autorização; remoção de DRM não faz parte do projeto. Transcrição, furigana, separação e alinhamento não têm garantia universal de acerto. GPU é opcional, e nenhum provedor de letras candidato deve se tornar requisito obrigatório para o caminho local.
