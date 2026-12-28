# Processamento de músicas no KRK

> Para o perfil de PC ativo, consulte o [fluxo do Studio 2.0](krk-studio.md). Esta descrição registra a linha de base anterior ao GAME e ao novo alinhamento.

Referência técnica do fluxo de importação, preparação e publicação  
Estado documentado: **11 de setembro de 2026**  
Configuração examinada: **`candidate-1`**

Este documento descreve o comportamento realmente implementado no KRK, desde
a entrada de uma gravação até sua disponibilização no catálogo. Ele também
explica os fundamentos matemáticos dos algoritmos empregados, os contratos
entre processos, os controles de integridade e aquilo que ainda não pode ser
considerado musicalmente homologado.

> **Regra de leitura:** uma execução sem erros prova apenas que o software
> produziu artefatos estruturalmente válidos. Ela não prova que a letra, o tempo,
> a separação vocal ou a melodia estejam musicalmente corretos.

## 1. Legenda de maturidade

| Marcador | Significado |
| --- | --- |
| **Implementado** | O comportamento existe no código e possui verificação automatizada ou evidência reproduzível. |
| **Experimental** | O comportamento existe, mas seus parâmetros ou sua qualidade musical ainda não foram calibrados suficientemente. |
| **Homologação pendente** | A conclusão depende de uma referência independente, escuta humana, hardware físico ou ensaio nativo ainda indisponível. |
| **Planejado** | Existe em contrato, documento ou código auxiliar, mas ainda não integra o fluxo completo usado pelo produto. |

Os marcadores são cumulativos. Por exemplo, o detector de altura pode estar
**Implementado** e **Experimental** ao mesmo tempo: ele executa corretamente do
ponto de vista de software, porém ainda não possui erro musical comprovado.

## 2. Sumário do fluxo

O serviço local C++ é o único dono do catálogo SQLite e da fila persistente. Os
workers Python não acessam o banco. Cada worker recebe um trabalho JSON, produz
arquivos em uma tentativa temporária e encerra. O serviço valida o manifesto,
os hashes e os tamanhos antes de tornar a tentativa imutável e registrar seu
resultado.

```mermaid
flowchart TD
    A["Arquivo local"] --> I["Inspeção"]
    B["Link Spotify / Apple / YouTube"] --> ID["Identificação pública"]
    ID --> C["Confirmação humana do candidato"]
    C --> D["Download YouTube"]
    D --> I
    I --> ING["Ingestão e deduplicação por SHA-256"]
    ING --> N["Normalização PCM"]
    N --> S["Separação: vocal + instrumental"]
    S --> T["Transcrição ASR"]
    T --> L["Letra e alinhamento observado"]
    L --> M["Melodia: pYIN + TorchCrepe"]
    M --> R["Leitura japonesa"]
    R --> P["Validação e publicação"]
    P --> Q{"Gate de qualidade"}
    Q -->|"todas as medições aprovadas"| READY["Pronta"]
    Q -->|"falha ou medição ausente"| BLOCKED["Bloqueada"]
```

### 2.1 Tecnologias e responsabilidades

| Componente | Responsabilidade no KRK | Limite deliberado |
| --- | --- | --- |
| C++20 + Drogon | API local, fila, estados, SQLite, execução e publicação | Não executa modelos musicais. |
| SQLite | Catálogo, trabalhos, tentativas, artefatos e eventos | Apenas o serviço C++ abre o banco. |
| Python | Aquisição e uma etapa pesada de preparação por processo | Não agenda trabalhos nem grava no SQLite. |
| FFmpeg/ffprobe | Inspeção, decodificação, normalização e extração de áudio | Não decide qualidade musical. |
| ONNX Runtime + audio-separator | Inferência da separação vocal/instrumental em CPU | Validade do WAV não implica boa separação. |
| faster-whisper | Transcrição e observações temporais | ASR não é fonte oficial de letra. |
| SudachiPy | Segmentação e leitura de japonês | Dicionário não resolve toda leitura contextual. |
| librosa pYIN + TorchCrepe | Candidatos de frequência fundamental | Frequência detectada não identifica sozinha a voz principal. |
| React + TypeScript | Catálogo, progresso, reprodução e prévia | Oculta dimensões não validadas da prévia normal. |

### 2.2 Configuração executada

O arquivo `experiments/stage-1/config.runtime.json` contém os valores atualmente
usados pelo serviço:

| Campo | Valor atual | Efeito |
| --- | --- | --- |
| `version` | `candidate-1` | Participa da identidade e da publicação. |
| `offline` | `true` | Modelos não podem ser baixados durante a preparação. |
| `threads` | `2` | Limita threads de CPU dos workers. |
| `chunk_seconds` | `30` | Tamanho lógico de chunks em operações que suportam divisão. |
| `audio_source` | `vocals` | Transcrição, alinhamento e melodia usam o stem vocal. |
| `timeout_seconds` | `7200` | Uma etapa pode executar por até duas horas. |
| separação | `UVR_MDXNET_KARA_2.onnx` | Modelo local de separação. |
| transcrição | `faster-whisper-small` | Modelo ASR padrão atual. |
| melodia | `ensemble` | Executa pYIN e TorchCrepe sequencialmente em CPU. |

Os ambientes Python são separados por etapa. Isso impede que dependências
pesadas e por vezes incompatíveis sejam carregadas simultaneamente. O worker só
importa a biblioteca necessária após descobrir qual etapa deve executar.

### 2.3 Matriz operacional das etapas

Esta matriz permite localizar rapidamente entradas, saídas, dependências,
falhas dominantes e fronteira de cache. As seções posteriores desenvolvem os
algoritmos, parâmetros e fórmulas.

| Etapa | Entradas | Saídas principais | Sistema carregado | Validação/falha dominante | Invalida se mudar |
| --- | --- | --- | --- | --- | --- |
| `identify` | URL/título/artista | candidatos e proveniência preliminar | Spotify oEmbed, Apple Lookup, yt-dlp | URL/coleção, timeout, acesso, nenhum candidato | somente aquisição daquela importação |
| `download` | candidato confirmado e opção de vídeo | mídia, `source.json` e versões | yt-dlp, EJS, Node, FFmpeg | ID/live/duração, arquivo parcial, decode e espaço | inspeção e toda preparação posterior |
| `inspect` | arquivo local/adquirido | SHA-256, bytes e metadados | ffprobe e FFmpeg | stream, duração e decodificação integral | identidade da gravação e todas as etapas |
| `normalize` | original gerenciado | `normalized.wav` | FFmpeg | espaço, PCM esperado e diferença de duração ≤150 ms | separação e dependentes |
| `separate` | WAV normalizado | `vocals.wav`, `instrumental.wav` | audio-separator, ONNX Runtime, KARA_2 | dois stems reconhecíveis, arquivos regulares, tamanho e hash | transcrição, alinhamento, melodia, leitura e publicação |
| `transcribe` | vocal ou original normalizado | segmentos, palavras e idioma | faster-whisper/CTranslate2 | modelo local, idioma suportado, intervalos e texto | alinhamento, leitura e publicação |
| `align` | transcrição e letra opcional | linhas, palavras e `krk.timeline/v2` | lyric-align opcional ou SequenceMatcher | identidade da letra, ordem, limites e evidência observada | leitura e publicação |
| `melody` | vocal ou original normalizado | frames v2 e eventos melódicos v1 | librosa/pYIN e TorchCrepe | contratos, ordem, F0, confiança, RMS e concordância | publicação |
| `reading` | resultado de alinhamento e idioma | tokens/leitura japonesa | SudachiPy + Core | intervalos herdados, OOV e proporção desconhecida | publicação |
| `publish` | `result.json` e hash de seis etapas | `prediction.json`, qualidade e decisão | validadores Python + serviço C++ | contrato, hash, tempo, frequência e gate | apenas a publicação; caches anteriores permanecem |

Cada linha corresponde a um processo de etapa. A fila C++ pode reutilizar uma
linha somente quando todos os arquivos registrados continuarem presentes, com
mesmo tamanho e SHA-256, e quando a configuração do Job coincidir.

## 3. Objetos persistentes e armazenamento

### 3.1 Diretórios gerenciados

Por padrão, o catálogo reside em `.local/data`:

```text
.local/data/
├── catalog.sqlite          # catálogo e fila persistente
├── service.lock            # exclusão de outra instância do serviço
├── staging/                # uploads ainda não ingeridos
├── originals/              # conteúdo original, nomeado pelo SHA-256
├── jobs/                   # contratos JSON enviados aos workers
├── attempts/
│   ├── <uuid>.partial/     # tentativa em construção
│   └── <uuid>/             # tentativa concluída e validada
├── lyrics/                 # manifestos/textos vinculados ao hash da gravação
├── backups/                # espaço reservado para cópias recuperáveis
└── ...
```

Uma tentativa só perde o sufixo `.partial` depois que seu manifesto e todos os
artefatos passam pelas verificações. O `rename` ocorre no mesmo sistema de
arquivos; assim, leitores não observam uma publicação pela metade.

### 3.2 Modelo SQLite

O banco usa `PRAGMA journal_mode=WAL`, `foreign_keys=ON`, timeout de ocupação de
3 segundos e `PRAGMA user_version=1`.

| Tabela | Identidade | Conteúdo |
| --- | --- | --- |
| `tracks` | UUID; SHA-256 único em coluna própria | Documento JSON da gravação e seu estado. |
| `jobs` | UUID | Importação ou reprocessamento e próxima etapa. |
| `attempts` | UUID | Uma execução concreta de uma etapa. |
| `artifacts` | UUID | Caminho controlado, tipo, hash e tamanho. |
| `events` | sequência autoincremental | Tipo, payload JSON e instante em milissegundos. |
| `profiles`, `sessions`, `queue_items`, `results` | UUID | Estruturas reservadas para etapas futuras do produto. |

