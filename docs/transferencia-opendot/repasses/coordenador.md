# KRK · Repasse do coordenador

## Status

Baseline local de 05/12/2026 concluído. Três testes existentes de alinhamento passaram com entradas simuladas. A raiz canônica é `/home/city/ドキュメント/Proprio/krk`. O checkout está em `master`, sem commits, com os arquivos do projeto não rastreados. A etapa 1 segue em validação. O teste de recuperação após interrupção também passou no Linux. A única escrita do coordenador no checkout foi este repasse.

## Três decisões vigentes

1. **Escopo e sequência.** A etapa 2 pode avançar com a homologação externa pendente, conforme a especificação local aprovada. O produto continua sujeito aos aceites integrais do README, incluindo canto solo, operação offline de músicas prontas, participantes na LAN, histórico e instalação nativa em Windows/Linux. CPU e 8 GB seguem como meta a medir. [Escopo](../../../README.md), [Checklist](../../../Todo.md), [Etapa 2](../../../.scratch/stage-2/spec.md)
2. **Integridade dos resultados musicais.** `krk.prediction/v2` preserva as linhas Unicode e deixa sem tempos o texto sem observação. A prévia normal oculta tempos e notas ainda sem validação. Homologação exige referências independentes. O vínculo pelo hash identifica a gravação. A letra experimental do Genius conserva `authorized=false`. [ADR de proveniência](../../adr/0002-lyrics-provenance.md), [ADR da linha temporal](../../adr/0003-timeline-v2.md), [Critérios de aceitação musical](../../../.scratch/timeline-v2/spec.md)
3. **Integração e preservação.** Apenas o serviço C++ acessa SQLite em operação. Workers entregam arquivos e manifestos. O coordenador atribui um escritor por arquivo e mantém builds e inferências pesadas em série. Reservas de avaliação, originais e referências pessoais ficam em seus locais. O trabalho ocorre no checkout atual, com publicação, mudanças de acesso e rotinas fora do escopo. [Equipe](../EQUIPE.md), [Entrada](../LEIA-PRIMEIRO.md), [Processamento](../../processamento-de-musicas.md)

## Comandos e resultados

| Comando na raiz | Resultado |
| --- | --- |
| `GIT_OPTIONAL_LOCKS=0 git status --short --branch` | `No commits yet on master` e arquivos do projeto não rastreados. |
| `git log -1 --oneline` | Git confirmou a ausência de commits em `master`. |
| `rg --files` com filtros para testes e manifestos | Localizados testes Python dos workers, laboratório, scripts e serviço, teste C++ do serviço e testes Vitest dos dois frontends. |
| `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s workers/tests -p test_sync_timeline.py -v` | **3/3 passaram em 0,006 s.** Lacuna inicial fica sem tempo, linha repetida ambígua fica sem associação e o fluxo sem letra externa reaproveita os segmentos observados. |

