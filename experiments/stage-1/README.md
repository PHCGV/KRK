# Laboratório KRK — etapa 1

Implementação experimental de [plan-phase1.md](../../plan-phase1.md). Não é o aplicativo
de karaokê das etapas seguintes. O laboratório funciona localmente; resultados de
software e sinais sintéticos **não aprovam** a qualidade musical ou o alvo de 8 GB.

## Início rápido

Pré-requisitos: Python 3.11, FFmpeg/FFprobe no PATH e Node.js com npm. Os workers
pesados usam ambientes separados para evitar conflitos entre NumPy/PyTorch.

```bash
cd experiments/stage-1
python3.11 bootstrap.py
.venv-core/bin/python lab.py doctor
.venv-core/bin/python lab.py smoke
cd web
npm ci
npm run dev
```

No Windows, use `py -3.11 bootstrap.py` e `.venv-core\Scripts\python.exe` no lugar
de `.venv-core/bin/python`. Abra `http://127.0.0.1:5173` e escolha **Experimentar
sinal controlado**. Nenhuma música externa ou modelo é necessário para essa tela.

Para testar o pYIN no ambiente de melodia:

```bash
.venv-melody/bin/python lab.py smoke --melody
```

Neste workspace já existe `.venv/bin/python` com Python 3.11 e pYIN, usado nos
ensaios registrados em [VALIDATION.md](VALIDATION.md). É possível executar
`.venv/bin/python lab.py smoke --melody` diretamente.

## Comandos e contratos

```bash
python lab.py --help
python lab.py inventory '../../musicas para teste' --out runs/corpus.json
python lab.py references runs/corpus.json --out runs/references
python lab.py models models --out runs/models.json
python lab.py runtimes --config config.runtime.json --out runs/runtimes-linux.json
python lab.py report --root runs --corpus runs/corpus.json
```

O inventário tem ID `sha256:<hash completo>` e caminhos relativos à pasta de mídia.
Faz leitura completa por FFmpeg; erro de decodificação não é escondido pelo sucesso
do FFprobe. O comando retorna código 2 se o lote inicial estiver incompleto ou
inválido. Metadados inferidos dos nomes são apenas candidatos; `Alright.mp3` começa
sem idioma. As três reservas do plano começam no grupo `evaluation`.

Revisar no corpus: `language`, `recording.performer`, `recording.version`,
`recording.synthetic_voice`, `features`, `split`, `reviewed` e `authorization`
(`status: authorized`, origem e evidência). O inventário não sobrescreve arquivos
de corpus existentes. A decodificação não comprova integridade histórica de um
MP3 truncado num limite de quadro válido: sem hash/duração de origem, essa perda
pode ser indetectável. Registre-a na revisão de versão.

Todos os contratos usam `schema: krk.stage1/v1`; tempos em segundos desde o início
da gravação. Veja [CONTRACTS.md](CONTRACTS.md) para os formatos de anotação e saídas.

## Ambientes e modelos

`python3.11 bootstrap.py --workers` instala os seis ambientes em `.venv-*` e gera
`config.runtime.json` com os executáveis por etapa. Os arquivos `requirements/*.lock`
fixam dependências transitivas e hashes. PyTorch usa os wheels CPU do índice oficial
nos dois sistemas-alvo. Esses ambientes são candidatos: resolver dependências não
equivale a validar inferência musical. O bootstrap não baixa modelos nem músicas.

Para obter explicitamente os pesos e tokenizadores locais:

```bash
python3.11 bootstrap.py --workers
python3.11 setup_models.py
.venv-core/bin/python preflight.py --out runs/preflight.json
```

`setup_models.py` fixa revisões dos quatro repositórios Hugging Face e dos
metadados UVR/NLTK. Baixa somente pesos/configurações necessários, sem executar
código remoto dos repositórios. Confere tamanho e hashes publicados quando
disponíveis, publica apenas downloads completos e registra SHA-256/proveniência
em `models/licenses.json`. Para UVR e recursos sem hash upstream, o primeiro
download HTTPS estabelece o hash local; isso não é autenticação independente
nem revisão de licença. Downloads interrompidos ficam como `.download.partial`.
Use `--only separation transcription align-ja align-en align-pt nltk` para
selecionar recursos. Modelos já presentes com hash diferente não são sobrescritos.
A publicação atômica usa hard links no mesmo diretório; use um sistema de arquivos
com suporte a eles (por exemplo, ext4 ou NTFS). Uma corrida com outro instalador
falha sem substituir o arquivo que ele publicou.

