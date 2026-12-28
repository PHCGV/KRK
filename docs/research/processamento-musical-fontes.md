# Fontes oficiais dos sistemas usados no processamento musical do KRK

Data da pesquisa: 11/09/2026.

## Objetivo e critério de evidência

Este levantamento reúne fontes primárias para as tecnologias que aparecem no
pipeline do KRK. Foram aceitos como evidência:

- documentação mantida pelo próprio projeto;
- código-fonte e notas de versão do repositório oficial;
- documentação do provedor da API;
- artigo original do algoritmo, quando a documentação oficial o referencia.

Blogs, tutoriais de terceiros e resultados de busca não foram usados como
fundamento. Links para GitHub abaixo apontam para o repositório do mantenedor da
tecnologia, não para um fork. Nenhuma letra protegida é reproduzida.

Este arquivo não substitui a leitura do código do KRK. Sua função é delimitar
com precisão o que cada dependência oferece e o que continua sendo decisão,
validação ou responsabilidade do KRK.

## Versões observadas no repositório

| Componente | Versão ou seleção local | Evidência no KRK |
| --- | --- | --- |
| Configuração de laboratório | `candidate-1`, offline, 2 threads | `experiments/stage-1/config.runtime.json` |
| `audio-separator` | `0.30.2` | `experiments/stage-1/requirements/separation.lock` |
| ONNX Runtime da separação | `1.22.1` | `experiments/stage-1/requirements/separation.lock` |
| Modelo de separação | `UVR_MDXNET_KARA_2.onnx` | `experiments/stage-1/config.runtime.json` |
| `faster-whisper` | `1.2.0`; o ambiente de alinhamento fixa `1.2.1` | `experiments/stage-1/requirements/transcription.lock` e `experiments/stage-1/requirements/alignment.lock` |
| Modelo ASR | `faster-whisper-small`, formato CTranslate2 | `experiments/stage-1/config.runtime.json` |
| `lyric-align` | o código declara `0.3.0`, sem lock de pacote encontrado | `workers/timeline.py` |
| `SudachiPy` | `0.6.10` | `experiments/stage-1/requirements/reading.txt` |
| `SudachiDict-core` | `20250515` | `experiments/stage-1/requirements/reading.txt` |
| `librosa` | `0.11.0` | `experiments/stage-1/requirements/melody.lock` |
| `torchcrepe` | `0.0.24` | `experiments/stage-1/requirements/melody.lock` |
| `yt-dlp` | `2026.8.19` | `workers/requirements-acquisition.lock` |
| `yt-dlp-ejs` | `0.8.0` | `workers/requirements-acquisition.lock` |

As versões de Drogon, SQLite e FFmpeg dependem do build/ambiente e devem ser
registradas pelo relatório de runtime. A mera presença de uma versão no lock não
prova que um artefato foi produzido com ela; o manifesto da tentativa continua
sendo a evidência por execução.

## 1. Drogon

### O que a fonte oficial estabelece

