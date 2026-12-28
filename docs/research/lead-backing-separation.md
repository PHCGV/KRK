# Pesquisa: separação de voz principal e backing vocals

**Data:** 2026-10-09  
**Estado:** BVE v1 executado sem o contexto `vocal_split_model` do UVR GUI e também medido como cadeia de dois estágios contra referências MIR-1K; RoFormer Karaoke avaliado contra referência conhecida e comparado auditivamente em MIRROR. A escuta humana continua pendente; nenhum modelo novo foi promovido.

## Pergunta

O problema observado em `Ado - MIRROR` não é somente separar “vocais” de
“instrumental”: o resultado deve remover a voz principal do karaokê, preservando
respostas vocais de apoio importantes. O segundo estágio anterior aplicou um
modelo karaoke genérico ao stem vocal; o usuário não percebeu melhoria de
vazamento. Esta pesquisa procura um modelo cujo objetivo declarado seja
especificamente extrair backing vocals.

## Resultado principal

O candidato do primeiro teste é o modelo VR **`UVR-BVE-4B_SN-44100-1.pth`**,
incluído no catálogo oficial do UVR. A metadata VR upstream associa o
checkpoint ao MD5 `944950a9c5963a5eb70b445d67b7068a` e o marca
`is_bv_model=true`, `is_bv_model_rebalanced=0.9`. O arquivo `-2.pth` é uma
variante distinta indicada no mapa de `python-audio-separator`; não presumimos
equivalência nem a testamos aqui.
[Catálogo UVR](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/gui_data/model_manual_download.json),
[metadata VR upstream](https://raw.githubusercontent.com/TRvlvr/application_data/main/vr_model_data/model_data_new.json),
[mapeamento BVE v2](https://github.com/nomadkaraoke/python-audio-separator/blob/main/docs/deton24-model-mapping-and-ensemble-guide.md#L291-L320).

Isso é conceitualmente diferente de `UVR_MDXNET_KARA_2.onnx` e
`mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt`, que o KRK usou para
obter instrumentais sem vocal. Os dois modelos existentes não foram
homologados como separadores de lead e backing entre si; empilhar um segundo
modelo karaoke não estabelece esse comportamento. O candidato D anterior e a
avaliação pendente do usuário estão descritos em
[`MIRROR-VOCAL-PITCH-EXPERIMENT.md`](../../experiments/stage-1/MIRROR-VOCAL-PITCH-EXPERIMENT.md);
os modelos configurados aparecem em
[`config.runtime.json`](../../experiments/stage-1/config.runtime.json).

Na versão instalada no KRK, a metadata upstream nomeia o alvo primário como
`Vocals`; o worker o salva como `vocals.wav` e o complemento como
`instrumental.wav`. Isso **não** autoriza chamar as saídas de backing e lead.
O código do UVR GUI contém um rebalance BVE condicional: quando o modelo está no
contexto `vocal_split_model`, a saída identificada como backing é ajustada
subtraindo o vocal mestre para formar uma candidata a lead. Já a rotina genérica
`process_vocal_split_chain` exclui explicitamente modelos marcados
`is_bv_model`. A chamada direta do `python-audio-separator` utilizada aqui não
executa esse rebalance condicional. Portanto, o alvo e seu complemento são
registrados somente como **alvo vocal não classificado** e **residual não
classificado**. A metadata BVE descreve a finalidade do checkpoint, não os
papéis efetivos dos stems produzidos por este passe nem a qualidade em MIRROR.
[Implementação do rebalance BVE e rotina genérica de vocal split no UVR GUI](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py),
[metadata oficial de modelos VR](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/models/VR_Models/model_data/model_data.json),
[caminho comum do audio-separator](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/separator/common_separator.py).

## Variante F: entrada condicionada pela redução de instrumental

A função oficial [`reduce_mix_bv`](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/lib_v5/spec_utils.py)
forma a entrada do modelo como `vocals + (1 - reduction_rate) * instrumental`;
com o valor padrão `reduction_rate=0.9`, isso equivale a vocal + 10% do
instrumental. O KRK agora oferece essa receita como experimento F
(`--bve-input-mode uvr-reduced-mixture`). O relatório registra a fórmula, taxa,
hash da entrada e hash do stem resultante.

F reproduz **somente a preparação da entrada**, não o rebalance BVE de saída
condicional do UVR GUI. Portanto, F não recebe os nomes backing/lead. A
comparação F vs. E mantém o mesmo checkpoint, faixa, stem inicial e composição
de prévia; a mudança isolada é a presença de 10% do instrumental na entrada BVE.
Esta é uma inferência experimental sobre a diferença que queremos isolar, não
uma garantia de equivalência com todas as configurações do UVR GUI.

### Resultado F em MIRROR

Executado em 2026-10-09 com o mesmo primeiro estágio KARA2, a mesma faixa e os
mesmos quatro intervalos. A única mudança em relação ao passe direto E foi a
entrada do BVE; a prévia final soma o alvo vocal BVE não classificado ao
instrumental do primeiro estágio. O relatório de escuta é
[`mirror-11c7747c/index.html`](../../.local/listening/mirror-11c7747c/index.html)
e contém versões brutas e pareadas por RMS.

| Medida de pitch (só comportamento interno) | Vocal do estágio 1 | Residual F não classificado |
| --- | ---: | ---: |
| Frames elegíveis | 44/1.550 (2,84%) | 15/1.550 (0,97%) |
| Eventos elegíveis | 1 | 0 |
| Frames ambíguos | 69,74% | 73,68% |
| Discordância entre detectores comparáveis | 26,03% | 20,47% |

A discordância caiu, mas a cobertura elegível também caiu e o residual não
produziu evento elegível. Sem chart independente, hashes de referência e revisão
da gravação exata, isso não mede acurácia nem confirma qual voz foi seguida. O
resultado não sustenta usar o residual F como entrada de notas.

| Etapa | Tempo | Pico RSS do processo |
| --- | ---: | ---: |
| KARA2 no recorte de 72 s | 45,80 s | 2,37 GiB |
| BVE com vocal + 10% instrumental | 88,07 s | 2,11 GiB |
| Pitch no vocal de estágio 1 | 57,09 s | 1,84 GiB |
| Pitch no residual F | 56,48 s | 1,80 GiB |

O host tinha 16,44 GB de RAM física e o pico de swap observado no processo F
foi cerca de 5,50 GiB; portanto, o limite `RLIMIT_AS=8 GiB` da execução não
substitui teste físico de 8 GB. A escuta A/F pelo mantenedor ainda é necessária
para avaliar se F preserva 0:11–0:14 e 0:46–0:50 sem manter o vazamento em
0:27–0:31 e 1:03–1:06. O áudio segue experimental e não foi promovido.

O JSON detalhado, hashes, parâmetros e métricas de pitch estão em
[`comparison.json`](../../.local/listening/mirror-11c7747c/comparison.json) e
[`pitch-source-comparison.json`](../../.local/listening/mirror-11c7747c/pitch-source-comparison-8c5e9cb8/pitch-source-comparison.json).

Com o modelo BVE já instalado no diretório de modelos, os comandos reproduzíveis
para gerar novos identificadores de relatório são:

```bash
prlimit --as=8589934592 -- python3 scripts/compare_separation.py \
  --source 'musicas para teste/Ado - MIRROR.mp3' \
  --baseline '.local/data/attempts/e71d24e9-ba0f-4107-917d-7f7cce42e3f3/instrumental.wav' \
  --backing-vocal-model UVR-BVE-4B_SN-44100-1.pth \
  --bve-input-mode uvr-reduced-mixture

prlimit --as=8589934592 -- python3 scripts/compare_pitch_sources.py \
  --comparison .local/listening/<novo-id>/comparison.json
```

`<novo-id>` é o diretório `mirror-*` impresso pelo primeiro comando. O segundo
mede apenas cobertura e comportamento interno; não gera acurácia sem referência
independente.

## Experimento executado

O candidato foi executado na CLI para testar esta hipótese:

1. Rodar o baseline `UVR_MDXNET_KARA_2.onnx` na mixagem e guardar seu stem
   instrumental e seu stem vocal.
2. Rodar o BVE v1 diretamente pelo `audio-separator` somente no stem vocal e
   guardar o alvo e o residual com hashes distintos; esse passe não aplica o
   rebalance BVE condicional do UVR GUI.
3. Somar o instrumental do estágio 1 ao alvo vocal não classificado do BVE, sem
   adicionar o residual; manter este último como candidato separado para
   diagnóstico de pitch/revisão, nunca como lead confirmado.
4. Produzir prévias brutas e pareadas por RMS para as mesmas quatro janelas:
   0:11–0:14 e 0:46–0:50 (preservar respostas); 0:27–0:31 e 1:03–1:06 (reduzir
   vazamento de lead).
5. Medir tempo, pico de RSS, hashes, formato, duração e clipping. As inferências
   foram feitas uma por vez, em CPU.
6. Avaliar a melodia no stem de lead candidato somente contra referência
   independente ligada ao hash exato da gravação. Sem essa referência, reportar
   apenas cobertura/discordância algorítmica e manter as notas experimentais.

A soma acima é uma hipótese de roteamento, não uma garantia de papel vocal: o
passe pode remover partes da cantora, manter lead no alvo, ou tratar uma resposta
sobreposta de modo diferente. O nível de ganho do alvo vocal também precisará de
revisão auditiva; RMS igual não é medida de fidelidade ou vazamento.

## CPU, memória e tempo

O mantenedor classifica o BVE como VR, e o `python-audio-separator` expõe
seleção de dispositivo torch no mecanismo geral, incluindo o caminho CPU.
[Configuração de dispositivo no separador comum](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/separator/common_separator.py#L1498-L1514).
O ensaio local confirmou que as etapas terminaram em CPU, sob limite de espaço
de endereçamento virtual por processo de 8 GiB. Isso é evidência de que esta
execução específica completou sob esse limite; não é validação de RAM física de
8 GB, cgroup ou pressão agregada do sistema. O host tinha 16.444.010.496 bytes
de RAM e já apresentava cerca de 6,1 GiB de swap em uso; durante os jobs, o pico
observado de swap ficou entre 6,10 e 6,24 GiB. Logo, o alvo de hardware de 8 GB
continua **pendente** e não se deve extrapolar esse ensaio para ele.

## Licença e proveniência dos pesos

O README oficial do UVR diz que os modelos do pacote foram treinados pelos
desenvolvedores centrais (exceto Demucs v3/v4 de quatro stems) e orienta
desenvolvedores terceiros a cumprir a licença MIT com crédito ao UVR e seus
desenvolvedores. O BVE v1 consta no catálogo oficial. O KRK registra essa
condição e inclui atribuição no manifesto; como não há licença individual no
checkpoint, isso não é uma afirmação de que o peso possa ser redistribuído ou
usado comercialmente fora da declaração upstream.
[README/licença UVR](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/README.md#license),
[catálogo oficial BVE](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/gui_data/model_manual_download.json),
[repositório de pesos](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models).

O setup reproduz o identificador UVR usado pelo separador: MD5 dos últimos
`10000 * 1024` bytes (o arquivo BVE validou como
`944950a9c5963a5eb70b445d67b7068a`) e registra também SHA-256 do arquivo inteiro.
O peso instalado tem 223.650.277 bytes e SHA-256
`56165bdfa0dd5df7930ff76652200dc287e1bfef622bba5c812c736dc22067fe`. A primeira
passagem do validador usou MD5 integral, rejeitou corretamente pela política
implementada, mas incorretamente para o formato UVR; a recuperação validada do
arquivo staging evitou baixar de novo. [Implementação upstream do identificador
UVR](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/separator/separator.py#L315-L340).

O fluxo foi executado em CPU com `RLIMIT_AS=8 GiB`; o host reportava 16,44 GB de
RAM total, portanto isso **não** é validação física de máquina com 8 GB.
KARA2 levou 43,39 s (pico RSS observado 2,38 GiB) e BVE levou 90,35 s (2,08
GiB). Foram geradas prévias brutas e pareadas por RMS para as quatro janelas,
comparando o instrumental atual ao composto BVE. RMS pareado é somente auxílio
de escuta, não um indicador de qualidade ou vazamento. A revisão auditiva ainda
está pendente. Relatório e players locais:
[`comparison.json`](../../.local/listening/mirror-e3dc5500/comparison.json) e
[`index.html`](../../.local/listening/mirror-e3dc5500/index.html).

Na comparação de pitch, o residual não classificado do passe BVE teve 42/1.550 frames elegíveis (2,71%),
1 evento elegível, 69,81% de frames ambíguos e discordância entre detectores de
20,14% nos frames comparáveis. O vocal original teve 42/1.550 elegíveis e
discordância de 26,46%. O residual do segundo KARA2 usado em comparação anterior
teve 138/1.550 frames elegíveis (8,90%). A queda de discordância no BVE é apenas
um sinal interno, sem ground truth; a cobertura do BVE não melhorou e a referência
independente continua ausente. O relatório está em
[`pitch-source-comparison.json`](../../.local/listening/mirror-e3dc5500/pitch-source-comparison-aa58c2d4/pitch-source-comparison.json).

## Critério de decisão

O BVE foi escolhido como hipótese porque sua categoria documentada menciona
backing vocals; a execução direta pelo adaptador não reproduz, porém, o
rebalance condicional do UVR GUI e não separa semanticamente os papéis. A execução
técnica está concluída, mas ainda não há evidência auditiva de que melhore a
música alvo. A cobertura elegível de pitch
não melhorou em relação ao vocal de estágio 1 e ficou abaixo do residual KARA2 de
um ensaio anterior. Como os números de pitch não têm ground truth, não provam
regressão de acurácia; ainda assim, não oferecem motivo para promover o BVE como
avanço na classificação de notas.

Uma execução só será considerada promissora se, em comparação pareada:

- preservar as respostas vocais nos dois trechos de refrão;
- reduzir o vazamento da voz principal nos outros dois trechos;
- não criar artefatos audíveis relevantes nem alterar a duração/alinhamento;
- manter consumo e duração compatíveis com CPU/8 GB;
- melhorar a classificação melódica somente quando comparada com notas de
  referência independentes.

Mesmo passando na inspeção técnica, continuará experimental até revisão
auditiva humana e validação independente. As saídas locais foram geradas e estão
no relatório citado; nenhuma foi aprovada ou promovida para uso pela aplicação.

## Candidato adicional: Mel-RoFormer-Karaoke-Aufr33/Viperx

Em 09/10/2026, o checkpoint
`mel_band_roformer_karaoke_aufr33_viperx_sdr_10.1956.ckpt` foi comparado com o
KARA2 em cinco cantores de avaliação MIR-1K, com canais isolados como referência.
O SI-SDRi médio subiu de 15,42 para 17,40 dB no vocal e de 15,40 para 17,36 dB
no instrumental; houve regressão individual em um dos cinco cantores. Isso
sustenta investigar o candidato, não promovê-lo para músicas comerciais nem
classificá-lo como separador lead/backing.

Também foi gerada uma comparação A/D de `Ado - MIRROR` nos quatro intervalos
definidos pelo usuário. A avaliação com referência e a escuta são evidências
separadas: o SI-SDR do MIR-1K não comprova que as respostas de 0:11–0:14 e
0:46–0:50 permaneçam nem que o vazamento em 0:27–0:31 e 1:03–1:06 diminua.
A revisão auditiva do [relatório A/D](../../.local/listening/mirror-4fe3859d/index.html)
continua pendente. O modelo configurado e os artefatos do catálogo não foram
alterados.

Metodologia, métricas de pitch nos stems, controle negativo do instrumental,
limites de memória e hashes estão em
[`mir1k-separation-pitch-benchmark.md`](mir1k-separation-pitch-benchmark.md).
O checkpoint RoFormer tem SHA-256
`1de20d459332fe8869aeb01327a31df0032262706e1365114e852dc271779813`; a licença
do peso permanece `upstream-review-pending`, mesmo que o wrapper
`audio-separator` declare MIT.

## Avaliação quantitativa da cadeia KARA2→BVE

Em 09/10/2026, o pipeline de dois estágios foi avaliado contra os canais e os
contornos de pitch do mesmo holdout de cinco cantores MIR-1K. A segunda etapa
recebe `vocal + 10% do instrumental`, conforme `reduce_mix_bv` no UVR upstream;
o instrumental candidato soma o primeiro instrumental ao alvo vocal BVE. O
roteamento de waveform segue o candidato “Instrumental (With Backing Vocals)”
do GUI, mas o passe direto do worker não cria o contexto `vocal_split_model`
que dá semântica a esses nomes no GUI. Logo, registramos somente `alvo vocal
BVE`, não backing vocal confirmado.

O SI-SDRi instrumental foi 15,404 dB com KARA2 e 15,408 dB com KARA2→BVE, uma
diferença média de apenas +0,004 dB. O controle instrumental de pitch tampouco
melhorou: falso pitch RMVPE foi 39,94%→39,99% no limiar 0,03 e 2,74%→3,10% em
0,30. O alvo BVE teve RPA 0% contra a referência da voz completa, mas MIR-1K
não contém referência separada de backing vocal; portanto, isso impede usar esse
alvo para notas da voz completa e não é avaliação de acurácia de backing.

No clipe `yifen_1_01`, o separador declarou o alvo BVE silencioso e não escreveu
o arquivo, embora tenha produzido o stem complementar. Só o avaliador de
pesquisa converte esse caso em WAV zero, condicionado à mensagem explícita e à
existência do complemento. Em `tammy_1_01` e `titon_1_01`, os resultados BVE
perderam 452 amostras (10,25 ms); a avaliação preencheu apenas a cauda até o
comprimento KARA2 e guardou a contagem exata. Mudanças maiores que 20 ms falham.

A execução total levou 125,82 s em CPU/2 threads, com pico RSS por etapa serial
de 2.720.927.744 bytes. O limite virtual era 8 GiB, mas a máquina tinha 16,44 GB
físicos e usou swap; o alvo físico de 8 GB não foi homologado. Relatório, hashes,
medições por faixa, licenças, tempos e comandos reproduzíveis estão no
[benchmark MIR-1K](mir1k-separation-pitch-benchmark.md) e em
`.local/validation/mir1k-kara2-bve-evaluation-5-final/comparison.json` e
`.local/validation/mir1k-kara2-bve-pitch-evaluation-5.json`.

Este ensaio não apresenta avanço quantitativo no instrumental nem na extração
de notas. Ele não resolve a escuta de A/F em `MIRROR`; a revisão auditiva das
quatro regiões segue necessária e não foi substituída por métricas do MIR-1K.
Nenhum worker, modelo de produção, contrato público ou publicação aprovada foi
alterado.
