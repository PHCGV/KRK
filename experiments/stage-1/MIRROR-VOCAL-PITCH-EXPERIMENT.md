# MIRROR: separação e avaliação experimental de notas

**Estado:** experimental; comparação auditiva e referências independentes pendentes.  
**Data:** 2026-10-09.  
**Escopo:** recorte inicial de 72 s de `Ado - MIRROR.mp3`; não altera a publicação da faixa.

## Pergunta e desenho

O baseline é o instrumental já ouvido pelo usuário, produzido por
`UVR_MDXNET_KARA_2.onnx`. O candidato D testa uma composição condicionada em dois
estágios:

1. aplicar `UVR_MDXNET_KARA_2.onnx` à mixagem e reter seus stems vocal e
   instrumental;
2. aplicar `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt` somente ao
   stem vocal do estágio 1;
3. somar o instrumental do estágio 1 com o residual instrumental do estágio 2,
   em float32, e limitar o pico a 0,95 (−0,45 dBFS) para que a prévia PCM não
   clippe.

A estrutura é inspirada por pipelines karaoke open source que condicionam uma
segunda separação a um stem vocal, como o
[UltraStarKaraokeMaker](https://github.com/walterfr/UltraStarKaraokeMaker/blob/main/python-sidecar/pipeline/separate.py),
mas não reutiliza nem presume a precisão do resultado de terceiros. O residual
pode conter instrumentos ou voz; o nome “candidato” não significa que o modelo
isolou a cantora principal.

## Identidade e configuração

| Dado | Valor |
| --- | --- |
| SHA-256 da gravação original | `9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142` |
| SHA-256 do instrumental baseline | `df0613886d42b7ff872b7c2811b0f635ea0faf92a8a4091f2f1bda27aee4289f` |
| SHA-256 do stem vocal que alimentou o estágio 2 | `159c774c8f11dc87cfac8baef5284fa3406fbc89ff25c2ef0e767e90e79a68f6` |
| SHA-256 do candidato D limitado | `e6f379961e679a131a59fe31aef9f2a17ca0073563948da12a26b54cd2c5d47c` |
| Perfil | `candidate-1`, CPU, 2 threads, chunks de 30 s, timeout de 7200 s, offline |
| Janela processada | 72 s; as quatro janelas de revisão têm 11–14, 46–50, 27–31 e 63–66 s |

Os modelos são identificados por hash no arquivo de comparação. O registro local
de proveniência ainda declara a licença de ambos como `upstream-review-pending`;
`upstream_hash_verified=false`. Portanto, não redistribuir os pesos nem assumir
permissão além do uso local já configurado.

## Execução e recursos observados

| Estágio | Modelo | Tempo do worker | Pico RSS observado |
| --- | --- | ---: | ---: |
| Separação 1 | UVR_MDXNET_KARA_2 | 47,87 s | 2,44 GB |
| Separação 2, sobre o stem vocal | Mel-Band RoFormer Karaoke | 240,66 s | 2,53 GB |

O supervisor amostrou a árvore de processos a cada 100 ms. O host reportou
16,44 GB de RAM total; o pico global de memória usada e o swap incluem outros
processos da máquina. Isso **não** é um ensaio nativo de um computador limitado a
8 GB. Os valores de RSS abaixo de 8 GB são somente desta árvore observada e não
provam o requisito de plataforma.

O candidato D final decodifica, tem 72,000 s, PCM float32 estéreo a 44,1 kHz,
sem NaN/Inf, e pico limitado a −0,4455 dBFS. A soma sem limitador atingia
`+0,4605 dB` e foi marcada como substituída; seus recortes não são os que devem
ser avaliados.

## Comparação auditiva requerida

Abra [a comparação A/D](../../.local/listening/mirror-e4718a0d/index.html) e
compare, nos dois grupos separados de cada trecho, o baseline A com o candidato D:

- **Saída bruta:** preserva os níveis produzidos originalmente.
- **Volume pareado por RMS:** aplica somente ganho linear constante, sem boost,
  limiter, compressão ou EQ. O destino é o menor nível RMS viável por trecho,
  mantendo 1 dB de margem de pico; a tolerância de pareamento é 0,15 dB.

O RMS é calculado sobre as amostras PCM16 intercaladas dos canais, normalizado
por 32768. Para cada trecho `i`, o nível RMS em dBFS é
`R_i = 20 log10(sqrt(mean(x²)) / 32768)` e o pico amostral é `P_i`. O alvo
comum é `T = min_i(R_i + min(0, -1 dB - P_i))`; o ganho aplicado é
`G_i = T - R_i`. Assim `G_i ≤ 0`, sem amplificar nenhum trecho, e o alvo
considera a margem de pico. Esta é uma comparação de nível RMS, não loudness
perceptual ITU/EBU nem medição de vazamento.

Nos quatro recortes brutos D estava 1,59–1,77 dB acima de A em RMS. No grupo
pareado, D é atenuado entre 1,59 e 1,77 dB; A não recebe ganho. Os oito
derivados têm RMS correspondente e pico abaixo de −1,9 dBFS. Eles são arquivos
de escuta auxiliares; não substituem nem modificam qualquer WAV bruto ou a faixa
publicada. Parear nível reduz um viés auditivo, mas não mede vazamento vocal,
separação perceptual ou qualidade musical.

Avalie separadamente as intenções musicais:

- 0:11–0:14 e 0:46–0:50: as respostas vocais de apoio devem permanecer;
- 0:27–0:31 e 1:03–1:06: o vazamento da voz principal deve diminuir.

O relatório é `exploratory-human-comparison-pending`. Ainda não há resultado de
escuta do usuário para D, logo não se afirma que o vazamento diminuiu ou que os
backings foram preservados. A publicação A continua intacta. A criação dos
derivados pareados para este relatório existente é reproduzível sem reexecutar
separadores:

```bash
python scripts/match_review_levels.py --report .local/listening/mirror-e4718a0d
```

Novas comparações geradas por `scripts/compare_separation.py` passam a produzir
os dois grupos automaticamente.

## Avaliação de notas

O laboratório agora compara eventos de nota com `note_events` de uma referência
revisada, em passos de 10 ms, excluindo as regiões declaradas incertas. Além de
erro absoluto em cents, reporta:

A comparação exige `note_reference` v1 com hashes da gravação e do chart/anotação,
origem independente, rendition, alvo (`nominal-vocal-notes` ou
`observed-vocal-f0`) e revisão identificada. `prediction.track_id` precisa
coincidir com o SHA-256 da referência. Isso evita comparar outra gravação, mas a
flag de independência ainda é uma declaração humana; o software não autentica
que a fonte foi produzida sem consultar o detector.

- `note_reference_coverage`: duração das notas de referência coberta por evento
  elegível;
- `note_class_accuracy`: duração corretamente classificada entre detecções que
  coincidem com notas anotadas;
- `note_class_recall`: duração corretamente classificada sobre toda a duração
  anotada;
- `note_precision`: duração corretamente classificada sobre todas as detecções
  elegíveis nos trechos revisados;
- `note_false_positive_duration_seconds`: detecções elegíveis em trechos
  revisados sem nota anotada.

### Comparação de entrada do detector (sem ground truth)

Rodei o ensemble pYIN + TorchCrepe, com a mesma configuração, nos quatro
recortes-alvo concatenados (15,5 s no total; 0,5 s de silêncio entre recortes),
primeiro sobre o vocal do UVR e depois sobre a saída vocal do segundo separador:

| Medida algorítmica | Vocal UVR | Vocal condicionado |
| --- | ---: | ---: |
| Eventos detectados | 1 | 4 |
| Frames elegíveis | 43/1550 (2,77%) | 126/1550 (8,13%) |
| Frames ambíguos | 69,61% | 60,39% |
| Discordância entre detectores comparáveis | 25,83% | 17,69% |
| Tempo de execução | 59,16 s | 54,98 s |
| Pico RSS observado | 1,92 GB | 1,95 GB |

Por janela, a elegibilidade foi 0%→0% (11–14 s), 7,25%→14,5% (27–31 s),
0%→3% (46–50 s) e 4,33%→18,33% (63–66 s). Isso indica somente maior cobertura
e concordância interna parcial do detector; **não mede acurácia** e não prova
que as notas pertencem à voz principal. A taxa ambígua continuou alta. O relatório
com hashes, janelas e resultados está em
`.local/listening/mirror-e4718a0d/pitch-window-comparison.json`.

Essa distinção evita que um sistema pareça preciso quando detecta notas somente
em partes já anotadas. As métricas pressupõem que os trechos revisados estejam
completos; detecção em trecho sem nota anotada pode ser uma anotação incompleta,
por isso a revisão da referência continua obrigatória.

### Novo experimento: KARA_2 → KARA_2

Este é um candidato separado do teste RoFormer acima. O mesmo
`UVR_MDXNET_KARA_2.onnx` foi aplicado primeiro à mixagem e depois ao stem vocal
do primeiro passe. O instrumental do primeiro passe foi somado ao residual do
segundo, com o limitador já descrito acima. Repetir um modelo karaoke num stem
vocal **não** o transforma num separador lead/backing validado.

O SHA-256 do modelo foi
`bf32e15105a09c0f7dddd2b67346146334d6f3ecb399ed7638eba2ab07cbf5f4` nos dois
passes. Ambos rodaram em CPU, perfil `candidate-1`, 2 threads; duraram 46,24 s e
46,57 s, com pico RSS observado de 2,38 GiB e 2,37 GiB. O host reportou
16,44 GB decimais de RAM total, portanto isto **não** valida operação em uma
máquina de 8 GB. O registro local ainda tem licença `upstream-review-pending`
e `upstream_hash_verified=false`; os pesos não devem ser redistribuídos.

O instrumental candidato tem SHA-256
`93994d82611ef34b5ff000dc02687b7665715ddbe89a56187942cca8d33bf8e1`.
Escute a [comparação A/D](../../.local/listening/mirror-ed97e176/index.html);
nenhuma decisão humana sobre este novo candidato foi registrada.

Para comparar pitch, extraí as mesmas janelas cronológicas de cada stem,
convertidas para mono PCM16/16 kHz e separadas por 0,5 s de silêncio. O detector
foi o ensemble pYIN + TorchCrepe (`full`), com limites 65,4–1396,9 Hz, hop de
160 amostras, mesmo limiar/política experimental e 2 threads. As duas entradas
somam 15,5 s e produzem 1550 frames cada.

| Medida interna do detector | Vocal do estágio 1 | Vocal do estágio 2 |
| --- | ---: | ---: |
| Frames elegíveis | 43/1550 (2,77%) | 138/1550 (8,90%) |
| Eventos de nota elegíveis | 1 | 5 |
| Frames ambíguos | 70,00% | 60,06% |
| Discordância nos frames comparáveis | 26,77% | 21,25% |
| Duração do worker de pitch | 54,12 s | 54,36 s |
| Pico RSS observado | 1,83 GiB | 1,80 GiB |

Por janela, a elegibilidade mudou de 0% para 0% (0:11–0:14), 7,25% para
14,25% (0:27–0:31), 0% para 6,75% (0:46–0:50) e 4,33% para 17,67%
(1:03–1:06). É um aumento de cobertura interna do pitch candidato, não de
acurácia: as janelas sem notas de referência, especialmente respostas de apoio,
não permitem saber se o detector seguiu a voz principal, backing vocal ou um
harmônico/instrumento. A elegibilidade no stem não prova redução de vazamento
no instrumental, nem que os eventos estão afinados corretamente.

O relatório com hashes independentes para cada janela de áudio, eventos,
configuração, tempos e recursos fica em
`.local/listening/mirror-ed97e176/pitch-source-comparison-96f6a37b/pitch-source-comparison.json`.
Reproduza a separação e a análise com:

```bash
comparison=$(python scripts/compare_separation.py \
  --source 'musicas para teste/Ado - MIRROR.mp3' \
  --baseline '.local/data/attempts/e71d24e9-ba0f-4107-917d-7f7cce42e3f3/instrumental.wav' \
  --conditioned-lead-model UVR_MDXNET_KARA_2.onnx)
python scripts/compare_pitch_sources.py --comparison "$comparison"
```

O CLI verifica os hashes dos stems antes de executar, valida que as quatro
regiões pertencem à revisão atual e mantém as saídas em uma subpasta nova. Os
testes em `scripts/tests/test_pitch_comparison.py` garantem que o resumo nunca
emita acurácia ou vencedor sem referência independente.

#### Ensaio com limite de espaço de endereçamento

Reexecutei os dois passes em sequência com `prlimit --as=8589934592` herdado
pelos subprocessos. Ambos terminaram: 43,67 s e 40,95 s, com pico RSS de
2,38 GiB em cada estágio. O relatório completo é
`.local/listening/mirror-1b7f575a/comparison.json`; o registro do limite e dos
valores medidos está em
`.local/listening/mirror-1b7f575a/memory-cap-observation.json`. Os hashes dos
stems e do candidato são iguais aos do ensaio sem esse limite.

Este é somente um teste de **espaço de endereçamento virtual por processo**. Não
limita a soma de RSS da árvore como um cgroup faria, não limita a memória física
do host e não valida um PC real com 8 GB. O host ainda reportou 16,44 GB de RAM
total. Reproduza com o mesmo comando prefixado por `prlimit`:

```bash
prlimit --as=8589934592 -- python3 scripts/compare_separation.py \
  --source 'musicas para teste/Ado - MIRROR.mp3' \
  --baseline '.local/data/attempts/e71d24e9-ba0f-4107-917d-7f7cce42e3f3/instrumental.wav' \
  --conditioned-lead-model UVR_MDXNET_KARA_2.onnx
```

A referência local de MIRROR ainda é um rascunho não revisado e não contém
`note_events`. Não existe ground truth independente para pontuar a classificação
musical desta execução. Os testes sintéticos verificam somente o cálculo,
rejeição de eventos ambíguos, exclusão de incertezas e eventos falsos em silêncio;
não comprovam acurácia de canto real.

## Verificação reproduzível

```bash
python scripts/compare_separation.py \
  --source 'musicas para teste/Ado - MIRROR.mp3' \
  --baseline '.local/data/attempts/e71d24e9-ba0f-4107-917d-7f7cce42e3f3/instrumental.wav' \
  --conditioned-lead-model mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt

(cd experiments/stage-1 && python -m unittest tests.test_media tests.test_evaluation -v)
PYTHONPATH=experiments/stage-1 python -m unittest discover -s workers/tests -v
python -m unittest discover -s scripts/tests -v
```

Após corrigir o caso de pitch ausente, a suíte completa do laboratório passou:
70 testes, 3 skips opcionais por ausência de Sudachi/core. Também passaram os
58 testes de workers e, após a inclusão das prévias pareadas, os 7 testes dos
scripts de comparação. O relatório detalhado,
configurações, hashes, recursos e hashes dos oito recortes estão em
`.local/listening/mirror-e4718a0d/comparison.json`.

## Próximos critérios para sair de experimental

1. Escuta do usuário nos quatro trechos, avaliando vazamento e preservação
   separadamente; se D não passar ambos, manter A e testar outra hipótese.
2. Encontrar uma referência temporizada e revisada de notas ligada ao SHA-256
   exato da gravação. O parser local agora aceita MIDI e UltraStar v1, mas não
   existe chart confirmado para este áudio. Ambos expressam notas nominais, não
   frequência vocal exata. Comparar `note_precision`, `note_class_accuracy`,
   recall e cents depois da revisão da correspondência e das anotações. A busca
   de fontes está registrada em
   [`docs/research/MIRROR-NOTE-REFERENCE-SOURCES.md`](../../docs/research/MIRROR-NOTE-REFERENCE-SOURCES.md).
3. Conferir termos de licença dos dois modelos com as fontes upstream.
4. Repetir perfil de recursos num ambiente nativo limitado a 8 GB.

Até esses critérios serem satisfeitos, D e as notas permanecem somente como
prévia experimental; nenhuma faixa se torna `Pronta`.

## Experimento exploratório: passe direto BVE v1 (papéis vocais não classificados)

O segundo estágio KARA2 não gerou diferença perceptível no teste anterior. Foi
executado um passe direto de `UVR-BVE-4B_SN-44100-1.pth` somente no stem vocal.
O alvo `vocals.wav` do passe foi somado ao instrumental do primeiro estágio para
criar uma prévia; o residual `instrumental.wav` foi preservado como
`bve-residual-candidate.wav` para diagnóstico de pitch. **Nenhuma saída é
classificada como backing ou lead.** O código do UVR GUI aplica um rebalance BVE
condicional: em um contexto `vocal_split_model`, subtrai o vocal mestre da
saída backing para derivar uma candidata a lead. A rotina genérica
`process_vocal_split_chain`, por outro lado, exclui explicitamente modelos
`is_bv_model`. O caminho direto do `audio-separator` usado aqui não executa esse
rebalance condicional. A flag `is_bv_model` descreve o checkpoint, mas não prova
que os stems desse passe tenham papéis vocais separados. Os artefatos são
separados, com hash próprio; nada substitui a publicação atual.

Fontes upstream: [rebalance BVE condicional e rotina genérica de vocal split no UVR GUI](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py),
[metadata VR oficial](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/models/VR_Models/model_data/model_data.json).

Uma variante adicional isola a receita oficial de entrada `reduce_mix_bv`:
`vocals + (1 - 0.9) * instrumental`, isto é, vocal + 10% do instrumental.
Ela pode ser executada com `--bve-input-mode uvr-reduced-mixture`. Essa variante
usa apenas a fórmula de pré-condicionamento; não aplica o rebalance BVE de saída
do UVR GUI e mantém os papéis não classificados. A implementação e os testes
determinísticos estão em `scripts/compare_separation.py`.

### Resultado F: vocal + 10% instrumental (2026-10-09)

Rodado em CPU sob `RLIMIT_AS=8 GiB`, F levou 88,07 s no estágio BVE (RSS máximo
2,11 GiB). O primeiro estágio KARA2 levou 45,80 s (RSS 2,37 GiB). No residual F,
15/1.550 frames foram elegíveis (0,97%) e não houve evento elegível; o vocal do
primeiro estágio tinha 44/1.550 frames (2,84%) e um evento elegível. A
discordância entre detectores caiu de 26,03% para 20,47%, mas isso é somente
concordância interna, não acurácia. O residual F não mostrou ganho para a
classificação de notas. A referência independente permanece ausente.

A página para escuta A/F — incluindo os trechos de preservação e vazamento — é
[`index.html`](../../.local/listening/mirror-11c7747c/index.html). Os detalhes,
hashes e recursos estão nos relatórios
[`comparison.json`](../../.local/listening/mirror-11c7747c/comparison.json) e
[`pitch-source-comparison.json`](../../.local/listening/mirror-11c7747c/pitch-source-comparison-8c5e9cb8/pitch-source-comparison.json).
Escuta humana e homologação em máquina física com 8 GB continuam pendentes.

Obtenha o modelo pelo setup opcional, que confere o identificador UVR — MD5 dos
últimos `10000 * 1024` bytes —
`944950a9c5963a5eb70b445d67b7068a`, registra SHA-256 do arquivo inteiro e inclui
atribuição ao UVR. Não distribuir o checkpoint. Em seguida:

```bash
python scripts/compare_separation.py \
  --source 'musicas para teste/Ado - MIRROR.mp3' \
  --baseline '.local/data/attempts/e71d24e9-ba0f-4107-917d-7f7cce42e3f3/instrumental.wav' \
  --backing-vocal-model UVR-BVE-4B_SN-44100-1.pth
```

O caminho foi coberto por testes determinísticos de seleção de stems sem rótulos
semânticos, integridade dos hashes e contenção de caminho no relatório de pitch.

### Resultado do BVE v1 em MIRROR (2026-10-09)

O checkpoint foi obtido do release oficial, validado pela regra de identificação
UVR e instalado localmente: 223.650.277 bytes, SHA-256
`56165bdfa0dd5df7930ff76652200dc287e1bfef622bba5c812c736dc22067fe`. O primeiro
validador assumiu MD5 integral e rejeitou o arquivo; o código upstream mostrou
que o identificador usa os últimos 10.240.000 bytes. O setup foi corrigido para
essa regra. O arquivo completo que permanecia em staging foi validado e
promovido atomicamente, sem novo download.

Com `prlimit --as=8589934592`, as etapas pesadas rodaram uma por vez em CPU:

| Etapa | Tempo | Pico RSS observado |
| --- | ---: | ---: |
| KARA2 na mixagem (estágio 1) | 43,39 s | 2,38 GiB |
| BVE no stem vocal (estágio 2) | 90,35 s | 2,08 GiB |
| Pitch no vocal original | 58,11 s | 1,81 GiB |
| Pitch no residual BVE | 54,32 s | 1,80 GiB |

O host tinha 16.444.010.496 bytes de RAM total. `RLIMIT_AS` limita espaço de
endereçamento por processo; não substitui cgroup nem homologação em hardware
físico de 8 GB. O host já apresentava aproximadamente 6,10 GiB de swap em uso
antes/durante os jobs; os picos observados ficaram entre 6,10 e 6,24 GiB, sem
atribuição exclusiva destes processos. Esse ensaio não permite concluir como o
pipeline se comportará em uma máquina real de 8 GB.

O residual BVE não classificado não aumentou a cobertura elegível de pitch:

| Medida interna | Vocal estágio 1 | Residual BVE |
| --- | ---: | ---: |
| Frames elegíveis | 42/1550 (2,71%) | 42/1550 (2,71%) |
| Eventos elegíveis | 1 | 1 |
| Frames ambíguos | 69,87% | 69,81% |
| Discordância entre detectores comparáveis | 26,46% | 20,14% |

A discordância caiu, mas é apenas sinal interno: a referência independente não
existe e isso não demonstra acurácia. O residual KARA2 de um ensaio anterior
teve 138/1550 frames elegíveis (8,90%), também sem ground truth. Portanto, o
BVE ainda não deve alimentar notas publicadas. Os números anteriores continuam
descrevendo o mesmo arquivo residual por hash; apenas corrigimos sua
interpretação, que não permite chamá-lo de voz principal. O relatório legado
foi preservado e marcado com o rótulo histórico e sua reclassificação explícita.

Relatórios completos:

- Separação e oito recortes brutos/pareados: `.local/listening/mirror-e3dc5500/comparison.json`.
- Players dos quatro trechos A/E: `.local/listening/mirror-e3dc5500/index.html`.
- Pitch, hashes, intervalos e recursos: `.local/listening/mirror-e3dc5500/pitch-source-comparison-aa58c2d4/pitch-source-comparison.json`.

A escuta humana de A/E, a referência independente de notas e o ensaio físico de
8 GB continuam pendentes. A faixa permanece experimental/bloqueada; nenhum
resultado substitui a publicação existente ou altera o estado `Pronta`.

## Ensaio adicional: Mel-RoFormer-Karaoke-Aufr33/Viperx (2026-10-09)

O modelo karaoke Mel-RoFormer existente no catálogo local foi comparado com o
instrumental KARA2 atual. O ensaio com referência conhecida em cinco clipes
MIR-1K mostrou SI-SDRi médio 1,98 dB maior para vocal e 1,96 dB maior para
instrumental, com melhoria em quatro de cinco clipes e regressão no quinto.
Esses clipes usam canais isolados do conjunto como alvo; não são uma medida de
lead-versus-backing e não demonstram que a voz principal de `MIRROR` seja
removida enquanto as respostas são mantidas.

Foi criada uma prévia A/D de `MIRROR` nos intervalos 0:11–0:14, 0:46–0:50,
0:27–0:31 e 1:03–1:06. A escuta está pendente; o resultado não foi promovido.
O modelo de produção continua KARA2 e o instrumental anteriormente aprovado
foi preservado. Relatório de áudio:
[`index.html`](../../.local/listening/mirror-4fe3859d/index.html).

A avaliação de pitch contra `.pv` no vocal separado do holdout obteve RPA a
50 cents de 94,76% (TorchCrepe) no KARA2 e 95,29% (RMVPE) no RoFormer; já o
controle negativo instrumental registrou falsos pitches em 57,79% e 41,65% dos
frames, respectivamente, no limiar RMVPE 0,03. Elevar esse limiar diminui o
falso pitch instrumental, mas também reduz recall vocal. Esses resultados
indicam trade-off e não bastam para trocar o detector. A avaliação completa,
incluindo threshold sweep, recursos, hashes, referências e limites, está em
[`docs/research/mir1k-separation-pitch-benchmark.md`](../../docs/research/mir1k-separation-pitch-benchmark.md).

## Avaliação independente da cadeia BVE de dois estágios (2026-10-09)

Além da prévia A/F em `MIRROR`, KARA2→BVE foi avaliado contra os canais isolados
e o pitch anotado de cinco cantores reservados do MIR-1K. A segunda entrada
seguiu `vocals + 10% do instrumental`; o candidato final somou o instrumental
KARA2 ao alvo vocal BVE, mantendo esse alvo sem classificação semântica.

O SI-SDRi médio do instrumental foi 15,404 dB no KARA2 e 15,408 dB em KARA2→BVE
(+0,004 dB, empate prático). O falso pitch instrumental RMVPE foi 39,94%→39,99%
no limiar 0,03 e 2,74%→3,10% em 0,30; portanto, não houve redução mensurada.
MIR-1K não fornece referências separadas para lead e backing, então o ensaio não
testa a preservação seletiva dos refrões de `MIRROR`. O relatório da cadeia,
incluindo a recuperação auditável de um alvo explicitamente silencioso, ajuste
de cauda até 20 ms, hashes, recursos e licenças, está em
[`docs/research/mir1k-separation-pitch-benchmark.md`](../../docs/research/mir1k-separation-pitch-benchmark.md).

Também foi medida a classificação frame a frame do pitch observado para o
semitom temperado mais próximo. Em RMVPE `0,30`, RoFormer obteve F1 de 86,60%
contra 86,20% em KARA2 e 1,76% contra 2,74% de frames com candidatos falsos no
instrumental; o recall vocal diferiu apenas 0,15 ponto percentual. Como essa
referência é derivada do F0 contínuo do MIR-1K, não de um chart de notas, e cobre
somente cinco cantores, o pequeno ganho não escolhe modelo ou limiar. A fórmula,
as demais variantes e os limites estão no relatório de benchmark acima.

A escuta A/F dos quatro intervalos continua pendente e nenhuma saída foi
promovida para o pipeline principal.