O [repositório oficial do Drogon](https://github.com/drogonframework/drogon)
define o projeto como um framework HTTP baseado em C++17/20. Entre os recursos
documentados estão I/O de rede não bloqueante, modo assíncrono, roteamento,
uploads/downloads, JSON, WebSocket e acesso a SQLite por pool de threads.

A [explicação oficial do modelo de threads](https://github.com/drogonframework/drogon/wiki/ENG-FAQ-1-Understanding-drogon-threading-model)
descreve loops de eventos por thread. Cada loop executa tarefas em ordem e uma
tarefa longa ou I/O bloqueante atrasa as seguintes. A documentação recomenda
não executar trabalho bloqueante ou computacional pesado no event loop.

A [documentação oficial de corrotinas](https://github.com/drogonframework/drogon/wiki/ENG-17-Coroutines)
explica que as APIs `*Coro` suspendem o fluxo enquanto o framework reutiliza a
thread; isso simplifica o controle assíncrono, mas não elimina sozinho bloqueios,
uso incorreto de threads ou problemas de vida útil.

### Como isso informa o documento do KRK

- Drogon fornece a camada HTTP e seus mecanismos de concorrência.
- Processar separação, ASR ou melodia no próprio event loop seria contrário ao
  modelo operacional documentado; a supervisão de workers externos é uma
  arquitetura do KRK.
- `setThreadNum`, limites de corpo, bind em localhost, filas, estados e o lock
  global não são garantias automáticas do framework: são configurações e
  políticas implementadas pela aplicação.
- Drogon aceitar multipart ou servir downloads não valida extensão, conteúdo,
  integridade, espaço livre ou direitos sobre a mídia. Essas verificações
  pertencem ao KRK.

## 2. SQLite: WAL e transações

### O que a fonte oficial estabelece

A documentação [Write-Ahead Logging](https://sqlite.org/wal.html) explica que,
em modo WAL, o arquivo principal permanece inalterado durante a transação e as
mudanças são anexadas ao arquivo `-wal`. O commit ocorre quando um registro de
commit é anexado. Um *checkpoint* posteriormente transfere páginas confirmadas
de volta ao banco principal.

WAL permite leitores simultâneos com um escritor: leitores fixam um *end mark*
e observam um snapshot consistente, mas existe somente um escritor por vez.
WAL exige que os processos estejam no mesmo host porque o índice compartilhado
usa memória compartilhada; não é apropriado assumir seu funcionamento em um
filesystem de rede. O modo é ativado por `PRAGMA journal_mode=WAL` e persiste no
arquivo do banco. Os arquivos `-wal` e `-shm` fazem parte do estado operacional
e não devem ser descartados ou separados do banco aberto.

A documentação de [transações SQLite](https://sqlite.org/lang_transaction.html)
estabelece que toda leitura/escrita ocorre dentro de transação, implícita ou
explícita. `BEGIN ... COMMIT` não aninha; para aninhamento usam-se savepoints.
Várias transações de leitura podem coexistir, mas só uma transação de escrita.

`BEGIN IMMEDIATE`, usado pelo KRK, inicia imediatamente a transação de escrita;
se outro escritor já estiver ativo, a abertura pode retornar `SQLITE_BUSY`. A
conexão do KRK configura `sqlite3_busy_timeout(..., 3000)`, que é uma decisão
local de espera, não uma propriedade universal de WAL.

O guia [Atomic Commit in SQLite](https://sqlite.org/atomiccommit.html) detalha as
hipóteses de armazenamento e sincronização que sustentam atomicidade. O nível
de durabilidade também depende de `PRAGMA synchronous`, do VFS, do sistema de
arquivos e do hardware; ativar WAL isoladamente não autoriza prometer imunidade
a toda falha física.

### Ressalva de versão em 2026

A própria página de WAL registra um bug raro de reset concorrente corrigido no
SQLite 3.51.3 e em backports indicados pelo projeto. Como a versão de SQLite não
é fixada neste repositório, o diagnóstico deve registrar `sqlite3_libversion()`
e comparar com as correções oficiais, sem inferir exposição apenas pelo ano do
sistema operacional.

### Biblioteca versus política do KRK

- WAL e a transação tornam atômicas as escritas abrangidas no mesmo banco; não
  tornam atômica, por si só, a combinação banco + filesystem.
- O rename de uma tentativa `.partial`, a ordem entre manifesto/artefatos/banco,
  a recuperação de tentativas interrompidas e a preservação de publicações
  anteriores são protocolos do KRK.
- `foreign_keys=ON`, o timeout de 3 segundos, schemas JSON e eventos persistidos
  também são escolhas locais.
- Backup de um banco em WAL deve respeitar as instruções do SQLite; copiar
  somente `catalog.sqlite` enquanto conexões estão abertas pode omitir commits.

## 3. FFmpeg e ffprobe

### Inspeção

A documentação oficial do [ffprobe](https://ffmpeg.org/ffprobe.html) define:

- `-show_format`: informações do contêiner;
- `-show_streams`: uma seção para cada stream de mídia;
- `-select_streams`: restringe as seções relacionadas aos streams;
- `-show_entries`: escolhe campos da saída;
- `-of json`: serializa em JSON.

Esses recursos sustentam a leitura de codec, canais, sample rate, duração e
tags. Eles não garantem que o arquivo inteiro possa ser decodificado: sondar o
cabeçalho e decodificar todos os pacotes são operações diferentes.

### Decodificação e normalização

A documentação oficial do [ffmpeg](https://ffmpeg.org/ffmpeg.html) estabelece
que `-map` controla explicitamente a seleção de streams, `-vn` exclui vídeo,
`-ac` define a quantidade de canais, `-ar` a taxa de amostragem e `-codec:a` o
codec de áudio. A opção global `-xerror` faz o processo parar e sair em erro
quando encontra erro de processamento.

Sem `-map`, a seleção automática de áudio documentada pelo FFmpeg escolhe o
stream com mais canais e usa o menor índice somente para desempate. Portanto,
“primeiro stream de áudio” deve ser obtido explicitamente com o specifier usado
pelo KRK (`-map 0:a:0`), não inferido do comportamento automático.

O KRK usa essas primitivas para selecionar `0:a:0`, fazer uma decodificação
integral para o muxer `null` e produzir PCM WAV `pcm_s16le`. A escolha do
primeiro stream, 44,1 kHz, dois canais, PCM de 16 bits, proibição de overwrite e
tolerância de 150 ms são políticas do KRK, não defaults ou garantias do FFmpeg.

### Limites de inferência

- Um exit code zero confirma que aquela invocação terminou segundo o build e
  opções usados; não prova autenticidade, qualidade perceptual ou identidade da
  gravação.
- Duração do contêiner e duração observada no stream podem divergir. A regra de
  escolha e a tolerância devem ser documentadas como validação local.
- O comportamento e os codecs disponíveis dependem do build. Registrar saída de
  `ffmpeg -version`/`ffprobe -version` na assinatura de runtime torna a execução
  auditável.

## 4. audio-separator, UVR MDX-Net e ONNX Runtime CPU

### audio-separator e arquitetura MDX

O [repositório oficial do audio-separator](https://github.com/nomadkaraoke/python-audio-separator)
documenta uma API/CLI de separação em stems que executa modelos pré-treinados,
principalmente oriundos do Ultimate Vocal Remover (UVR). Para a arquitetura MDX,
os defaults documentados são:

```text
hop_length = 1024
segment_size = 256
overlap = 0.25
batch_size = 1
enable_denoise = false
```

O próprio projeto informa os trade-offs: segmentos maiores podem consumir mais
recursos e alterar a qualidade; overlap maior custa mais tempo; batch maior usa
mais RAM e afeta velocidade, mas não é apresentado como melhoria de qualidade;
o denoise executa processamento adicional.

O [código oficial do `MDXSeparator`](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/separator/architectures/mdx_separator.py)
mostra o uso de STFT, divisão em chunks sobrepostos, janela de Hann, inferência
do modelo e combinação/normalização das janelas. Ele também explicita:

```text
chunk_size = hop_length * (segment_size - 1)
step = int((1 - overlap) * chunk_size)
```

Essas equações descrevem a implementação do adaptador MDX, não uma fórmula
universal de separação musical nem o interior aprendido da rede ONNX.

O modelo `UVR_MDXNET_KARA_2.onnx` é distribuído na coleção de artefatos do
[model_repo de TRvlvr](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models),
usada pelo setup do KRK. O arquivo do modelo é um conjunto de pesos/grafo; a
página de release não constitui, sozinha, uma especificação de desempenho,
corpus, limite de erro ou garantia de adequação a toda gravação.

O [código oficial do UVR](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py)
confirma a família de processamento: modelos MDX, STFT, ONNX Runtime e produção
de fonte primária/secundária. Não se deve, porém, atribuir ao KRK todas as
opções da GUI do UVR: o KRK chama `audio-separator` com um subconjunto explícito.
O [mapeamento de nomes oficial do UVR](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/models/MDX_Net_Models/model_data/model_name_mapper.json)
também é uma evidência primária da identidade dos modelos reconhecidos pelo
ecossistema. O [artigo original do KUIELab-MDX-Net](https://arxiv.org/abs/2111.12203)
fornece o contexto científico da arquitetura de separação, mas não é uma ficha
de qualidade específica para os pesos `KARA_2`.

Uma formulação conceitual segura para a transformação usada pela implementação
é:

\[
X[m,k]=\sum_n x[n]w[n-mH]e^{-j2\pi kn/N}
\]

\[
\widehat{S}=f_\theta(X),
\qquad
\widehat{s}=\operatorname{ISTFT}(\widehat{S})
\]

Uma expressão como `\(\widehat{S}=M_\theta(X)\odot X\)` pode explicar em geral
modelos baseados em máscara. O código público observado, porém, comprova o fluxo
STFT → modelo → iSTFT, não uma máscara separada como contrato público do
arquivo `UVR_MDXNET_KARA_2.onnx`; essa última fórmula não deve ser atribuída
diretamente aos pesos usados pelo KRK.

### ONNX Runtime CPU

A documentação de [Execution Providers do ONNX Runtime](https://onnxruntime.ai/docs/execution-providers/)
explica que providers implementam kernels para alvos de hardware. A
[API Python oficial](https://onnxruntime.ai/docs/api/python/api_summary.html)
define `InferenceSession` como a classe de carga/execução de grafos ONNX; CPU é
o alvo default permitido sem provider explícito, e providers em uma lista são
considerados em ordem de prioridade.

A documentação oficial de [gerenciamento de threads](https://onnxruntime.ai/docs/performance/tune-performance/threading.html)
e a [FAQ do repositório](https://github.com/microsoft/onnxruntime/blob/main/docs/FAQ.md)
explicam como `intra_op_num_threads`, `inter_op_num_threads` e, conforme o build,
`OMP_NUM_THREADS` controlam formas diferentes de paralelismo. Portanto,
`CPUExecutionProvider` indica o backend de
execução, mas não prova sozinho que o processo respeitou exatamente duas
threads; a configuração e as medições de runtime continuam necessárias.

### Biblioteca versus política do KRK

- A biblioteca produz stems; os nomes `vocals.wav` e `instrumental.wav`, a
  exigência de ambos, hashes, limites de duração e publicação são do KRK.
- Um WAV legível e com duração plausível prova integridade estrutural, não baixa
  interferência. Vazamento vocal, remoção de instrumentos, reverberação, coro e
  voz secundária exigem referência independente ou revisão perceptual.
- STFT representa o sinal no tempo-frequência e a rede estima transformações
  nesse domínio, mas não há base oficial para inventar no documento uma fórmula
  de máscara específica do modelo `KARA_2` se ela não estiver publicada.
- Fixar pesos, configuração auxiliar e hashes é parte da reprodutibilidade do
  KRK; o nome do modelo isolado é insuficiente.

## 5. faster-whisper e Whisper

### Modelo e runtime

O [repositório oficial do faster-whisper](https://github.com/SYSTRAN/faster-whisper)
define-o como uma reimplementação do Whisper sobre CTranslate2, mecanismo de
inferência para Transformers. A documentação mostra explicitamente execução
CPU `compute_type="int8"`, transcrição com `beam_size=5`, timestamps de palavras
por `word_timestamps=True` e VAD opcional por `vad_filter=True`.

A [release oficial 1.2.0](https://github.com/SYSTRAN/faster-whisper/releases/tag/v1.2.0)
documenta a versão fixada no ambiente de transcrição. O ambiente de alinhamento
usa 1.2.1; como comportamento pode mudar entre versões, o manifesto deve
registrar qual worker realmente executou a etapa.

O [código oficial de transcrição](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py)
define os campos de segmento `start`, `end`, `text`, `avg_logprob`,
`no_speech_prob` e palavras opcionais. Também expõe parâmetros como
`log_prob_threshold`, `no_speech_threshold`, `condition_on_previous_text`,
`word_timestamps` e `vad_filter`.

O [artigo original do Whisper](https://cdn.openai.com/papers/whisper.pdf) e o
[repositório oficial da OpenAI](https://github.com/openai/whisper) descrevem um
modelo Transformer encoder-decoder multitarefa. O áudio é transformado em
log-Mel spectrogram; o encoder produz representações do áudio e o decoder
autorregressivo condiciona cada próximo token aos tokens anteriores e ao áudio.
A cada passo, logits são convertidos em uma distribuição sobre tokens. Busca em
feixe é uma política de decodificação, não uma nova medição acústica.

### Interpretação correta dos campos

- `avg_logprob` resume log-probabilidades dos tokens escolhidos no segmento;
  não é probabilidade calibrada de a letra estar correta.
- `no_speech_prob` é uma saída do modelo usada com regras de decodificação;
  não é um detector infalível de ausência de canto.
- Timestamp de palavra é uma estimativa do algoritmo. Não equivale a marcação
  humana nem torna oficial o texto reconhecido.
- A documentação do faster-whisper diz que o VAD integrado filtra regiões sem
  fala quando ativado. A decisão do KRK de usar `vad_filter=false` é deliberada,
  voltada ao risco de canto sustentado ser tratado como silêncio.
- `condition_on_previous_text=false`, idioma solicitado, threshold de
  `no_speech`, modelo `small`, `num_workers=1`, arquivos locais e duas threads
  são escolhas do KRK.

### Limite essencial

Whisper foi concebido para reconhecimento de fala geral e tarefas relacionadas;
nem o artigo nem o faster-whisper prometem transcrição exata de canto. O texto
ASR deve ser chamado de observação automática: omissões, substituições,
repetições e alucinações precisam ser medidos contra referência independente.

## 6. lyric-align

O [repositório oficial do lyric-align](https://github.com/ijuinryukichi/lyric-align)
declara que a biblioteca ancora linhas conhecidas a segmentos/timestamps de ASR
por similaridade em nível de caractere. Isso atende idiomas sem separação por
espaços e tolera diferenças entre ASR e texto conhecido. O core pode receber
segmentos prontos e não precisa executar ASR.

A documentação explicita o contrato de “lacunas honestas”: uma linha abaixo do
limiar fica sem correspondência; interpolação é opcional e deve continuar
marcada como estimada. O alinhador varre para frente monotonicamente para lidar
com ordem e repetições. A [release 0.3.0](https://github.com/ijuinryukichi/lyric-align/releases/tag/v0.3.0)
é a versão declarada no adaptador do KRK.

Ressalvas para o documento principal:

- O README do projeto apresenta thresholds default próprios (0,25 para CJK e
  0,50 para alfabético). Os thresholds 0,55/0,65 do KRK são política local.
- Agrupar de um a três segmentos, limitar janela a 12 s, gap a 1,5 s, eliminar
  crops sobrepostos, exigir evidência para repetições e escolher uma subsequência
  por programação dinâmica são implementações em `workers/timeline.py`.
- O KRK usa uma chamada local do `align` para pontuar candidatos e depois aplica
  seu próprio algoritmo global. Não se deve atribuir toda a timeline ao pacote.
- O pacote também consegue interpolar e gerar timestamps por caractere, mas a
  ADR 0003 do KRK proíbe inventar tempos internos a partir de uma âncora de linha.
- Cobertura e score estrutural não são acurácia temporal. A documentação do
  projeto relata ensaios limitados; o KRK ainda precisa de ground truth próprio.
- O nome `lyric-align-0.3.0` aparece no código, porém não foi encontrado um pin
  correspondente nos requirements atuais. O documento auditável deve registrar
  essa diferença em vez de afirmar que a instalação está garantida.

## 7. SudachiPy e SudachiDict-core

O [repositório oficial do SudachiPy](https://github.com/WorksApplications/SudachiPy)
define o projeto como tokenizador japonês e documenta tokenização multigranular
nos modos A, B e C. No exemplo oficial, C preserva a unidade mais longa, B faz
uma divisão intermediária e A uma divisão curta.

Cada morfema expõe `surface()`, `dictionary_form()`, `reading_form()`, classe
gramatical e informação de dicionário. O projeto identifica OOV com dictionary ID
`-1`; a API Python também fornece `is_oov()`. O README avisa que resultados de
normalização/leitura dependem da edição do dicionário. As edições são `small`,
`core` e `full`, e `core` é o default documentado.

### Biblioteca versus política do KRK

- Sudachi produz análise morfológica e leitura de dicionário; não escuta a voz,
  não conhece pronúncia cantada e não produz sincronização.
- Escolher `SplitMode.C`, fixar `SudachiDict-core==20250515`, marcar OOV como
  ambíguo e agrupar palavras separadas por gaps de até 1 s são decisões do KRK.
- `reading_form()` pode ser vazio ou inadequado para nome próprio, estrangeirismo,
  jogo de palavras, ateji ou pronúncia artística. OOV deve permanecer explícito.
- A superfície Unicode exibida não deve ser substituída pela forma normalizada ou
  pelo dicionário. Preservar espaços, pontuação, texto latino e combining marks
  é contrato do KRK.
- Uma âncora de tempo em nível de linha não fornece tempos acústicos de cada
  morfema. Copiar o intervalo da linha para tokens é escopo de tempo, não
  medição de onset/offset.

## 8. librosa.pyin

A documentação oficial de [`librosa.pyin` 0.11.0](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html)
define pYIN como estimador probabilístico de frequência fundamental (F0). Primeiro
gera candidatos e probabilidades com YIN; depois usa Viterbi para estimar a
sequência mais provável de F0 e flags de sonoridade.

A API recebe `fmin`, `fmax`, sample rate, `frame_length` e `hop_length`, entre
outros priors. Retorna três séries: F0 em hertz, flag voiced e probabilidade de
voicing. Por default, frames não sonoros usam `NaN` em F0. A documentação cita o
[artigo original de pYIN](https://ieeexplore.ieee.org/document/6853678) e o
[artigo original de YIN](https://doi.org/10.1121/1.1458024).

No KRK, `sr=16000`, `frame_length=2048`, `hop_length=160`,
`fmin=65.4`, `fmax=1396.9`, chunks de 30 s e o threshold de confiança 0,35 são
parâmetros locais. Em particular:

- `hop_length=160` a 16 kHz produz um ponto a cada 10 ms;
- a janela de 2048 amostras cobre 128 ms, embora o passo seja 10 ms;
- o threshold 0,35 não é recomendado como universal pela documentação;
- F0 pode corresponder a backing vocal, harmônico, vazamento instrumental ou
  erro de oitava; `voiced=True` não significa “cantora principal”;
- chunking, deduplicação de bordas, RMS e fusão com outro detector pertencem ao
  KRK, não ao `librosa.pyin`.

## 9. TorchCrepe

O [repositório oficial do TorchCrepe](https://github.com/maxrmorrison/torchcrepe)
define a biblioteca como implementação PyTorch do rastreador de pitch CREPE.
`predict` recebe áudio, sample rate, hop, intervalo de frequência, capacidade do
modelo (`tiny` ou `full`), batch, dispositivo e decoder. Com
`return_periodicity=True`, também retorna periodicidade semelhante ao confidence
score do CREPE.

O decoder default documentado é Viterbi, usado para penalizar grandes saltos e
reduzir erros de metade/dobro de frequência em relação ao argmax. A biblioteca
oferece `threshold.Silence` porque CREPE não foi treinado em silêncio e pode dar
alta confiança a bins de pitch silenciosos. Oferece ainda
`threshold.Hysteresis` para remover regiões voiced espúrias. O README diz
explicitamente que parâmetros de filtro/threshold devem ser ajustados aos dados.

### Biblioteca versus política do KRK

- `model="full"`, CPU, duas threads Torch, batch 512, Viterbi, silêncio a -80 dB,
  histerese 0,19/0,31 e periodicidade mínima 0,31 são configurações locais.
- O exemplo oficial usa `Silence(-60)`, mas não o declara universal. O -80 dB do
  KRK precisa permanecer versionado e calibrado no corpus real.
- A periodicidade mede quão compatível o frame é com o rastreamento, não a
  probabilidade de pertencer à voz principal.
- Exigir concordância com pYIN, divergência máxima de 80 cents, RMS mínimo 0,01,
  fusão geométrica, segmentação e duração mínima são políticas do KRK.
- Dois detectores podem concordar no mesmo vazamento ou harmônico. Concordância
  reduz candidatos, mas não homologa melodia nem identidade de fonte.

## 10. yt-dlp e yt-dlp-ejs

O [repositório oficial do yt-dlp](https://github.com/yt-dlp/yt-dlp) documenta
extração de metadados e formatos, seleção de formato, download e integração
com FFmpeg. O próprio projeto classifica FFmpeg/ffprobe, `yt-dlp-ejs` e um runtime
JavaScript suportado como dependências fortemente recomendadas; EJS é necessário
para suporte completo ao YouTube.

O guia oficial [EJS do yt-dlp](https://github.com/yt-dlp/yt-dlp/wiki/EJS)
explica que o YouTube apresenta desafios JavaScript e que o yt-dlp usa scripts
externos do `yt-dlp-ejs` executados por um runtime. Node precisa ser habilitado e
a versão mínima documentada é 22. Deno é o runtime recomendado e habilitado por
default; Node, Bun e QuickJS têm regras próprias.

O [repositório oficial do yt-dlp-ejs](https://github.com/yt-dlp/ejs) o define
como pacote de JavaScript externo para múltiplos runtimes. A documentação adverte
que a versão do pacote deve corresponder à exigida pelo `pyproject.toml` do
yt-dlp usado. As versões locais possuem releases oficiais:
[yt-dlp 2026.08.19](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.08.19) e
[yt-dlp-ejs 0.8.0](https://github.com/yt-dlp/ejs/releases/tag/0.8.0).

### Configuração e limites do KRK

- O KRK fornece explicitamente o caminho do Node em `js_runtimes` e define
  `remote_components` vazio. Assim, depende do pacote EJS local e não autoriza o
  download dinâmico de componentes remotos.
- `noplaylist`, retries, socket timeout, limite de 1 GiB, formato de áudio/vídeo,
  proibição de overwrite e nomes de saída são políticas do KRK.
- O yt-dlp expõe metadados reportados pela fonte. Título, canal e duração não
  provam que o vídeo é a mesma gravação do catálogo; a confirmação humana e a
  tolerância de duração são controles do KRK.
- Compatibilidade de um extractor pode mudar quando o site muda. Fixar a versão
  melhora reprodutibilidade, mas não garante disponibilidade futura.
- Capacidade técnica de obter uma URL não concede autorização jurídica. O
  adaptador deve respeitar as condições da fonte e usar conteúdo próprio ou
  autorizado; o yt-dlp não é uma camada de licenciamento.

## 11. Spotify oEmbed

A [referência oficial do oEmbed do Spotify](https://developer.spotify.com/documentation/embeds/reference/oembed)
documenta `GET https://open.spotify.com/oembed?url=...` para uma URL Spotify de
show, episódio, artista, álbum ou faixa. A resposta pode conter `title`, HTML do
embed, thumbnail, dimensões, tipo, versão e identificação do provedor.

O [tutorial oficial](https://developer.spotify.com/documentation/embeds/tutorials/using-the-oembed-api)
explica que oEmbed serve para obter informação básica e construir previews de
links/embeds.

Consequências para o KRK:

- Usar `title` como pista de identificação é compatível com a finalidade da API.
- A resposta oEmbed documentada não fornece arquivo de áudio integral nem, no
  contrato mostrado, artista e duração estruturados. O adaptador do KRK deixa
  `artist` ausente e pede complementação/confirmação.
- oEmbed identifica a entidade Spotify, não encontra automaticamente uma
  gravação equivalente no YouTube. Busca de candidatos e confirmação são do KRK.
- HTML/thumbnail do embed não devem ser confundidos com permissão de baixar,
  armazenar ou processar o fonograma.

## 12. Apple iTunes Search API: Lookup

A documentação oficial arquivada da Apple para [Lookup](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/LookupExamples.html)
estabelece consultas por iTunes ID e permite selecionar a entidade `song`.
Consultas por ID são descritas como mais rápidas e com menos falsos positivos do
que buscas textuais.

A seção oficial [Understanding Search Results](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/UnderstandingSearchResults.html)
documenta JSON UTF-8 e campos de faixa como `trackName`, `artistName` e
`trackTimeMillis`. A [página atual do programa de parceiros](https://performance-partners.apple.com/search-api)
também descreve o endpoint `https://itunes.apple.com/lookup` e as entidades de
música.

Ressalvas:

- A documentação principal em `developer.apple.com` está no arquivo histórico;
  o adaptador deve tratar indisponibilidade e mudanças de contrato como falhas de
  provedor, não como corrupção do catálogo.
- `country` escolhe a storefront e faz parte da identidade da consulta.
- Converter `trackTimeMillis / 1000` é a transformação de unidade do KRK.
- O Lookup retorna metadados de catálogo, não o arquivo integral da música. A
  documentação limita previews promocionais e não autoriza usá-los como fonte
  independente de entretenimento/processamento.
- Correspondência Apple → YouTube e a tolerância `max(2 s, 3%)` após download
  são políticas do KRK, não garantias da Apple.

## 13. Matriz de fronteiras de responsabilidade

| Sistema | Fornece | Não prova nem decide |
| --- | --- | --- |
| Drogon | HTTP, rotas, uploads, concorrência e integração | validade da mídia; ordem do pipeline; qualidade musical |
| SQLite | transações, locking, WAL, snapshots | atomicidade conjunta com arquivos; protocolo de recovery do KRK |
| FFmpeg/ffprobe | inspeção, seleção, decode, resample, encode | identidade, autorização ou qualidade perceptual |
| audio-separator/MDX | inferência de stems | isolamento perfeito ou voz principal validada |
| ONNX Runtime | execução do grafo no provider escolhido | qualidade dos pesos; limite exato de recursos sem configuração |
| faster-whisper | segmentos, tokens e tempos estimados | letra oficial ou precisão em canto |
| lyric-align | similaridade e âncoras candidatas | thresholds/política global do KRK; ground truth temporal |
| SudachiPy | tokens, formas e leituras de dicionário | pronúncia efetivamente cantada; tempos internos |
| pYIN | F0, voiced e probabilidade por frame | identidade da cantora; evento musical homologado |
| TorchCrepe | pitch e periodicidade por frame | voz principal; correção melódica |
| yt-dlp/EJS | extração e download tecnicamente suportados | autorização ou equivalência da gravação |
| Spotify oEmbed | metadados básicos/preview de link | fonograma integral; artista/duração completos no contrato usado |
| Apple Lookup | metadados de catálogo por ID | arquivo integral; correspondência com outra plataforma |

## 14. Checklist de uso no documento do pipeline

Ao incorporar estas fontes em `docs/processamento-de-musicas.md`:

1. Citar a fonte oficial junto à primeira explicação da tecnologia.
2. Em seguida, declarar os parâmetros encontrados no código como
   **Implementado** ou **Experimental**, nunca como defaults universais.
3. Não atribuir a uma biblioteca a programação dinâmica, os thresholds, hashes,
   cache, gates e estados que pertencem ao KRK.
4. Não converter saída estruturalmente válida em afirmação de precisão musical.
5. Manter ASR, alinhamento, leitura e melodia como dimensões independentes.
6. Registrar versões de binários, pacotes, pesos e configuração por tentativa.
7. Preservar incertezas: stem com interferência, linha não observada, OOV,
   frame de F0 inelegível e métrica sem referência não devem ser preenchidos por
   inferência silenciosa.
8. Tratar APIs de catálogo e download como capacidades distintas e registrar
   proveniência/autorização separadamente.

## Referências oficiais consolidadas

- Drogon: [repositório](https://github.com/drogonframework/drogon),
  [modelo de threads](https://github.com/drogonframework/drogon/wiki/ENG-FAQ-1-Understanding-drogon-threading-model),
  [corrotinas](https://github.com/drogonframework/drogon/wiki/ENG-17-Coroutines).
- SQLite: [WAL](https://sqlite.org/wal.html),
  [transações](https://sqlite.org/lang_transaction.html),
  [atomic commit](https://sqlite.org/atomiccommit.html).
- FFmpeg: [ffprobe](https://ffmpeg.org/ffprobe.html),
  [ffmpeg](https://ffmpeg.org/ffmpeg.html).
- Separador/UVR: [audio-separator](https://github.com/nomadkaraoke/python-audio-separator),
  [`MDXSeparator`](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/separator/architectures/mdx_separator.py),
  [UVR](https://github.com/Anjok07/ultimatevocalremovergui),
  [release dos modelos](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models).
- ONNX Runtime: [Execution Providers](https://onnxruntime.ai/docs/execution-providers/),
  [API Python](https://onnxruntime.ai/docs/api/python/api_summary.html),
  [threads](https://onnxruntime.ai/docs/performance/tune-performance/threading.html),
  [FAQ](https://github.com/microsoft/onnxruntime/blob/main/docs/FAQ.md).
- Whisper: [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
  [release 1.2.0](https://github.com/SYSTRAN/faster-whisper/releases/tag/v1.2.0),
  [código da transcrição](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py),
  [Whisper oficial](https://github.com/openai/whisper),
  [artigo](https://cdn.openai.com/papers/whisper.pdf).
- Alinhamento: [lyric-align](https://github.com/ijuinryukichi/lyric-align),
  [release 0.3.0](https://github.com/ijuinryukichi/lyric-align/releases/tag/v0.3.0).
- Japonês: [SudachiPy](https://github.com/WorksApplications/SudachiPy),
  [SudachiDict](https://github.com/WorksApplications/SudachiDict).
- Pitch: [`librosa.pyin`](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html),
  [pYIN](https://ieeexplore.ieee.org/document/6853678),
  [YIN](https://doi.org/10.1121/1.1458024),
  [TorchCrepe](https://github.com/maxrmorrison/torchcrepe).
- Aquisição: [yt-dlp](https://github.com/yt-dlp/yt-dlp),
  [guia EJS](https://github.com/yt-dlp/yt-dlp/wiki/EJS),
  [yt-dlp-ejs](https://github.com/yt-dlp/ejs),
  [release yt-dlp](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.08.19),
  [release EJS](https://github.com/yt-dlp/ejs/releases/tag/0.8.0).
- Catálogos: [Spotify oEmbed](https://developer.spotify.com/documentation/embeds/reference/oembed),
  [tutorial oEmbed](https://developer.spotify.com/documentation/embeds/tutorials/using-the-oembed-api),
  [Apple Lookup](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/LookupExamples.html),
  [campos do resultado Apple](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/UnderstandingSearchResults.html),
  [página atual da Search API](https://performance-partners.apple.com/search-api).
