# Ensaio experimental de separação e pitch com MIR-1K

**Data:** 09/10/2026  
**Estado:** resultados reproduzíveis em CPU; RoFormer é candidato experimental; revisão auditiva de `Ado - MIRROR` e homologação em hardware de 8 GB pendentes.

## Objetivo e decisão atual

O ensaio mede duas partes que precisam funcionar juntas para o KRK: separar o
vocal do acompanhamento sem modificar a linha temporal e extrair notas do stem
vocal sem transformar notas instrumentais em notas cantáveis. O fluxo padrão da
aplicação **não foi alterado**: continua usando `UVR_MDXNET_KARA_2.onnx`, e os
eventos de pitch continuam experimentais.

O candidato **Mel-RoFormer-Karaoke-Aufr33/Viperx** teve melhoria média de cerca
de 2 dB de SI-SDRi tanto para voz quanto para acompanhamento em cinco clipes de
avaliação do MIR-1K. Isso é uma evidência objetiva favorável, não uma aprovação
do resultado de `MIRROR`: em um dos cinco cantores houve regressão, o conjunto é
pequeno e não contém o caso de produto mais difícil — respostas vocais de apoio
que devem permanecer no instrumental enquanto a voz principal é removida.

O teste de pitch também não aponta um vencedor universal. RMVPE foi o melhor dos
três detectores no vocal RoFormer por RPA a 50 cents, mas emitiu pitch em 41,6%
dos frames do instrumental RoFormer no limiar padrão. Um limiar mais alto reduz
esse falso positivo à custa de cobertura/recall vocal. Nenhuma saída de nota foi
promovida.

A cadeia de dois estágios KARA2→BVE foi medida separadamente nos mesmos cinco
cantores reservados. Ela produziu apenas +0,004 dB de SI-SDRi médio no
instrumental contra KARA2 sozinho — empate prático nesta amostra — e não reduziu
falsos pitches no instrumental. O ensaio também encontrou saídas BVE
explicitamente silenciosas e diferenças de comprimento na cauda; ambos os casos
são registrados, não tratados como sucesso silencioso.

## Dados, proveniência e seleção

