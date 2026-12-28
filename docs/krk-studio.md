# KRK Studio 2.14 para PC

Veja a [prévia isolada da 2.17](research/krk-2.17-ritmo.md) para testar a reconstrução, a escala adaptativa e a pontuação em メーベル e MIRROR.

Veja também a [prévia isolada da 2.15](research/krk-2.15-ensaio.md) com técnicas vocais e letras externas.

Guia da versão de ensaio de 23/12/2026. O [relatório de pesquisa](research/krk-2.0-analise-comparativa.md) registra as escolhas, as medições e as diferenças em relação à demonstração de MIRROR.

## Começar a cantar

Neste PC Linux, abra [o serviço local](http://127.0.0.1:8770). Se estiver desligado, execute na raiz do projeto e mantenha o processo aberto.

```bash
python3 scripts/run_studio.py --check
python3 scripts/run_studio.py
```

O inicializador usa a configuração local `.local/studio.json`, o catálogo `.local/data`, o binário `.local/build/krk-service` e a interface de produção `apps/web/dist`. A opção de conferência valida a presença dos componentes principais e os hashes de GAME, MMS, RMVPE e das pistas preservadas. O processo atende só em 127.0.0.1. Para verificar a instância correta, abra [o diagnóstico](http://127.0.0.1:8770/api/health). O campo `engine` deve indicar GAME + SwiftF0 + RMVPE. A versão antiga de demonstração usa outro modo de inicialização.

1. Na **Biblioteca**, abra a gravação. Se quiser montar uma sequência, use **Adicionar à fila**. A fila permite subir, remover e escolher faixas. A escolha do cantor inicia o consumo do item. A próxima música depende de seleção no PC.
2. Em **Prévia**, alterne entre original, instrumental, voz principal, apoio estimado e todas as vozes. A posição é preservada. Em **Conferir lacunas e notas em revisão**, escolha um tempo para ouvir a passagem a partir de um segundo antes. Há controles para ver a letra completa e as limitações da referência.
3. Clique em **Ensaiar** ou **Cantar**. Selecione um perfil ou crie um, depois selecione o nome. O convidado recebe pontos em tela sem histórico nominal.
4. Clique em **Ligar microfone** e autorize a captura. Em **Áudio e fundo**, selecione o dispositivo e use **Calibrar latência** com o microfone em posição de ouvir os pulsos da saída de áudio. O teste pausa a música. A mediana dos atrasos só é aplicada se pelo menos quatro dos cinco pulsos forem detectados com dispersão de até 60 ms. Trocas de dispositivo invalidam a compensação. Uma calibração inconclusiva deixa a correção zerada.
5. A voz-guia tem volume regulável. Retorno e gravação começam desligados. Para ouvir o próprio microfone use fones. O retorno pode ter atraso físico. Escolha fundo neutro, imagem ou vídeo local, ou o vídeo importado quando disponível. O vídeo de fundo permanece mudo.
6. Volte ao palco e clique em **Cantar**. A linha branca marca o instante da música. As barras turquesa indicam alvos, o traço âmbar mostra a voz e as barras lilás ficam fora do placar. Observe a contagem de entrada e a próxima frase. A barra de espaço pausa ou retoma quando o foco não está em um controle. Em **Preferências** ajuste tamanho e furigana.
7. Deixe a música chegar ao fim para salvar os trechos avaliados no perfil. **Sair** encerra a sessão sem salvar a pontuação. Consulte **Histórico** para rever a avaliação e as versões da referência e da fórmula.

## Importar e reparar uma música

**Importar música** aceita MP3, WAV, FLAC, OGG, M4A, AAC e MP4 até 1 GiB. Escolher o idioma ajuda se a gravação mistura idiomas. Um link do YouTube exige conferir a gravação antes de baixá-la. Spotify e Apple Music fornecem identificação para a busca. Verifique se intérprete, duração e versão coincidem e use apenas mídia autorizada. A preparação de um arquivo local utiliza modelos locais. Consultas e aquisições por link exigem rede, Node.js e os componentes do yt-dlp.

Em **Processamento**, acompanhe a etapa, cancele ou tente novamente. O serviço sequencia os trabalhos e precisa liberar a trava de preparação para cantar. A biblioteca pode manter a última publicação durante uma tentativa nova. Uma publicação experimental não substitui outra aprovada. O cadastro reconhece originais repetidos por SHA-256.

Na gravação, expanda **Letra ou partitura de referência**. Escolha o arquivo, registre a origem e as condições de uso, confirme a autorização e envie. Formatos até 2 MiB incluem TXT simples em UTF-8, LRC/ELRC, SRT, VTT, ASS/SSA, TTML, MIDI e UltraStar v1 em TXT. Para MIDI polifônico selecione uma pista de melodia monofônica. Para dueto escolha a voz UltraStar. O deslocamento adiciona segundos aos tempos de um arquivo temporizado. O TXT simples depende do alinhamento acústico.

A interface registra a referência e solicita reprocessamento. Uma falha entre as duas operações pode ser retomada por **Reprocessar música**. A referência ativa mais recente de cada tipo tem prioridade. Uma referência errada deve ser desassociada. Esse comando preserva o arquivo e o registro histórico. O [contrato HTTP](openapi.yaml) também permite registrar um endereço HTTPS para comparação, sem baixar nem usar esse vídeo como partitura.

## Como o áudio vira letra e barras

- O [serviço](../apps/service/src/catalog.cpp) preserva o original, separa cada tentativa e verifica integridade antes de reutilizar etapas. O [adaptador](../workers/studio.py) seleciona pistas preservadas apenas para a gravação exata prevista na configuração. Para as demais, KARA2 e Demucs estimam os vocais e o acompanhamento por frase. O apoio é a diferença entre o conjunto vocal e a voz principal. Pode conter resíduo instrumental ou vocal.
- Texto associado ao áudio tem prioridade. Na ausência de letra adequada, o reconhecimento local usa faster-whisper. O [alinhador](../workers/singing_ctc.py) preserva a grafia, produz unidades fonéticas e procura evidências em passos de 20 ms. No japonês tenta também o modelo inglês em lacunas com texto latino, outra pista vocal e correspondências espectrais entre repetições da mesma letra. O alinhamento de uma linha repetida não implica que todas as suas sílabas tenham tempo. Sem evidência, o texto continua disponível sem marcação.
- O [transcritor](../workers/singing_notes.py) usa GAME Small 1.0.3 com quatro iterações de segmentação e semente 2026. Para cada nota, SwiftF0 precisa encontrar voz em pelo menos 35% das amostras e concordar dentro de um semitom em pelo menos metade das amostras sonoras. Notas de uma partitura importada também passam por conferência acústica. Sem partitura, o sistema tenta uma segunda pista e procura sequências estáveis em que SwiftF0 e a periodicidade da onda concordem. Somente regiões classificadas como voz principal recebem esses reparos.
- O [consenso de altura](../workers/consensus.py) usa RMVPE na voz principal a cada 10 ms para verificar os alvos automáticos. Recorta bordas sem sustentação, acompanha mudanças rápidas de altura e consulta repetições da própria gravação quando há confirmação local. A partitura importada continua com seus tempos e alturas de origem. O [relatório de verificação](research/krk-2.1-consenso-melodico.md) mostra os resultados e limitações.
- O placar e o desenho usam a mesma altura local. A margem em relação à mediana é de 1,5 semitom para uma nota comum e seis para uma curva recuperada por consenso. Sem ponto válido a menos de 25 ms, vale a mediana. Uma curva recuperada a menos de 120 ms da barra anterior não exige um novo ataque.
- A [revisão acústica](../workers/acoustic_review.py) confere a repetição da onda em conflitos curtos e compara os harmônicos do vocal com o instrumental em intervalos livres. A [avaliação da versão 2.2](research/krk-2.2-revisao-acustica.md) detalha os critérios e medições. Em **Trechos recuperados**, o tempo ao lado do horário representa o intervalo original. A linha abaixo indica quanto entra no placar. Uma **Proposta descartada** perdeu sustentação depois de um recorte. Continua disponível para escuta e impede a aprovação automática.
- O [filtro de atividade vocal](../workers/voicing.py) consulta o Silero VAD incluído no faster-whisper e cruza sua saída com a altura e a forma de onda. Uma barra automática sem contexto vocal é excluída. As barras de GAME também podem terminar antes ou se dividir por uma interrupção. Para verificar os cortes, abra **Ouvir intervalos retirados da pontuação** dentro da revisão. O [relatório da versão 2.3](research/krk-2.3-atividade-vocal.md) registra os resultados e os riscos.
- A [versão 2.4](research/krk-2.4-bordas-vocais.md) reavalia o início e o fim das notas automáticas e compensa gravações baixas apenas no detector de fala. O volume de reprodução não muda. Para aplicar o filtro a uma previsão antiga, reprocesse a melodia.
- A [versão 2.5](research/krk-2.5-continuidade-vocal.md) acompanha a altura em torno das pausas, protege finais de vogais e recupera inícios fracos com medições consecutivas. A pontuação mantém os mesmos limites. Para atualizar uma faixa da biblioteca, use **Reprocessar música**.
- Na [versão 2.6](research/krk-2.6-curvas-e-pausas.md), uma barra pode acompanhar a mudança de altura dentro da sílaba. O desenho e a pontuação usam a mesma curva confirmada. A análise de energia relativa à frase ajuda a limitar caudas e a preservar ataques fracos. Reprocesse faixas antigas para obter as novas medições.
- A [versão 2.7](research/krk-2.7-falsos-alvos.md) compara a energia da sílaba e da frase com a altura medida em torno de cada borda. O ajuste respeita a nota vizinha e as pausas revisadas. Use **Reprocessar música** para aplicar a análise a uma faixa antiga.
- A [versão 2.8](research/krk-2.8-periodicidade.md) verifica se a onda se repete na frequência estimada e protege vogais fracas quando o detector de fala perde confiança.
- A [versão 2.9](research/krk-2.9-presenca-altura-tempo.md) avalia a presença de canto no áudio, verifica a altura medida e delimita as barras. A preparação usa o modelo local em `workers/vocal_presence.npz`.
- A [versão 2.10](research/krk-2.10-transicoes-vocais.md) verifica as transições entre voz, ruído e silêncio com o modelo local `workers/transition_evidence.npz`. Recupera uma frequência do segundo detector se a onda confirmar o período. Para atualizar mapas anteriores, use **Reprocessar música**.
- A [versão 2.11](research/krk-2.11-pausas.md) verifica pausas curtas mesmo quando os detectores continuam indicando uma nota. Uma vogal fraca pode manter a barra se a onda sustentar a altura medida. Use **Reprocessar música** para atualizar faixas antigas.
- A [versão 2.12](research/krk-2.12-contornos.md) mantém os cortes quando sobra um fragmento sem amostras de altura. O aviso **Contorno vocal medido** indica uma recuperação dentro de uma lacuna aberta. Só os intervalos corroborados recebem pontos.
- Na [versão 2.14](research/krk-2.14-periodo-local.md), a onda da voz ajuda a corrigir a afinação local do alvo. Reprocesse a música na Biblioteca para atualizar um mapa antigo.
- Na [versão 2.13](research/krk-2.13-bordas-swift.md), as barras reconstruídas pelo SwiftF0 passam pela revisão final dos limites. O placar e o palco acompanham as curvas medidas nessas barras. Reprocesse as músicas antigas para atualizar os limites.
- O sistema mantém a contagem bruta de intervalos de pelo menos 250 ms sem alvo elegível nas regiões de voz principal provável. A tela distingue **Trechos sem altura estável** de **Lacunas em investigação**. Os primeiros exigem medições nas duas pistas vocais. Se faltam dados ou os detectores divergem, a lacuna continua em investigação. Em **Conferir lacunas e notas em revisão**, cada botão mostra o início e a duração, em milissegundos, e reproduz a partir de um segundo antes. Confira primeiro a voz principal e compare com o original. Ausência de altura estável pode acompanhar consoantes, pausas e falhas de separação. As notas lilás e as lacunas ficam fora da pontuação.
- A [publicação](../workers/preparation.py) mantém o estado de qualidade independente do placar. Com os limites atuais sem homologação, as novas faixas utilizáveis ficam em **Ensaio**, com `decision=inconclusive` e `practice=true`. Para um ensaio é preciso ter texto temporizado e notas corroboradas. Sem esse mínimo, a preparação requer correção. Os ensaios mostram estimativas que podem errar. Um resultado de ensaio não comprova precisão musical.

## Pontuação solo-v3 e privacidade

No [ensaio da beta interna](beta-interna-pc.md), o Studio identifica ataques na referência e no microfone pela retomada após silêncio ou por uma mudança superior a 80 cents, respeitando um intervalo de 120 ms. Uma divisão de barra sem mudança audível deixa de criar cobrança adicional. Resultados antigos continuam com a versão original.

A [avaliação](../apps/web/src/solo-score.ts) dá até 100 pontos. A afinação vale 70% e o ritmo vale 30%. A comparação aceita outra oitava e reduz linearmente o crédito de afinação até zero em um semitom de erro. Os ataques são associados uma única vez dentro de uma tolerância de 400 ms. Uma pausa ou mudança de posição delimita trechos. O resumo final pondera a duração dos trechos avaliados e considera somente medidas disponíveis de ritmo. Se faltar uma das medidas, o total fica em branco. O serviço admite até 32 trechos por resultado.

O relógio do instrumental orienta letra, barras e captura. A projeção temporal desconta a idade do quadro capturado e a latência medida uma vez. Silêncio em um alvo afeta a medida. Silêncio durante todo o trecho fica sem medida. Interrupção de captura e ausência de alvo não são registradas como desafinação.

Perfis e resultados ficam no SQLite local. Fila de canto e preferências ficam no armazenamento do navegador. Gravações opcionais guardam a voz isolada no IndexedDB por segmento de reprodução. Podem ser ouvidas e apagadas em **Histórico**, inclusive como convidado. São compartilhadas pelos usuários do mesmo perfil de navegador e endereço. Limpar os dados do site as apaga. Trocar entre localhost e 127.0.0.1 muda o armazenamento. Os perfis do KRK não são contas protegidas por senha.

## Reproduzir o ambiente de desenvolvimento

O ambiente preparado nesta máquina usa Python 3.11, dois ambientes isolados de CPU, FFmpeg, Node, C++20, SQLite, OpenSSL e Drogon. Os arquivos de dependências registram as versões Linux testadas. A separação usa NumPy 1 e o restante do processamento usa NumPy 2. Manter PyTorch e TorchAudio em 2.8 para esta implementação de alinhamento.

```bash
uv venv --python 3.11 .local/krk2
uv venv --python 3.11 .local/krk2-separator
uv pip install --python .local/krk2/bin/python --extra-index-url https://download.pytorch.org/whl/cpu -r workers/requirements-studio.lock
uv pip install --python .local/krk2-separator/bin/python --extra-index-url https://download.pytorch.org/whl/cpu -r workers/requirements-studio-separator.lock
npm ci --prefix apps/web
npm run build --prefix apps/web
cmake -S apps/service -B .local/build -DCMAKE_PREFIX_PATH="$PWD/.local/native/prefix"
cmake --build .local/build -j2
```

São necessários os [modelos do laboratório](../experiments/stage-1/README.md) e sua configuração local, inclusive KARA2, Demucs, faster-whisper e alinhadores EN/PT. Extraia [GAME Small ONNX](https://github.com/openvpi/GAME/releases/tag/v1.0.3) em `.local/music/GAME-1.0.3-small-onnx`. Os arquivos de configuração, vocabulário e pesos do [alinhador japonês MMS](https://huggingface.co/NextFire/mms-300m-ForcedAligner-karaoke-ja-Latn/tree/2ab2b5f46539ee284703c281f286b01d2410ee12) ficam em `.local/music/mms`. Em `.local/models/pitch`, o Studio requer o [código do RMVPE](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/blob/81eed5e8f68b6bed1789f682fe78cdd324495afc/infer/rmvpe.py) com o nome `rmvpe_rvc.py` e o peso `rmvpe.pt`. Os dois já estão no PC. O [adaptador](../experiments/stage-1/krk_lab/rmvpe.py) confere os dois SHA-256 antes de carregar. Um perfil anterior sem `singing.rmvpe` continua com o método anterior. Para usar a nova versão em músicas antigas, regenere o perfil, reinicie o serviço e use **Reprocessar música** na gravação escolhida. Verifique as licenças de cada modelo antes de distribuir. As pastas locais de modelos, mídia, ferramentas e bases não entram no Git.

Gere o perfil com `python3 scripts/configure_studio.py`. Nesta máquina foi usado `python3 scripts/configure_studio.py --mirror-08`, que exige os artefatos pessoais anteriores, preserva a seleção auditiva do instrumental e libera apenas o texto experimental da gravação correspondente para o ensaio local. Para atualizar o código de preparação, gere novamente o perfil com a mesma opção, reinicie o serviço e reprocesse. A assinatura dos adaptadores invalida o cache antigo.

## Verificações repetíveis

```bash
npm test --prefix apps/web
npm run build --prefix apps/web
ctest --test-dir .local/build
export KRK_SERVICE_BINARY="$PWD/.local/build/krk-service"
export KRK_MIRROR_DEMO_WAV="$PWD/.local/listening/mirror-frases-toxB5S/08-separacao-automatica-por-frases.wav"
.local/krk2/bin/python -B -m unittest discover -s apps/service/tests
PYTHONPATH=workers:experiments/stage-1 .local/krk2/bin/python -B -m unittest discover -s workers/tests
.local/krk2/bin/python -B -m unittest discover -s scripts/tests
(cd experiments/stage-1 && ../../.local/krk2/bin/python -B -m unittest discover -s tests)
.local/krk2/bin/python scripts/evaluate_studio.py
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 4
```

As cinco últimas verificações usam o subconjunto MIR-1K já preparado. As opções `--other-songs`, `--new-songs` e `--song-rank` também requerem o arquivo original local e `unrar`. A cópia anterior ao Studio está em `.local/backups/krk-pre-v2`. Ela inclui o código selecionado e o catálogo SQLite daquele momento. Não é cópia completa de mídia, modelos ou dados do navegador. Preservar o catálogo atual antes de qualquer recuperação.

### Ensaio automatizado no Chromium

O [teste de canto](../scripts/studio_smoke.cjs) usa exclusivamente o catálogo isolado na porta 8771. Antes de executá-lo, inicie uma segunda instância com `--root .local/qa/data --port 8771 --config .local/qa/config.json` e apenas uma faixa de 21 s chamada **Ensaio QA** preparada para ensaio. Esse catálogo foi criado na verificação local. A música não é enviada ao exterior. O teste cria um perfil e guarda um resultado sintético nessa base, ativa retorno e gravação no navegador temporário, testa a reprodução e exclui a gravação. Use a versão instalada do Playwright Core e um executável Chromium acessível à máquina.

```bash
NODE_PATH="$PWD/.local/browser/node_modules" KRK_CHROMIUM="$HOME/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell" node scripts/studio_smoke.cjs
```
