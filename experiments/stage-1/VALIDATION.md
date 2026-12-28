# Evidências da etapa 1

Atualização: 04/09/2026. **Etapa 1 não concluída; etapa 2 não liberada.**
O laboratório possui infraestrutura funcional, seis ambientes CPU instalados,
modelos locais e inferência completa em gravação real. O modo `--technical`
permite continuar o desenvolvimento com revisões pendentes, conforme a
[ADR 0001](../../docs/adr/0001-ensaios-tecnicos-com-revisao-pendente.md).
Conclusão técnica de um pipeline não equivale a aprovação de qualidade musical,
validação em 8 GB ou revisão jurídica.

## Ensaios técnicos atuais

As seis etapas concluíram a gravação completa `Ado - MIRROR.mp3` em CPU,
com `offline: true`, sem downloads durante a inferência. O
[resultado](runs/technical-calibration/results/f5a8f806715f469291cfe9009eee931e.json)
contém hashes de entrada, modelos, código e artefatos; versões dos ambientes;
tempos, logs e amostras de recursos. Não houve reutilização de cache nesse ensaio.

| Etapa | MIRROR: tempo | MIRROR: pico RSS observado |
| --- | ---: | ---: |
| Normalização | 1,12 s | 109,7 MiB |
| Separação vocal/instrumental | 102,42 s | 2,69 GiB |
| Transcrição small INT8 | 53,00 s | 1,29 GiB |
| Alinhamento japonês | 30,73 s | 2,01 GiB |
| Melodia pYIN | 83,23 s | 645,0 MiB |
| Leitura Sudachi | 0,30 s | 117,2 MiB |

Total das etapas: 270,8 s para uma gravação de 179,77 s. RSS inclui supervisor e
descendentes observados, não apenas o modelo. O sistema tinha aproximadamente
15,3 GiB de RAM e outros processos ativos; isso **não comprova a meta de 8 GB**.
A saída contém 502 unidades alinhadas, 17.977 quadros de melodia e 502 leituras.
No japonês, o alinhador retorna unidades de caracteres, não necessariamente palavras.
A confiança média de pYIN foi 0,116 entre os quadros considerados vozeados; 13,55%
das leituras foram marcadas como desconhecidas. São indicadores candidatos,
não taxas de acerto contra uma referência humana.
Com o limiar experimental de confiança `>= 0,5` usado pela pontuação ao vivo,
somente 743 dos 17.977 quadros (4,13% da gravação) seriam avaliáveis. Portanto,
este sucesso de execução **não torna MIRROR pronta para uma pontuação confiável**.
É necessário comparar com anotações humanas e calibrar/avaliar a referência,
sem reduzir o limiar apenas para fazer o ensaio passar.

Falhas reais identificadas e corrigidas antes desse ensaio:

- ONNX 1.19.0 não importava com ml-dtypes 0.4.x: separador fixado em ONNX 1.18.0.
- faster-whisper 1.2.0 importava `requests` sem declará-lo: dependência explícita
  adicionada e lockfile regenerado com hashes.
- Soma de tempos de janelas podia inverter valores matematicamente iguais por
  ruído de ponto flutuante: conversão global com precisão de microssegundo e
  teste de regressão, mantendo a rejeição de inversões reais.
- Um descendente resistente a SIGTERM podia sobreviver à saída do pai: limpeza
  do grupo Linux corrigida e testada. Windows usa Job Object; teste nativo pendente.

As tentativas com falha estão preservadas em `runs/technical-mirror/`.
Downloads incompletos permanecem em `.download.partial`, fora do inventário de
recursos de inferência. A [checagem prévia](runs/technical-preflight.json) passou
nos imports reais dos seis ambientes, recursos de modelos e tokenizadores locais.
Ela verifica integridade e disponibilidade, não qualidade nem licenciamento.