As tabelas de documentos possuem `CHECK(json_valid(data))`. Os nomes de tabela
aceitos são allowlisted no código e valores variáveis usam parâmetros SQLite.
Uma atualização de trabalho normalmente persiste o JSON e acrescenta um evento
`job.updated`. Mudanças relacionadas à conclusão de uma etapa são agrupadas em
`BEGIN IMMEDIATE`/`COMMIT`; qualquer exceção executa `ROLLBACK`.

`Source` e `Publication` não possuem tabelas próprias nesta versão: ficam
embutidos no documento JSON de `tracks` (`sources[]`, `publication` e,
eventualmente, `experimental_publication`). Essa distinção importa ao consultar
ou migrar o banco.

### 3.3 Identidades principais

- **Track:** gravação única pelo conteúdo. Duas origens com bytes idênticos
  apontam para o mesmo Track.
- **Source:** proveniência de uma importação: arquivo declarado, URL solicitada,
  identidade pública, candidato confirmado e fonte efetivamente obtida.
- **Job:** intenção persistente de importar ou reprocessar.
- **Attempt:** execução individual de uma etapa do Job.
- **Artifact:** arquivo publicado e acessível apenas por um identificador.
- **Publication:** conjunto coerente de stems, predição, métricas, configuração
  e decisão de qualidade.

### 3.4 Inventário completo de arquivos e artefatos

O termo *artefato* tem dois alcances. Dentro de uma tentativa, é qualquer
arquivo de resultado enumerado no `manifest.json`. No catálogo público, é um
arquivo registrado na tabela `artifacts` e entregue por UUID. Logs operacionais
ficam no diretório da tentativa, mas deliberadamente não entram na lista
assinada pelo manifesto.

| Local/etapa | Arquivo | Conteúdo | Entra no manifesto da tentativa | Publicado na tabela `artifacts` |
| --- | --- | --- | --- | --- |
| `jobs/` | `<attempt-id>.json` | Entrada `krk.worker/v1` congelada para a execução | Não; é entrada | Não |
| qualquer tentativa | `result.json` | Resultado estruturado da etapa e inventário de pacotes quando aplicável | Sim | Não diretamente |
| qualquer tentativa bem-sucedida | `manifest.json` | Job, Attempt, etapa, `data` e hashes dos arquivos produzidos | É a lista assinada; não lista a si próprio | Não |
| qualquer tentativa | `stdout.log`, `stderr.log` | Saía capturada dos processos | Não | Não |
| qualquer tentativa | `resources.jsonl`, `supervision.json` | Amostras e resumo de recursos/ciclo de vida | Não | Não |
| tentativa com erro | `error.json` | Código e mensagem diagnóstica limitados | Pode existir sem manifesto final | Não |
| `identify` | `result.json` | Identidade pública, candidatos e eventual erro de provedor | Sim | Não |
| `download` | `source.<ext>`, `audio.m4a`, `video.mp4`, `source.json` | Mídia obtida, derivações opcionais e proveniência da aquisição | Sim, para os arquivos que existirem | O áudio vira original após inspeção; vídeo opcional é registrado |
| `inspect` | `result.json` | SHA-256, bytes e metadados do primeiro stream de áudio | Sim | O arquivo inspecionado é copiado para `originals/` e registrado como `original` |
| `normalize` | `normalized.wav` | PCM s16le, 44,1 kHz, estéreo | Sim | Não; permanece cache intermediário |
| `separate` | `vocals.wav`, `instrumental.wav` | Stems estimados | Sim | Sim, quando `publish` conclui |
| `transcribe` | `result.json` | Segmentos, palavras, idioma, probabilidades e métricas internas | Sim | Não isoladamente; é incorporado à predição |
| `align` | `result.json` | `krk.timeline/v2`, linhas imutáveis, âncoras e métricas | Sim | Não isoladamente; é incorporado à predição |
| `melody` | `result.json` | Frames `krk.pitch-frame/v2` e eventos `krk.melody/v1` | Sim | Não isoladamente; é incorporado à predição |
| `reading` | `result.json` | Tokens, leituras, flags OOV/ambiguidade e métricas | Sim | Não isoladamente; é incorporado à predição |
| `publish` | `prediction.json`, `result.json` | Documento consolidado e decisão do gate | Sim | `prediction.json` é registrado como `prediction` |
| `originals/` | `<sha256>.<ext>` | Bytes exatos importados ou adquiridos | Fora de tentativa | Sim, como `original` |
| `originals/` | `<sha256>.mp4` | Vídeo opcional remuxado | Fora da tentativa final | Sim, como `video` |

O manifesto inclui `path`, `sha256` e `bytes` para cada arquivo listado. O
serviço resolve o caminho dentro de `.partial`, compara tamanho e hash e só
então renomeia o diretório. Como os arquivos de supervisão e logs não são
listados, eles são diagnósticos, não entradas confiáveis da publicação.

## 4. Estados e orquestração

```mermaid
stateDiagram-v2
    [*] --> queued: importação aceita
    queued --> processing: lock adquirido e worker iniciado
    processing --> queued: etapa concluída; existe próxima etapa
    processing --> awaiting_confirmation: candidatos encontrados
    awaiting_confirmation --> queued: candidato confirmado
    processing --> ready: publicação aprovada
    processing --> blocked: publicação inconclusiva ou rejeitada
    queued --> cancelled: cancelamento antes de iniciar
    awaiting_confirmation --> cancelled: cancelamento
    processing --> cancelled: supervisor encerra processo
    processing --> failed: worker ou validação falha
    failed --> queued: nova tentativa
    blocked --> queued: reprocessamento
    ready --> queued: reprocessamento preservando publicação válida
```

Internamente também existem `importing` e `completed`. O primeiro é reconhecido
pelas regras de atividade/recuperação, mas o upload multipart atual cria o Job
diretamente como `queued`; portanto, ainda não há uma janela persistida de
`importing` no fluxo normal. `completed` é usado quando uma importação encontra
conteúdo já catalogado e apenas acrescenta a proveniência. A interface traduz
os estados para português.

O scheduler consulta trabalhos `queued` aproximadamente a cada 100 ms. Embora
o armazenamento devolva os itens em ordem decrescente, o laço os percorre ao
contrário e, portanto, considera os mais antigos primeiro. Em seguida, adquire
um lock pesado compartilhado e
inicia no máximo uma etapa. Um arquivo `CANCEL` no diretório de lock pausa a
preparação global e sinaliza o worker ativo para liberar recursos.

```mermaid
sequenceDiagram
    participant UI as Interface React
    participant API as Serviço C++/Drogon
    participant DB as SQLite
    participant SUP as Supervisor Python
    participant W as Worker da etapa
    UI->>API: POST de importação/reprocessamento
    API->>DB: persiste Job + evento
    API->>API: adquire lock e monta krk.worker/v1
    API->>SUP: inicia processo e mantém stdin aberto
    SUP->>W: inicia ambiente Python específico
    loop a cada 100 ms
        SUP->>SUP: mede processos, RSS, CPU e cancelamento
    end
    W->>W: produz result.json e artefatos
    W->>SUP: grava manifest.json e encerra
    SUP->>API: código de saída
    API->>API: valida contrato, hash, tamanho e caminhos
    API->>API: rename .partial para diretório final
    API->>DB: transação de etapa, Job, Track e eventos
    API-->>UI: WebSocket informa nova sequência
    UI->>API: GET /api/events?after=N e novo snapshot
```

## 5. Entrada por arquivo local

**Maturidade:** **Implementado**.

### 5.1 Recepção HTTP

`POST /api/imports/file` aceita exatamente um arquivo multipart e os campos
opcionais `title`, `artist` e `language`. O Drogon possui limite de corpo de
1 GiB; somente 1 MiB pode permanecer integralmente na memória, e o restante é
direcionado ao upload em disco.

Extensões aceitas: `.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`, `.mp4` e `.aac`.
A extensão é apenas uma triagem inicial. A aceitação real depende de `ffprobe` e
da decodificação completa posterior.

Antes de salvar em `staging`, o serviço exige aproximadamente:

$$
B_{livre} \ge 2B_{upload}+1\,MiB
$$

Essa verificação cobre a cópia temporária e a futura preservação. A normalização
faz sua própria estimativa mais precisa em uma etapa posterior.

O nome fornecido pelo usuário é preservado como proveniência, mas não determina
o caminho final. O staging recebe UUID e extensão normalizada, reduzindo colisões
e evitando que o nome do cliente controle diretórios internos.

### 5.2 Inspeção e ingestão

O upload cria um Job `file`, `queued`, com próxima etapa `inspect`. A inspeção
calcula SHA-256, tamanho e metadados. Após sucesso:

1. O serviço procura um Track com o mesmo SHA-256.
2. Se existir, acrescenta um novo Source, marca `duplicate=true` e conclui o Job.
3. Se não existir, copia o staging para `originals/<sha256>.<extensão>`.
4. Recalcula o SHA-256 do original gerenciado.
5. Cria Track, Source e Artifact do tipo `original`.
6. Enfileira `normalize`.

Depois que o diretório da tentativa de inspeção é validado e renomeado, essas
mudanças de catálogo e o avanço do Job ocorrem na mesma transação SQLite. A
cópia para `originals/` é uma operação de filesystem executada antes do
commit: SQLite não pode revertê-la. Uma falha de banco pode, portanto, deixar
um arquivo órfão recuperável, mas não um Track parcialmente confirmado.

O arquivo escolhido pelo usuário nunca é sobrescrito. Mesmo quando os metadados
declarados e as tags internas divergem, ambos podem ser preservados: título e
artista declarados têm precedência para apresentação; as tags continuam no
objeto `media`.

## 6. Entrada por link

**Maturidade:** identificação e aquisição **Implementadas**; disponibilidade de
serviços externos permanece variável.

### 6.1 Validação e normalização da URL