Os destinos HTTPS/CDN são limitados aos projetos oficiais; a lista do Hugging Face
segue sua [documentação de downloads](https://huggingface.co/docs/hub/en/models-downloading).
ONNX está fixado em 1.18.0 no separador: o ensaio real revelou incompatibilidade
de importação entre ONNX 1.19.0 e ml-dtypes 0.4.x na combinação inicial.
`requests` também está explicitamente fixado: faster-whisper 1.2.0 importa esse
pacote, mas não o declara nas dependências. `preflight.py` verifica os imports
reais dos seis ambientes em processos CPU/offline, o dicionário e os hashes locais
antes de iniciar inferências demoradas. Não é uma avaliação de precisão musical.

Se o Vite falhar com `ENOSPC: System limit for number of file watchers reached`,
o limite é de observadores do sistema, não necessariamente espaço em disco. No
Linux, execute `CHOKIDAR_USEPOLLING=1 npm run dev` dentro de `web/` como alternativa
local, sem alterar limites globais. Essa alternativa pode aumentar o uso de CPU.

| Etapa | Ambiente | Recurso local esperado |
| --- | --- | --- |
| Normalização | core | FFmpeg/FFprobe |
| Separação | separation | `models/UVR_MDXNET_KARA_2.onnx` e metadados auxiliares do separador |
| Separação de backing (opcional) | separation-bve | `models/UVR-BVE-4B_SN-44100-1.pth` e metadata VR; atribuição UVR registrada |
| Transcrição | transcription | `models/faster-whisper-small/` no formato CTranslate2 |
| Alinhamento | alignment | `models/align-en/`, `align-ja/`, `align-pt/` no formato Hugging Face |
| Melodia | melody | pYIN; nenhum peso externo |
| Leitura | reading | SudachiPy e SudachiDict-core, instalados no ambiente |

O script utiliza os projetos oficiais nos caminhos acima. Para alinhamento, o candidato japonês é
`jonatasgrosman/wav2vec2-large-xlsr-53-japanese`, o português é
`jonatasgrosman/wav2vec2-large-xlsr-53-portuguese` e o inglês pode usar
`facebook/wav2vec2-base-960h`. Inclua o tokenizer NLTK `punkt_tab` em
`models/nltk_data/`. Modelos e recursos auxiliares são inventariados por SHA-256.
`models/licenses.json` registra origem, revisão, hashes e licenças declaradas pelos
projetos, mantendo a revisão como pendente. Arquivos ausentes causam falha explícita.

Preparação consulta somente modelos locais. `offline: true` também bloqueia novas
conexões de sockets Python nos workers, incluindo downloads auxiliares implícitos.
Isso não é uma sandbox de rede do sistema operacional; o ensaio final offline deve
desconectar a rede nativamente, com todos os recursos presentes. Para instalar sem
rede, prepare um wheelhouse **em cada sistema** e passe `bootstrap.py --wheelhouse
CAMINHO --workers`. Preserve também os arquivos de modelos e as instalações de
FFmpeg/Drogon. Os wheels Linux não substituem os wheels Windows.

Documentação primária usada nos adaptadores:
[audio-separator](https://github.com/nomadkaraoke/python-audio-separator),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[WhisperX](https://github.com/m-bain/whisperX),
[pYIN](https://librosa.org/doc/0.11.0/generated/librosa.pyin.html),
[SudachiPy](https://github.com/WorksApplications/SudachiPy).

## Preparar e comparar uma gravação

### Ensaios técnicos com revisões pendentes

Por solicitação do usuário, a revisão jurídica foi separada do desenvolvimento
técnico, sem presumir autorização. A decisão está registrada na
[ADR 0001](../../docs/adr/0001-ensaios-tecnicos-com-revisao-pendente.md).
Com os modelos locais, use o corpus técnico já disponível neste workspace:

```bash
python lab.py run runs/corpus-technical.json '../../musicas para teste' sha256:9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142 --config config.runtime.json --root runs/technical-mirror --technical
python lab.py report --root runs/technical-mirror --corpus runs/corpus-technical.json
```

Em outro workspace, crie o inventário e substitua o caminho do corpus e o ID.
`--technical` aceita o idioma candidato do inventário ou `--language pt|en|ja`.
Não altera o corpus, não permite reservas nem um congelamento e nunca concede
aprovação final. `technical_status` distingue `completed`, `partial`, `failed`,
`cancelled` e `not-run`; a conclusão das etapas não comprova precisão musical.

O experimento A/D de “MIRROR” testa uma segunda separação apenas sobre o stem
vocal, mantendo o baseline publicado intacto. O comando reproduzível, hashes,
recursos, licenças pendentes e a revisão auditiva necessária estão em
[MIRROR-VOCAL-PITCH-EXPERIMENT.md](MIRROR-VOCAL-PITCH-EXPERIMENT.md); os recortes
para ouvir ficam em `.local/listening/` e ainda não são uma aprovação.

Para testar a hipótese diferente de remover backing vocal do lead, instale o
modelo BVE v1 opcional e gere novas prévias. O setup verifica o identificador
MD5 UVR (calculado nos últimos `10000 * 1024` bytes) e registra também o SHA-256
completo; o uso exige crédito ao UVR e seus
desenvolvedores, conforme o README upstream. O arquivo de pesos fica local e
não deve ser redistribuído pelo KRK:

```bash
.venv-core/bin/python setup_models.py --only separation-bve
cd ../..
comparison=$(python scripts/compare_separation.py \
  --source 'musicas para teste/Ado - MIRROR.mp3' \
  --baseline '.local/data/attempts/e71d24e9-ba0f-4107-917d-7f7cce42e3f3/instrumental.wav' \
  --backing-vocal-model UVR-BVE-4B_SN-44100-1.pth)
python scripts/compare_pitch_sources.py --comparison "$comparison"
```

Na hipótese BVE, o alvo vocal do estágio 2 é somado ao instrumental do estágio
1 para escuta, e seu residual é analisado separadamente como candidato de voz
principal para pitch. Os nomes semânticos vêm da metadata do modelo e não são
verdade de referência: os quatro trechos precisam ser revisados auditivamente.
Ambos os relatórios continuam experimentais e sem acurácia de notas enquanto
não existir referência independente ligada ao hash desta gravação.

Para testar os dois caminhos com texto próprio, `python smoke_speech.py` gera
fala sintética em português usando `espeak-ng` (dependência opcional) e executa
os seis workers, primeiro com ASR e depois com o texto conhecido. O ensaio usa o
áudio original para análise, mantém os resultados em `runs/speech-smoke/` e não
representa canto, Vocaloid ou medição independente de precisão musical.

Para diagnosticar somente parte do pipeline, acrescente, por exemplo,
`--stages normalize separate`. A ordem das etapas continua obrigatória.
`benchmark --technical` executa o pipeline completo três vezes; não aceita um
subconjunto de etapas. Relatórios não confundem esses ensaios com validação final.

O corpus técnico registra a origem declarada pelo usuário (extração por
bibliotecas Python, finalidade privada) e a identificação informada de
`Alright.mp3`: Kendrick Lamar, álbum *To Pimp a Butterfly*. A versão efetiva da
gravação e a qualidade continuam sem revisão independente.

### Preparação e avaliação finais

Com autorização, gravação e referências revisadas:

```bash
python lab.py run runs/corpus.json '../../musicas para teste' 'sha256:HASH' --config config.runtime.json
python lab.py run runs/corpus.json '../../musicas para teste' 'sha256:HASH' --config config.runtime.json --source original
python lab.py run runs/corpus.json '../../musicas para teste' 'sha256:HASH' --config config.runtime.json --lyrics lyrics/mirror.json
python lab.py compare runs/results/RESULTADO.json runs/references/REFERENCIA.json
```

`--source original` permite comparar a análise do áudio original com o vocal
separado durante a calibração. O caminho de letra conhecida aceita um manifesto
**somente de texto**, sem tempos, melodia ou anotações revisadas. Exemplo:

```json
{
  "schema": "krk.stage1/v1",
  "kind": "lyrics",
  "authorized": true,
  "source": "origem e autorização conferidas pelo responsável",
  "version": "1",
  "text_file": "mirror.txt"
}
```

No modo final, a letra local precisa de autorização revisada. No modo técnico,
o mesmo manifesto pode manter `authorized: false`, com origem informada; campos
de anotações continuam proibidos. Em ambos os casos, o alinhador recebe
janelas automáticas de ASR; no caminho conhecido, distribui o texto nessas janelas
por proporção de tokens. Isso é uma aproximação experimental que pode falhar em
omissões/repetições. A concordância letra/ASR, cobertura e confiança são medidas
separadas. Timestamps válidos não provam que uma tradução ou versão errada seja
compatível. Teste os candidatos negativos antes de aprovar os filtros.

No caminho automático não existe CER verdadeiro sem referência revisada:
`text_cer_against_asr` fica `null`, nunca um zero artificial. Há indicadores de
logprob/no-speech e texto em regiões sem referência vocal. Ajuste os filtros
relevantes a cada caminho em configurações versionadas durante a calibração.
Métricas ausentes ou limites não revisados resultam em `inconclusive`; confiança
do modelo não é probabilidade garantida de acerto. As configurações iniciais não
aprovam músicas automaticamente.

Referências independentes de notas podem incluir `note_events` MIDI ou UltraStar
`.txt` v1 com `start`, `end` e semitom MIDI no arquivo de referência do hash
exato. `workers/reference_files.py::parse_reference` converte ambos; em duetos
UltraStar requer `ultrastar_voice`. O parser não confirma a identidade da
gravação nem marca o JSON como revisado, e ainda não está conectado à API/UI.
A comparação reporta cobertura, erro em cents, precisão, acurácia da classe e
recall; eventos ambíguos/preview-only não contam como acertos. Esses charts
validam notas nominais e tempos anotados, não a frequência real da cantora.
“MIRROR” ainda não tem esses eventos revisados, portanto não há taxa de acerto
musical reportável. Para impedir comparações entre masters diferentes, uma
referência com `note_events` precisa declarar `note_reference` v1 com SHA-256 da
gravação e do arquivo-fonte, proveniência independente, rendition, alvo e
revisão humana. O `track_id` da previsão precisa coincidir exatamente com o da
referência. A flag `independent` é uma declaração revisada, não uma prova
automática; consulte [CONTRACTS.md](CONTRACTS.md) para o formato.

## Cancelamento e reutilização

```bash
python lab.py cancel --root runs
python lab.py resume --root runs
```

Uma etapa pesada roda por processo. Um lock do sistema operacional impede duas
etapas simultâneas no mesmo `--root`. A interface e o serviço devem usar esse
mesmo diretório. Use um único root para ensaios que compartilhem os recursos.
`Ctrl+C`, cancelamento e timeout encerram o worker; no Linux, seu grupo de
processos também é encerrado, incluindo descendentes resistentes a SIGTERM após
a saída do pai. No Windows, um launcher entra num Job Object com kill-on-close
antes de criar o worker; `taskkill /T` solicita o encerramento e o Job Object cobre
descendentes órfãos. Esse caminho foi implementado, mas ainda requer ensaio nativo.

Saídas nascem em `attempts/*.partial`. Só são promovidas após retorno zero,
verificação do contrato, tempos, áudio e hashes. Falhas permanecem disponíveis
para diagnóstico. Após reinício, diretórios parciais não são reaproveitados.
O cache inclui entrada, configuração, pesos, código, FFmpeg e versões do ambiente;
todos os artefatos são conferidos antes de reutilizar. `--no-cache` mede execução
efetiva. Original e resultados de outras faixas não são apagados.

## Serviço C++ e microfone

Pré-requisitos de build: compilador C++20, CMake, Drogon (testado com 1.9.11),
JsonCpp, SQLite e dependências nativas do Drogon. Com esses pacotes instalados:

```bash
cmake -S service -B service/build -DCMAKE_BUILD_TYPE=Release
cmake --build service/build --config Release -j 2
service/build/krk-lab-service runs
```

No Windows/MSVC o executável fica normalmente em
`service\build\Release\krk-lab-service.exe`. Compilação nativa Windows ainda deve
ser verificada. O caminho do diretório aceita Unicode.

O serviço escuta apenas em `127.0.0.1:8765`. Não há catálogo ou API de produto.
SQLite registra eventos de medição. `GET /lab/health` informa o estado;
`POST /lab/session/start` solicita cancelamento e só permite cantar depois de
adquirir o mesmo lock dos workers. Uma resposta 409 requer aguardar a saída do
worker e tentar novamente. Heartbeats renovam a exclusão desde a aquisição,
inclusive durante permissão de microfone. Ao parar, a preparação permanece pausada
até `lab.py resume`. Uma sessão abandonada expira em 20 segundos.

Na interface, selecione microfone e calibre com pulsos ou loopback. A calibração
mede os instantes dos pulsos nas amostras, não o instante de chegada da mensagem
nem o centro da janela de pitch. Troca de dispositivo invalida a calibração.
Não há retorno de voz. O AudioWorklet publica apenas altura/RMS/confiança/tempos;
não há MediaRecorder, upload ou persistência de PCM. Somente métricas resumidas
são salvas em localStorage (20 ensaios) e exportadas em JSON.

## Congelamento e relatório final

Complete 30 gravações (6 de calibração + 4 de avaliação por idioma), incluindo
voz sintetizada japonesa em ambos os grupos. Revise três trechos por música,
letras, tempos, leituras japonesas e melodia. Mantenha incertezas explícitas.
Prepare negativos `wrong-version`, `translation`, `romanization`, `incompatible`.

Colete `lab.py runtimes` em ambos os sistemas. Fixe modelos, configurações,
limiares de preparação/avaliação e pesos antes de abrir as reservas:

```bash
python lab.py freeze runs/corpus.json runs/references --config config.runtime.json --models models --reviewer NOME --runtime-record runs/runtimes-windows.json --out runs/frozen-v1.json
python lab.py run runs/corpus.json '../../musicas para teste' 'sha256:HASH' --config config.runtime.json --frozen runs/frozen-v1.json
python lab.py compare runs/results/RESULTADO.json runs/references/REFERENCIA.json --frozen runs/frozen-v1.json
python lab.py benchmark runs/corpus.json '../../musicas para teste' 'sha256:HASH' --config config.runtime.json --observe-pid PID_SERVICO --observe-pid PID_NAVEGADOR
python lab.py report --root runs --corpus runs/corpus.json --evidence evidence/review.json
```

Cada configuração final/caminho possui seu congelamento. Os registros nativos
permitem paths/compiladores diferentes entre sistemas sem mudar os parâmetros
do algoritmo. Comparação exige o mesmo congelamento da preparação e verifica
hashes das anotações, letras e negativos associados.

Benchmark executa três vezes, sem reutilizar saídas. A primeira é rotulada como
primeiro carregamento do processo, as outras como arquivos aquecidos; não se
alega limpeza do cache do sistema. Repita por idioma, sistema e caminho textual.
Falha, bloqueio ou cancelamento interrompe as repetições e retorna código 2;
somente três preparações completas retornam sucesso de execução.
`resources.jsonl` mede sistema, supervisor, descendentes e PIDs adicionais a cada
100 ms, incluindo RAM, swap e CPU. Use o processo principal do navegador para
incluir seus descendentes. RSS soma páginas compartilhadas; não equivale a USS.

O relatório agrupa idioma, voz sintetizada, sistema, caminho, split e finalidade. Distingue
bloqueio de aprovação incorreta (denominador: aprovações com comparação revisada).
As capacidades recebem `approved`, `rejected` ou `inconclusive` somente com
parecer revisado e arquivos de evidência com hashes, conforme `CONTRACTS.md`.
Sem corpus, comparações reservadas e repetições exigidas, a etapa 2 fica bloqueada.
Uma capacidade aprovada em sinal sintético não comprova canto real.
Repetições só completam um benchmark quando pertencem à mesma faixa,
configuração, congelamento e lote, com as seis etapas concluídas. Ensaios técnicos
têm contadores próprios e não recebem taxa de bloqueio de qualidade artificial.

## Verificar o software

```bash
python -m unittest discover -s tests -v
python lab.py smoke --melody
npm test --prefix web
npm run build --prefix web
python service/check.py service/build/krk-lab-service
```

Os testes principais são locais e não baixam modelos. O smoke com `--melody`
precisa do ambiente de melodia. O teste do serviço exige binário compilado e porta
8765 livre. Para os critérios externos de conclusão, siga [VALIDATION.md](VALIDATION.md).