`Kendrick Lamar - i.mp3` também concluiu as seis etapas em CPU, sem cache:
[resultado inglês](runs/technical-calibration/results/c6935c2e85b346d6a82d3b12bd5e064e.json).
Foram 419,7 s para a gravação de 337,04 s. Tempos por etapa: normalização 1,33 s,
separação 170,45 s, transcrição 88,95 s, alinhamento 32,34 s, pYIN 126,59 s e
etapa de leitura 0,10 s (explicitamente não aplicável ao inglês).
O maior RSS observado foi 3,06 GiB durante a separação. O
[relatório das duas gravações](runs/technical-calibration/report.md) registra
duas conclusões técnicas, sem liberação da etapa 2.

Na revisão de software, o benchmark passou a encerrar com código de erro na
primeira execução incompleta; o relatório exige lote identificado e etapas
completas sem cache. A publicação dos downloads usa criação atômica sem
substituição, inclusive quando outro processo cria o destino simultaneamente.
Esses ajustes posteriores aos dois ensaios não alteram os adaptadores musicais;
suas regressões estão na suíte de testes, e futuras execuções invalidam o cache
anterior pelo hash de código.

O [smoke de fala portuguesa](runs/speech-smoke/92cac078/report.md), executado
após os ajustes finais, concluiu as seis etapas nos dois caminhos:
[transcrição automática](runs/speech-smoke/92cac078/results/b5dde883ae35428a9a2f1d9873a93663.json)
e [texto conhecido](runs/speech-smoke/92cac078/results/2894f8d0229b4bf6ab9c2722046dfb46.json).
O áudio foi gerado localmente com eSpeak NG 1.52.0 a partir do texto próprio em
`smoke_speech.py`. A análise usou o áudio original, não o stem vocal, exercitando
também essa opção do pipeline. Esse fixture verifica integração do alinhador
português e do caminho de letra conhecida; não substitui músicas em português,
Vocaloid ou referências de canto revisadas.

## Arquivos reais

O [inventário inicial](runs/corpus-initial.json) contém dez MP3s, 40.858.543 bytes
(aproximadamente 39 MiB) e 2.264,024 segundos (37min44s). Todos passaram pela
decodificação completa com FFmpeg 8.1.2. Caminhos japoneses, espaços, parênteses
e símbolos foram usados sem renomear os originais.

As sete faixas de calibração passaram pelo worker de normalização para WAV PCM
44,1 kHz estéreo, em processos separados. As saídas foram decodificadas e suas
durações conferidas contra os originais, com diferença limitada a 150 ms.
Os SHA-256 dos dez MP3s permaneceram idênticos ao inventário após o ensaio.
O [registro de mídia](runs/initial-media/6edd54f9/summary.json) liga cada faixa
à execução, hashes dos artefatos, tempo, eventos e amostras de recursos.

Não foram normalizadas nem usadas para ajustar filtros as três reservas:

- `【Ado】シャルル Prod. by キタニタツヤ.mp3`;
- `【Ado】モンストロ（Monstruo）.mp3`;
- `Yorushika - DARMA GRAND PRIX.mp3`.

Os dez [rascunhos de referência](runs/references-initial) contêm somente espaços
para anotações e sugestões de três trechos. Não contêm letras, tempos de palavras
ou melodia revisados; `reviewed` permanece falso. Nenhum idioma ou direito de uso
foi confirmado automaticamente. No [corpus técnico](runs/corpus-technical.json),
`Alright.mp3` foi identificado pelo usuário como Kendrick Lamar, álbum
*To Pimp a Butterfly*, com idioma candidato inglês. A origem declarada é extração
por bibliotecas Python para uso privado; versão e revisões continuam pendentes.

O campo `complete: true` do inventário significa **lote inicial presente e
decodificável**, não corpus científico completo nem fase aprovada.