São aceitas somente URLs HTTPS, sem usuário/senha e sem porta diferente de 443,
nos hosts e formatos abaixo:

| Provedor | Formato inicial aceito | Uso |
| --- | --- | --- |
| YouTube | vídeo, short ou live com ID de 11 caracteres | Identificação e fonte efetiva de áudio. |
| Spotify | `open.spotify.com/track/<id>` | Identificação pública; não fornece o áudio. |
| Apple Music | faixa específica por `song` ou parâmetro `i` de álbum | Identificação pública; não fornece o áudio. |

Playlists, álbuns sem faixa selecionada e outras coleções retornam
`collection-not-supported`. A URL é reconstruída em forma canônica quando
possível.

### 6.2 Identificação pública

- Spotify consulta seu endpoint oEmbed e recupera principalmente o título.
- Apple Music consulta o iTunes Lookup pelo ID e país, recuperando título,
  artista e duração.
- Se identidade pública for insuficiente, o usuário pode fornecer título,
  artista ou um YouTube correspondente.

O sistema então consulta diretamente um vídeo YouTube ou executa busca
`ytsearch5:<título> <artista>`. Entradas live são descartadas. O título é
inspecionado por expressões indicativas de `ao vivo`, `cover`, `remix` e
`instrumental/karaokê`; essa classificação é apenas aparente.

O Job muda para `awaiting-confirmation`. Nada é baixado antes de o usuário
confirmar exatamente uma URL presente na lista de candidatos.

### 6.3 Download confirmado

O `yt-dlp` executa com playlist desativada, duas tentativas gerais, duas de
fragmento, duas de extrator, timeout de socket de 20 segundos e cache próprio
desabilitado. O runtime Node é informado explicitamente e componentes remotos de
JavaScript permanecem desativados. O limite máximo por arquivo é 1 GiB.

Sem vídeo, a preferência é `bestaudio/best`. Com vídeo, a seleção prioriza MP4
com vídeo e M4A; o FFmpeg remuxa para `video.mp4` e extrai `audio.m4a`.

Depois do download, o sistema verifica:

- existência de exatamente um arquivo final, sem `.part`/`.ytdl`;
- mesmo ID YouTube confirmado;
- conteúdo não live;
- decodificação integral;
- espaço livre mínimo de 512 MiB antes de começar;
- duração máxima configurável, padrão de uma hora;
- diferença de duração em relação ao candidato:

$$
|d_{obtida}-d_{confirmada}| \le \max(2\text{ s},0{,}03d_{confirmada})
$$

Também são registrados versões de `yt-dlp`, `yt-dlp-ejs` e Node, licença quando
informada pela fonte e a advertência de que disponibilidade não constitui
autorização de uso.

### 6.4 Taxonomia de falhas externas

| Código | Condição típica | Recuperação apresentada |
| --- | --- | --- |
| `access-limited` | HTTP 403/429, login, bot, idade ou geografia | Tentar depois ou importar arquivo local. |
| `source-unavailable` | vídeo privado, removido ou inexistente | Escolher outra gravação. |
| `timeout` | consulta excedeu o tempo | Repetir. |
| `download-interrupted` | fragmento/execução interrompida | Repetir mantendo a proveniência. |
| `network-error` | erro de rede não classificado | Verificar conexão. |
| `identification-incomplete` | faltam título ou fonte correspondente | Refinar título/artista/YouTube. |
| `recording-changed` | ID, estado live ou duração não coincide | Confirmar novamente. |
| `duration-limit` | duração acima do limite | Usar uma gravação dentro do escopo. |

## 7. Etapa 1 — inspeção

**Maturidade:** **Implementado**.

### Finalidade

Provar que há um stream de áudio decodificável, medir suas propriedades e
estabelecer a identidade de conteúdo que acompanhará todas as etapas.

### Entradas e saídas

- Entrada: arquivo em staging ou áudio adquirido.
- Saída `result.json`: `sha256`, `bytes` e `media`.
- `media`: duração, codec, sample rate, canais e tags do contêiner.

### Processo

O `ffprobe` usa `-show_format`, `-show_streams` e JSON. O primeiro stream cujo
`codec_type` é `audio` é selecionado. A duração do stream tem precedência; na
ausência dela, usa-se a duração do formato. A duração deve ser finita e positiva.

Em seguida, o FFmpeg decodifica o primeiro stream até o fim sem gerar arquivo:

```text
ffmpeg -nostdin -v error -xerror -err_detect explode \
       -i <entrada> -map 0:a:0 -f null -
```

`-xerror` e `-err_detect explode` convertem erros de decodificação em falha do
processo. Ver somente o cabeçalho não seria suficiente para descobrir corrupção
em uma região posterior da música.

### SHA-256

O hash é calculado incrementalmente, sem carregar a música inteira na memória:

$$
H_0=IV,\qquad H_{i+1}=SHA256Compress(H_i,bloco_i)
$$

O código C++ usa blocos de 65.536 bytes; o helper Python usa blocos de 1 MiB.
Ambos produzem o mesmo digest SHA-256 de 256 bits. O valor é identidade de
conteúdo e verificação de integridade, não autenticação criptográfica de autor.

### Falhas

Ausência de stream, duração zero/NaN/infinita, erro do ffprobe, erro de
decodificação, leitura incompleta ou alteração posterior do arquivo interrompem
o fluxo. Nenhum Track novo é publicado nesses casos.

## 8. Etapa 2 — normalização

**Maturidade:** **Implementado**.

### Finalidade

Produzir um WAV PCM previsível para os modelos, preservando o original e a linha
temporal. Na configuração do produto, `normalize()` é chamado com 44.100 Hz e
dois canais. O helper também aceita 16 kHz/mono em ensaios.

### Espaço necessário

PCM signed 16-bit usa dois bytes por amostra por canal. Para duração $T$,
sample rate $F_s$ e $C$ canais:

$$
B_{PCM}=T\,F_s\,C\,2
$$

O KRK acrescenta 10% de margem e 1 MiB:

$$
B_{estimados}=\lfloor T\,F_s\,C\,2\,1{,}1\rfloor+1\,MiB
$$

Exemplo para 180 s, 44.100 Hz e estéreo:

$$
B_{estimados}\approx180\times44100\times2\times2\times1{,}1+1.048.576
\approx35{,}97\,MB
$$

### Conversão

O FFmpeg seleciona `0:a:0`, remove vídeo, define canais e taxa de amostragem e
codifica como `pcm_s16le`. `-n` proíbe sobrescrever saída existente.

Antes da conversão, o original passa novamente por decodificação integral. Ao
final, o WAV é inspecionado e deve satisfazer:

$$
|T_{normalizado}-T_{original}|\le0{,}15\text{ s}
$$

Uma mudança maior invalidaria todos os tempos posteriores.

## 9. Etapa 3 — separação vocal e instrumental

**Maturidade:** **Implementado**, **Experimental** e com **Homologação pendente**.

### Sistema utilizado

O worker carrega `UVR_MDXNET_KARA_2.onnx` por `audio-separator` e exige o
`CPUExecutionProvider` do ONNX Runtime. O resultado esperado é exatamente:

- `vocals.wav`: estimativa do conjunto vocal;
- `instrumental.wav`: estimativa do acompanhamento.

Nomes de saída que não possam ser classificados nesses dois tipos fazem a etapa
falhar.

### Fundamento conceitual

Para uma janela $w[n]$ e avanço $h$, uma representação tempo-frequência típica é:

$$
X(m,k)=\sum_n x[n]w[n-mh]e^{-j2\pi kn/N}
$$

Uma rede de separação estima máscaras $M_v(m,k)$ e $M_i(m,k)$ para vocal e
instrumental:

$$
\hat V(m,k)=M_v(m,k)X(m,k),\qquad
\hat I(m,k)=M_i(m,k)X(m,k)
$$

Os sinais retornam ao tempo por uma transformada inversa com sobreposição e
soma. Essas equações explicam a família de técnicas; os detalhes internos do
modelo ONNX pertencem ao artefato e à biblioteca, não são reimplementados pelo
KRK.

### Parâmetros do adaptador

| Parâmetro | Valor | Observação |
| --- | --- | --- |
| `hop_length` | 1024 | Parâmetro do adaptador MDX. |
| `segment_size` | 256 | Segmentação aceita pelo backend. |
| `overlap` | 0,25 | Aceita intervalo de 0 a 0,75. |
| `batch_size` | 1 | Reduz pico de memória em CPU/8 GB. |
| `enable_denoise` | `false` | Evita transformação adicional não calibrada. |
| formato | WAV, 44.100 Hz | Facilita validação e reprodução. |

### Limites de qualidade

Separação é subdeterminada: voz e instrumentos compartilham frequências e
reverberação. Há dois erros especialmente importantes:

- **vazamento:** voz principal permanece no instrumental;
- **remoção excessiva:** backing vocals, efeitos ou instrumentos essenciais são
  removidos junto com a voz principal.

Hoje o KRK valida que os dois nomes possam ser classificados, que os arquivos
existam e que tamanho/SHA-256 coincidam com o manifesto. O adaptador solicita
WAV a 44,1 kHz, mas a etapa não executa ainda uma segunda decodificação integral
nem compara explicitamente a duração de cada stem com o normalizado. Essa é uma
lacuna de integridade a corrigir; não deve ser descrita como garantia existente.
Mesmo depois dessa validação estrutural, não seria possível inferir que o balanço
perceptual está correto. As regiões de `MIRROR` relatadas pelo usuário continuam
parte da homologação auditiva.

## 10. Etapa 4 — transcrição automática

**Maturidade:** **Implementado** e **Experimental**.

### Sistema e configuração

O produto usa `faster-whisper` com um modelo local `faster-whisper-small`:

| Opção | Valor atual |
| --- | --- |
| dispositivo | CPU |
| compute type | INT8 |
| threads | 2 |
| workers internos | 1 |
| beam size | 5 |
| timestamps por palavra | ativados |
| VAD | desativado na passagem inicial; usado para selecionar janelas de recuperação no vocal separado |
| contexto do segmento anterior | desativado |
| modelos remotos | proibidos |

O stem vocal é a entrada padrão. O modelo produz segmentos com `start`, `end`,
`text`, `avg_logprob`, `no_speech_prob` e, quando disponíveis, palavras com
probabilidade própria.

No worker do produto, o detector de atividade vocal avalia o vocal separado após a passagem inicial. O Small repete apenas as janelas vocais sem texto, com o descarte por silêncio desativado. Se ainda houver lacunas ou segmentos de baixa confiança, o Turbo instalado localmente tenta essas janelas depois de o Small liberar o modelo. O worker restaura os tempos no relógio da gravação e rejeita sobreposições com segmentos preservados. O Turbo pode substituir um segmento fraco se cobrir a maior parte da mesma ocorrência. Cada recuperação informa o modelo e a quantidade de segmentos aceitos. A confiança do modelo continua sendo um filtro experimental.

O perfil experimental `transcription.segmentation: "vocal-rms"` escolhe os cortes pela energia do vocal separado. `transcription.language_mode: "track"` usa a língua selecionada para a faixa e `"window-auto"` detecta a língua a cada janela. Com `transcription.audio_source: "original"`, as mesmas janelas são aplicadas à mixagem normalizada, somente na etapa de transcrição. O worker conserva o relógio da gravação e registra os limites e idiomas observados. O perfil usa o filtro normal de silêncio e temperatura zero, que desativa a amostragem aleatória do decodificador. A configuração padrão continua com `"native"` enquanto a acurácia dessas variantes estiver em avaliação. [Método e ensaio](research/melhorias-reconhecimento-de-canto.md)

Para medir erros por tipo de trecho, `scripts/evaluate_lyric_excerpts.py` compara o `result.json` da etapa de transcrição com uma referência `krk.lyric-excerpts/v1`. A referência deve conter `recording_sha256`, `duration`, `reviewer`, `reviewed: true`, `independent: true` e uma lista `excerpts`. Cada recorte tem `start`, `end` e `kind` (`ja`, `en`, `pt`, `mixed` ou `instrumental`). Recortes cantados exigem `text` revisado e podem ter `alternatives` com grafias equivalentes validadas. O avaliador apresenta as taxas literal e tolerante e conta os caracteres emitidos nos instrumentais. As alternativas revisadas entram somente na avaliação.

### Funcionamento conceitual

O áudio é convertido em representação espectral e codificado por um Transformer.
Um decoder autoregressivo estima tokens condicionados ao áudio e aos tokens já
escolhidos:

$$
P(y\mid x)=\prod_{t=1}^{L}P(y_t\mid y_{<t},x)
$$

Beam search mantém até cinco hipóteses por passo e busca uma sequência de alta
probabilidade acumulada. INT8 reduz memória e custo de multiplicações, mas pode
alterar discretamente a inferência em relação a float16/float32.

As métricas diagnósticas atuais são médias aritméticas:

$$
\overline{\log P}=\frac{1}{S}\sum_{s=1}^{S}avg\_logprob_s
$$

$$
\overline{P_{silêncio}}=\frac{1}{S}\sum_{s=1}^{S}no\_speech\_prob_s
$$

Esses valores são confiança interna do modelo, não precisão medida contra uma
transcrição independente.

### Omissões e alucinações

Canto contém vibrato, melismas, pronúncia estilizada, mixagem e sobreposição. O
ASR pode omitir uma frase cantada, repetir texto, interpretar instrumentos como
fala ou produzir texto plausível sem correspondência acústica. Por isso:

- texto ASR nunca substitui silenciosamente uma letra hash-keyed;
- regiões não observadas não recebem tempo por interpolação;
- o produto não considera uma taxa de confiança do modelo como aprovação.

## 11. Letras, identidade e proveniência

**Maturidade:** associação local **Implementada**; provedores externos e precisão
permanecem **Experimentais**.

### 11.1 Manifesto de letra

Uma letra local é encontrada por `lyrics/<source_sha256>.json`. O manifesto de
texto aceita apenas os campos definidos pelo contrato, entre eles:

```json
{
  "schema": "krk.stage1/v1",
  "kind": "lyrics",
  "source_sha256": "<hash da gravação>",
  "source": "https://fonte.example/faixa",
  "provider": "provedor",
  "authorized": false,
  "conditions": "uso experimental local",
  "version": "1",
  "text_file": "<arquivo UTF-8 relativo>"
}
```

O texto deve ser UTF-8, não vazio e ter no máximo 100.000 caracteres. Caminhos
são resolvidos dentro do diretório do manifesto. Campos de anotação musical são
proibidos nesse contrato para impedir que dados de avaliação contaminem a
preparação.

O hash do texto usa JSON canônico (`sort_keys=true`, sem NaN e preservando
Unicode) antes do SHA-256. O status de autorização externa continua `false` até
existir comprovação do titular ou do provedor.

### 11.2 Escolha do texto

O sistema compara a letra candidata com a transcrição por distância de edição.
Se o manifesto estiver vinculado exatamente ao SHA-256 da gravação, o texto é
mantido mesmo quando o ASR discorda, mas recebe `candidate-mismatch`. Isso trata
o hash da gravação como sinal de identidade superior a um ASR ruidoso, sem
fingir que a divergência não existe.

Sem vínculo exato, a letra só é aceita se o erro estiver abaixo do limite
exploratório, atualmente 0,35 por padrão.

Para sequências $A$ e $B$, a distância de Levenshtein satisfaz:

$$
D(i,j)=\min\begin{cases}
D(i-1,j)+1 & \text{remoção}\\
D(i,j-1)+1 & \text{inserção}\\
D(i-1,j-1)+[A_i\ne B_j] & \text{substituição}
\end{cases}
$$

A taxa de erro é:

$$
ER=\frac{D(A,B)}{|A|}
$$

- **WER:** $A$ e $B$ são palavras normalizadas.
- **CER:** $A$ e $B$ são caracteres/unidades normalizadas; no japonês, espaços
  são removidos e caracteres alfanuméricos são comparados individualmente.

NFKC e `casefold` servem à comparação. A superfície original da letra não é
reescrita com essa forma normalizada.

### 11.3 Referências temporizadas opcionais

Há parsers implementados e testados para LRC/ELRC, SRT, ASS/SSA, TTML, MIDI e
UltraStar `.txt` v1. O parser UltraStar aceita arquivos UTF-8 (com ou sem BOM),
limita cada linha a 64 KiB e o arquivo a 8 MiB, exige BPM finito e valida todos
os intervalos contra a duração informada. TTML com DTD ou entidades é rejeitado.
MIDI exige track monofônica explícita quando mais de uma contém notas; UltraStar
exige seleção explícita da voz quando o chart contém mais de uma. Charts com o
header legado `#RELATIVE` são rejeitados, pois sua semântica temporal não está
implementada e ignorá-lo poderia deslocar incorretamente todas as notas.