O teste desta rodada usou o Python existente e entradas simuladas. As baterias descritas no Todo e no relatório da etapa 1 são históricas. A execução real de MIRROR de 11/09/2026 também é histórica. Foram observadas 20 de 59 linhas, com 55 eventos melódicos, 60,56% de divergência ou ambiguidade e 6,86% de frames elegíveis. Esses números são diagnósticos internos. [Teste executado](../../../workers/tests/test_sync_timeline.py), [Validação histórica](../../../experiments/stage-1/VALIDATION.md), [Execução de melodia](../../../experiments/stage-1/runs/mirror-melody-v1.md), [Dados de MIRROR](../../processamento-de-musicas.md#21-estado-real-de-mirror)

A memória nativa essencial da primeira rodada foi confirmada como efetivada no OpenBot. O adendo foi lido e a mesma entrada foi atualizada para apontar à seção de preferências permanentes. O OpenBot confirmou a revisão efetivada na mesma entrada. Skills prioritárias localizadas na árvore do projeto. A instalação por perfil ainda depende de verificação no OpenBot.

## CA-07 · Recuperação após interrupção

```bash
PYTHONDONTWRITEBYTECODE=1 python3 apps/service/tests/test_lifecycle.py ServiceLifecycleTests.test_service_sigkill_reaps_tree_and_restart_resumes_unfinished_stage -v
```

**1/1 passou em 1,787 s.** O serviço foi encerrado à força durante a separação simulada. Os processos de teste foram encerrados, a tentativa anterior foi marcada como interrompida e a nova retomou a separação reaproveitando a normalização concluída. O WAV original e seu hash foram preservados, sem faixa publicada.

A execução foi serial, em Linux, com serviço HTTP em loopback, FFmpeg real, WAV de silêncio e configuração, catálogo SQLite e saídas em diretório temporário, cuja remoção foi conferida. Reutilizei o binário Debug local de 10/09/2026. As datas dos fontes e a configuração CMake são compatíveis com esse checkout. A correspondência binário-fonte não foi comprovada por reconstrução. Sem instalação, build ou inferência nesta rodada. [Teste de recuperação](../../../apps/service/tests/test_lifecycle.py)

O especialista de Serviço registrou uma execução complementar com cache adulterado após interrupção. Ela passou em 3,602 s e demonstrou recálculo da normalização mesmo quando só um byte foi alterado. Usei o resultado registrado pelo especialista e conferi as asserções no teste existente. A recuperação no Windows continua pendente. [Repasse de Serviço](servico.md)

## Adendo de preferências

Leitura confirmada da seção de preferências permanentes. As duas revisões privadas cobrem intenção e resultado, depois evidências e contradições. Relatos usam estados verificáveis, português, fuso America/Bahia e fechamento com Status e Melhorias/vulnerabilidades. [Preferências permanentes](../LEIA-PRIMEIRO.md#preferências-permanentes-do-usuário-a-preservar)

## Melhorias e vulnerabilidades

- **Qualidade musical.** Faltam referências independentes revisadas de tempos, notas e voz principal em MIRROR, além de cobertura PT/EN/JA e Vocaloid real. A revisão local do proprietário registra que D não trouxe melhora perceptível no comparativo registrado. O benchmark e o ticket ainda apontam escuta pendente. Conferir identidade e data do comparativo antes de atualizar o status desses registros. Nenhuma promoção de D. [Revisão](../../../experiments/stage-1/reviews/mirror-instrumental.json), [Benchmark](../../research/mir1k-separation-pitch-benchmark.md), [Ticket](../../../.scratch/timeline-v2/issues/03-lead-melody-events.md)
- **Produto e operação.** Ainda faltam evidências de importação e recuperação integradas, canto completo, microfone e latência reais, operação offline no hardware-alvo e distribuição nativa. A árvore sem commits não oferece histórico Git para recuperação. [Checklist](../../../Todo.md), [Contrato HTTP](../../openapi.yaml)

## Próximo incremento verificável

Serviço executou `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest apps.service.tests.test_lifecycle.ServiceLifecycleTests.test_cancel_active_stage_reaps_tree_and_keeps_original_unpublished -v` e reportou **1/1 passou em 1,618 s**. Em Linux, com binário existente, WAV sintético, catálogo temporário e separação simulada, o teste verifica estado cancelado, encerra os descendentes, preserva os bytes e o SHA-256 do WAV e impede a publicação da separação incompleta. O coordenador conferiu as asserções no código. Ainda falta executar a recuperação nativa no Windows e testar a interrupção entre promoção de arquivos e transação SQLite antes de fechar CA-07. [Testes de recuperação](../../../apps/service/tests/test_lifecycle.py), [Aceites](../../../Todo.md#checklist-de-aceitação-da-versão)

## Triagem dos repasses recebidos

- **Áudio.** 17 testes de software registrados e hash da gravação conferido pelo especialista. Priorizar a anotação independente das quatro janelas de MIRROR antes de comparar detectores. O rótulo D identifica comparações distintas. [Áudio e melodia](audio.md)
- **Letras e Interface.** Letras propôs um caso sintético que acompanha Unicode e lacunas até o JSON publicado. Interface registrou 6 testes de prévia e 22 de áudio sintético aprovados e apontou que a prévia calcula a condição de qualidade da leitura japonesa sem aplicá-la ao furigana. A correção deve ter um teste de renderização. Serviço e Interface apontaram rotas de referências documentadas no OpenAPI sem registro no serviço atual. [Letras](letras.md), [Interface](interface.md), [Serviço](servico.md)
- **Documentação.** O guia precisa de uma passagem acompanhada por importação autorizada, fila e prévia. As legendas japonesas do explicador ainda requerem revisão nativa. [Documentação](documentacao.md)
- **Qualidade e distribuição.** Matriz mínima conferida. Para medir os tempos de MIRROR, anotar às cegas pelo menos 20 inícios de linha distribuídos pela faixa. Fixar a correspondência por ocorrência e o denominador antes de comparar, contando linhas elegíveis sem previsão. Metas de cobertura ≥90%, mediana ≤350 ms e P95 ≤750 ms. Em `.local/data` e `experiments/stage-1/runs`, a conferência por SHA-256 encontrou seis `prediction.json` legados ligados à gravação. A busca por `krk.prediction/v2` em predições, resultados e arquivos de timeline nesses diretórios não encontrou a saída necessária. Localizar o artefato v2 vinculado à gravação e à configuração antes de decidir sobre nova inferência. A anotação independente pode avançar em paralelo a essa busca. Homologação em Windows/Linux nativos com 8 GB, offline integrado, instalação, LAN e áudio físico segue pendente. [Qualidade e distribuição](qualidade.md)

## Pendências para a beta

O proprietário aprovou a beta integral com os aceites CA-01 a CA-21 e homologação humana e física. A primeira frente é qualidade musical, começando por MIRROR. Esta lista reúne pendências já identificadas e indica a evidência que falta.

| Área | Pendência e evidência exigida | Responsável |
| --- | --- | --- |
| Canto solo e prévia | Integrar uma sessão de canto com instrumental, pausa e retomada, letras e notas no relógio do áudio. Verificar o controle de qualidade do furigana na renderização e exercitar o fluxo offline em uma faixa de ensaio. | Interface, com Serviço |
| Captura e pontuação | Integrar microfone, escolha e perda de dispositivo, calibração, retorno inicialmente desligado, afinação com tolerância de oitava e ritmo. Medir latência e continuidade com dispositivo físico. | Interface e Áudio |
| Preparação e catálogo | Verificar importação, confirmação/troca de gravação, falha de aquisição, fallback local da letra e proteção contra saídas parciais. As rotas de referências previstas no OpenAPI precisam de implementação e teste de ponta a ponta. | Serviço e Letras |
| Recuperação e recursos | Cancelamento explícito, retomada após encerramento forçado e descarte de cache adulterado foram exercitados no Linux. Testar interrupção entre promoção dos arquivos e transação SQLite, recuperação nativa no Windows e liberação do worker antes do canto. | Serviço, com Qualidade |
| Qualidade musical | Reunir referências independentes para tempos e melodia de MIRROR, verificar separação de voz principal, leitura cantada, Vocaloid e PT/EN/JA. Preservar o corpus reservado. | Áudio, Letras e Qualidade |
| Participantes e histórico | Integrar sessão, QR/PIN, fila compartilhada, perfis, histórico e gravação opcional. Verificar permissões no serviço, reconexão, concorrência e ausência de áudio persistido com gravação desligada. | Serviço e Interface |
| Distribuição e guia | Verificar instalação, atualização e restauração, preparar e cantar sem internet com os modelos já disponíveis e medir desempenho em CPU/8 GB em Windows e Linux. Ensaiar o guia local do testador. | Qualidade e Documentação |

## Primeiro incremento musical

O proprietário aprovou o início por MIRROR. Roteiro e duas tabelas de escuta preparados localmente. O hash e a duração foram conferidos. O proprietário indicará os revisores. A comparação começa após congelar a referência de pelo menos 20 inícios de linha e das quatro janelas de voz principal e apoio. [Roteiro de escuta](../ROTEIRO-ESCUTA-MIRROR.md)

Áudio localizou um resultado KARA2 vinculado às quatro janelas e ao mapa de tempo do original. A conferência do coordenador confirmou o hash da gravação e do WAV de recortes e mapeou a única nota de volta a 30,92–31,00 s, com fim cortado pela janela. Esse resultado permite medir cobertura e falsos positivos nas janelas quando a referência chegar. A amostra não basta para homologar P95 dos limites ou taxa de erros de oitava da faixa. Letras registrou sete predições v1 no catálogo e ainda não localizou a saída v2 de tempos por linha. Há uma transcrição histórica encontrada no diretório técnico de MIRROR. Verificar a proveniência e a compatibilidade dos segmentos antes de recompor a timeline v2 com o alinhador, sem repetir a etapa de transcrição se a saída servir. A condição experimental da letra externa foi preservada. [Áudio](audio.md#beta-em-definição--reaproveitamento-sem-inferência), [Letras](letras.md#beta-de-letras--evidências-locais-em-05122026)

Serviço concluiu o teste de cancelamento explícito do CA-07 em paralelo. Para canto solo, a ordem proposta é fixar uma publicação aprovada e íntegra para reprodução offline, coordenar a liberação e retomada da fila de preparação, e persistir os resultados por sessão, faixa e perfil com versões da referência e da pontuação. A sequência de Interface prevê reprodução offline de faixa Pronta com relógio único para áudio, letra, notas e fundo (CA-02/10/15), confirmação da liberação de recursos pelo serviço antes do canto (CA-11) e captura e pontuação no mesmo relógio (CA-08/09). O histórico local é parte da beta integral. A matriz de distribuição e o caminho do testador foram encaminhados aos responsáveis. Cada especialista tem escrita exclusiva no próprio repasse.

## Correção de qualidade da prévia japonesa

Interface corrigiu os dois caminhos, linhas sincronizadas e lista de palavras. O texto e seus tempos ficam disponíveis quando aprovados. O furigana exige leitura aprovada. Os dois casos reproduziram o defeito e passaram após a correção. O comando `npm test -- --no-cache src/preview.test.ts src/preview-render.test.tsx` passou 8/8 segundo Interface. A revisão do coordenador conferiu a chamada no componente e `./node_modules/.bin/tsc --noEmit` passou. Falta avaliação da leitura cantada em faixa real. [Prévia](../../../apps/web/src/Preview.tsx), [Regressão](../../../apps/web/src/preview-render.test.tsx)

## Regressão da previsão v2

Letras acrescentou a regressão que atravessa o alinhamento e a montagem do JSON. Unicode e espaços chegaram intactos, e só a linha observada recebeu tempo e identificação da passagem. As quatro verificações de qualidade passaram no Python comum e no ambiente de alinhamento. Os 17 testes da timeline também passaram segundo Letras. A proveniência dos 32 segmentos japoneses do ASR histórico foi conferida por tamanho, SHA-256 e vínculo do stem à gravação. [Teste de qualidade](../../../workers/tests/test_quality.py#L58), [Repasse de Letras](letras.md)

Executei `align_observed` no ambiente de alinhamento com o resultado histórico e a letra experimental já vinculada à gravação. O manifesto manteve `authorized=false`. A saída [local de calibração](../../../.local/mirror-beta-calibration/line-starts.json) contém IDs, ordinais, estados e tempos, sem texto da letra. Foram observadas 21/59 linhas (35,6%), com as demais sem tempos. O histórico de 20/59 tem outra execução como origem. A contagem nova é estrutural, com erro absoluto e cobertura sobre âncoras independentes ainda pendentes. Nenhum modelo, publicação ou registro do catálogo participou dessa recomposição.

Áudio acrescentou mediana com tolerância de oitava e taxa de erro de oitava ao avaliador de notas. O denominador usa pares de amostras de 100 Hz com evento elegível e nota de referência. O avaliador deixa as duas métricas indefinidas sem pares. Segundo Áudio, passaram 12/12 testes de avaliação e 7/7 de eventos. O coordenador conferiu as métricas e os casos no código. A medição do P95 em faixa real continua pendente. A implementação foi verificada no incremento abaixo. [Avaliador](../../../experiments/stage-1/krk_lab/evaluation.py#L242), [Teste](../../../experiments/stage-1/tests/test_evaluation.py#L138)

## Verificação do caminho do catálogo

Documentação identificou que o início rápido do README abre o laboratório. Registrou separadamente o roteiro de entrada do catálogo, com configuração, dados e bloqueio dos workers isolados. Para verificar o recorte do serviço, executei `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest apps.service.tests.test_api.ApiTests.test_import_search_preview_duplicate_cancel_and_restart -v`. **1/1 passou em 1,326 s**, com binário existente, WAV sintético gerado pelo FFmpeg, HTTP local e dados temporários limpos pelo teste. Importação, pesquisa, leitura parcial do original por HTTP, deduplicação, cancelamento e persistência após reinício foram exercitados. Faltam passagem pela interface, escuta, preparo completo, instalação limpa e sessão de canto. [Roteiro](documentacao.md), [Teste HTTP](../../../apps/service/tests/test_api.py#L84)

## Matriz de evidências da beta integral

Cada linha abaixo refere-se ao critério completo em [Todo.md](../../../Todo.md#checklist-de-aceitação-da-versão). As evidências parciais preservam o limite do ambiente e dos dados usados. Todos os aceites integrados continuam abertos.

| Aceite | Evidência disponível | O que falta para fechar |
| --- | --- | --- |
| CA-01 · Fluxo completo | Importação, catálogo e acesso ao original exercitados via HTTP. Sessão solo, perfil e histórico implementados e testados com dados sintéticos. | O fim natural e o histórico passaram com serviço real e mídia sintética. Falta o fluxo completo de link confirmado, preparação, fila compartilhada, canto e relatório. |
| CA-02 · Offline | Execuções CPU históricas com modo offline configurado. | Desligar a internet em ensaio controlado com modelos locais, preparar e tocar faixa pronta, reabrir biblioteca e histórico. |
| CA-03 · Correspondência | Casos simulados de identificação e candidatos. | Trocar e cancelar candidato real de Spotify/Apple antes do download e conferir origem na interface. |
| CA-04 · Aquisição | Classificações de falha exercitadas em testes de unidade. | Interromper a rede e retentar no fluxo integrado, verificando mensagens e biblioteca utilizável. |
| CA-05 · Falha técnica | Interrupção com separação simulada preservou o original em Linux. | Exercitar corrupção, pouco espaço e perda do worker em dados isolados, inclusive na janela entre arquivos e transação. |
| CA-06 · Qualidade insuficiente | Testes do gate com dados controlados. MIRROR segue bloqueada. | Conferir motivo, ausência de saída parcial e reprocessamento pela interface em casos representativos. |
| CA-07 · Cancelamento e reinício | Cancelamento explícito, encerramento forçado e cache adulterado testados em Linux. | Exercitar Windows nativo e concluir a verificação de recuperação da publicação. |
| CA-08 · Afinação | O produto exerce afinação e oitavas com referência aprovada sintética, em memória. | Medir com microfone físico e referência musical independente. |
| CA-09 · Ritmo e captura | Pontuação de ritmo, silêncio, ausência de referência e perda exercitados com dados sintéticos. Seleção e desconexão verificadas com dispositivo simulado. | Medir o viés físico no relógio da sessão, verificar a compensação e ensaiar microfone real. |
| CA-10 · Sincronização | Letra, notas e fundos locais seguem a posição do instrumental. Testes sintéticos, inclusive no navegador, cobriram busca, pausa, retomada e troca de fundo. | A confirmação integrada com serviço real e mídia sintética passou. Falta verificar escuta humana e medir a sincronização visual com amostragem mais densa e mídia representativa autorizada. |
| CA-11 · Recursos durante o canto | Fluxo integrado verificado no Linux com trabalhador e áudio sintéticos. O sinal pós-ganho foi cortado com a thread da tela bloqueada. | Congelamento real da aba, escuta física e Windows nativo. |
| CA-12 · Concorrência na LAN | Catálogo atual opera em loopback. | Integrar fila e reconexão e testar em PC e pelo menos dois celulares reais na mesma rede. |
| CA-13 · Permissões | Sessão de participantes pendente. | Testar em LAN real, pelo fluxo normal, QR/PIN e ações administrativas recusadas pelo serviço. |
| CA-14 · Gravação | Sem persistência integrada do canto. | Com microfone físico, exercitar gravação ativada e desligada, exclusão e leitura após reinício. |
| CA-15 · Idiomas | Regressões de Unicode, lacunas e furigana aprovadas com entradas sintéticas. | Revisão humana de letras, tempos e leitura cantada em PT/EN/JA e sessão integrada. |
| CA-16 · Distribuição | Roteiro de desenvolvimento e binários no host local. | Instalador, atualização e recuperação de banco e mídia em instalações limpas Windows/Linux nativas. |
| CA-17 · Hardware-alvo | Host Linux de cerca de 15 GiB e medições históricas por etapa. | Medir o sistema integrado em máquinas nativas Windows e Linux com 8 GB, CPU e sem GPU dedicada. |
| CA-18 · Letra autorizada | Manifesto técnico de MIRROR ligado ao SHA-256. Uso experimental sem autorização de distribuição registrada. | Revisar autorização, texto, leitura e tempos da gravação e verificar os artefatos permitidos offline. |
| CA-19 · Fallback | Política de seleção e transcrição simulada exercitadas. | Demonstrar transcrição local quando faltar letra utilizável, offline e sem edição manual. |
| CA-20 · Versão incompatível | Parsers rejeitam formatos e tempos inválidos em fixtures. | Exercitar outra gravação, tradução e romanização, com revisão da identidade e do fallback na preparação. |
| CA-21 · Vocaloid | Diagnósticos históricos e cálculo de nota em sinal controlado. | Selecionar gravações Vocaloid reais, revisar coro, canto rápido e leitura divergente com referência independente. |

**Verificação complementar.** `PYTHONPATH=experiments/stage-1:workers PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest workers.tests.test_acquisition workers.tests.test_lyrics_reference_policy workers.tests.test_reference_files` passou 30/30. A primeira invocação, sem os caminhos de importação, falhou ao carregar a política de letras. Os casos passam com os imports do laboratório e do worker no caminho de teste. Nenhuma fonte online ou faixa real passou por esses testes.

**Próxima dependência humana.** O proprietário indicará os revisores de MIRROR. Uma pessoa anota 20 ou mais inícios e duas anotam as quatro janelas vocais separadamente, sem abrir o resultado experimental. Revisão do corpus, identificação da gravação e autorização de letras permanecem exigências próprias. [Roteiro](../ROTEIRO-ESCUTA-MIRROR.md)

**Próxima dependência física.** Qualidade precisa do canto integrado para medir microfone, latência e continuidade. O aceite exige ainda cenários em Windows/Linux nativos com 8 GB e em LAN com celulares reais. [Matriz de Qualidade](qualidade.md)

## Comparação dos inícios revisados

Implementado o comparador de inícios de linha para a saída experimental de MIRROR. Usa somente a gravação e a base textual com os mesmos SHA-256. Mede cobertura sobre todas as âncoras revisadas, inclusive as que não têm previsão. Os erros mediano e P95 consideram apenas os pares. Uma amostra abaixo de 20 âncoras permanece insuficiente. Os resultados pertencem ao escopo dos inícios revisados e não alteram o catálogo ou o gate de qualidade. [Comparador](../../../scripts/evaluate_line_starts.py), [Testes](../../../scripts/tests/test_evaluate_line_starts.py)

1. Recolher e congelar as tabelas independentes antes de abrir a saída experimental. Excluir apenas ocorrências incertas, com justificativa definida na conciliação.
2. A partir do texto e da ordem das ocorrências, mapear cada início confirmado ao ordinal de base zero da linha-fonte, sem usar os tempos previstos para decidir o pareamento. Preservar uma ocorrência confirmada sem linha correspondente com `ordinal: null`.
3. Guardar o JSON de referência em `.local/mirror-beta-calibration/line-start-reference.json`, com `schema: "krk.line-start-reference/v1"`, `reviewer`, `reviewed: true`, `independent: true`, os campos `recording_sha256` e `reference_text_sha256` e `anchors` em ordem temporal. Cada âncora contém `ordinal` e `start` em segundos.
4. Executar o comando e registrar os hashes das duas entradas, a cobertura, a mediana e o P95. O resultado positivo valida apenas os inícios comparados.

```bash
python3 -B scripts/evaluate_line_starts.py .local/mirror-beta-calibration/line-starts.json .local/mirror-beta-calibration/line-start-reference.json
```

Passaram 6 testes sintéticos de cobertura, erro, tamanho de amostra, validação de identidade e caso sem pares. A verificação pela linha de comando também leu o arquivo experimental e retornou referência insuficiente com uma referência sintética vazia. O teste removeu seus arquivos temporários. Não foi produzida uma medição musical de MIRROR.

O avaliador de notas agora calcula o P95 dos limites em pares por sobreposição revisada. A contagem exige as duas posições no interior do mesmo trecho revisado e exclui bordas cortadas e trechos incertos. A verificação do coordenador passou os 16 testes do avaliador, com quatro casos novos de pareamento, recorte e falta de bordas. Nenhuma métrica de MIRROR foi calculada com essa implementação. [Avaliador](../../../experiments/stage-1/krk_lab/evaluation.py#L242), [Casos](../../../experiments/stage-1/tests/test_evaluation.py#L188) A indicação de revisores permanece a dependência para anotar a faixa e executar a comparação real. [Roteiro de escuta](../ROTEIRO-ESCUTA-MIRROR.md)

## Retomada do desenvolvimento

Os seis especialistas estavam disponíveis e sem tarefas pendentes antes da retomada. A equipe opera sob demanda. A comparação de MIRROR está pronta para receber a referência humana, que ainda não chegou. Isso bloqueia a medição musical de MIRROR. O desenvolvimento das frentes independentes pode avançar.

Serviço concluiu o teste isolado de pausa e retomada da preparação (CA-11). Passou individualmente em 2,526 s e junto ao cancelamento explícito em 4,239 s (2/2). A verificação conferiu encerramento do worker e descendente, fila em espera durante a pausa e reaproveitamento da normalização com SHA-256 intacto. Ambiente Linux, binário existente, separação simulada e catálogo temporário. O aceite integrado ainda depende de ligar o ciclo de vida da sessão de canto à suspensão e liberação dos recursos. O OpenAPI passou a documentar a resposta atual de saúde, em que a confirmação de worker encerrado exige `active_job` vazio após a pausa. [Estado do serviço](../../openapi.yaml#L10) [Teste de ciclo de vida](../../../apps/service/tests/test_lifecycle.py), [Catálogo](../../../apps/service/src/catalog.cpp#L89)

## Sessão solo e proteção da preparação

A proposta de Serviço fixa uma publicação aprovada e permite o canto apenas após encerrar os workers e obter a trava da preparação. A renovação expira se o cliente desaparecer. A pausa manual e o encerramento da sessão têm controles separados. O contrato cobre repetição, concorrência, reinício e devolução dos recursos. [Proposta](servico.md#proposta-de-contrato-da-sessão-solo-local)

Serviço entregou e compilou as quatro operações REST locais. O coordenador conferiu a especificação e as rotinas de proteção de reinício no código. Serviço registrou 9/9 testes de ciclo de vida (quatro novos), 3/3 de API e 1/1 do núcleo no Linux. A sessão fixa os artefatos e aguarda a saída do worker e a trava de preparação, conserva a pausa manual e rejeita renovação terminal. Os testes usaram raízes e gravações sintéticas isoladas. [Contrato](../../openapi.yaml#L31), [Testes HTTP](../../../apps/service/tests/test_lifecycle.py#L223) Interface concluiu o desenho do cliente e quatro cenários simulados. O fluxo aguarda `ready`, mantém a publicação fixada e para a reprodução antes de encerrar a sessão. Se a abertura confirmar depois de o usuário sair, o cliente encerra o mesmo ID. Se o cliente desaparecer, a concessão expira. O Serviço recebeu esse alinhamento durante a implementação. As rotas passaram no teste HTTP local. Interface entregou a tela ligada a «Cantar», com espera pela sessão pronta, publicação fixada, início explícito, renovação, interrupção no relógio Web Audio e descarregamento antes de encerrar. Segundo Interface, passaram 18/18 testes (oito novos), build local para diretório temporário e ensaio de navegador com transporte HTTP simulado. O ensaio verificou clique, mudança de posição, pausa, retomada, renovação, falha HTTP e encerramento. Os dados temporários foram removidos, com atualização do cache incremental TypeScript. [Tela](../../../apps/web/src/SoloSession.tsx), [Controle](../../../apps/web/src/solo-session.ts), [Testes](../../../apps/web/src/solo-session.test.ts), [Renderização](../../../apps/web/src/solo-session.test.tsx) [Fluxo da Interface](interface.md#revisão-da-proposta-de-sessão-solo-local)

CA-11 também requer verificar o corte real de áudio já carregado com aba congelada. O teste com relógio JavaScript simulado verifica as decisões da tela, mas não comprova o corte audível nesse cenário. O corte agendado está no código e ainda precisa dessa verificação. Qualidade verificou o fluxo integrado no Linux com backend real, frontend compilado e catálogo sintético. O worker e o descendente encerraram antes do áudio, e o ensaio confirmou início explícito, renovação HTTP, descarregamento antes do DELETE e retomada da fila com o SHA-256 da normalização preservado. O medidor após o ganho registrou silêncio cerca de 0,97 s antes do prazo estimado, com mídia em buffer e a thread JavaScript bloqueada. Congelamento efetivo da aba, escuta física e Windows nativo continuam pendentes. Processos e dados temporários foram removidos. [Ensaio integrado](qualidade.md#ca-11--sessão-solo-integrada-no-linux)

O ensaio detectou 403 ao servir arquivos de mesma origem na porta configurável. Serviço corrigiu a correspondência com a porta configurada e preservou a rejeição de origem indevida, requisição entre sites e mutação sem cabeçalho administrativo. O coordenador conferiu os ramos do filtro no código. Serviço registrou 14/14 testes HTTP e de ciclo de vida no Linux, com build serial e catálogo de teste isolado. Qualidade confirmou em navegador real que HTML, JavaScript, CSS e catálogo carregaram com HTTP 200 na mesma porta não padrão que havia falhado. A faixa sintética apareceu como Pronta. O reteste ficou restrito ao carregamento da página e removeu o ambiente temporário. [Filtro](../../../apps/service/src/main.cpp#L42), [Regressões](../../../apps/service/tests/test_api.py#L88)

Interface entregou a visualização compartilhada de notas na prévia e na sessão solo (CA-10/RF-18). Letra e notas consomem a mesma posição do instrumental. Só aparecem eventos elegíveis quando a melodia está aprovada. A atualização do catálogo não troca a publicação da sessão. Interface registrou 21/21 testes e verificação de tipos concluída, com três regressões sintéticas novas. [Notas](../../../apps/web/src/Preview.tsx#L32), [Sessão solo](../../../apps/web/src/SoloSession.tsx#L120), [Testes](../../../apps/web/src/solo-session.test.tsx)

Interface entregou fundo neutro, imagem local e vídeo local mudo. O vídeo acompanha o relógio do instrumental na entrada, pausa, retomada e busca. Falhas voltam ao neutro e arquivos temporários de vídeo são liberados na troca e na saída. Interface registrou 15/15 testes focados, verificação de tipos, build e ensaio no navegador com PNG/WebM/WAV sintéticos e HTTP simulado. Duas trocas mantiveram o avanço do instrumental sem chamadas extras de reprodução ou pausa. A busca de áudio e vídeo coincidiu em 12 s. O ensaio não mediu deriva ou interrupção audível em uso real. [Fundo](../../../apps/web/src/SoloBackground.tsx), [Testes](../../../apps/web/src/SoloBackground.test.tsx)

Serviço entregou o ID opcional do vídeo importado no snapshot da sessão. O campo é omitido se o vídeo estiver ausente, adulterado ou com caminho inválido. O instrumental e a predição continuam disponíveis. Consultas, repetição e renovação preservam o ID fixado. Serviço registrou 15/15 testes HTTP e de ciclo de vida, incluindo leitura parcial do MP4 sintético. O coordenador conferiu o campo opcional no OpenAPI. Interface entregou o seletor «Vídeo da gravação» em sessão pronta, ligado exclusivamente ao ID fixado. A ausência esconde a opção. Em falha de leitura, mantém áudio, letra e notas e retorna ao fundo neutro. Segundo Interface, passaram 28/28 testes, verificação de tipos, build e ensaio em navegador com HTTP simulado. Qualidade recebeu a validação com backend real e medição de deriva e continuidade na troca de fundos. [Contrato](../../openapi.yaml#L319), [Regressão de Serviço](../../../apps/service/tests/test_lifecycle.py#L287)

### Ensaio integrado de fundos e passagem para captura

Qualidade verificou trocas entre neutro, vídeo fixado e vídeo local, pausa, retomada, busca e fallback de vídeo inválido com binário real e navegador Linux. Cinco trocas sem silêncio pós-ganho nas janelas de 650 ms, com blocos de 2,67 ms. A deriva P95 entre elementos foi 205,8 ms na janela desde a abertura do vídeo importado e 6,4 ms após 500 ms. Os P95 de retomada e WebM local foram 56,5 e 7,2 ms. A amostragem visual foi irregular e a medição de sinal não cobre percepção de cliques ou interrupções. O aceite CA-10 permanece aberto para escuta humana e vídeo representativo. [Ensaio QA](qualidade.md#ca-10rf-15--fundos-e-sincronização-na-sessão-solo)

Interface entregou seleção e captura explícita em sessão pronta (RF-17/CA-09), com indicadores distintos de permissão negada, dispositivo indisponível, desconexão e captura ativa. As faixas do microfone são encerradas ao ocultar a aba, trocar dispositivo, sair ou perder a sessão. A captura permanece em memória, sem retorno sonoro, gravação ou upload. Segundo Interface, passaram 41/41 testes, verificação de tipos, build e navegador com dispositivo simulado, inclusive fechamento após HTTP 410. [Painel](../../../apps/web/src/SoloMicrophone.tsx), [Captura](../../../apps/web/src/solo-microphone.ts)

Interface entregou a calibração explícita de ida e volta (RF-20) na sessão pronta. Ela usa o fluxo de áudio existente, pausa o instrumental, detecta pulsos e guarda a medida em memória vinculada à captura. Invalida ao trocar ou perder o dispositivo, ocultar a aba ou encerrar a sessão. O instrumental só retoma por comando do usuário. Segundo Interface, passaram 52/52 testes, verificação de tipos e build. Um ensaio de navegador com pulsos sintéticos detectou cinco ocorrências com atraso de 72 ms e saída do Worklet silenciosa. Nenhum dispositivo físico foi acionado. A compensação ainda não foi aplicada. [Controle](../../../apps/web/src/solo-calibration.ts), [Medição](../../../apps/web/src/solo-calibration-audio.ts)

Interface entregou a altura vocal no relógio da sessão (RF-18, CA-08/09). O YIN/AudioWorklet existente reutiliza o microfone e o contexto do instrumental. A posição decorre do timestamp do centro da janela e da amostra simultânea do instrumental. Pausa, busca, troca, calibração e fim invalidam estimativas antigas. A tela distingue silêncio, referência indisponível e captura perdida. Interface registrou 59/59 testes, verificação de tipos, build e ensaio de Worklet com sinais de 220, 440 e 660 Hz, silêncio sem altura e saída digital zero. Nenhum dispositivo físico foi acionado. [Relógio da voz](../../../apps/web/src/solo-voice.ts), [Worklet](../../../apps/web/src/solo-voice-audio.ts)

Interface entregou afinação e ritmo experimentais separados e em memória, sobre as notas elegíveis da predição fixada. A afinação dobra o erro por oitava e usa tolerância experimental de 100 cents. O ritmo pareia ataques uma vez em até ±400 ms. Ausência de referência, silêncio e perda da captura ficam sem pontuação numérica. Busca e interrupções separam as amostras. Segundo Interface, 74/74 testes, verificação de tipos e build temporário passaram. [Cálculo e estados](../../../apps/web/src/solo-score.ts), [Interface](../../../apps/web/src/SoloScoreReadout.tsx) Áudio concluiu a revisão de latência. O timestamp da voz já indica o centro da janela e o mapeamento desconta o tempo até a leitura do instrumental. A calibração por pulsos mede a ida e volta até o microfone em outro contexto, sem estabelecer o viés restante no relógio da reprodução. A pontuação nesta etapa segue sem correção automática. A compensação depende de medir esse viés uma vez com a mesma entrada, saída e reprodução, verificando zero e +120 ms de atraso conhecido e invalidação após mudar a saída. O protocolo sintético distingue correção única de dupla. O ensaio físico e a validação de CA-08/09 em uso real continuam pendentes. [Revisão de latência](audio.md#revisão-de-latência-da-sessão-solo--rf-20-ca-08-e-ca-09)

Serviço entregou a criação e a listagem de perfis locais (RF-12/RF-21). O serviço atribui UUID, preserva Unicode e mantém homônimos como perfis distintos. Segundo Serviço, 17/17 testes HTTP e de ciclo de vida passaram no Linux, com dados temporários e persistência após reinício. O coordenador conferiu as rotas no OpenAPI. Serviço entregou o perfil opcional fixado na abertura da sessão e preservado após reinício. Perfil inválido ou ausente no banco é rejeitado antes de reservar a sessão. Repetição não renova e alteração do perfil dá conflito. Serviço registrou 19 execuções aprovadas no Linux, correspondentes a 18 casos distintos de teste em catálogo temporário. Interface entregou criação, listagem e escolha explícita de perfil na tela, preservando canto sem perfil. Em erro de perfil inexistente, a tela recarrega a lista sem alterar a escolha. Segundo Interface, passaram 80/80 testes, verificação de tipos, build temporário e ensaio em navegador com HTTP simulado, incluindo Unicode, homônimos e renovação com perfil fixado. O resultado experimental ainda está em memória. Persistência, medidas por trecho e histórico continuam pendentes. [Contrato](../../openapi.yaml#L31), [Testes](../../../apps/service/tests/test_api.py#L132)

## Histórico local por perfil

A proposta RF-21 registra um resultado experimental por sessão com perfil, preservando faixa, publicação e hash da predição fixada. O cliente declara o fim natural da mídia e envia apenas afinação, ritmo e intervalo do último segmento contínuo avaliado, sob a versão `solo-experimental-1`. O servidor valida vínculos e limites e grava resultado e sessão terminal juntos. Uma saída por DELETE não produz resultado. O histórico consulta somente o perfil escolhido. A declaração do cliente não serve de prova independente de canto ou precisão. [Contrato proposto](servico.md#proposta-de-contrato-de-resultado-e-histórico-solo)

Serviço entregou o backend e os testes. Após a conclusão do build de perfis da Interface, o coordenador executou `cmake --build apps/service/build --target krk-service --parallel 1` e `PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest apps.service.tests.test_api apps.service.tests.test_lifecycle -v`. Compilação em série e **20/20 testes em 59,031 s** passaram. Os dois casos novos verificam transação terminal, idempotência, isolamento por perfil, rejeições, ausência de mídia de performance e persistência após reinício, em catálogo temporário. Interface entregou o salvamento no fim natural com perfil e predição fixados, congelando o último trecho contínuo válido. Encerra a mídia e a captura antes do envio e repete o mesmo corpo em falhas transitórias. O histórico exibe apenas o perfil escolhido, com faixa, trecho e versões. Segundo Interface, passaram 90/90 testes, verificação de tipos e compilação temporária, com rede simulada. Qualidade confirmou o fluxo de ponta a ponta no Linux com backend real, Chrome e microfone sintético. O fim natural gravou um resultado com trecho, versão e hash verificados. Após reinício, o perfil A manteve o resultado e B seguiu vazio. Saída antecipada e canto sem perfil não gravaram resultado. Os arquivos de mídia existentes mantiveram os hashes e os temporários foram removidos. O ensaio verifica o fluxo e não a precisão musical. [Ensaio de histórico](qualidade.md#rf-21--resultado-e-histórico-por-perfil-no-linux) [API](../../openapi.yaml#L126), [Teste de resultado](../../../apps/service/tests/test_lifecycle.py#L245)

Interface definiu o fechamento único antes de pausa, busca, troca, calibração ou lacuna. A ordem da execução e as revisitas são preservadas e o trecho invalidado por perda da captura não gera medida. A conclusão natural silenciosa com captura válida conserva os trechos anteriores válidos. Se houver perda da captura no fim, saída antecipada, perfil ausente, concessão vencida ou lista vazia, não é registrado resultado. Serviço recebeu a exigência de idempotência sensível à ordem e de limites explícitos sem descarte silencioso. O histórico legado continua legível e não haverá média implícita. O contrato ainda está em revisão, sem código nesta rodada. [Critérios de Interface](interface.md#rf-21--histórico-de-múltiplos-trechos)

### Histórico de múltiplos trechos verificado no Linux

O fluxo solo agora salva e exibe até 32 trechos em ordem de execução, com limite de 8 KiB no pedido. Preserva revisitas, mantém o resultado legado legível e conserva faixa, perfil, publicação e versões. A resposta estendida mantém o último trecho no campo de compatibilidade `metrics`. Uma nova tentativa com os mesmos dados retorna o registro anterior. Mudar a ordem dos trechos retorna conflito. [Contrato](../../openapi.yaml#L126), [Testes HTTP](../../../apps/service/tests/test_lifecycle.py#L245)

O coordenador verificou a compilação serial do serviço e 21/21 testes HTTP e de ciclo de vida em Linux. Reexecutou o teste de compatibilidade após acrescentar a confirmação de que reenviar um resultado legado como lista de um item preserva o registro e seu formato. Na interface, 99/99 testes e a compilação de produção passaram em cópia temporária.

No Chrome com o serviço real, uma faixa sintética de oito segundos e um microfone simulado de 440 Hz, duas pausas seguidas de retomada produziram três trechos no fim natural. A faixa de captura encerrou. Após reiniciar o serviço, os mesmos intervalos voltaram na mesma ordem pela interface, e o segundo perfil continuou vazio. As respostas dos dois históricos permaneceram idênticas antes e depois do reinício. A aba, o serviço e os diretórios temporários do ensaio foram encerrados ou removidos. O ensaio cobre a integração local. A qualidade musical, o microfone físico e a compensação da latência continuam pendentes. A gravação opcional e a participação de celulares na LAN permanecem como entregas próprias.

## MVP local de MIRROR · 06/12/2026

O proprietário aceitou a separação da versão 08 na escuta. O WAV completo tem
179,7689 s e hash `c070d77b39c4e2220b3af062fac57af9d54bbae876809abac6983a035c30a786`.
Esse aceite cobre o instrumental dessa gravação. [Aceite da escuta](../../../.local/listening/mirror-frases-toxB5S/revisao-do-usuario.json)
· [Método de separação](../../research/reducao-vazamento-vocal-mirror.md#separação-automática-por-frases)

A rodada de decisão confirmou canto solo de MIRROR inteira no Linux local,
com o instrumental 08, letra, microfone e guia de afinação. O usuário aprovou
o uso da letra já salva para a demonstração interna sinalizada, com destaque
e barras somente onde houver evidência. O ensaio físico foi combinado para
cerca de 20h em America/Bahia, com apresentação até aproximadamente 00h05 de
07/12. Alvo interno de integração às 18h. A demonstração usa instância e dados
locais separados. A classificação musical e o catálogo pessoal permanecem
fora do fluxo de demonstração.

Áudio fornece eventos candidatos no relógio original. Letras fornece texto,
ocorrências e tempos defensáveis. Serviço é o único escritor do backend e
Interface, do frontend. Qualidade verifica a sessão, os hashes, a exibição, o
microfone simulado e pausa/busca/fim. O coordenador monta a referência unificada
e verifica a integração. Inferências e builds pesados são enfileirados. Um
ensaio físico separado confirma uso do microfone e a percepção musical dos
tempos e da barra. Se algum trecho ficar sem evidência, a tela conserva a
lacuna e documenta cobertura em vez de atribuir uma nota ou tempo.

O OpenBot registrou um único acompanhamento do ensaio para 06/12 às 20h
America/Bahia. A instância de demonstração está reservada no loopback
`127.0.0.1:8767`, com manifesto que fixa a gravação e o instrumental 08.
A apresentação ainda depende da montagem dos insumos, da verificação no
navegador e da decisão após a escuta física.

### Primeira instância executável

Às 14h19 de 06/12, o pacote inicial subiu em `http://127.0.0.1:8767/` com o
bundle web isolado e o binário do Serviço. HTTP serviu os mesmos hashes do
manifesto, respondeu 206 para leitura parcial do WAV e 404 para a rota do
catálogo nessa origem. O catálogo normal continuou respondendo na porta 8766.
No navegador, o coordenador abriu MIRROR, iniciou e pausou a reprodução,
buscou 30,8 s e verificou uma linha ativa e barras na janela. Em 4,3 s, a
tela indicou a falta de legenda temporizada. Qualidade recebeu a URL para
verificação independente com microfone simulado, retomada e fim.

O guia inicial contém 104 eventos do vocal complementar associado ao
instrumental 08, com 15,79 s de notas candidatas. A reconstrução do
instrumental pelo agente de Áudio foi idêntica ao WAV aceito. O pacote
inicial preserva 21 linhas com tempos e 38 sem marcação. A cobertura pode
ser ampliada antes do ensaio sem atribuir tempos ou notas sem evidência.
[Manifesto local](../../../.local/mvp-mirror/coordenador/insumos/mirror-demo.json)
· [Guia candidato](../../../.local/mvp-mirror/audio/mirror-08-pitch-guide.json)

O coordenador também substituiu a captura dessa aba por um oscilador local
de 440 Hz em memória. A voz apareceu como ponto da barra durante a
reprodução, sumiu na pausa e a aba de ensaio foi fechada. O microfone
físico não foi acionado nessa verificação.

Às 14h25, Qualidade confirmou a entrega inicial no Chrome com o WAV 08,
incluindo pausa e retomada, seeks, destaques candidatos e lacunas. O ponto
da voz respondeu a fontes de 440 e 660 Hz em memória e sumiu no silêncio.
No fim natural aos 179,768912 s, a captura foi encerrada. A instância de
origem permaneceu disponível. [Validação independente de software](../../../.local/mvp-mirror/qualidade/PROTOCOLO.md#5-resultado-do-ensaio-integrado)

Às 14h28, a variante de escuta com o guia aditivo entrou em
`http://127.0.0.1:8768/` com o mesmo WAV 08 e a mesma letra da 8767. Os 104
eventos do guia inicial permaneceram idênticos. A variante oferece 165 eventos
e 22,61 s de guia, um acréscimo de 61 eventos e 6,82 s. O coordenador verificou
os dois endpoints e uma nota adicional visível no navegador aos 20,9 s. A
origem 8767 é a demonstração inicial com o ensaio integrado executado. A
origem 8768 é uma comparação experimental de pitch, sem novo aceite musical.

### Endereço para o ensaio físico

Use [MIRROR no Linux local](http://127.0.0.1:8769/) para o ensaio de 06/12 às
20h, America/Bahia. A instância isolada serve o instrumental 08 e o guia
candidato RMVPE 0,50, integrado depois de validar o arquivo entregue por Áudio.
Os 165 eventos de 8768 foram preservados e 55 foram acrescentados. São 220
barras em 29,932 s dos 179,769 s da faixa. Os eventos acrescentados exigem
concordância com outro detector e respeitam as exclusões de apoio e incerteza.

A letra tem 22 de 59 linhas temporizadas como candidatas. Na segunda ocorrência
de uma linha repetida, a comparação espectral de duas separações vocais
localizou o mesmo deslocamento de 82,10 s, conferido também nas duas metades
do trecho. A nova candidata aparece de 2:02,98 a 2:07,96. Os limites foram
transferidos da primeira ocorrência, que também é candidata. Os ensaios de
alinhamento por reconhecimento de caracteres em oito linhas e nas duas
ocorrências de 「もう一回！」 terminaram sem novos tempos elegíveis. As 37 linhas
restantes têm texto de referência e seguem sem destaque. A distinção entre
fala e canto aguarda escuta.

No navegador, a predição final exibiu a nova linha em 126,2 s, mostrou a
lacuna no início e respondeu a 440 e 660 Hz simulados com leituras de 440 e
661 Hz. Sem sinal, o ponto da voz sumiu. A busca para 179,3 s, a retomada e
o fim natural encerraram a captura simulada. O ensaio não observou gravação
nem escritas pela interface. A autorização de microfone e a escuta física
ficam com o usuário. As versões 8767 e 8768 continuam disponíveis para
comparação. A versão das 20h lê o [manifesto final](../../../.local/mvp-mirror/coordenador/ensaio-20h-final/mirror-demo.json).