Foi usado um subconjunto local do [MIR-1K](https://doi.org/10.6084/m9.figshare.5802891.v1),
disponibilizado no Figshare sob [CC BY 4.0](https://figshare.com/articles/dataset/MIR-1K_rar/5802891).
O conjunto documenta canal esquerdo como acompanhamento, canal direito como
voz e contornos de pitch anotados; suas janelas de pitch têm avanço de 20 ms
([descrição do conjunto](https://zenodo.org/records/3532216),
[convenção temporal publicada no MIREX](https://music-ir.org/mirex/wiki/2009%3AAudio_Melody_Extraction)).

O arquivo de origem corresponde ao MD5 publicado
`1810d01457ccbb84a0b41c4da53eee74`. O subconjunto seleciona o primeiro clipe
`_01` de cada um dos 19 prefixos de cantor presentes, em ordem do manifesto; não
é uma partição oficial aleatória. O índice divide os 14 primeiros cantores para
calibração exploratória e reserva os cinco últimos (`leon`, `stool`, `tammy`,
`titon`, `yifen`) para avaliação. O hash do manifesto é
`83a800f1acab1569a87575919dd3539b5f7ad8c7115607673c24e09269e90dc9`.

Limitações importantes:

- são gravações de cantores amadores em trechos curtos, não música japonesa comercial nem a gravação de Ado;
- os canais separados e `.pv` são referências do próprio conjunto, não foram re-revisados por KRK;
- os canais de voz e acompanhamento não testam explicitamente preservação de backing vocals em uníssono/sobreposição;
- resultados não generalizam automaticamente para outra mixagem, reverberação, separação ou distribuição de pitch.

## Como a mistura sintética e os stems foram medidos

Em cada arquivo estéreo original de 16 kHz, a entrada é reconstruída como:

\[
x_{mix}(t)=0{,}5x_{acomp}(t)+0{,}5x_{voz}(t)
\]

As referências de cada stem recebem o mesmo ganho de 0,5. O sinal é reamostrado
por fator racional de 441/160 para 44,1 kHz e duplicado para estéreo, adequado
ao caminho de inferência dos modelos. Os ganhos são iguais, mas **não** se força
SNR de 0 dB: o nível relativo depende do conteúdo original. Quando o clipe é
menor que 8 segundos, adiciona-se silêncio no fim para compatibilidade com a
janela MDXC; as métricas usam apenas o intervalo de duração original. A origem
não é sobrescrita.

Para cada stem mono-downmixed, usa-se SI-SDR com centragem de média:

\[
\alpha=\frac{\langle \hat{s},s\rangle}{\lVert s\rVert^2},\qquad
SI\text{-}SDR=10\log_{10}
\frac{\lVert\alpha s\rVert^2}{\lVert\hat{s}-\alpha s\rVert^2}
\]

e a melhoria sobre a própria mixagem:

\[
SI\text{-}SDR_i=SI\text{-}SDR(estimativa,referência)-SI\text{-}SDR(mix,referência).
\]

A medida é invariante ao ganho e penaliza interferência e distorção. O script
alinha por amostra zero, sem busca de correlação; discrepâncias de duração acima
de 20 ms falham a validação. O valor médio é a média aritmética do SI-SDRi por
clipe, não um valor único calculado concatenando todos os cantores.

### Separação: KARA2 versus Mel-RoFormer-Karaoke

| Modelo | Stem avaliado | SI-SDR do output (média) | SI-SDRi sobre a mix (média) | Tempo médio/clipe | Pico de RSS |
|---|---|---:|---:|---:|---:|
| `UVR_MDXNET_KARA_2.onnx` | Vocal | 15,34 dB | 15,42 dB | 10,01 s | 2,42 GiB |
| `UVR_MDXNET_KARA_2.onnx` | Instrumental | 15,39 dB | 15,40 dB | 10,01 s | 2,42 GiB |
| `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt` | Vocal | 17,33 dB | 17,40 dB | 39,32 s | 2,38 GiB |
| `mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt` | Instrumental | 17,35 dB | 17,36 dB | 39,32 s | 2,38 GiB |

O RoFormer melhorou o SI-SDRi dos dois stems em quatro dos cinco clipes; em
`tammy_1_01` caiu cerca de 1,15 dB no vocal e 1,16 dB no instrumental. Portanto,
a média positiva não elimina regressões individuais. A diferença média foi
aproximadamente +1,98 dB para vocal e +1,96 dB para instrumental.

O nome “karaoke” identifica o propósito/modelo upstream, não prova separação
lead/backing. O mapeamento oficial lista o checkpoint como modelo karaoke e o
release contém o peso e seu YAML
([mapeamento](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/models.json),
[release](https://github.com/nomadkaraoke/python-audio-separator/releases/tag/model-configs)).
O arquivo local tem 913.096.801 bytes e SHA-256
`1de20d459332fe8869aeb01327a31df0032262706e1365114e852dc271779813`. O
`audio-separator` (versão local 0.30.2) é código MIT, mas o registro de licença
do KRK continua `upstream-review-pending` para os pesos: não inferimos permissão
de redistribuição a partir da licença do wrapper.

### Dois estágios: KARA2 seguido de UVR BVE

O experimento BVE foi executado nos mesmos cinco cantores reservados. O primeiro
estágio é `UVR_MDXNET_KARA_2.onnx`; para a segunda etapa, o ensaio reproduz a
fórmula de entrada `vocals + (1 - 0,9) * instrumental` do helper upstream
`reduce_mix_bv`. A composição final candidata soma o instrumental do primeiro
estágio ao alvo vocal retornado pelo BVE. O UVR GUI usa uma composição desse
tipo para “Instrumental (With Backing Vocals)” quando o stem tem o papel BVE;
este worker direto não executa a configuração `vocal_split_model` nem valida
que seu stem `Vocals` seja semanticamente o stem de backing do GUI. Portanto, o
ensaio reproduz a equação e o roteamento candidato, não a semântica do modelo
nem todo o contexto de execução do UVR GUI. [Helper de redução](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/lib_v5/spec_utils.py#L3387-L3394),
[composição de stems](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py#L2816-L2825)
e [ramo condicional BVE](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py#L2864-L2901).

O checkpoint BVE tem SHA-256
`56165bdfa0dd5df7930ff76652200dc287e1bfef622bba5c812c736dc22067fe`; o
registro local declara o uso conforme a atribuição MIT indicada pelo UVR README,
mas o checkpoint não acompanha uma licença individual. Isso não é autorização
para redistribuição: a revisão das condições upstream continua necessária.

| Configuração | Stem comparado à referência | SI-SDRi médio | Mudança contra KARA2 |
|---|---|---:|---:|
| KARA2 | Vocal separado | 15,422 dB | — |
| KARA2→BVE | Alvo vocal BVE, sem papel confirmado | -95,363 dB | não comparável: o alvo BVE não pretende reter a voz completa anotada |
| KARA2 | Instrumental | 15,404 dB | — |
| KARA2→BVE | Instrumental KARA2 + alvo vocal BVE | 15,408 dB | +0,004 dB |

O instrumental teve resultado praticamente igual ao KARA2 nos cinco clipes; não
há melhora medida de separação para justificar a segunda inferência. O canal de
referência MIR-1K contém uma única categoria “voz”, sem anotações separadas de
lead/backing, então nem essa pequena diferença pode responder se as respostas do
refrão de `MIRROR` seriam preservadas. O alvo BVE apresentou RPA a 50 cents de
0% contra a referência vocal completa em todos os três detectores; isso o torna
inadequado como fonte de notas para **a voz completa nesse corpus**, mas não
mede a precisão de um eventual stem de backing, para o qual não há ground truth.

O controle negativo do instrumental mostra que pitch falso praticamente não
muda. Para RMVPE, as proporções foram:

| Limiar RMVPE | KARA2 instrumental | KARA2→BVE instrumental |
|---:|---:|---:|
| 0,03 | 39,94% | 39,99% |
| 0,20 | 4,91% | 5,28% |
| 0,30 | 2,74% | 3,10% |

Em 0,30, o falso pitch do instrumental final BVE foi ligeiramente maior, não
menor; não se selecionou um limiar nem se alterou o detector de produção. O
KARA2 vocal separado permaneceu em RPA de 83,84% (pYIN), 94,84% (TorchCrepe) e
94,61% (RMVPE a 0,03) contra o contorno anotado. O alvo BVE não pode substituir
esse stem para notas da linha vocal completa.

### Integridade temporal e caso de alvo silencioso

Em `tammy_1_01` e `titon_1_01`, os WAVs BVE terminaram 452 amostras (10,25 ms em
44,1 kHz) antes do stem KARA2. O avaliador ajusta apenas a cauda para o número
de amostras do primeiro estágio, preserva a origem temporal e rejeita diferenças
acima de 20 ms. O número de amostras inseridas ou removidas fica no manifesto;
não há busca de correlação nem deslocamento do áudio.

Em `yifen_1_01`, o `audio-separator` avisou explicitamente que o stem de Vocals
estava silencioso/vazio, escreveu o complementar Instrumental e o worker não
conseguiu renomear um arquivo de vocal inexistente. Para **medição somente**, o
avaliador criou um vocal zero apenas quando os logs continham essa advertência,
o alvo estava ausente e o instrumental complementar estava presente. O estado
de falha do worker original foi preservado no relatório, junto à proveniência da
recuperação. A aplicação e os workers de produção não mudaram esse comportamento.

Este caso reduz a média do alvo BVE, mas não foi removido do holdout: excluir uma
saída silenciosa enviesaria a medição. Ele também demonstra por que o estado da
etapa e a evidência do stem precisam ser registrados separadamente.

O benchmark completo de dois estágios levou 125,82 s em CPU com dois threads; o
tempo acumulado foi 50,22 s no KARA2 e 66,39 s no BVE. O maior RSS observado em
uma etapa serial foi 2.720.927.744 bytes. O `RLIMIT_AS` foi 8 GiB, mas a máquina
tinha 16,44 GB de RAM física e usava swap; isso não é validação em hardware
físico de 8 GB.

## Pitch: métricas e resultado nos stems separados

As referências `.pv` são lidas como MIDI fracionário; zero indica frame não
vozeado. Para cada rótulo a 20 ms, seleciona-se o frame de detector de 10 ms no
tempo de referência (primeiro centro em 20 ms, sem interpolação). Em vocals,
compara-se com os contornos anotados. No instrumental, a referência é toda
não-vozeada e conta-se o detector que produziu uma previsão onde não há alvo
vocal.

\[
RPA_{50c}=\frac{\#\{frames\ vocais\ com\ |1200\log_2(\hat f/f)|\le50\}}
{\#\{frames\ vocais\ de\ referência\}},\qquad
FPR_{instrumental}=\frac{\#\{frames\ marcados\ vozeados\}}{\#\{frames\ sem\ voz\}}.
\]

São cinco gravações com 1.933 frames alinhados, dos quais 1.337 têm pitch vocal
de referência. O RPA mede tolerância de pitch **condicionado ao stem**, não
identidade da cantora nem percepção de karaokê.

| Stem vocal separado | pYIN RPA ±50c | TorchCrepe RPA ±50c | RMVPE RPA ±50c, limiar 0,03 |
|---|---:|---:|---:|
| KARA2 | 83,84% | **94,76%** | 94,61% |
| RoFormer | 84,07% | 93,64% | **95,29%** |

O vencedor depende do modelo de separação: pYIN fica semelhante; TorchCrepe
favorece KARA2; RMVPE favorece RoFormer. O resultado não valida a fusão pYIN +
TorchCrepe usada pelo KRK e não testa ainda RMVPE como detector funcional da
aplicação.

| Controle negativo: instrumental separado | pYIN: falso pitch | TorchCrepe: falso pitch | RMVPE 0,03: falso pitch |
|---|---:|---:|---:|
| KARA2 | 8,95% | 57,79% | 39,94% |
| RoFormer | 9,26% | 60,17% | 41,65% |

Assim, embora o RoFormer melhore a separação por SI-SDRi, isso não se converte
automaticamente em menos pitch instrumental. O controle também mostra que
periodicidade/harmônicos do acompanhamento continuam parecendo notas para os
detectores.

### Sensibilidade do limiar RMVPE

O limiar `thred` é o máximo de saliência usado pelo decodificador upstream. A
varredura abaixo reutiliza o mesmo hidden representation nos mesmos cinco
holdouts; ela é diagnóstica, não é uma seleção independente de threshold.

| Limiar | RPA vocal KARA2 | RPA vocal RoFormer | FPR instrumental KARA2 | FPR instrumental RoFormer |
|---:|---:|---:|---:|---:|
| 0,03 | 94,61% | 95,29% | 39,94% | 41,65% |
| 0,10 | 94,47% | 94,99% | 10,09% | 10,55% |
| 0,20 | 94,32% | 94,84% | 4,91% | 5,07% |
| 0,30 | 93,94% | 94,61% | 2,74% | 1,76% |
| 0,50 | 92,22% | 93,49% | 0,62% | 0,16% |

Em RoFormer, elevar o limiar de 0,03 para 0,30 reduz falso pitch instrumental de
41,65% para 1,76%, enquanto RPA vocal cai de 95,29% para 94,61% e recall de
vozeamento cai de 97,98% para 96,34%. O compromisso é mensurável, mas precisa
ser calibrado em vocal e instrumental de diferentes gêneros; nenhum threshold
foi promovido.

### Classificação experimental por semitom

Para medir a etapa que transforma F0 em rótulo de nota, o avaliador também
quantiza cada frame de 20 ms para o semitom temperado mais próximo. Para
frequência `f`,

\[
m(f)=69+12\log_2(f/440),\qquad n(f)=\lfloor m(f)+0{,}5\rfloor.
\]

Um frame vocal é classificado corretamente quando o inteiro `n(f)` estimado
coincide com o inteiro obtido do contorno fracionário observado do MIR-1K.
Precisão e recall são calculados respectivamente sobre todos os frames que o
detector marcou e sobre os frames vocais de referência; frames sem estimativa
contam como erro de recall. Em stems instrumentais, todo pitch emitido é um
falso candidato. O avaliador agrega contagens antes de calcular as taxas, para
que faixas com quantidades diferentes de frames não recebam peso artificial
igual.

Isso mede **classificação frame a frame de pitch observado quantizado**, não
acurácia de notas de partitura, chart, duração ou fronteira de nota. O `.pv` do
MIR-1K fornece F0 fracionário e não uma referência independente de notas
nominais. Portanto, o resultado é diagnóstico experimental e não valida a
melodia de karaoke do KRK.

| Separador | Detector/limiar | F1 de semitom vocal | Recall vocal | Candidatos falsos no instrumental |
|---|---|---:|---:|---:|
| KARA2 | pYIN | 77,43% | 76,07% | 8,95% |
| RoFormer | pYIN | 75,55% | 75,47% | 9,26% |
| KARA2 | RMVPE 0,03 | 83,90% | 86,91% | 39,94% |
| RoFormer | RMVPE 0,03 | 84,87% | 86,61% | 41,65% |
| KARA2 | RMVPE 0,20 | 85,74% | 86,54% | 4,91% |
| RoFormer | RMVPE 0,20 | 86,19% | 86,39% | 5,07% |
| KARA2 | RMVPE 0,30 | 86,20% | 86,16% | 2,74% |
| RoFormer | RMVPE 0,30 | **86,60%** | 86,31% | **1,76%** |

No limiar fixo 0,30, RoFormer teve F1 de semitom 0,40 ponto percentual maior e
0,98 ponto percentual menos candidatos falsos instrumentais que KARA2; o
recall vocal diferiu em 0,15 ponto. É uma vantagem pequena neste holdout de
cinco cantores, não uma seleção de modelo ou limiar. Os parâmetros não foram
recalibrados neste resultado e nenhum detector mudou no produto. O ensaio levou
68,40 s em CPU/2 threads, pico RSS de 943.532 KiB; o limite virtual era 8 GiB
em um host com 16,44 GB físicos, não um teste de hardware físico de 8 GB.

### Detector em áudio limpo versus mixagem

Também se mediu o pitch diretamente nos canais originais antes de aplicar
separação. A divisão de 14/5 por cantores é mantida. No holdout dos cinco
vocais limpos, TorchCrepe alcançou RPA de 96,19%; RMVPE `0,03` alcançou 98,06%
e `0,20` alcançou 97,76%. Esse desempenho não sobrevive integralmente ao mix:
em mono-mix, no mesmo holdout, RMVPE `0,03` teve RPA 93,72% e falso-alarme de
vozeamento de 31,21% em regiões anotadas sem voz; em `0,20`, RPA caiu a 88,18%
com falso-alarme 5,03%. Isso confirma que pontuar o canal vocal limpo sozinho
superestima a robustez necessária a uma música mixada/separada.

## Comparação auditiva pendente em Ado - MIRROR

O RoFormer foi executado na gravação exata do corpus local e produz oito
recortes no relatório abaixo. O conjunto mantém cada saída original e o novo
candidato, ambos em bruto e pareados por ganho RMS, nos mesmos tempos pedidos:

| Intervalos | Objetivo |
|---|---|
| 0:11–0:14; 0:46–0:50 | preservar as respostas vocais do refrão |
| 0:27–0:31; 1:03–1:06 | reduzir vazamento da voz principal |

O teste do MIR-1K não responde se a nova prévia cumpre esses dois objetivos em
`MIRROR`. É necessária a escuta humana do
[comparativo A/D](../../.local/listening/mirror-4fe3859d/index.html); o estado
do relatório continua `exploratory-human-comparison-pending`. O RoFormer não foi
somado a um stem BVE ou chamado de lead/backing. A faixa cadastrada e o stem
instrumental atual permanecem intactos.

No trecho contínuo de 72 segundos, a execução RoFormer levou 231,02 s em CPU,
dois threads, com pico RSS observado de 2,36 GiB. O comando herdou
`RLIMIT_AS=8 GiB`; o host tinha 16,44 GB de RAM e cerca de 7,2 GiB de swap
ocupada durante o job. Esse ensaio **não comprova** funcionamento em máquina
física de 8 GB.

## Artefatos locais e reprodução

Todos os relatórios e modelos permanecem em `.local/` e `experiments/stage-1/models/`
(ignorados pelo Git). Relatórios de benchmark têm hashes das fontes, referências,
modelos e stems.

- Separação MIR-1K, cinco cantores: `.local/validation/mir1k-separation-evaluation-5-padded/comparison.json`.
- Cadeia BVE de dois estágios, cinco cantores: `.local/validation/mir1k-kara2-bve-evaluation-5-final/comparison.json`.
- Pitch nos stems separados: `.local/validation/mir1k-separated-pitch-evaluation-5.json`.
- Pitch KARA2 vs. KARA2→BVE (pYIN, TorchCrepe e RMVPE): `.local/validation/mir1k-kara2-bve-pitch-evaluation-5.json`.
- Classificação frame a frame por semitom (pYIN/RMVPE; KARA2/RoFormer): `.local/validation/mir1k-note-class-evaluation-5.json`.
- Sweep RMVPE no mesmo conjunto de stems: `.local/validation/mir1k-separated-pitch-rmvpe-sweep-5.json`.
- pYIN/RMVPE calibração (14 cantores) e avaliação (5): `.local/validation/mir1k-pitch-calibration-14.json` e `.local/validation/mir1k-pitch-evaluation-5.json`.
- Escuta A/D MIRROR: `.local/listening/mirror-4fe3859d/index.html`; manifestos com hashes em `comparison.json`.

Com os modelos locais instalados, os comandos principais são:

```bash
prlimit --as=8589934592 -- \
  experiments/stage-1/.venv-separation/bin/python scripts/evaluate_mir1k_separation.py \
  --out .local/validation/novo-separation-evaluation \
  --models UVR_MDXNET_KARA_2.onnx,mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt \
  --split evaluation --threads 2

prlimit --as=8589934592 -- \
  experiments/stage-1/.venv-separation/bin/python scripts/evaluate_mir1k_bve_pipeline.py \
  --out .local/validation/novo-kara2-bve-evaluation \
  --split evaluation --threads 2 --bve-reduction-rate 0.9

prlimit --as=8589934592 -- \
  experiments/stage-1/.venv-melody/bin/python scripts/evaluate_mir1k_separated_pitch.py \
  --separation-report .local/validation/novo-kara2-bve-evaluation/comparison.json \
  --out .local/validation/novo-kara2-bve-pitch.json \
  --detectors pyin,torchcrepe,rmvpe --rmvpe-thresholds 0.03,0.20,0.30 --threads 2

prlimit --as=8589934592 -- \
  experiments/stage-1/.venv-melody/bin/python scripts/evaluate_mir1k_separated_pitch.py \
  --separation-report .local/validation/novo-separation-evaluation/comparison.json \
  --out .local/validation/novo-pitch-evaluation.json \
  --detectors pyin,torchcrepe,rmvpe --rmvpe-thresholds 0.03 --threads 2

prlimit --as=8589934592 -- \
  experiments/stage-1/.venv-melody/bin/python scripts/evaluate_mir1k_separated_pitch.py \
  --separation-report .local/validation/novo-separation-evaluation/comparison.json \
  --out .local/validation/novo-rmvpe-sweep.json \
  --detectors rmvpe --rmvpe-thresholds 0.03,0.05,0.10,0.20,0.30,0.50 --threads 2

prlimit --as=8589934592 -- \
  experiments/stage-1/.venv-melody/bin/python scripts/evaluate_mir1k_separated_pitch.py \
  --separation-report .local/validation/mir1k-separation-evaluation-5-padded/comparison.json \
  --out .local/validation/mir1k-note-class-evaluation-5.json \
  --detectors pyin,rmvpe --rmvpe-thresholds 0.03,0.20,0.30 --threads 2
```

O wrapper `prlimit` limita espaço virtual por processo, não RSS físico agregado.
As execuções existentes tiveram picos RSS por processo menores que 2,5 GiB,
mas a máquina local tinha 16,44 GB físicos e swap usada. Homologação em Windows
e Linux com RAM física de 8 GB continua pendente.

## Implementação e fontes

Os avaliadores são experimentais e ficam fora do fluxo de preparação:

- `scripts/evaluate_mir1k_pitch.py` — leitura dos `.pv`, 14/5 por cantor, pYIN/RMVPE/TorchCrepe e sweep de limiar;
- `scripts/evaluate_mir1k_separation.py` — mix sintética com hashes, padding MDXC, SI-SDRi e execução pelo supervisor serial do laboratório;
- `scripts/evaluate_mir1k_bve_pipeline.py` — cadeia KARA2→BVE, pré-condicionamento UVR, composição candidata, reconciliação explícita de cauda e recuperação auditável de alvo BVE silencioso;
- `scripts/evaluate_mir1k_separated_pitch.py` — avaliação hash-bound de F0, classificação frame a frame por semitom e controle negativo instrumental;
- testes em `scripts/tests/test_mir1k_*evaluation.py` e `scripts/tests/test_mir1k_bve_pipeline.py`.

O RMVPE usado é a arquitetura open source descrita no
[paper](https://arxiv.org/abs/2306.15412), carregada do wrapper RVC em revisão
fixada e com `torch.load(weights_only=True)`; isso não transforma o checkpoint
em parte do produto. Os arquivos locais são verificados por SHA-256 antes de
inferência.

| Artefato | SHA-256 |
|---|---|
| Código pYIN/RMVPE/MIR-1K | `e08ba5badaea317237797d0336264fd2f7ae905e9de9ed03711cbb44f0630d42` |
| Código benchmark de separação | `7f49428cc21e097c3ed29fafeec17406519947dac33f46dc8a417db04c921dde` |
| Código benchmark KARA2→BVE | `141ed9dbe4caca8ae636998fd2735d7b5035d4eb06f2f20588f5daf9af8bc4ca` |
| Código pitch sobre stems separados | `7475553f32ba2d98c1e81235d80bead1bc7f58552270cb54f8b5cc638560f7f7` |
| Pesos KARA2 | `bf32e15105a09c0f7dddd2b67346146334d6f3ecb399ed7638eba2ab07cbf5f4` |
| Pesos BVE | `56165bdfa0dd5df7930ff76652200dc287e1bfef622bba5c812c736dc22067fe` |
| Pesos RoFormer Karaoke | `1de20d459332fe8869aeb01327a31df0032262706e1365114e852dc271779813` |
| Pesos RMVPE | `6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193` |

## Portões antes de qualquer promoção

1. Revisão humana do A/D em `MIRROR`, confirmando preservação das respostas e redução do vazamento; RMS não substitui essa escuta.
2. Calibração de separação e pitch em mais gêneros, com partição por artista/gravação e limites definidos antes do conjunto final.
3. Referência independente para o vocal lead real de `MIRROR`; o MIR-1K não oferece referência dessa gravação.
4. Análise dos falsos pitches do instrumental, ajustando vozeamento e modelo sem perder notas sustentadas/vibrato do vocal.
5. Ensaios físicos nativos Windows/Linux em 8 GB, incluindo concorrência e swap, não apenas `RLIMIT_AS` no host maior.
6. Revisão da licença dos pesos antes de distribuição.

Até esses portões passarem, RoFormer e RMVPE continuam **candidatos experimentais**; o resultado aprovado anterior permanece preservado.
