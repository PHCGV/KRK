# KRK 2.0 · Do áudio ao canto no PC

Pesquisa e ensaios de 21/12/2026, America/Bahia. Este relatório separa histórico, resultados medidos nesta rodada e recomendações de produto. A última seção registra a implementação para comparação com essas recomendações.

## Decisão recomendada

**Preservar o instrumental 08 de MIRROR como referência de escuta e reconstruir a cadeia que transforma a voz em letra sincronizada e notas cantáveis.** O cantor relatou barras ausentes e erradas, sincronização ruim, dificuldade de leitura e falta de pontuação. A demonstração antiga tinha texto completo de fonte externa, apenas 22 das 59 linhas marcadas e 29,932 segundos de barras. O placar estava deliberadamente desativado.

O experimento que melhor explica o problema é a troca da entrada de um mesmo detector. Na gravação inteira de MIRROR, o YT Karaoke gerou 13,166 segundos de barras com seu próprio áudio vocal e 47,488 segundos com a voz complementar do KRK 08. Mesmo a segunda alternativa perdeu uma passagem importante e incluiu uma resposta vocal que deveria ficar no acompanhamento. Os [resultados detalhados](#mirror-yt) sustentam o uso de áudio especializado para análise, revisão dos limites das notas e validação dos papéis vocais.

| Necessidade do cantor | Referência principal | Adaptação ao KRK | Limite que precisa de teste |
| --- | --- | --- | --- |
| Começar sem montar arquivos à mão | [YT Karaoke](#yt) | Importação com progresso, busca de referências, reaproveitamento local e voz-guia regulável | Título e duração também podem identificar covers ou versões ao vivo |
| Cantar a frase certa na hora certa | [Nightingale](#ng) e [karaoke-jp](#jp) | Texto original ligado a uma leitura fonética e a observações do vocal separado | Repetições, vogais longas, mistura de idiomas e trechos de apoio |
| Ver notas sustentadas e mudanças reais de altura | [USKMaker](#usk) e [karaoke-jp](#jp) | Extrair eventos musicais, comparar com o contorno vocal e associar sílabas e melismas | Vibrato, portamento, confusão de oitava e pausas |
| Saber onde entrar e se está afinado | [MID2BAR](#mid) e [Nightingale](#ng) | Páginas por frases, cursor, traçado da voz, letra atual e próxima linha | Escala legível, latência física, nota sustentada na virada da página |
| Entender o resultado | [Nightingale](#ng) e [MID2BAR](#mid) | Afinação por tempo cantável, ritmo por ataques, histórico por perfil | Silêncio, perda de captura e trecho sem referência são situações distintas |

## Objetivos remapeados

Os [requisitos do produto](../../README.md), a [lista de aceites](../../Todo.md) e as decisões desta rodada dão prioridade ao uso pessoal no PC. A primeira entrega ao cantor precisa abranger o percurso completo de uma gravação.

- **Catálogo e operação, RF-01 a RF-11.** Abrir arquivo ou link, distinguir a origem solicitada da efetivamente utilizada, confirmar a gravação, acompanhar a preparação, reconhecer duplicatas, recuperar falhas e repetir somente etapas invalidadas. Spotify e Apple Music são fontes de identificação. O vínculo com áudio autorizado precisa ser explícito.
- **Preparação musical, RF-06 a RF-09 e CA-15/18 a 21.** Gerar acompanhamento, voz de análise, texto, pronúncia e notas no relógio da gravação. Priorizar letra autorizada compatível e manter transcrição local de reserva. Cobrir português, inglês e japonês, inclusive Vocaloid. A preparação habitual deve dispensar edição manual.
- **Experiência e resultado, RF-12 e RF-15 a RF-22.** Biblioteca, fila local, perfis, ensaio, calibração de microfone, canto solo em tela cheia, avaliação de afinação e ritmo, resultado por trecho, histórico e gravação local opcional. Retorno de voz inicialmente desligado. Preservar o funcionamento offline de faixas prontas.
- **Metas transversais, RNF-01 a RNF-05.** Preparação sequencial em CPU, GPU opcional, alvo de 8 GB, reprodução contínua e proteção dos originais. O serviço local é o único escritor do SQLite. Cada previsão deve ser reproduzível por versão de código, modelo, parâmetros e áudio. O trabalho pesado deve liberar os recursos antes do canto.
- **Adiados pelo proprietário nesta rodada.** Celulares, sessão por QR/PIN, fila compartilhada e instaladores. Permanecem documentados como evolução. A meta de compatibilidade Windows/Linux exige medição nativa. A execução aqui ocorreu em Linux.

O objetivo implícito é **confiança durante o canto**. A tela precisa antecipar a entrada seguinte, deixar o cantor distinguir sua voz do alvo e explicar o resultado. Uma nota gerada para preencher um vazio pode fazer o programa penalizar uma interpretação correta.

## Trajetória reconstruída

O checkout estava sem commits no início da análise. As datas abaixo vêm de relatórios, decisões e artefatos preservados. Elas descrevem o que foi possível verificar e não constituem um histórico integral de todas as conversas.

| Período | Evidência | Aprendizado |
| --- | --- | --- |
| Setembro de 2026, laboratório | [Plano inicial](../../plan-phase1.md) e [validação de 04/09](../../experiments/stage-1/VALIDATION.md). Dez MP3 decodificados, sete normalizados, três reservados. Seis etapas em CPU consumiram 270,8 s em MIRROR e 419,7 s em *i*. Português foi exercitado com fala sintética. | A conclusão técnica provou integração. No primeiro MIRROR, o critério de confiança liberaria 743 de 17.977 quadros para pontuar. O computador tinha cerca de 15,3 GiB. |
| Setembro, catálogo | A [ADR 0001](../adr/0001-ensaios-tecnicos-com-revisao-pendente.md) permitiu ensaios técnicos e o [escopo posterior da etapa 2](../../.scratch/stage-2/spec.md) autorizou prosseguir com homologação pendente. O [contrato do serviço](../openapi.yaml) passou a descrever importação, confirmação, recuperação e prévia. | A autorização para desenvolver o catálogo preservou os critérios musicais em aberto. |
| Setembro, letra e linha temporal | [ADR 0002](../adr/0002-lyrics-provenance.md), [ADR 0003](../adr/0003-timeline-v2.md) e [teste de melodia](../../.scratch/timeline-v2/issues/03-lead-melody-events.md). Texto externo ligado ao áudio por hash. Primeira versão de linhas observadas com 20/59. Fusão pYIN/TorchCrepe com 55 eventos, 60,56% de divergência ou ambiguidade e 6,86% dos quadros elegíveis. | Cobertura da letra, identificação da versão, leitura e precisão dos tempos requerem verificações distintas. O percentual de quadros elegíveis mede um filtro interno. |
| Outubro, papéis vocais | [Experimentos em MIRROR](../../experiments/stage-1/MIRROR-VOCAL-PITCH-EXPERIMENT.md), [separação de apoio](lead-backing-separation.md) e [MIR-1K](mir1k-separation-pitch-benchmark.md). Em cinco clipes, RoFormer melhorou em média cerca de 2 dB na separação frente ao KARA2 e regrediu para um cantor. Acrescentar BVE ao KARA2 rendeu +0,004 dB no acompanhamento. | Melhorar a separação média ainda pode apagar respostas importantes. A [busca por uma partitura de MIRROR](MIRROR-NOTE-REFERENCE-SOURCES.md) deixou em aberto a equivalência com o áudio local. |
| Novembro, comunicação | [Roteiro do explicador](../roteiro-linkedin-karaoke-revisado.md) e [método de análise visual](karaoke-video-reference-methods.md). | Os materiais ajudam a explicar o sistema. Vídeos produzidos ou de terceiros têm arranjos e relógios próprios. |
| 05 e 06/12, retomada | [Transferência técnica](../transferencia-opendot/RECIBO.md), [repasse do coordenador](../transferencia-opendot/repasses/coordenador.md) e [testes de integração](../transferencia-opendot/repasses/qualidade.md). O desenvolvimento avançou até sessão solo, fundos, captura, perfis, avaliação e histórico no Linux. | Os repasses posteriores registram avanços ausentes em resumos antigos. O ensaio automatizado com microfone simulado e o uso físico relatado pelo cantor têm alcances diferentes. |
| 06/12, instrumental | [Separação automática por frases](reducao-vazamento-vocal-mirror.md) e [aceite do 08](../transferencia-opendot/repasses/coordenador.md#mvp-local-de-mirror--06122026). As tentativas anteriores ainda deixavam voz ou cortavam respostas. A versão 08 alterou oito regiões identificadas automaticamente e recebeu aceite auditivo para MIRROR. | Manter a possibilidade de usar um vocal diferente para extrair a melodia. O aceite alcança o instrumental desta faixa. |
| 06/12, reconhecimento | [Medição de texto](acuracia-letras-geradas.md) e [estudo das causas](causas-erros-transcricao-mirror.md). Em ensaio separado da demonstração, a recuperação passou de 22 para 24 linhas ancoradas, mas o erro literal por caractere aumentou de 74,75% para 75,64% contra a letra candidata. | O usuário já dispõe do texto externo. A prioridade é localizar quando ele é cantado. A métrica literal também é sensível a grafia e variantes de pronúncia. |
| 06/12, demonstração | [Registros dos três guias](../transferencia-opendot/repasses/coordenador.md#primeira-instância-executável). O guia evoluiu de 104 para 165 e 220 eventos. A última predição tinha 22 linhas candidatas e 37 sem tempo. A [comparação com EdKara](mirror-pitch-bar-edkara.md) encontrou concordância em até 50 cents em 499 de 581 amostras sobrepostas. | Os 85,9% de concordância cobrem só 5,81 s de outro arranjo. O cantor relatou notas erradas e faltantes. O aplicativo de demonstração desabilitava calibração e pontuação. |
| 21/12, redefinição | Escopo aprovado pelo proprietário nesta rodada. | Reconstruir toda a experiência de PC e investigar cada trecho cantável sem nota confiável. O escopo exclui a implantação de acesso móvel e a criação de instaladores. |

### O que falhou na demonstração

No [artefato final local](../../.local/mvp-mirror/coordenador/ensaio-20h-final/mirror-demo.json), o SHA-256 da gravação começa em `9b642f2b542f`, o do instrumental em `c070d77b39c4` e o da predição em `afc08fb90508`. Os 220 eventos são os do [guia RMVPE 0,50](../../.local/mvp-mirror/audio/mirror-08-pitch-guide-rmvpe-050.json). No conjunto, 156 duram menos de 150 ms, com os limites arredondados ao milissegundo. A primeira linha temporizada começa em 30,22 s. Os intervalos temporizados cobrem 75,06 s dos 179,77 s de áudio. Uma linha completa na fonte externa podia ficar totalmente invisível durante o canto.

Na versão anterior, `segment_events` encerrava uma nota ao primeiro quadro reprovado. Os diferentes filtros de confiança, apoio e borda de frase podiam fragmentar o contorno antes do desenho. A prévia ainda colocava uma janela de 12 s em 720 unidades horizontais e separava os semitons por apenas 2,3 unidades verticais. A nota mediana de 110 ms ocupava 6,6 unidades horizontais. A rota da demonstração omitia a associação entre voz e avaliador, a ação de calibrar e o placar final. São observações sobre o [código anterior arquivado localmente](../../.local/backups/krk-pre-v2/source.tgz), nos módulos `melody.py`, `Preview.tsx` e `SoloSession.tsx`. O [repasse de áudio](../transferencia-opendot/repasses/audio.md) explica por que medir o atraso precisa ser acompanhado de compensação no mesmo relógio.

## Investigação dos cinco projetos

As referências de código estão fixadas em revisões. As evidências de execução em `.local` ficam somente no PC. A reprodução em outro computador exige obter novamente as dependências, os dados autorizados e as versões indicadas.

<a id="ng"></a>
### 1. Nightingale · experiência e avaliação

O [Nightingale ac7a37f](https://github.com/rzru/nightingale/tree/ac7a37ff3f9af487b42b83f5c0096cc50dce9f0f) combina biblioteca, separação, letra, mistura de voz-guia e canto. O [separador](https://github.com/rzru/nightingale/blob/ac7a37ff3f9af487b42b83f5c0096cc50dce9f0f/app-core/analyzer/stems.py#L13) oferece Demucs e indica pelo nome o mesmo modelo RoFormer já avaliado no KRK. É preciso conferir a identidade dos pesos antes de repetir a inferência. O [tratamento japonês](https://github.com/rzru/nightingale/blob/ac7a37ff3f9af487b42b83f5c0096cc50dce9f0f/app-core/analyzer/cjk.py#L502-L532) associa cada trecho escrito à leitura em hiragana para alinhamento. Isso permite conservar kanji e pontuação sem obrigar o alinhador a adivinhar a pronúncia a partir da grafia.

**Resultados locais.** Com Node 26.5.0, pitchy 4.1.0 e fft.js 4.0.4, o [ensaio dos módulos originais](../../.local/research-jp/probe.mjs) mediu senóides de 110, 220, 440 e 880 Hz a 48 kHz com erro máximo arredondado de 0,0085 cent. Silêncio, 65 Hz, 1.100 Hz e sinal fraco foram rejeitados. A [função de similaridade](https://github.com/rzru/nightingale/blob/ac7a37ff3f9af487b42b83f5c0096cc50dce9f0f/client/src/features/playback/lib/pitch/state.ts#L32-L40) deu 100% em uníssono e oitava, 83,33% um semitom acima e 50% três semitons acima. Um segundo correto rendeu 1.000 pontos. Retroceder a meio segundo e terminar em silêncio reteve 500 pontos. Em 500 ms com compensação de 80 ms, a amostra inicial foi 20.160, equivalente a 420 ms. [Registro da execução](../../.local/research-jp/probe.log).

**Uso recomendado.** Reutilizar a organização da [calibração](https://nightingale.cafe/docs/scoring/), a [voz-guia ajustável](https://nightingale.cafe/docs/stems/) e a correção de contagem ao retroceder. Validar a tolerância com cantores e medir o ritmo separadamente. O resultado obtido com tons puros não mede a precisão do canto real. A experiência integral do aplicativo e a captura física ficaram sem teste.

<a id="jp"></a>
### 2. karaoke-jp · sincronização japonesa e desenho

O [karaoke-jp 10f1fc5](https://github.com/Lanternko/karaoke-jp/tree/10f1fc5e442c1cf3a1d2e49600d29381d870e787) prepara vídeo a partir de letra conhecida. Uma mora é uma unidade rítmica do japonês. O [alinhador MMS](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/scripts/forced_align_mms.py#L492-L515) usa leitura romanizada e alinha sequências de sons ao vocal. Quando falta evidência, pode completar tempos entre vizinhos. A [grade visual](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/scripts/make_display_grid.py#L1-L32) ajusta a largura exibida das notas e usa uma conversão entre tempo real e posição na tela. A saída de exibição deve ficar separada do relógio da avaliação.

Nas imagens públicas de [duas linhas](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/figures/dualline.png) e [destaque por mora](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/figures/wipe.png), o cursor vertical, o contorno das letras e o espaço acima dos kanji ajudam a distinguir passado, presente e próxima entrada. O [renderizador reutiliza MID2BAR](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/Snakefile#L605-L653). As duas interfaces compartilham parte da implementação.

**Resultados locais.** A [suíte original](https://github.com/Lanternko/karaoke-jp/tree/10f1fc5e442c1cf3a1d2e49600d29381d870e787/tests) passou em [175/175 casos](../../.local/research-jp/pytest-8.log) com Python 3.11.13, pytest 8.4.2 e Torch 2.8.0 CPU. A [tentativa anterior](../../.local/research-jp/pytest-9.log) com pytest 9 e sem Torch teve cinco falhas. Na [prova de grade](../../.local/research-jp/grade.log), quatro notas a 120 BPM geraram duas páginas e 13 pares ordenados de âncoras. Nas oito bordas de entrada, o erro de ida e volta foi 0 ms. Isso testa a transformação geométrica. A [fusão de melodias](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/scripts/melody_union.py) preencheu 360 ms de uma pausa artificial de 400 ms quando outra fonte ofereceu uma nota sobreposta.

**Uso recomendado.** Comparar a leitura em hiragana com a romanização cantada, sinalizar origem e confiança de cada intervalo, exigir presença da voz principal e manter respirações. Testar o transcritor [GAME](https://github.com/openvpi/GAME) com semente fixa e [SOME](https://github.com/openvpi/SOME) como candidato em CPU. O fluxo completo documentado pressupõe GPU NVIDIA. Os testes do gerador com entradas controladas não medem a qualidade de inferência desses modelos em MIRROR.

<a id="usk"></a>
### 3. USKMaker · da voz às notas

O [USKMaker 96f362d](https://github.com/walterfr/UltraStarKaraokeMaker/tree/96f362df2e17c467b31e3acc8415a46b7dd8361c) parte de letra conhecida. O [extrator de frequência](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/python-sidecar/pipeline/pitch.py#L184-L264) lê uma janela por palavra e preserva a série de frequências e confianças. O [construtor de notas](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/python-sidecar/pipeline/build_song.py#L906-L1035) escolhe limites de sílaba, detecta mudanças sustentadas de altura dentro da mesma sílaba, prolonga vogais e converte o resultado para a grade UltraStar. Essa ordem é útil para o KRK. Arredondar o tempo cedo demais pode suprimir ataques rápidos.

**Resultados locais.** O [ensaio com SwiftF0 0.2.0 e ONNX](../../.local/research-notas/ensaio.py) usou sílabas artificiais com limites exatos em arquivos de 16 kHz, uma nota por segundo e 240 BPM. O bloco de análise espectral do MID2BAR recebeu 4.096 amostras a 44,1 kHz. As aplicações e janelas são diferentes. Esta comparação ilustra o efeito dos harmônicos. [Dados das duas execuções](../../.local/research-notas/dados.json).

| Estímulos sintéticos entre MIDI 45 e 81 | Notas corretas no USKMaker | Frequências arredondadas corretas no MID2BAR |
| --- | ---: | ---: |
| Fundamental dominante com três harmônicos | 12/12 | 12/12 |
| Segundo harmônico dominante | 12/12 | 0/12, todas uma oitava acima |
| Senóide pura | 11/12, uma nota sem confiança | 12/12 |

Três casos orientam a implementação.

1. O detector reconheceu o salto MIDI 57 → 69 → 57. A [correção por contexto](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/python-sidecar/pipeline/build_song.py#L649-L797) transformou as três notas em 57. A suavização automática deve preservar saltos acusticamente sustentados e conservar a frequência original para diagnóstico.
2. Uma sílaba atribuída a 125 ms mudos entre dois tons MIDI 57 recebeu uma nota 57 pontuável apesar da confiança zero. O [resgate de sílabas curtas](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/python-sidecar/pipeline/build_song.py#L807-L842) pode transferir a nota de uma vizinha. Toda nota recuperada precisa de evidência positiva de canto.
3. A [segmentação de melismas](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/python-sidecar/pipeline/build_song.py#L426-L541) manteve unido um vibrato de ±60 cents a 5 Hz, separou uma pausa de 200 ms e reconheceu um salto de cinco semitons em 1 s. O mesmo salto em 600 ms virou uma única nota. Canto rápido e Vocaloid requerem um teste próprio.

O [controle de colapso de linhas](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/python-sidecar/pipeline/ctc_align.py#L979-L995) alertou quando linhas originalmente espaçadas em 2 s passaram a 0,5 s. É útil para localizar versos comprimidos pelo alinhador. O teste cobriu a regra de verificação, sem executar o alinhamento acústico completo. A [avaliação do próprio autor](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/CHANGELOG.en.md#L106-L119) informa correlação de contorno de 0,688 para 0,721 em 55 músicas ao restringir frequências. O dado mede correlação, não exatidão das notas de MIRROR.

<a id="yt"></a>
### 4. YT Karaoke · importação e processamento local

A referência confirmada foi [uditkarode/karaoke 792ea61](https://github.com/uditkarode/karaoke/tree/792ea6102b1213e86d7a0559123f9e71d6bb028a). A [cadeia de preparação](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/session.dart#L50-L195) consulta metadados, adquire áudio, decodifica, separa o centro estéreo, busca letra sincronizada, tenta obter notas UltraStar e recorre à análise da voz. O [reprodutor](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/ui/karaoke_player.dart#L19-L64) mistura original e instrumental e corrige diferenças acima de 35 ms. Para o KRK, uma única base temporal para as duas saídas evita deslocar a voz-guia ao pausar ou buscar.

O estado visual de cada etapa favorece a recuperação de falhas. No código analisado, a consulta de metadados antecede a checagem da cópia local e algumas etapas aceitam apenas a presença do arquivo. O KRK deve abrir uma publicação íntegra diretamente do disco e invalidar etapas por conteúdo, configuração e versão. O [armazenamento de preferências](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/settings.dart#L14-L35) grava usuário e senha opcionais em JSON legível. Evitar esse padrão no produto. Nenhuma credencial real foi usada.

**Resultados locais.** Com Dart 3.14.4 no Linux x86-64, as [40 verificações originais](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/tool/unit_checks.dart) [passaram](../../.local/research-yt/unit.log), incluindo tons puros, ruído, PCM, LRC, UltraStar e cálculo de oitava. A função de pontuação testada pelo autor replica parte da fórmula do aplicativo. O [motor ao vivo](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/ui/scoring.dart#L22-L160) usa atraso fixo de 180 ms e tolerância de 1,5 semitom. O [decodificador](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/audio_decoder.dart) retornou falta de suporte nativo ao Linux. Testamos a partir de WAV local. Ficaram sem validação a aquisição por URL, a interface Flutter e o áudio ao vivo de macOS/Windows.

No [ensaio complementar](../../.local/research-yt/case.dart), uma mistura estéreo de 6 s com sinal lateral a 330 Hz e dois tons centrais de 440 e 660 Hz gerou MIDI 69 e 76. O [teste original de reconstrução](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/tool/recon_check.dart) [reprovou](../../.local/research-yt/recon.log) com 38,83 dB para a faixa inteira, abaixo dos 45 dB exigidos. [Retirar as primeiras 4.096 amostras por canal](../../.local/research-yt/metrics.log) elevou a relação sinal/erro a 84,36 dB. O resultado sugere uma sensibilidade na borda inicial. Reconstruir a mistura pela soma das saídas também não prova que o centro contenha exclusivamente a voz.

Uma sequência de dez entradas de frase com deslocamento conhecido de +640 ms foi aceita com o valor correto. Ao alterar **todas** as alturas do guia de MIDI 69 para 62, mantendo os tempos, a confiança retornada permaneceu idêntica. O [alinhador](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/alignment.dart#L31-L81) mede a coincidência entre ataques. O KRK precisa comprovar separadamente a tonalidade, o arranjo e eventuais cortes. O [agrupador](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/notes.dart#L34-L80) descartou uma nota de 110 ms e reteve as de 150 e 200 ms. [Saída completa](../../.local/research-yt/case.log).

<a id="mid"></a>
### 5. MID2BAR Player · páginas, microfone e cursor

O [MID2BAR e02bcaa](https://github.com/keisuke-okb/mid2bar-player/tree/e02bcaa20a48990982c199ad71088caadef47028) espera uma [melodia MIDI com marcadores e uma letra LRC com leituras](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/README.md#L92-L142). A contribuição central é projetar as notas em páginas e coordenar o cursor e o microfone. O KRK precisa gerar os limites automaticamente a partir da estrutura cantada.

No [teste de geometria](../../.local/research-notas/resultado.md), duas páginas de quatro segundos usaram a faixa horizontal de 100 a 1.820. Uma nota de 1 a 2 s ocupou de 530 a 960. Aos 2 s o [cursor](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/app.py#L877-L892) chegou a 960 e aos 4 s retornou a 100. Uma nota de 3,5 a 4,5 s terminou na coordenada 2.035 da primeira página e ficou ausente da segunda na [projeção calculada](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/app.py#L364-L449). Recortar a representação nas duas páginas mantendo a identidade musical única evita perder o fim ou cobrar dois ataques. A medição substituiu o desenho do cursor por uma coleta de coordenadas.

A [avaliação do MID2BAR](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/app.py#L659-L859) recebeu quadros sintéticos a cada 50 ms contra MIDI 60 por um segundo. MIDI 60 ou 72 renderam 100. MIDI 61 ou 63 renderam 70 apesar de coincidência zero. Cantar correto por meio segundo e omitir o restante rendeu 85. Sem amostras, o resultado foi zero. [Medições locais](../../.local/research-notas/dados.json). Uma parcela da fórmula mede proximidade à própria altura arredondada. A recomendação é comparar a voz com a referência efetiva e contabilizar a duração integral exigida, preservando o ritmo como medida independente.

## Experimentos comparativos desta rodada

<a id="mirror-yt"></a>
### MIRROR inteira · por que contar barras engana

Usamos a gravação de calibração de 179,769 s, identificada pelo hash do [manifesto local](../../.local/mvp-mirror/coordenador/ensaio-20h-final/mirror-demo.json). O FFmpeg decodificou o áudio para 44,1 kHz estéreo PCM16. Executamos [separação por cancelamento central](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/vocal_separator.dart) e [extração de melodia](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/pitch.dart#L170-L234) do YT Karaoke. A segunda execução da extração usou o vocal complementar local da versão 08, com os mesmos parâmetros. O KRK de dezembro serve como controle histórico. [Programa do ensaio](../../.local/research-yt/music.dart), [cálculo](../../.local/research-yt/count.py) e [resultados](../../.local/research-yt/count.log).

| Entrada e método | Barras | Duração total | Mediana | Interseção com voz principal provável | Interseção com apoio provável |
| --- | ---: | ---: | ---: | ---: | ---: |
| Demonstração KRK 08 de dezembro | 220 | 29,932 s | 110 ms | 29,932 s | 0 s |
| Centro estéreo e YIN do YT Karaoke | 64 | 13,166 s | 186 ms | 9,617 s | 0 s |
| Vocal 08 e YIN do YT Karaoke | 183 | 47,488 s | 209 ms | 43,080 s | 0,578 s |

A classificação antiga estima 99,730 s de voz principal. Ela já foi usada para filtrar as barras antigas e favorece o KRK nesse recorte. Estes números **não medem acerto de altura ou cobertura contra anotação independente**.

| Janela de escuta | Função a preservar | KRK 08 | YT com centro | YT com vocal 08 |
| --- | --- | ---: | ---: | ---: |
| 11–14 s | Resposta de apoio | 0 s | 0 s | 0 s |
| 27–31 s | Voz principal aguda | 0,370 s | 0,094 s | 0,465 s |
| 46–50 s | Resposta de apoio | 0 s | 0 s | 0,217 s |
| 63–66 s | Voz principal aguda | 0,362 s | 0 s | 0 s |

As [quatro janelas](reducao-vazamento-vocal-mirror.md) cobrem momentos que motivaram a revisão do acompanhamento. Um resultado de 0 s indica ausência de barras naquela janela. O número de segundos efetivamente cantados dentro dela ainda precisa de escuta anotada. A variante com vocal 08 ampliou a presença de notas, mas perdeu o caso de 63–66 s e incluiu parte de uma resposta.

O [processo Dart](../../.local/research-yt/music.log) consumiu 28,34 s de relógio e pico de 448.640 KiB de memória residente. A separação levou 22,222 s e as duas extrações, 3,102 e 1,856 s. A medição exclui aquisição, decodificação externa, geração anterior do vocal 08, interface e captura. Uma única execução não permite generalizar desempenho.

### MIR-1K · o que se perde ao montar as barras

Usamos somente os 14 clipes de calibração do [subconjunto local](mir1k-separation-pitch-benchmark.md) de [MIR-1K, distribuído sob CC BY 4.0](https://doi.org/10.6084/m9.figshare.5802891.v1). Os cinco de avaliação permaneceram reservados neste ensaio. Conferimos os hashes do manifesto e das 14 duplas de arquivos. Cada canal foi convertido separadamente em WAV mono PCM16 a 44,1 kHz. O direito contém voz e o esquerdo serve de controle instrumental. As marcações de frequência fornecidas pelo conjunto começam em 20 ms e avançam a cada 20 ms conforme o [avaliador do KRK](../../scripts/evaluate_mir1k_pitch.py). São 5.829 instantes, 3.704 com voz anotada e 2.125 sem voz no canal vocal.

| Medida em cada instante | Detecção nos 3.704 trechos de voz | Acerto em até 50 cents, incluindo oitava | Falso alarme nos 2.125 instantes sem voz | Detecção no controle instrumental de 5.829 instantes |
| --- | ---: | ---: | ---: | ---: |
| Contorno SwiftF0 via USKMaker | 95,36% | 3.451 · 93,17% | 7,58% | 36,68% |
| Contorno YIN do YT Karaoke | 97,71% | 3.309 · 89,34% | 9,18% | 50,30% |
| Barras YT com mínimo original de 150 ms | 78,59% | 2.076 · 56,05% | 2,87% | 35,13% |
| Barras YT com mínimo experimental de 80 ms | 87,61% | 2.321 · 62,66% | 3,25% | 42,32% |

O [ensaio SwiftF0](../../.local/research-yt/mir_usk.py) chamou o extrator original sobre o clipe inteiro com limiar 0,55 e faixa 65–1.050 Hz. Esse uso isola a detecção, sem montar o arquivo UltraStar. O [ensaio YT](../../.local/research-yt/mir.dart) chamou `midiAt` e mediu as barras nos intervalos fechados no início e abertos no fim. Ambos usaram a amostra anterior disponível com tolerância de idade de 120 ms. [Contagens SwiftF0](../../.local/research-yt/mir_usk.log) e [contagens YIN](../../.local/research-yt/mir.log).

**Interpretação.** A referência de MIR-1K acompanha a frequência instantânea. Uma barra representa uma nota nominal e pode suavizar vibrato legitimamente. Por isso a diferença de 89,34% para 56,05% inclui a mudança de representação, o arredondamento tonal, a perda de bordas e a supressão de notas curtas. Baixar o limite para 80 ms recuperou 245 instantes corretos, mas também elevou a ocupação do controle instrumental. A presença de frequência em um instrumento é esperada. O risco para o KRK é atribuir a frequência à voz principal. A comparação favorece SwiftF0 como candidato de análise em CPU e exige validação de papel vocal e de segmentação. Esses resultados de calibração não estimam a qualidade em novas músicas japonesas.

## Condições de reaproveitamento

| Código na revisão analisada | Condição identificada | Decisão para o projeto |
| --- | --- | --- |
| [Nightingale](https://github.com/rzru/nightingale/tree/ac7a37ff3f9af487b42b83f5c0096cc50dce9f0f#license) | GPL-3.0-or-later | Estudar a interação e a aritmética. Avaliar compatibilidade antes de incorporar código. |
| [karaoke-jp](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/LICENSE) | PolyForm Noncommercial 1.0.0 | Usar como referência técnica para implementação própria. A licença impõe restrição comercial. |
| [USKMaker](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/LICENSE) | MIT | Preservar licença e avisos aplicáveis se houver incorporação de código. |
| [YT Karaoke](https://github.com/uditkarode/karaoke/tree/792ea6102b1213e86d7a0559123f9e71d6bb028a) | Sem arquivo de licença encontrado nessa revisão | Estudar o comportamento. Manter o código-fonte fora da distribuição do KRK. |
| [MID2BAR](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/LICENSE) | Apache-2.0 | Conservar avisos e identificar adaptações se reutilizadas. A [música de exemplo](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/README.md#L192-L198) recebe tratamento separado. |

As condições de código, modelos e mídia são independentes. O [alinhador japonês de canto](https://huggingface.co/NextFire/mms-300m-ForcedAligner-karaoke-ja-Latn) declara CC BY-NC-SA 4.0. A alternativa de [hiragana por wav2vec2](https://huggingface.co/vumichien/wav2vec2-large-xlsr-japanese-hiragana) declara Apache-2.0. Conferir as autorizações do peso efetivamente escolhido, das fontes tipográficas, das gravações e das letras. O arquivo externo de MIRROR preserva a situação experimental documentada na [ADR 0002](../adr/0002-lyrics-provenance.md). Os testes usaram material local sem envio de áudio a terceiros. A revisão não constitui parecer jurídico nem auditoria de segurança.

## Critérios para adotar o fluxo híbrido

1. **Confirmar arquivo e fontes.** Validar identidade da gravação, ordem das seções, deslocamento e tonalidade de qualquer guia externo. Testar outra versão da música, cortes no meio, mudanças de andamento e referências de dueto. Uma referência usada como entrada não serve de gabarito para a mesma saída.
2. **Comparar uma variável de cada vez.** Fixar acompanhamento, texto e gravação. Comparar voz complementar, vocal isolado por outro modelo e mistura. Na melhor fonte, variar alinhador, transcritor de notas e segmentador separadamente. Medir as quatro janelas de MIRROR e escutar os limites de transição em volume igualado.
3. **Reprocessar lacunas.** Para cada frase cantável sem notas ou com estimativas conflitantes, registrar a causa, tentar outra fonte vocal ou outro detector e rever o resultado. Conservar pausas, falas e apoio. Bloquear a preparação se restar trecho relevante sem evidência confiável. A ausência de uma referência não deve virar zero na avaliação do cantor.
4. **Medir com a referência congelada.** Seguir o [roteiro de escuta](../transferencia-opendot/ROTEIRO-ESCUTA-MIRROR.md). Comparar pelo menos 20 entradas independentes de linha distribuídas pela faixa. Mediana do erro absoluto de até 350 ms, P95 de até 750 ms e, para o destaque interno, P95 de até 300 ms. Mediana de erro tonal de até 50 cents com redução de oitava, erros de oitava abaixo de 2% e P95 de limites de até 250 ms. Os [limiares históricos de cobertura](../../.scratch/timeline-v2/spec.md) são insuficientes por si só para o objetivo atual de atender a todas as frases cantáveis.
5. **Proteger a avaliação.** Conferir em separado uníssono, oitava, desvio de semitom, atraso deliberado, silêncio, microfone desconectado, troca de saída, busca e interrupção. O relógio real deve governar a análise mesmo se a grade visual for ampliada. Conferir placar e histórico com o mesmo perfil, sessão, referência e versão do algoritmo.
6. **Testar o uso físico.** Ler as duas linhas e as notas à distância em 720p, 1080p e 4K. Testar PT, EN, JA e Vocaloid. Medir o conjunto com serviço, navegador e trabalhadores em CPU com 8 GB. Os testes controlados de cada projeto deixam pendente a homologação de voz real, desempenho nativo e precisão musical do produto completo.

## Como reproduzir as verificações de pesquisa

Executar em ambiente restrito, com dependências locais conferidas por hash. A rede foi usada para consulta pública e obtenção de fontes e ferramentas. As referências a `.local` apontam para artefatos ignorados pelo Git neste computador. Os trechos abaixo presumem que essas pastas existam. Os relatórios de [Nightingale e karaoke-jp](../../.local/research-jp/resultado.md) e de [USKMaker e MID2BAR](../../.local/research-notas/resultado.md) detalham os comandos, versões e dependências específicas.

```bash
(cd .local/research-jp && sha256sum --check --quiet SHA256SUMS)
(cd .local/research-notas && sha256sum --check --quiet SHA256SUMS)
(cd .local/research-yt && sha256sum --check --quiet SHA256SUMS)
```

Para o YT Karaoke usamos o [arquivo de fontes](https://codeload.github.com/uditkarode/karaoke/zip/792ea6102b1213e86d7a0559123f9e71d6bb028a) de SHA-256 `2e6d1dd4aabe75cb6cc3713e36846c3f6af166a8899feaea9c49fbdb97bd1831`. O [SDK Dart](https://storage.googleapis.com/dart-archive/channels/stable/release/3.14.4/sdk/dartsdk-linux-x64-release.zip.sha256sum) foi verificado contra a soma oficial. As dependências Dart necessárias aos módulos foram verificadas contra o [arquivo de versões fixadas](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/pubspec.lock). Os [roteiros locais](../../.local/research-yt/) executam os módulos sem inicializar o Flutter.

```bash
cd .local/research-yt
./execute karaoke-*/tool/unit_checks.dart
./execute case.dart
./execute karaoke-*/tool/recon_check.dart
python3 -B metrics.py
nice -n 15 ./execute music.dart
python3 -B count.py
python3 -B mir.py
nice -n 15 ./execute mir.dart
env PYTHONPATH=../research-notas OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 ../research-notas/venv/bin/python -B mir_usk.py
```

Conferir as linhas finais dos programas Dart. O teste de reconstrução imprime `FAIL` sem alterar o código de saída do processo. O resultado negativo desse controle de borda permanece registrado.

## Resultados da implementação no KRK

### O que foi adotado em 22/12/2026

| Referência estudada | Decisão implementada no produto | Limite observado |
| --- | --- | --- |
| Nightingale | Microfone, alvo e avaliação na mesma tela. A compensação usa a latência medida. O resultado separa afinação e ataques e associa a referência à sessão. | O Chromium permite testar o comportamento com sinal simulado. O atraso real varia com placa, saída e sala. |
| karaoke-jp | Mantive os caracteres originais, as leituras japonesas, as unidades fonéticas e os tempos no relógio da gravação. O alinhador de canto [MMS japonês](https://huggingface.co/NextFire/mms-300m-ForcedAligner-karaoke-ja-Latn) tenta outra pista e outro idioma. O KRK acrescenta busca por repetição espectral da mesma linha. | A coincidência entre refrões pode localizar uma frase sem demonstrar a posição de cada mora. Uma leitura automática de kanji também pode divergir da interpretação cantada. |
| USKMaker | [SwiftF0](https://github.com/lars76/swift-f0) mede o contorno. [GAME](https://github.com/openvpi/GAME) estima limites e notas. O KRK compara os dois, verifica a voz principal e tenta outra pista. Em vazios, compara SwiftF0 com a periodicidade medida na onda. | Não houve validação independente de uma partitura completa de MIRROR. [SOME](https://github.com/openvpi/SOME) permaneceu como alternativa de pesquisa, sem ensaio de inferência local nesta rodada. |
| YT Karaoke | Busca por link com confirmação, preparação em etapas, preservação dos originais, reaproveitamento local, seleção da voz-guia e passagem da biblioteca ao canto. | Metadados de uma fonte pública chegaram à confirmação. Outra fonte estava indisponível. Download real externo, Spotify e Apple Music ponta a ponta ficaram sem confirmação. |
| MID2BAR | Altura em semitons, antecipação, posição atual, curva da voz e enquadramento por blocos de notas. A janela do KRK mostra oito segundos com cursor fixo e rolagem contínua. | O enquadramento muda com a tessitura. Ainda requer avaliação à distância em tela física. |

O [guia operacional](../krk-studio.md) descreve como usar, reproduzir e testar o aplicativo. As ideias foram implementadas sobre o catálogo existente. Foram mantidos os originais, os perfis e o instrumental aceito. O texto pessoal de MIRROR continua marcado como experimental. Não se incorporou o código dos cinco aplicativos ao executável.

### Medida independente do alvo de afinação

O [avaliador do Studio](../../scripts/evaluate_studio.py) usa os mesmos 14 clipes de calibração do [MIR-1K](https://doi.org/10.6084/m9.figshare.5802891.v1) da análise anterior. Reservou os outros cinco cantores. Cada amostra de referência dista 20 ms da anterior. A tolerância é ±50 cents, contando a oitava. O teste usa o canal de voz fornecido no corpus, classificado integralmente como voz principal, para isolar o comportamento do transcritor. No controle negativo faz deliberadamente a mesma suposição com o canal instrumental. O teste mede o alvo que o software entrega ao avaliador, sem o microfone do cantor.

| Versão medida | Cobertura sobre 3.704 instantes de voz | Mediana da barra dentro da tolerância | Contorno dentro da tolerância | Detecção em 2.125 instantes sem voz | Detecção em 5.829 instantes do instrumental |
| --- | ---: | ---: | ---: | ---: | ---: |
| GAME com conferência de SwiftF0 | 3.572 | 2.671 | 3.230 | 559 | 799 |
| Com recuperação por periodicidade | 3.622 | 2.708 | 3.279 | 561 | 913 |

Seguir o contorno elevou o acerto de 73,11% para 88,53% dos instantes sonoros no sistema com recuperação. A recuperação acrescentou 49 acertos de contorno e dois falsos positivos nos intervalos sem voz. No canal instrumental, aumentou a ocupação indevida em 114 instantes. Isso reforça a necessidade de excluir regiões de apoio e de manter o placar provisório. O contorno puro do USKMaker teve mais acertos no ensaio anterior com outra regra de amostragem. A meta de reduzir lacunas sem acrescentar notas espúrias continua aberta. [Contagens da execução local](../../.local/evaluation-final.log).

A repetição da preparação de uma amostra revelou variação dos limites de notas. O segmentador ONNX contém a operação `RandomUniformLike`. Fixei a semente em 2026 antes de abrir as sessões. Duas instâncias novas produziram os mesmos 82 eventos brutos na pista de 21 s, com hash idêntico [neste ambiente](../../.local/stability.log). O teste não garante resultados idênticos entre versões ou plataformas.

### Teste completo de uma nova importação

Um catálogo de teste separado recebeu um WAV de 21 s extraído da gravação local, a partir do segundo 18. O recorte tem identidade própria. Retirei desse perfil as pistas e o texto preservados, para efetivamente exercitar a separação e o reconhecimento. A importação passou por inspeção, normalização, KARA2, refinamento com Demucs, transcrição local, alinhamento, melodia, leitura e publicação de ensaio. Antes da fixação da semente, foram 7 de 9 linhas reconhecidas com tempo, 77 de 86 eventos corroborados e 3 lacunas. A amostra não constitui teste de generalização para outras músicas.

O navegador recarregou a fila, criou e selecionou um perfil de teste e reproduziu o recorte até o fim, com microfone simulado, retorno e guia. O serviço confirmou a gravação do resultado com HTTP 201 e sua leitura com HTTP 200. A interface reproduziu e excluiu a tomada de voz do navegador temporário. O teste de legenda LRC sintética substituiu as linhas automáticas por três linhas com tempos importados. Não se usou esse texto de teste em MIRROR no catálogo pessoal.

### MIRROR no catálogo pessoal

A execução final de 22/12, trabalho `84138bf5-202d-47eb-9f98-a3ab6ce390cd`, preservou o hash do instrumental 08, iniciado por `c070d77b39c4`. Conferi os hashes das cinco saídas e a integridade do SQLite. O [resultado local com as métricas](../../.local/data/attempts/8c17a049-ae6b-4915-993a-b5b909a9d470/result.json) corresponde à predição de hash iniciado por `e939b4d86558`. Esta publicação substitui as contagens intermediárias anteriores à fixação da semente.

| Medida | Demonstração anterior | Studio 2.0 |
| --- | ---: | ---: |
| Linhas com algum tempo candidato | 22 de 59 | 59 de 59 |
| Barras desenhadas | 220 | 449 |
| Mediana de duração das barras | 110 ms | 200 ms |
| Tempo com barras na versão antiga ou com alvos aceitos na nova | 29,932 s | 89,900 s |
| Barras que entram no placar | Placar desativado | 419 |
| Barras em conflito | Critério diferente | 30 em lilás, excluídas |
| Cobertura de regiões classificadas como voz principal | Critério diferente | 90,14% de 99,730 s |
| Classificação | Demonstração | Ensaio com avaliação provisória |

**O que a contagem de linhas representa.** O alinhamento inicial marcou 44 linhas. As novas tentativas em inglês e japonês contribuíram cinco, três delas parciais. Outras dez linhas foram localizadas ou reajustadas pela semelhança espectral de repetições. Nenhum desses números mede o erro de entrada contra marcações humanas. O texto de referência já existia antes desta implementação. Ele não demonstra que o reconhecimento automático recuperaria todas as palavras.

**O que a contagem de notas representa.** A pista principal forneceu 400 eventos corroborados, a segunda pista recuperou oito e a verificação de periodicidade recuperou onze. A duração coberta e a quantidade de barras dão uma medida de disponibilidade do guia. A precisão de afinação e de ataque desta gravação continua sem referência independente. As 30 barras em conflito são apresentadas para orientação e excluídas do placar.

**Onde ainda faltam alvos.** Estes 14 intervalos, em segundos desde o início do áudio, medem ausências de pelo menos 250 ms dentro das regiões de voz provável. Os demais vazios curtos também contam contra a cobertura. Eles podem conter respirações, articulações sem altura estável, vazamento de apoio ou erros de segmentação. É preciso ouvir os intervalos em contexto para distingui-los.

| Parte | Intervalos a conferir na prévia |
| --- | --- |
| Primeira parte | 28,250–28,510 · 30,480–30,770 · 57,410–57,890 |
| Segunda parte | 64,060–64,350 · 65,480–65,750 · 66,260–66,550 |
| Passagem central | 91,670–92,070 · 92,860–93,144 · 93,840–94,130 |
| Transição | 109,080–109,420 · 115,673–116,020 · 116,810–117,272 |
| Final | 162,240–162,500 · 167,870–168,130 |

As duas novas tentativas de estimar melodia e o alinhamento multimodelo aumentam o custo de CPU. O [alinhamento](../../.local/data/attempts/8fc54766-2b60-4e47-9ab7-6ffb50295d10/supervision.json) levou 119,68 s, com pico observado de 2,63 GiB no conjunto de processos acompanhado. A [melodia](../../.local/data/attempts/aa1567e3-c510-4637-abff-db38239bff5c/supervision.json) levou 72,28 s e chegou a 1,30 GiB. As medições ocorreram no Linux com cerca de 15,3 GiB e outras verificações simultâneas. A separação de MIRROR foi reutilizada e a medição não representa o tempo total de uma importação nova.

### Estado de validação

O [guia de execução](../krk-studio.md) contém os comandos. A interface passou em 113 testes, os workers em 77, os scripts em 61, o serviço em 25 testes HTTP e um teste nativo CTest. O laboratório executou 85 testes com três casos ignorados. A verificação da API incluiu confirmação, associação pelo hash correto, desassociação e preservação dos artefatos. O fluxo com LRC no navegador confirmou três tempos e reutilização da etapa de separação. Nos testes de palco em Chromium, 1280 × 720, 1920 × 1080 e 3840 × 2160 couberam na área do navegador. A medição de 4K foi de layout virtual.

Os modelos EN e PT carregaram e rejeitaram a atribuição de uma linha de teste a um tom puro. Essa verificação não substitui canto real nos dois idiomas. Não foram confirmados o microfone físico, o retorno acústico em fones, a estabilidade em 8 GB, a execução no Windows, a precisão de todo o repertório, Vocaloid nem a experiência integral de todos os programas externos. O computador de teste não expôs uma interface física de áudio. O produto local está apto para ensaios com o placar provisório. A condição de cobertura confiável integral pedida pelo cantor continua pendente.