No formato [UltraStar v1](https://github.com/UltraStar-Deluxe/format/blob/main/The%20UltraStar%20File%20Format%20%28v1%29.md),
os eventos estão em beats e o BPM declarado é implicitamente multiplicado por
quatro. Para cada nota de início $b$ e duração $d$ beats, BPM declarado $p$,
GAP $g$ em milissegundos e offset externo $o$ em segundos, o parser calcula:

$$
t_{início}=o+\frac{g}{1000}+b\frac{60}{4p},\qquad
t_{fim}=o+\frac{g}{1000}+(b+d)\frac{60}{4p}.
$$

O pitch publicado no chart é relativo a C4; a conversão para MIDI nominal é
$MIDI=60+pitch$. Somente notas cantáveis `:` e `*` viram eventos melódicos;
rap, freestyle e outros tipos não são tratados como pitch. A saída não copia o
texto silábico do chart. Isso mede aderência a notas nominais e tempos anotados,
não frequência vocal exata nem identidade da voz capturada. Charts não provam
que correspondem à gravação: a associação ao SHA-256 exato e a revisão humana
continuam obrigatórias antes de uso em avaliação.

**Planejado:** os endpoints aparecem no OpenAPI, mas o serviço C++ e a interface
ainda não conectam completamente esses arquivos ao pipeline. O parser é uma
ferramenta local; os charts não participam automaticamente da publicação atual.

## 12. Etapa 5 — sincronização observada

**Maturidade:** contrato e algoritmo **Implementados**; precisão
**Experimental**, com **Homologação pendente**.

### 12.1 Contrato `krk.timeline/v2`

O alinhamento separa quatro conceitos:

1. superfície da linha, imutável;
2. tokens e leituras linguísticas;
3. observações acústicas do ASR;
4. decisão de que uma observação ancora uma linha.

Cada linha começa como `unmatched`, `start=null`, `end=null` e motivo
`no-observed-match`. Pontuação e espaços são preservados, mas marcados como não
temporizados. Uma linha só se torna `aligned` se houver evidência acústica
compatível.

O worker pode preencher com alinhamento acústico CTC uma linha única e sem tempo em uma lacuna de até 12 s, quando o manifesto autoriza a letra e identifica a gravação pelo SHA-256. CTC compara o texto fornecido com as unidades acústicas do áudio. Linhas que misturam japonês e inglês exigem evidências compatíveis dos dois modelos e na ordem cantada. A versão exibida preserva a grafia da fonte. A recuperação acrescenta tempos de linha e preserva os tempos de token como indefinidos. Linhas repetidas ou lacunas com várias linhas continuam dependendo das observações que as desambiguem. A aprovação permanece sujeita às métricas independentes.

### 12.2 Tokenização sem perda

O texto é percorrido por code points e dividido em:

- sequências japonesas;
- sequências alfanuméricas latinas;
- combining marks ligados à sequência anterior;
- espaços consecutivos;
- pontuação individual.

A propriedade central é:

$$
surface_{linha}=\bigoplus_{i=1}^{n}surface_{token_i}
$$

onde $\oplus$ é concatenação exata. Se um tokenizer externo não preservar essa
igualdade, o KRK recua para um token único contendo a linha inteira.

### 12.3 Formação de candidatos

Para cada linha, o algoritmo examina grupos de um a três segmentos ASR
consecutivos. Um grupo é descartado se:

- sua duração exceder 12 s;
- houver gap maior que 1,5 s;
- os segmentos se sobrepuserem por mais de 50 ms;
- o intervalo estiver fora da gravação;
- o texto observado estiver vazio.

O texto de ambos os lados é normalizado por NFKC, `casefold` e remoção do que não
é letra ou número. A similaridade usa `lyric-align` quando instalado ou
`SequenceMatcher` como fallback determinístico. Os thresholds atuais são:

$$
score>\begin{cases}
0{,}55,&\text{linha japonesa}\\
0{,}65,&\text{demais linhas}
\end{cases}
$$

Candidatos acústicos sobrepostos são tratados como a mesma evidência; apenas o
de maior score permanece.

### 12.4 Ordem global e programação dinâmica

Escolher localmente o melhor candidato de cada linha pode inverter versos. O KRK
constrói caminhos monotônicos. Para cada caminho $p$:

$$
valor(p)=\left(n_{âncoras}(p),\sum_{a\in p}score_a\right)
$$

A comparação é lexicográfica: maximiza primeiro o número de linhas ancoradas e,
em empate, a soma dos scores. Só são mantidos os 32 melhores caminhos parciais
para limitar custo e memória.

Linhas de texto únicas são resolvidas primeiro. Para uma linha repetida, o
algoritmo considera o intervalo entre âncoras únicas anterior e seguinte. Ele só
atribui repetições quando a quantidade de observações dentro desse intervalo é
exatamente igual à quantidade de ocorrências esperadas. Caso contrário, todas
permanecem sem tempo.

### 12.5 Métricas estruturais

Para $L$ linhas-fonte e $A$ linhas ancoradas:

$$
line\_coverage=\frac{A}{L}
$$

$$
alignment\_mean\_score=\frac{1}{A}\sum_{i=1}^{A}score_i
$$

A mediana é o elemento central da lista ordenada de scores implementada. O
manifesto também registra o número de passes de observação distintos. Essas
métricas descrevem estrutura, não erro temporal contra verdade independente;
`timing_measurement` permanece `unverified`.

### 12.6 Por que não há rateio proporcional

Uma letra inteira distribuída uniformemente pela duração pode parecer completa,
mas cria tempos sem observação. O produto v2 proíbe isso. O algoritmo antigo
permanece apenas na CLI compatível do laboratório v1. Assim, uma omissão do ASR
vira uma lacuna visível em vez de uma sincronização falsa.

## 13. Etapa 6 — referência melódica

**Maturidade:** **Implementado**, **Experimental** e com **Homologação pendente**.

### 13.1 Preparação do sinal

O stem vocal é decodificado pelo FFmpeg para PCM `float32` little-endian, mono,
16 kHz. Se $x[n]$ são as amostras e $F_s=16000$, o instante da amostra é:

$$
t_n=\frac{n}{F_s}
$$

O hop atual é 160 amostras:

$$
\Delta t=\frac{160}{16000}=0{,}01\text{ s}=10\text{ ms}
$$

Há, portanto, até 100 observações de altura por segundo antes dos filtros.

### 13.2 pYIN

O `librosa.pyin` recebe frames de 2048 amostras, hop 160 e faixa
65,4–1396,9 Hz. O áudio é processado em chunks de 30 s com 2048 amostras de
contexto sobreposto nas bordas; somente frames pertencentes ao miolo lógico do
chunk são mantidos, evitando duplicação.

pYIN deriva candidatos de periodicidade e aplica um modelo probabilístico para
selecionar trajetórias de frequência. O KRK preserva separadamente:

- `f0`: frequência fundamental candidata;
- `voiced`: decisão de vozeamento do detector;
- `native_confidence`: probabilidade nativa;
- `eligible`: resultado da política versionada.

### 13.3 TorchCrepe

TorchCrepe recebe o mesmo PCM, modelo `full`, batch 512 e decoder Viterbi. A
periodicidade passa por filtro de silêncio em −80 dB e histerese com limites
0,19/0,31. Um frame só é considerado voiced pelo adaptador quando periodicidade
é pelo menos 0,31 e há frequência finita.

Histerese usa um limiar alto para iniciar uma região e um limiar baixo para
mantê-la, reduzindo alternância rápida perto da fronteira. Viterbi busca uma
trajetória global de alta probabilidade em vez de escolher independentemente o
pico de cada frame.

### 13.4 Energia RMS

Para uma pequena janela de $N=2048$ amostras:

$$
RMS=\sqrt{\frac{1}{N}\sum_{i=1}^{N}x_i^2}
$$

O gate atual exige `RMS >= 0,01`. Esse valor rejeita regiões muito fracas, mas
não prova presença de voz principal.

### 13.5 Contrato de frame

`krk.pitch-frame/v2` exige tempo finito e não negativo, frequência nula ou entre
20 e 5000 Hz, detector conhecido, confiança nativa entre 0 e 1, vozeamento
booleano e versão da política.

Um frame de detector é elegível quando:

$$
eligible=voiced\land f_0\ne null\land confidence\ne null
\land confidence\ge threshold_{detector}
$$

Thresholds atuais: 0,35 para pYIN e 0,31 para TorchCrepe.

### 13.6 Fusão dos detectores

Para cada frame pYIN, procura-se o frame TorchCrepe mais próximo em até 15 ms.
A diferença de altura é medida em cents:

$$
cents(f_a,f_b)=1200\log_2\left(\frac{f_a}{f_b}\right)
$$

Uma oitava equivale a 1200 cents; um semitom temperado, a 100 cents. Se a
diferença absoluta exceder 80 cents, o candidato recebe `lead_status=ambiguous`.

Quando ambos são finitos e concordam, a fusão usa a média geométrica:

$$
f_{fusão}=\sqrt{f_{pyin}f_{crepe}}
=2^{\frac{\log_2f_{pyin}+\log_2f_{crepe}}{2}}
$$

Essa média é natural em uma escala logarítmica de pitch. A confiança combinada
é o mínimo das duas confianças, e vozeamento/elegibilidade exigem que ambos os
detectores concordem. A concordância ainda não identifica qual fonte sonora
gerou o pitch.

### 13.7 Classificação de voz principal

Um frame é excluído na primeira condição aplicável:

1. frequência ausente ou fora de 20–5000 Hz;
2. não voiced;
3. detector desconhecido;
4. confiança abaixo do threshold;
5. ineligível na política nativa;
6. RMS abaixo de 0,01;
7. `lead_status` diferente de `probable`;
8. divergência acima de 80 cents.

Os motivos são persistidos, permitindo distinguir silêncio, baixa confiança,
desacordo e ambiguidade de fonte.

### 13.8 Segmentação em eventos

Frames elegíveis são agrupados enquanto:

$$
t_i-t_{i-1}\le\Delta t_{mediano}+0{,}03\text{ s}
$$

e

$$
|cents(f_i,f_{i-1})|\le80
$$

Um frame ineligível encerra o grupo. Eventos menores que 80 ms são descartados.
Para os restantes:

- início = tempo do primeiro frame;
- fim = tempo do último frame + hop mediano;
- pitch representativo = mediana das frequências;
- curva = todos os pares `(t, f0_hz)`;
- confiança por detector = média aritmética das confianças disponíveis.

Conversão do pitch mediano para nota MIDI fracionária:

$$
MIDI=69+12\log_2\left(\frac{f}{440}\right)
$$

Valores fracionários preservam desvios de afinação. A prévia desenha somente
eventos `probable` e `eligible`, não a curva F0 bruta.

### 13.9 Métricas da etapa

Para $F$ frames, $V$ voiced e $E$ elegíveis:

$$
melody\_voiced\_ratio=\frac{V}{F},\qquad
melody\_eligible\_ratio=\frac{E}{F}
$$

Também são registrados confiança média dos voiced, número de eventos, proporção
de frames elegíveis cobertos e proporções de desacordo/ambiguidade.

## 14. Etapa 7 — leitura japonesa

**Maturidade:** **Implementado** e **Experimental**.

Para idiomas diferentes de japonês, a etapa retorna lista vazia, métrica de
desconhecidos zero e `applicable=false`.

No japonês, SudachiPy usa o dicionário Core e `SplitMode.C`. Unidades alinhadas
são agrupadas enquanto o gap entre elas não excede um segundo. O texto de cada
grupo é concatenado e tokenizado contextualmente.

Cada token preserva:

- superfície original;
- leitura do dicionário quando aplicável;
- intervalo externo coberto;
- `unknown`/`ambiguous` para OOV;
- fonte `dictionary`;
- `reviewed=false`.

Existem hoje duas representações que não devem ser confundidas:

- `lyrics_lines[].tokens`, criado pelo alinhamento v2, reconstrói exatamente a
  linha e preserva japonês, latim, espaços, pontuação e combining marks; nessa
  chamada do produto ele ainda não recebe o parser Sudachi;
- `reading[]`, criado nesta etapa, usa somente unidades que o alinhamento
  observou, agrupa-as e aplica Sudachi; tokens compostos apenas por whitespace
  são descartados e a lista ainda não é mesclada de volta aos tokens imutáveis
  das linhas.

Assim, a preservação Unicode da letra está implementada no contrato de linha e
a leitura contextual está implementada como artefato separado, mas a projeção
final de furigana exclusivamente sobre tokens japoneses preservados ainda é
**Planejada** para a integração API/UI. O documento não apresenta essa junção
como pronta.

Para $U$ tokens desconhecidos entre $N$ tokens:

$$
reading\_unknown\_ratio=\frac{U}{N}
$$

No contrato de linhas v2, letras latinas, espaços e pontuação não recebem
furigana. Quando o alinhamento acústico existe somente no nível da linha, os
tokens do artefato de leitura podem herdar o escopo externo, mas o sistema não
subdivide uniformemente o intervalo para fingir tempos silábicos.

Leituras japonesas dependem de contexto, nomes, ateji e pronúncia artística. Uma
leitura de dicionário é candidata; apenas uma referência revisada pode medi-la.

## 15. Etapa 8 — montagem, validação e publicação

**Maturidade:** **Implementado**; aprovação musical está condicionada às
medições independentes.

### 15.1 Revalidação das entradas

Antes de montar `prediction.json`, o worker `publish` recebe os `result.json` de
todas as seis etapas de preparação e o SHA-256 esperado de cada um. Qualquer
divergência interrompe a publicação.

O validador exige:

- duração finita e positiva;
- palavras ordenadas, não vazias e dentro de `duration + 20 ms`;
- frames com tempos estritamente crescentes;
- frequências nulas ou entre 20 e 5000 Hz;
- contratos, detectores, flags e confianças válidos;
- eventos melódicos ordenados, não sobrepostos, com curva não vazia;
- somente evento `probable` pode ser `eligible`.

### 15.2 `krk.prediction/v2`

O documento consolidado contém:

```json
{
  "schema": "krk.prediction/v2",
  "kind": "prediction",
  "track_id": "<uuid>",
  "version": "candidate-1",
  "duration": 180.0,
  "time_base": "recording-start-seconds",
  "words": [],
  "lyrics_lines": [],
  "alignment": { "schema": "krk.timeline/v2" },
  "reading": [],
  "melody": [],
  "melody_events": [],
  "metrics": {},
  "quality": { "schema": "krk.quality/v1" },
  "decision": "inconclusive"
}
```

Todos os tempos usam segundos relativos ao começo da gravação original.

### 15.3 Métricas com referência independente

As referências de avaliação possuem trechos revisados e regiões explicitamente
incertas. Só entram no cálculo frames/palavras dentro dos trechos revisados e
fora das incertezas.

#### Texto

WER e CER usam a distância de edição descrita anteriormente.

#### Tempo

Somente fronteiras de unidades textuais que `SequenceMatcher` identifica nos
dois lados são comparadas. Para cada começo/fim compartilhado:

$$
e_t=|t_{predito}-t_{referência}|
$$

Se há $N$ palavras de referência e $K$ fronteiras comparáveis:

$$
timing\_coverage=\frac{K}{2N}
$$

Mediana e P95 são calculados por interpolação linear. Para valores ordenados e
$i=(n-1)q$:

$$
P_q=x_{\lfloor i\rfloor}+
(x_{\lceil i\rceil}-x_{\lfloor i\rfloor})(i-\lfloor i\rfloor)
$$

#### Melodia

Para cada frame voiced da referência, procura-se o frame predito mais próximo em
até 50 ms. O erro absoluto é:

$$
e_f=\left|1200\log_2\left(\frac{f_{predita}}{f_{referência}}\right)\right|
$$

Para ignorar diferenças puras de oitava:

$$
e_{oitava}=\left|(e_f+600)\bmod1200-600\right|
$$

Com $M$ pares encontrados e $R$ frames voiced na referência:

$$
melody\_coverage=\frac{M}{R}
$$

O sistema relata as medianas do erro normal e invariante de oitava.

#### Leitura e regiões instrumentais

`reading_cer` compara a concatenação das leituras revisadas com a predição. A
métrica `instrumental_word_count` conta palavras preditas cujo início cai em
trechos marcados como instrumentais, detectando texto espúrio onde não deveria
haver canto anotado.

### 15.4 Gate de qualidade

O gate só pode aprovar quando o conjunto de limites contém:

- `reviewed=true`;
- revisor identificado;
- versão não vazia;
- pelo menos um limite;
- valor confiável para cada métrica exigida.

Para uma métrica $m$ com limites opcionais $l_{min}$ e $l_{max}$:

$$
pass(m)=(l_{min}\text{ ausente}\lor m\ge l_{min})\land
(l_{max}\text{ ausente}\lor m\le l_{max})
$$

| Situação | Decisão |
| --- | --- |
| Alguma métrica fora dos limites | `rejected` |
| Nenhuma falha, mas limite ou medição ausente | `inconclusive` |
| Todas presentes, revisadas e dentro dos limites | `approved` |

`krk.quality/v1` separa `text`, `alignment`, `reading` e `melody`. Para idioma não
japonês, leitura é `not-applicable`. Uma dimensão sem medição independente é
`unverified`, mesmo que cobertura ou confiança interna sejam altas.

Se não existir texto temporizado ou nenhum frame possuir F0, a decisão é
`rejected` com motivo explícito. Com filtros atuais `uncalibrated-1`, a saída
normal é `inconclusive` e o Track fica `blocked`.

### 15.5 Publicação no catálogo

Após o worker finalizar:

1. o serviço valida `krk.worker/v1`, Job, Attempt e etapa;
2. valida todos os caminhos dentro de `.partial`;
3. recalcula tamanho e SHA-256;
4. renomeia o diretório para o UUID definitivo;
5. registra os artefatos `vocals`, `instrumental` e `prediction`;
6. persiste Publication e estados em transação;
7. emite eventos para atualização da interface.

Se já houver publicação `approved`, uma tentativa nova não aprovada vai para
`experimental_publication`; a versão aprovada continua disponível. Isso impede
que uma regressão retire uma música pronta do catálogo.

## 16. Cache, invalidação e reprocessamento

### 16.1 Identidade de execução no laboratório

O fingerprint é SHA-256 do JSON canônico que inclui:

- etapa e argumentos;
- hash da entrada e do original;
- configuração sem caminhos nativos irrelevantes;
- inventário e hashes dos modelos;
- hash do código dos módulos;
- runtime Python e versões de pacotes;
- proveniência/hash da letra;
- versão do FFmpeg;
- contrato de schema.

Formalmente:

$$
cacheKey=SHA256(JSON_{canônico}(identidade))
$$

No serviço, o Job preserva `steps` e `cache_config`. Reprocessamento reutiliza
etapas somente se a configuração completa continuar igual e cada artefato ainda
possuir tamanho e SHA-256 registrados.

### 16.2 Invalidação em cascata

```mermaid
flowchart LR
    N[normalize] --> S[separate]
    S --> T[transcribe]
    T --> A[align]
    A --> M[melody]
    M --> R[reading]
    R --> P[publish]
    X["primeira etapa inválida"] -. remove cache .-> X2["ela e todas as dependentes"]
```

Antes de iniciar uma etapa, o serviço percorre todas as anteriores. Ao encontrar
a primeira inválida, muda `next` para ela e remove seu registro e os registros
dependentes. Resultados anteriores íntegros permanecem reutilizáveis.

Uma alteração do original gerenciado é fatal: o serviço recalcula seu SHA-256
antes das etapas de preparação e exige igualdade com `source_sha256`.

## 17. Supervisão, cancelamento e recuperação

### 17.1 Um processo por etapa

O serviço inicia `workers/supervise.py` com o Python base; o supervisor inicia
`workers/entry.py` usando o ambiente específico da etapa. O descritor stdin liga
o ciclo de vida do supervisor ao serviço. Byte recebido ou EOF significa que o
dono morreu ou solicitou encerramento.

O processo da etapa começa em nova sessão/grupo no POSIX. No Windows, há wrapper
e finalização equivalente. A função de término envia SIGTERM ao grupo, espera
dois segundos e usa SIGKILL se necessário. O C++ mantém o pipe e, após uma curta
espera, também força o processo supervisor se ele não encerrar.

### 17.2 Recursos

A cada aproximadamente 100 ms, o supervisor registra em `resources.jsonl`:

- RSS agregado dos processos observados;
- CPU user + system;
- memória física total/disponível/usada;
- swap usada e contadores de entrada/saída;
- PIDs observados;
- CPU do sistema;
- tempo decorrido.

`supervision.json` consolida status, código de saída, duração, pico de RSS e uma
amostra após o encerramento.

### 17.3 Reinício

Na inicialização, Jobs em `processing` ou `importing` voltam para `queued`. A
tentativa ativa recebe `interrupted`. A mensagem informa que o sistema verificará
artefatos antes de retomar. Como cada etapa é revalidada por hash e tamanho, uma
saída parcial ou adulterada não é reutilizada.

### 17.4 Cancelamento

- Job ainda na fila: muda imediatamente para `cancelled`.
- Job ativo: fecha o pipe do supervisor; ele encerra a árvore.
- Download cancelado: usa código específico `download-interrupted`.
- Pausa global: devolve o Job para `queued` em vez de considerá-lo falha.

Resultados completos de etapas anteriores permanecem. O diretório parcial da
etapa interrompida nunca é publicado.

## 18. Segurança e fronteiras de confiança

### 18.1 API administrativa local

O serviço escuta apenas `127.0.0.1`. Cada requisição deve ter peer loopback,
Host `127.0.0.1`, `localhost` ou `[::1]`, Origin vazio ou explicitamente
allowlisted e `Sec-Fetch-Site` diferente de `cross-site`. Métodos mutáveis também
exigem `X-KRK-Client: web`.

Respostas incluem:

- `X-Content-Type-Options: nosniff`;
- `X-Frame-Options: DENY`;
- `Referrer-Policy: no-referrer`;
- `Cache-Control: no-store`;
- Content Security Policy restrita a `self`, mídia local/blob e sem frames.

### 18.2 Arquivos e caminhos

- uploads recebem nome interno aleatório;
- extensões são allowlisted, mas conteúdo passa por FFmpeg;
- caminhos de artefato devem permanecer dentro da raiz gerenciada;
- arquivos são servidos por UUID, nunca por caminho informado pelo cliente;
- cada leitura recalcula tamanho e SHA-256;
- HTTP Range aceita um intervalo por requisição e retorna 416 para formato ou
  limites inválidos;
- referências textuais possuem limite de 8 MiB e XML com DTD é recusado.

### 18.3 Rede e modelos

Aquisição externa é isolada das etapas de preparação. Durante inferência são
definidos `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, telemetria Hugging Face
desativada e `CUDA_VISIBLE_DEVICES=-1`. Em modo offline, conexões Python também
são bloqueadas. Modelos precisam existir localmente e seus hashes fazem parte da
identidade experimental.

Erros internos completos vão para logs locais; a API responde mensagem genérica
em falhas inesperadas, evitando expor stack trace ao navegador.

## 19. Eventos e atualização da interface

O serviço mantém uma sequência monotônica na tabela `events`. `GET /api/events`
aceita `after` e devolve até 500 eventos posteriores. O WebSocket
`/api/events/ws` não transporta o estado completo: envia `krk.events/v1` com a
sequência atual. O cliente então busca eventos/snapshot pela API, permitindo
recuperação após desconexão sem depender de mensagens transitórias.

Artefatos de áudio e vídeo aceitam HTTP Range, necessário para seek. A prévia
exibe original e, quando publicados, vocal/instrumental. Letras ou notas só
entram na apresentação validada se `krk.prediction/v2`, `krk.quality/v1` e a
dimensão correspondente estiverem `passed`. Resultados bloqueados continuam
acessíveis como referência experimental com avisos.

## 20. Contratos versionados

| Contrato | Produtor | Consumidor | Papel |
| --- | --- | --- | --- |
| `krk.worker/v1` | serviço/worker | ambos | Job, Attempt, evento final e manifesto de artefatos. |
| `krk.pitch-frame/v2` | detectores | melodia, validação e laboratório | F0, confiança nativa e elegibilidade versionada. |
| `krk.timeline/v2` | alinhamento | predição e UI | linhas, observações, algoritmo e ausência de timing sintético. |
| `krk.melody/v1` | segmentador | publicação e UI | eventos monofônicos candidatos à voz principal. |
| `krk.quality/v1` | publicação | catálogo e UI | status independente de texto, tempo, leitura e melodia. |
| `krk.prediction/v2` | publicação | UI e futuras sessões | documento consolidado da preparação. |
| `krk.events/v1` | serviço | UI | notificação de mudança de sequência. |

Os exemplos seguintes são deliberadamente mínimos: mostram as chaves que
definem a identidade de cada contrato, sem substituir os validadores do código.

### 20.1 Trabalho, manifesto e evento do worker

Entrada criada pelo serviço:

```json
{
  "schema": "krk.worker/v1",
  "job_id": "<uuid-do-job>",
  "attempt_id": "<uuid-da-tentativa>",
  "stage": "normalize",
  "output": "<raiz>/attempts/<uuid>.partial",
  "audio": "<raiz>/originals/<sha256>.wav",
  "config": { "version": "candidate-1", "offline": true, "threads": 2 }
}
```

Manifesto criado apenas após a etapa produzir seu `result.json`:

```json
{
  "schema": "krk.worker/v1",
  "job_id": "<uuid-do-job>",
  "attempt_id": "<uuid-da-tentativa>",
  "stage": "normalize",
  "data": { "schema": "krk.stage1/v1", "kind": "artifact" },
  "artifacts": [
    { "path": "normalized.wav", "sha256": "<sha256>", "bytes": 1234 },
    { "path": "result.json", "sha256": "<sha256>", "bytes": 567 }
  ]
}
```

O stdout emite uma linha `{"schema":"krk.worker/v1","event":"complete",
"stage":"normalize"}`. Em erro, `event` é `error`; essa linha é diagnóstica.
O serviço decide sucesso pelo código do processo e pela validação do manifesto.

### 20.2 Frame de pitch

```json
{
  "contract": "krk.pitch-frame/v2",
  "t": 10.25,
  "f0": 440.0,
  "native_confidence": 0.82,
  "voiced": true,
  "eligible": true,
  "detector": "pyin",
  "policy_version": "experimental-3"
}
```

`eligible` pertence à política daquele detector. A elegibilidade final para
um evento de voz principal ainda aplica RMS, concordância entre detectores e
`lead_status`.

### 20.3 Timeline e linhas

```json
{
  "alignment": {
    "schema": "krk.timeline/v2",
    "source": "observed-asr",
    "synthetic_timing": false,
    "algorithm_version": "observed-lines-v2",
    "passes": [{ "id": "pass-0", "segment_count": 1 }]
  },
  "lyrics_lines": [
    {
      "id": "<id-estável>",
      "ordinal": 0,
      "surface": "exemplo sintético",
      "start": null,
      "end": null,
      "status": "unmatched",
      "reason": "no-observed-match",
      "tokens": []
    }
  ]
}
```

A linha sem observação demonstra que `null` é um resultado válido e
informativo, não um campo que deva ser preenchido por rateio.

### 20.4 Evento melódico

```json
{
  "schema": "krk.melody/v1",
  "contract": "krk.melody/v1",
  "id": "note-0001",
  "start": 10.25,
  "end": 10.43,
  "pitch_hz_median": 440.0,
  "pitch_midi_float": 69.0,
  "curve": [{"t": 10.25, "f0_hz": 439.8}],
  "confidence": {"pyin": 0.82, "torchcrepe": 0.91},
  "source": "lead-vocal-candidate",
  "lead_status": "probable",
  "eligibility": "eligible"
}
```

O exemplo é sintético e não reproduz uma música protegida.

### 20.5 Qualidade e decisão

```json
{
  "schema": "krk.quality/v1",
  "text": { "status": "unverified", "reasons": ["sem referência independente"] },
  "alignment": { "status": "unverified", "reasons": ["sem erro temporal medido"] },
  "reading": { "status": "not-applicable", "reasons": [] },
  "melody": { "status": "failed", "reasons": ["limite revisado excedido"] }
}
```

Os status dimensionais aceitos pela UI são `passed`, `failed`, `unverified` e
`not-applicable`. A decisão agregada em `krk.prediction/v2` usa `approved`,
`rejected` ou `inconclusive`.

### 20.6 Notificação WebSocket

```json
{
  "schema": "krk.events/v1",
  "sequence": 42
}
```

A notificação não carrega o Job nem o Track. O cliente usa `sequence` para
consultar `/api/events?after=<sequência-anterior>` e depois reconcilia seu
snapshot.

## 21. Estado real de MIRROR

**Implementação:** o fluxo executa. **Qualidade musical:** não homologada.

Na reavaliação registrada em 11/09/2026:

| Evidência | Resultado |
| --- | ---: |
| linhas-fonte | 59 |
| linhas ancoradas por observação acústica | 20 |
| cobertura estrutural | 33,9% |
| eventos melódicos produzidos | 55 |
| frames voiced | 44,42% |
| frames elegíveis | 6,86% |
| divergência/ambiguidade entre detectores | 60,56% |
| cobertura dos frames elegíveis pelos eventos | 64,72% |

A baixa cobertura textual significa que o ASR não observou com segurança grande
parte da letra. A divergência melódica mostra que os detectores frequentemente
discordam ou encontram fontes ambíguas. O comportamento correto é manter a faixa
`Bloqueada`, mostrar a letra de referência separadamente e não apresentar tempos
ou notas como verdade.

Esses números não são erro contra ground truth: são diagnósticos internos. Para
homologar, ainda é necessário comparar com texto, tempos e melodia revisados e
independentes.

## 22. Capacidades futuras claramente separadas

### 22.1 Referências importadas pela interface — **Planejado**

Conectar LRC/ELRC, SRT, ASS/SSA, TTML e MIDI aos endpoints e telas; persistir
vínculo, offset, track selecionada e invalidação apenas das etapas dependentes.

### 22.2 Comparação formal de Whisper — **Homologação pendente**

Executar `small`, `large-v3-turbo` e `large-v3`, um por vez, sobre os mesmos
stems e referências. Comparar CER/WER, omissões, texto em regiões instrumentais,
erro temporal, duração e pico de memória. A configuração padrão continua
`small` até uma promoção explícita e reproduzível.

### 22.3 Corpus congelado — **Homologação pendente**

O laboratório exige 30 gravações: seis de calibração e quatro de avaliação por
idioma (`pt`, `en`, `ja`), com gravação, idioma, autorização e referências
revisadas. Configuração, código, modelos, runtimes e corpus devem ser congelados
antes de medir o conjunto de avaliação.

### 22.4 Referência da voz principal — **Homologação pendente**

Comparar eventos contra anotação vocal independente, incluindo backing vocals,
harmonias, vibrato, regiões instrumentais e mudança de oitava. Concordância
pYIN/TorchCrepe continuará sendo filtro, não ground truth.

### 22.5 Pontuação de canto — **Planejado para etapas posteriores**

A configuração contém `pitch_weight=0,7`, `rhythm_weight=0,3`, tolerância de
100 cents e 0,4 s. Esses valores ainda não participam da preparação descrita
neste documento e não devem ser interpretados como sistema de pontuação ativo.

### 22.6 Plataformas e hardware — **Homologação pendente**

Ainda faltam ensaios nativos completos em Windows e Linux x86-64 com 8 GB, além
de captura por microfone físico. Suítes simuladas validam contratos e ciclo de
vida, mas não substituem uma execução externa real.

## 23. Roteiro de diagnóstico reproduzível

### 23.1 Identificar onde o Job parou

1. Consultar `/api/jobs` e observar `state`, `next`, `attempt_id` e `error_code`.
2. Abrir `attempts/<attempt_id>.partial` se falhou ou `<attempt_id>` se concluiu.
3. Ler `error.json`, `stderr.log` e `supervision.json`.
4. Confirmar se a falha é do worker, timeout, cancelamento ou validação posterior.

### 23.2 Verificar integridade

1. Comparar SHA-256 do original com `track.sha256`.
2. Para cada artifact, comparar caminho contido, tamanho e hash.
3. Conferir se o manifesto pertence ao mesmo Job, Attempt e etapa.
4. Nunca renomear manualmente `.partial` para final.

### 23.3 Investigar letra incorreta

1. Confirmar `source_sha256` do manifesto.
2. Revisar provedor, URL, versão da gravação e `authorized`.
3. Comparar `matching_error` e status `candidate-mismatch`/`incompatible`.
4. Inspecionar separadamente texto-fonte, segmentos ASR e linhas ancoradas.
5. Não preencher lacunas com timestamps proporcionais.

### 23.4 Investigar sincronização

1. Contar linhas-fonte e linhas `aligned`.
2. Examinar `evidence_ids`, método e score.
3. Procurar repetições sem âncoras únicas vizinhas.
4. Medir tempos contra referência independente; cobertura não é precisão.

### 23.5 Investigar notas

1. Conferir se a entrada é o stem vocal correto.
2. Comparar frames pYIN e TorchCrepe no mesmo instante.
3. Separar `voiced`, confiança nativa, RMS, desacordo e `lead_status`.
4. Verificar eventos descartados por duração, gap ou salto.
5. Comparar apenas regiões anotadas por uma referência vocal independente.

### 23.6 Verificar recuperação

1. Interromper o serviço durante uma etapa de fixture.
2. Confirmar encerramento dos descendentes.
3. Reiniciar e verificar Attempt `interrupted` e Job `queued`.
4. Adulterar uma cópia de artefato de fixture mantendo o tamanho.
5. Confirmar que o hash força recomputação da primeira etapa inválida.

## 24. Glossário

| Termo | Definição neste projeto |
| --- | --- |
| ASR | Reconhecimento automático de fala/canto usado como observação, não letra oficial. |
| Artifact | Arquivo imutável registrado por ID, tamanho e SHA-256. |
| Attempt | Execução concreta e isolada de uma etapa. |
| Candidate | Gravação YouTube apresentada antes do download. |
| CER | Taxa de edição por caracteres/unidades. |
| Cents | Unidade logarítmica de intervalo; 1200 cents por oitava. |
| F0 | Frequência fundamental candidata. |
| Ground truth | Referência independente, revisada e com escopo explícito. |
| Hop | Avanço em amostras entre frames consecutivos. |
| Job | Trabalho persistente com estado e próxima etapa. |
| Melisma | Várias notas cantadas sobre uma unidade textual. |
| OOV | Token fora do vocabulário do dicionário. |
| Publication | Versão coerente de stems, predição, métricas e decisão. |
| RMS | Medida de energia média quadrática do sinal. |
| Source | Proveniência da gravação importada. |
| Stem | Componente estimado de uma mixagem, como vocal ou instrumental. |
| STFT | Transformada de Fourier de tempo curto. |
| Track | Gravação única identificada pelo conteúdo. |
| VAD | Detector de atividade vocal/fala. |
| WER | Taxa de edição por palavras. |

### 24.1 Índice de métricas

| Métrica persistida | Unidade/faixa | O que mede | Pode homologar sozinha? |
| --- | --- | --- | --- |
| `transcript_mean_logprob` | log-probabilidade média | Confiança interna dos segmentos ASR emitidos | Não |
| `transcript_mean_no_speech` | 0–1 | Propensão média do Whisper a não haver fala | Não |
| `text_cer_against_asr` | razão $\ge0$ | Divergência entre letra candidata e ASR, não CER contra ground truth | Não |
| `source_line_count` | contagem | Linhas não vazias da letra-fonte | Não |
| `aligned_line_count` | contagem | Linhas que receberam âncora observada | Não |
| `line_coverage` / `alignment_coverage` | 0–1 | Fração estrutural de linhas ancoradas; o segundo nome é alias legado | Não |
| `independent_anchor_count` | contagem | Âncoras de linha aceitas | Não; independência aqui é entre âncoras, não ground truth |
| `observation_pass_count` | contagem | Passes ASR distintos que contribuíram evidência | Não |
| `alignment_mean_score` | 0–1 | Similaridade média das linhas ancoradas | Não |
| `alignment_score_median` | 0–1 | Mediana implementada dos scores de âncora | Não |
| `melody_voiced_ratio` | 0–1 | Frames fundidos classificados como voiced | Não |
| `melody_eligible_ratio` | 0–1 | Frames que passaram pela política melódica | Não |
| `melody_mean_confidence` | 0–1 | Média da confiança nativa nos frames voiced | Não |
| `melody_event_count` | contagem | Eventos melódicos publicados na prévia | Não |
| `melody_event_eligible_ratio` | razão | Pontos elegíveis representados por curvas de eventos | Não |
| `melody_detector_disagreement_ratio` | 0–1 | Frames comparáveis marcados ambíguos | Não |
| `melody_ambiguous_ratio` | 0–1 | Ambiguidade em todos os frames candidatos | Não |
| `melody_detector_count` | 1 ou 2 | Detectores realmente executados | Não |
| `melody_torchcrepe_available` | 0 ou 1 | Se TorchCrepe participou da execução | Não |
| `reading_unknown_ratio` | 0–1 | Tokens japoneses sem leitura conhecida no resultado da etapa | Não |
| `wer`, `cer` | razão $\ge0$ | Erro textual contra referência revisada no escopo anotado | Sim, somente com limite revisado |
| `timing_median_seconds` | segundos | Mediana do erro absoluto de fronteira compartilhada | Sim, somente com cobertura e limite revisado |
| `timing_p95_seconds` | segundos | Percentil 95 do erro absoluto de fronteira | Sim, somente com cobertura e limite revisado |
| `timing_coverage` | 0–1 | Fronteiras comparáveis sobre $2N$ fronteiras de referência | Complementa erro; não sozinha |
| `melody_median_cents` | cents | Mediana do erro absoluto de F0 | Sim, com referência e cobertura revisadas |
| `melody_octave_invariant_median_cents` | 0–600 cents | Erro mediano removendo diferenças inteiras de oitava | Sim, com referência e cobertura revisadas |
| `melody_coverage` | 0–1 | Frames voiced de referência com candidato em até 50 ms | Complementa erro; não sozinha |
| `reading_cer` | razão $\ge0$ | Erro das leituras contra tokens japoneses revisados | Sim, com escopo e limite revisados |
| `instrumental_word_count` | contagem | Palavras ASR iniciadas em regiões instrumentais anotadas | Sim, com regiões e limite revisados |

Valores `null`, ausentes ou acompanhados de `timing_measurement=unverified` não
são convertidos em zero. Zero seria uma medição perfeita; ausência é falta
de evidência e conduz a `inconclusive` quando a métrica é exigida.

### 24.2 Tabela de versões observadas

| Componente/contrato | Versão ou seleção | Fonte local |
| --- | --- | --- |
| Serviço/catálogo | `0.2.0` | `apps/service/CMakeLists.txt` e `/api/health` |
| Configuração de preparação | `candidate-1` | `config.runtime.json` |
| Filtros de qualidade | `uncalibrated-1`, não revisados | `config.runtime.json` |
| Política melódica | `experimental-melody-1` | `config.runtime.json` |
| Política default de frame | `experimental-3` | `krk_lab/pitch.py` |
| Contratos | `worker/v1`, `pitch-frame/v2`, `timeline/v2`, `melody/v1`, `quality/v1`, `prediction/v2`, `events/v1` | produtores/validadores citados na seção 20 |
| `audio-separator` | `0.30.2` | lock do ambiente de separação |
| ONNX Runtime | `1.22.1` | lock do ambiente de separação |
| `faster-whisper` | `1.2.0` na transcrição; `1.2.1` no ambiente de alinhamento | locks dos ambientes Python |
| `SudachiPy` / `SudachiDict-core` | `0.6.10` / `20250515` | requirements de leitura |
| `librosa` / `torchcrepe` | `0.11.0` / `0.0.24` | lock do ambiente de melodia |
| `yt-dlp` / `yt-dlp-ejs` | `2026.8.19` / `0.8.0` | lock de aquisição |
| Drogon, SQLite, FFmpeg, Node | resolvidos pelo build/máquina | devem ser capturados por execução |

A versão em um lock descreve o ambiente pretendido. A evidência definitiva
de uma tentativa é seu manifesto, o inventário de pacotes e, quando aplicável,
os campos de versão emitidos pelo adaptador.

## 25. Fontes internas e decisões arquiteturais

O comportamento descrito deriva principalmente de:

- `apps/service/src/catalog.cpp`, `main.cpp`, `storage.cpp` e `process.cpp`;
- `workers/entry.py`, `preparation.py`, `timeline.py`, `reference_files.py`,
  `acquisition.py`, `lyrics.py` e `supervise.py`;
- `experiments/stage-1/krk_lab/`, especialmente `media.py`, `worker.py`,
  `melody.py`, `pitch.py`, `evaluation.py`, `runner.py` e `pipeline.py`;
- `experiments/stage-1/config.runtime.json`;
- `docs/openapi.yaml`;
- ADRs 0001, 0002 e 0003.

As decisões mais importantes são: separar ensaio técnico de aprovação final,
preservar proveniência de letras externas sem presumir licença e nunca inventar
tempos/notas para esconder ausência de evidência.

## 26. Referências externas

As fontes primárias dos componentes externos, com notas sobre sua relação com o
KRK, estão consolidadas em
[`research/processamento-musical-fontes.md`](research/processamento-musical-fontes.md).

Esse material deve ser lido como explicação dos sistemas utilizados. Parâmetros,
gates, contratos e decisões de produto continuam sendo definidos pelo código e
pelos ADRs do KRK.