Historicamente, as primeiras tentativas de `Ado - MIRROR.mp3` e `Kendrick Lamar - i.mp3` foram
bloqueadas antes dos modelos: gravação/autorização sem revisão, proveniência
ausente e idioma ainda não confirmado. Isso está no
[relatório do pipeline inicial](runs/initial-pipeline/report.md), com decisão
`inconclusive` e `stage2_release: false`. Esses bloqueios não medem qualidade de ASR.
Esse bloqueio histórico não impede o novo modo técnico. Agora há pesos locais
para separação, transcrição e alinhamento em português, inglês e japonês,
com revisões fixadas e proveniência em `models/licenses.json`.
Foram adquiridos 35 recursos, totalizando 3.454.931.275 bytes (aproximadamente
3,22 GiB). Os seis ambientes passaram por `pip check`, e os imports reais foram
verificados separadamente para detectar dependências omitidas nos metadados.

## Software e sinais controlados

Verificações executadas novamente após a disponibilização dos MP3s:

| Verificação | Resultado e abrangência |
| --- | --- |
| Python, `unittest discover -s tests -v` | 35 testes passaram: mídia, Unicode, cache, cancelamento/órfãos, contratos, métricas, proteção de reservas, modo técnico, benchmarks, downloads concorrentes, preflight e tempos de janelas. |
| Interface, `npm test` | 22 testes passaram: YIN, ±25/50/100 cents, ±12 semitons, atrasos de 50/100/200/400 ms, silêncio, captura perdida, referência ausente e detecção de pulsos. |
| Interface, `npm run build` | TypeScript e build de produção Vite passaram. |
| `lab.py smoke --melody` | FFmpeg e pYIN concluíram um sinal próprio de 440 Hz; erro absoluto mediano de 0,169 cents na região central. |
| Serviço, `service/check.py` | Passou: bind local, rejeição de origem externa, lock compartilhado Python/C++, cancelamento, heartbeat, SQLite persistente e diretório Unicode. |

O [smoke atual](runs/smoke/31ebd7e8/executions/results/29ab7ad9be92438480dfbc83aa695729.json)
registrou 18,58 s na etapa pYIN, incluindo inicialização/JIT, e pico observado de
460.169.216 bytes de RSS. É um sinal de três segundos, não um benchmark musical
nem comprovação de operação em 8 GB. As execuções anteriores foram preservadas.

Na verificação anterior da interface no navegador integrado, o AudioWorklet
processou sinais controlados pelo fluxo real de Web Audio:

- sem desvio/atraso: afinação 99, ritmo 98, agregado 99 e atraso mediano de −5 ms;
- com +50 cents e 200 ms: afinação 45, ritmo 52, agregado 47 e atraso mediano de 192 ms.

Esses números são observações manuais, não limites aprovados de usabilidade.
A interface foi inspecionada visualmente. Não houve teste com microfone físico,
permissão negada pelo usuário, desconexão real ou calibração acústica/loopback.

A repetição visual nesta implementação ficou pendente: o servidor Vite não iniciou
por `ENOSPC` no limite de observadores de arquivos do sistema, e o navegador
integrado bloqueou a recuperação da página de erro. Não foram alterados limites
globais nem usadas interfaces alternativas para contornar a restrição. Os 22
testes da interface e o build TypeScript/Vite passaram novamente; não se atribui
a esta tentativa uma nova aprovação visual.

## Ambiente e reprodução

[Diagnóstico registrado](runs/environment.json): Linux x86-64, kernel Fedora
7.1.12-200.fc44, Python 3.11.13, FFmpeg/FFprobe 8.1.2 e 16.444.231.680 bytes de RAM
(cerca de 15,3 GiB). **Não é a máquina-alvo de 8 GB.** Dispositivos de áudio não
foram registrados porque não participaram destes ensaios.

O serviço foi compilado localmente com GCC 16.2.1, CMake 3.31.6, Drogon 1.9.11,
JsonCpp e SQLite. Drogon usa o commit
`a22956b82b6b221ceeff83913c3014ce0d048555`; Trantor,
`43fd79b2dbac59608a819ebba167e8fe2c079d90`.
As dependências de desenvolvimento foram obtidas em diretórios locais; não houve
instalação de pacotes de sistema via sudo. O diagnóstico anterior não encontrou
CMake no PATH; a compilação usou `.venv/bin/cmake` posteriormente instalado.

Com as dependências já existentes neste workspace:

```bash
cd experiments/stage-1
.venv-core/bin/python -m unittest discover -s tests -v
.venv-core/bin/python preflight.py --out runs/preflight.json
.venv/bin/python lab.py smoke --melody
npm test --prefix web
npm run build --prefix web
.venv/bin/python service/check.py service/build/krk-lab-service
```

Para um ambiente novo, siga o [guia de instalação do laboratório](README.md).
`requirements/*.lock` contém versões e hashes resolvidos. Todos os seis ambientes
foram instalados; imports reais e inferência japonesa/inglesa passaram no Linux disponível.
Isso não substitui ensaio nativo Windows. O teste do serviço precisa da porta 8765 livre.

Os arquivos em `runs/`, modelos, ambientes e builds são locais e ignorados pelo
Git. Preserve esses artefatos separadamente ao transportar as evidências;
os links desta página apontam às execuções deste workspace.

## Critérios e pendências

| Entrega do plano | Evidência disponível | Necessário para conclusão |
| --- | --- | --- |
| 1. Inventário/laboratório | Dez MP3s decodificados, sete normalizados, originais preservados, smoke Linux. | Revisão de origem, autorização, idioma e versão; smoke Windows. |
| 2. Corpus/referências | IDs, divisão inicial e dez rascunhos não revisados. | 30 músicas autorizadas, 6/4 por idioma, Vocaloid real nos dois grupos, letras/trechos revisados e negativos. |
| 3. Preparação | Ambientes/pesos locais, preflight, modo técnico e seis etapas concluídas em MIRROR e i; cache e cancelamento testados. | Comparar qualidade com referências humanas nos três idiomas e Vocaloid; revisar licenças posteriormente. |
| 4. Áudio/pontuação | Interface, YIN, relógio do áudio, sinais controlados e testes da pontuação. | Captura física, calibração, troca/desconexão, clipping e continuidade do áudio. |
| 5. Calibração/8 GB | Medição por processo e serviço C++/SQLite testado no Linux disponível. | Filtros revisados e congelados; ensaios completos nativos Windows/Linux em 8 GB, três repetições por idioma/caminho e rede desconectada. |
| 6. Decisão | Relatório com evidências vinculadas por hash e bloqueio de liberação incompleta. | Parecer revisado por capacidade e comparações nas reservas após congelamento. |

Se a classificação sugerida pelos nomes for confirmada, ainda faltam dez músicas
em português, oito em inglês (se `Alright` for inglesa) e duas japonesas com voz
sintetizada real. Covers humanos de composições Vocaloid não suprem esse requisito.

Os filtros de qualidade estão **sem calibração**, com limites ausentes e revisão
falsa. Não aprovam faixas. A pontuação `experimental-1` usa pesos iniciais 70%/30%,
tolerâncias experimentais de 100 cents/400 ms, comparação de oitava e tratamento
explícito de trechos não avaliáveis. Esses valores são candidatos, não critérios
de aceitação aprovados. Ver [configuração](config.json) e [pontuação](web/src/scoring.ts).

Limitações conhecidas: alinhamento de letra conhecida usa distribuição aproximada
nas janelas automáticas; leituras do Sudachi não são leituras cantadas revisadas;
bloqueio de sockets Python não equivale a isolamento de rede do sistema;
encerramento de descendentes órfãos no Windows ainda requer verificação nativa.

As skills de implementação incremental/TDD orientaram os testes por contrato;
frontend-design orientou a interface de ensaio; code-review levou às correções
de proveniência/congelamento, métricas de texto e tempos japoneses, calibração
por amostras, renovação da sessão e referências de baixa confiança.
Nesta continuação, implementação incremental/TDD e diagnóstico orientaram as
correções a partir das falhas reais; security-and-hardening orientou downloads
verificados e isolamento; code-review-and-quality orientou a revisão das mudanças.
documentation-and-adrs orientou a separação explícita entre software implementado
e capacidade musical comprovada neste registro. As skills de navegador foram
usadas na tentativa visual, interrompida pelas limitações descritas acima.
