# Studio 2.7 • Por que uma barra passa do fim do canto

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Comparação anterior](krk-2.6-curvas-e-pausas.md)

## Onde se concentram os erros

Nos 69 clipes originais, **607 dos 675 falsos alvos estavam a até 60 ms do canto**. Em 481 casos a altura anotada mais próxima vinha antes do erro, incluindo empates, e em 194 vinha depois. Quando se considera a posição dentro da própria barra prevista, 522 estavam mais perto do fim e 376 nos últimos 40 ms. A concentração volta a aparecer nos 125 clipes complementares, com 841 de 908 próximos ao canto e 642 mais próximos da altura anterior.

A unidade é um quadro de 20 ms, portanto uma única barra pode gerar vários erros. A referência de altura do [MIR-1K](https://zenodo.org/records/3532216) define quando há uma nota esperada. Uma segunda anotação indica presença vocal. Uma terceira discrimina sons sem altura. A divisão abaixo cruza as três. Ausência vocal anotada pode incluir resíduos da voz ou do acompanhamento no áudio. A classe sozinha não prova qual fonte se ouviu.

| Quadro com alvo e sem altura de referência | 2.6 | 2.7 |
| --- | ---: | ---: |
| Sem atividade vocal anotada | 547 | 524 |
| Fricativa ou africada | 92 | 89 |
| Som de /h/ | 20 | 19 |
| Oclusiva | 16 | 12 |
| Total | 675 | 644 |

**Hipótese predominante.** O segmentador permite que a barra continue depois da parte cantável da sílaba. A nota nominal pode continuar valendo quando falta medição, mas esse mecanismo explica apenas parte do problema. Em 647 dos 675 instantes já havia alvo antes do último filtro. Em 584 havia um ponto de altura a menos de 25 ms na curva, mesmo sem exigir que ele passasse no limite de afinação do placar. Uma cauda tonal pode enganar também o detector. Essas contagens se sobrepõem. O diagnóstico é compatível com persistência da frequência nas bordas, sem demonstrar uma causa única para todos os quadros.

**Relógio.** Desloquei a consulta da barra em passos de 5 ms, mantendo as anotações fixas. Nenhum deslocamento global melhorou o resultado. A diferença entre as extremidades das barras pede decisões locais. Dos 167 quadros fracos sem alvo, 84 estavam mais perto do fim de uma barra e 83 do começo.

| Deslocamento em ms | −20 | −15 | −10 | −5 | 0 | +5 | +10 | +15 | +20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Falsos alvos | 1.111 | 879 | 819 | 707 | 675 | 737 | 769 | 904 | 968 |
| Fracos sem barra | 335 | 267 | 258 | 194 | 167 | 279 | 271 | 375 | 408 |

## O que aproveitamos dos cinco projetos

A [comparação original](krk-2.0-analise-comparativa.md) cobre a experiência completa. Nesta rodada examinei as implementações abaixo e testei adaptações no KRK. Os números de corte medem somente uma simulação dos limiares de amplitude aplicada aos alvos já ativos da versão 2.6. Usei desvio padrão do sinal em janelas de 25 ms no mesmo instante e estatísticas do clipe. Não são resultados de execução integral dos aplicativos.

| Fonte e mecanismo | Decisão no KRK |
| --- | --- |
| [Nightingale](https://github.com/rzru/nightingale/blob/ac7a37ff3f9af487b42b83f5c0096cc50dce9f0f/client/src/features/playback/lib/pitch/detect.ts) combina energia, clareza e faixa de frequência no microfone | O corte isolado em 0,005 retirou 12 falsos alvos e um quadro fraco cantado. Combinamos indícios de altura e energia. |
| [karaoke-jp](https://github.com/Lanternko/karaoke-jp/blob/10f1fc5e442c1cf3a1d2e49600d29381d870e787/scripts/line_end_repair.py#L84) usa pico local e limita o reparo de uma linha pelo ataque seguinte | Adaptamos a ideia às duas bordas da nota, com teto na barra vizinha e na região da voz principal. A letra fica intacta. |
| [USKMaker](https://github.com/walterfr/UltraStarKaraokeMaker/blob/96f362df2e17c467b31e3acc8415a46b7dd8361c/pitch.py#L143) usa SwiftF0 e energia por palavra | Aproximar o pico da palavra pelo do clipe e aplicar o menor limiar entre −50 dBFS e 30 dB abaixo do pico retirou dois falsos alvos e um quadro fraco. O KRK compara sílaba e frase. |
| [YT Karaoke](https://github.com/uditkarode/karaoke/blob/792ea6102b1213e86d7a0559123f9e71d6bb028a/lib/core/pitch.dart#L235) associa YIN, percentil de energia e continuidade | O corte em 8% do percentil 90 com piso de 0,003 retirou 131 falsos alvos, mas também 44 quadros fracos cantados. Descartamos esse corte global. |
| [MID2BAR Player](https://github.com/keisuke-okb/mid2bar-player/blob/e02bcaa20a48990982c199ad71088caadef47028/app.py#L665) separa atraso do microfone e tempo da nota | Testamos o relógio da referência separadamente. Mantivemos o início inclusivo, fim exclusivo e a calibração independente do microfone. |

## Como o preparo mudou

O [filtro](../../workers/voicing.py) calcula a energia a cada 10 ms. A janela central de 20 ms e a de 40 ms são comparadas ao pico local em ±400 ms e à média quadrática da frase em ±1,5 s. A queda para os próximos 10 a 60 ms ajuda a localizar a saída. A análise combina essas relações com a confiança atual do RMVPE e a confiança dos dois rastreadores 20 ms antes e depois. Uma regressão logística exploratória nos 125 clipes complementares orientou os pesos. O código executa uma soma ponderada ajustada nos conjuntos de desenvolvimento, sem instalar outro modelo. A saída é um indicador assinado, sem interpretação probabilística.

- Abaixo de −1,45 no fim ou −0,35 no início, o filtro pode retirar uma sequência contígua de até nove ou seis medições, preservando ao menos 50 ms e uma curva válida. Há uma compensação limitada de até 0,4 para frases de pico baixo. O ganho de reprodução permanece igual.
- Uma subida rápida da atividade vocal protege o início original se os dois detectores confirmam altura 50 ms depois. Uma pausa já medida como aperiódica conserva suas bordas. Cortes que afetariam intervalos recuperados e pontuáveis são vetados.
- A partir de 0,1 a borda pode recuperar até três medições contíguas. Cada uma exige frequência, confiança e variação local. Desvios maiores que 1,5 semitom exigem continuidade e confirmação do SwiftF0, até cinco semitons. Uma extensão não pode atravessar a próxima barra, mudar de região vocal ou cobrir uma pausa revisada. A lista de cortes desconta o tempo recuperado.
- Aplicação restrita a barras automáticas elegíveis de GAME e consenso. Não há identificadores de música, tempos fixos de MIRROR ou anotações do corpus no processamento. As tolerâncias do placar permanecem iguais.

## Resultado e riscos

Cada clipe usa seu próprio percentil 20 de energia entre quadros com canto anotado para definir voz fraca. Um acerto de altura exige erro de no máximo meio semitom. O grupo de 69 tem 17.864 quadros cantados e 3.584 fracos. Usei os mesmos resultados dos detectores nas duas versões, repeti a seleção de alvo no código TypeScript do palco e verifiquei os dois canais separados dos 222 clipes em volume original. Os totais de Python e TypeScript coincidiram.

| Clipes, versão 2.6 → 2.7 | Falsos alvos | Fracos sem barra | Acertos de altura | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 69 originais | 675 → 644 | 167 → 158 | 17.332 → 17.345 | 3.192 → 3.200 |
| 125 complementares de desenvolvimento | 908 → 842 | 372 → 338 | 34.829 → 34.863 | 6.368 → 6.393 |
| 28 recortes avaliados após o ajuste | 230 → 226 | 85 → 71 | 8.026 → 8.038 | 1.464 → 1.475 |
| **222 distintos** | **1.813 → 1.712** | **624 → 567** | **60.187 → 60.246** | **11.024 → 11.068** |
| 14 vocais originais repetidos a −30 dB | 123 → 122 | 91 → 88 | 3.477 → 3.479 | 586 → 587 |

Nos 69 originais saíram 58 falsos alvos e entraram 27. Houve menos falsos alvos em 29 clipes e mais em 11. Recuperamos 22 quadros fracos e perdemos 13. A ausência de barra em qualquer intensidade passou de 200 para 185. Ainda restam 582 falsos alvos próximos ao canto e 62 mais distantes. Nos 14 atenuados, a classe sem atividade vocal piorou de 96 para 97 mesmo com a melhora total.

Nos 28 recortes novos, oito tiveram menos falsos alvos, cinco tiveram mais e 15 empataram. A cobertura fraca melhorou em 11 e piorou em um. Nenhum perdeu acertos totais de altura. O ganho em falsos alvos nesse conjunto foi pequeno. Os 28 são quintos trechos de músicas dos mesmos 14 intérpretes de calibração. Os cinco intérpretes reservados continuam fora do estudo. Nenhum dos 222 acompanhamentos isolados ganhou alvo. Isso não garante o mesmo em misturas ou outras gravações.

## Reprodução

O [avaliador](../../scripts/evaluate_studio.py) aceita agora o quinto trecho e a opção de diagnóstico. Requer o arquivo local MIR-1K verificado, unrar, ffmpeg e os modelos do Studio. A classificação por tipo de som é exclusiva da avaliação. Os comandos abaixo executam os dois lotes novos e o teste atenuado. Para repetir o conjunto original, use o manifesto padrão e os quatro valores de `--song-rank` no primeiro trecho. Para os 125 complementares, use os valores 1 a 3 de `--song-rank` em cada trecho de 2 a 4.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs --segment 5 --diagnose
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs --segment 5 --diagnose
.local/krk2/bin/python scripts/evaluate_studio.py --quiet --diagnose
```

No primeiro lote novo, a execução desde o áudio encontrou 110 falsos alvos, 86 em quadros sem atividade vocal. Dos 727 quadros fracos, 694 receberam barra e 637 acertaram a altura. Os testes de regressão cobrem a continuação medida até a próxima nota, o limite da voz principal, a cauda tonal, a proteção da pausa, o ataque rápido e o alinhamento das anotações.

## Conferência no produto

A primeira prévia de MIRROR ampliou uma pausa analisada e encurtou o começo de outra nota. Isso abriu dois intervalos em revisão. A proteção de pausas e de ataques de voz em subida corrigiu os dois casos na regra geral. O reprocessamento integral no Studio 2.7 publicou o mapa `6f7423dbc875` para ensaio. O instrumental publicado tem o mesmo SHA-256 do arquivo 08. Os tempos das 59 linhas foram preservados, com três linhas parciais.

- MIRROR manteve 464 notas corroboradas, zero conflitos de prévia, cinco fragmentos descartados e zero lacunas em investigação a partir de 250 ms. A pausa de 109,08 a 109,42 s segue fora do placar. O tempo com alvos passou de 84,599 para 84,234 s. As 155 entradas de corte não se sobrepõem aos alvos ativos.
- Nos recortes de 45 a 69 s, DARMA GRAND PRIX manteve 71 notas corroboradas e nenhuma lacuna aberta, com 15,857 s de alvos. Alright manteve 127 notas corroboradas, três lacunas abertas e 17,541 s de alvos. Esses recortes reutilizaram a separação anterior. Nenhuma das três músicas tem aqui uma referência independente para comprovar a precisão de cada nota.
- Passaram 121 testes dos processadores, 65 dos scripts, 119 da interface, 25 de integração do serviço e um de núcleo. O verificador do placar executou 11.017 verificações em MIRROR. No Chromium, um ensaio de convidado com microfone simulado e saltos de reprodução mostrou a revisão, o placar e o resultado final. A rota opcional da demonstração antiga retornou 404. A biblioteca serviu o mapa verificado da faixa.
- O serviço ficou ativo com processamento habilitado. O estado `blocked` da tarefa com `practice=true` permite ensaio e impede homologação automática. Permanecem pendentes a validação musical e o teste com microfone físico.
