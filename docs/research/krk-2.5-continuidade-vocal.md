# Studio 2.5 • Continuidade do canto

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Medição anterior](krk-2.4-bordas-vocais.md)

## Diagnóstico

Nos 69 clipes de MIR-1K, 669 dos 772 falsos alvos estavam mais perto do fim da barra do que do início. Já 165 dos 198 quadros fracos sem alvo estavam a até 20 ms de alguma borda. A amplitude sozinha falhou nos dois sentidos. Uma consoante ruidosa pode manter o nível de uma vogal, enquanto a frequência de uma voz que perde volume pode continuar mensurável. Num teste mais agressivo, encurtar finais com baixa confiança reduziu os falsos alvos para 656, mas deixou 246 quadros fracos sem alvo. Descartei essa opção.

No [processamento de barras automáticas](../../workers/voicing.py) há três mudanças nas bordas das notas.

- **Início fraco.** Quando a amplitude não indica um ataque claro, o filtro consulta o RMVPE até 20 ms antes da barra. Exige frequência medida, confiança crescente e três observações seguintes com altura e confiança superior a 0,5. O ataque deve estar a até 1,5 semitom da barra e da medição seguinte. O limite acompanha o [placar](../../apps/web/src/solo-score.ts). A borda pode anteceder a observação em 5 ms, respeitando as decisões acústicas e a barra anterior.
- **Fim da vogal.** Uma variação rápida entre amostras pode indicar ruído quando a periodicidade e a confiança na altura estão baixas. Uma queda brusca de amplitude também pode indicar fim de nota se as quatro medições seguintes perderem a altura. Antes desses dois cortes adicionais, o filtro verifica se a última frequência ainda acompanha a anterior. O teste de queda já existente em 2.4 continua ativo.
- **Pausas.** Um pico de correlação isolado entre duas observações fracas pode interromper a detecção de uma pausa. Agora o filtro considera esse pico parte da pausa se nenhum dos detectores sustentar a retomada. Para intervalos internos bastam quatro observações fracas seguidas em vez de cinco.

O filtro não recebe o nome da música, o intérprete ou a referência de avaliação. A partitura importada continua fora desse processamento.

## Teste de cada alteração isolada

Mesmas medições de GAME, SwiftF0 e RMVPE, mesmas revisões anteriores, mesmos critérios de crédito. Os números são quadros de 20 ms, não notas inteiras. A referência externa identifica o canto e a altura. Cada acerto exige erro máximo de meio semitom no alvo local. O grupo fraco usa a energia abaixo do percentil 20 dos quadros cantados de cada clipe.

| Configuração nos 69 clipes | Falsos alvos | Fracos sem alvo | Acertos totais | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 2.4 | 772 | 198 | 16.697 | 3.069 |
| Apenas início | 805 | 168 | 16.720 | 3.088 |
| Apenas fim | 727 | 205 | 16.695 | 3.068 |
| Apenas pausas | 726 | 200 | 16.697 | 3.069 |
| **2.5 em conjunto** | **720** | **177** | **16.718** | **3.087** |

Dos 772 falsos alvos, 85 saíram e 33 novos entraram. A contagem caiu em 33 clipes, ficou igual em 24 e subiu em 12. Entre os 3.584 quadros fracos, 30 recuperaram a barra e nove perderam. Dos 177 ausentes, 85 já estavam sem alvo antes do filtro e 92 perderam o alvo nessa etapa. Entre os 17.864 quadros cantados houve 23 novos acertos de afinação e duas perdas. Os controles instrumentais continuaram sem alvos.

Dos 720 falsos alvos restantes, 647 ficam a até 60 ms de um quadro anotado com canto e 73 ficam mais longe. A avaliação conserva todos eles. Proximidade temporal não demonstra erro de anotação. Cortar uma margem fixa penalizaria também vogais válidas.

## Transferência para outros recortes

| Grupo | Falsos alvos vocais | Fracos sem alvo | Acertos totais | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 28 recortes adicionais da análise anterior | 247 → 220 | 102 → 89 | 7.509 → 7.526 | 1.358 → 1.372 |
| 14 recortes usados para revisar finais fracos | 118 → 104 | 60 → 59 | 3.722 → 3.726 | 663 → 665 |
| 14 recortes separados no teste das bordas | 111 → 101 | 50 → 48 | 3.189 → 3.191 | 566 → 568 |
| 14 recortes que revelaram o problema instrumental | 125 → 116 | 51 → 44 | 3.827 → 3.832 | 707 → 711 |
| 14 recortes finais separados de todos os ajustes | 160 → 144 | 50 → 45 | 3.883 → 3.890 | 696 → 702 |
| 14 clipes originais atenuados em 30 dB | 124 → 124 | 97 → 93 | 3.349 → 3.351 | 558 → 559 |

A primeira tentativa nos 14 recortes de revisão piorou os fracos ausentes de 60 para 63. As seis perdas ficaram nos primeiros 5 ms após o início de um corte. Isso motivou proteger a última medição com frequência contínua. Esses clipes passaram a fazer parte do desenvolvimento. O primeiro lote com o terceiro trecho foi medido depois de fixar as regras de borda. Seis clipes tiveram menos falsos alvos e oito empataram. Quatro quadros fracos recuperaram barras e dois perderam. Os recortes usam as mesmas vozes de calibração. As cinco vozes reservadas para homologação permaneceram intactas.

Nos recortes de 45 a 69 s com separação real, DARMA GRAND PRIX manteve 71 barras corroboradas e nenhuma lacuna aberta. A duração pontuável passou de 15,645 para 15,730 s. Alright passou de 126 para 127 barras corroboradas, com 17,901 → 17,757 s e três lacunas em investigação. Uma divisão pode gerar mais barras sem aumentar a duração. Não há anotação independente para aferir a afinação dessas gravações.

## Quando a pista instrumental parece canto

No segundo lote de terceiros trechos, o canal instrumental de `khair_5_03` acumulou 261 falsos alvos em 2.4 e 259 após as mudanças nas bordas. Nenhum desses 259 alvos correspondia à altura de canto anotada. O canal vocal correto teve 277 acertos em 296 quadros cantados. As verificações de fala e altura aceitavam juntas evidências moderadas do instrumento durante quase toda a passagem.

Na revisão final, a via que combina atividade de fala e RMVPE exige também uma janela próxima com produto das médias de confiança de pelo menos 0,6. A janela mede 100 ms e a busca alcança quatro segundos de cada lado. Isso permite reconhecer sílabas fracas ao redor da evidência mais forte. As alternativas de concordância entre detectores e contraste com o acompanhamento continuam disponíveis. A regra reduziu o controle de 259 para zero e não mudou os totais vocais dos lotes anteriores. Pode haver perda em frases inteiras fracas sem qualquer confirmação próxima.

No último lote de 14 recortes, oito tiveram menos falsos alvos, cinco empataram e um piorou. Sete tiveram menos quadros fracos sem alvo, cinco empataram e dois pioraram. Os controles instrumentais ficaram em zero nas duas versões. No total de 153 clipes distintos, sem somar o ensaio atenuado, os falsos alvos vocais passaram de 1.533 para 1.405 e os quadros fracos sem alvo de 511 para 462. Os controles instrumentais passaram de 261 para zero. Esse total reúne desenvolvimento e verificação e não mede generalização para intérpretes inéditos.

## MIRROR na biblioteca

O Studio publicou a previsão `408e02fe36a0` (prefixo SHA-256) em modo Ensaio. O instrumental 08 manteve o prefixo `c070d77b39c4`. A verificação de integridade conferiu os arquivos da publicação, o catálogo SQLite e a temporização das 59 linhas. Três linhas permanecem parcialmente alinhadas. São 464 notas corroboradas e 84,488 s de alvos, 301 ms a menos que em 2.4. Há 134 cortes com 7,246 s no total e cinco fragmentos descartados. A pausa entre 109,080 e 109,420 s segue sem altura estável e fora da pontuação. Não há lacunas em investigação a partir de 250 ms.

Após a última mudança no detector de contexto, uma nova execução da etapa de melodia confirmou igualdade dos diagnósticos e dos 464 eventos com a publicação. O [avaliador do palco](../../scripts/verify_studio_targets.ts) passou em 9.757 verificações sintéticas, 465 com alvo e 9.292 sem alvo. As verificações podem repetir posições. Depois do reinício, o Chromium confirmou os 15 atalhos de revisão e a lista de cortes. Acionei o primeiro atalho de cada seção e o ensaio de convidado chegou ao placar final com microfone simulado. A rota da demonstração antiga retornou 404. A biblioteca funcionou sem ela. A homologação musical e o canto com microfone físico permanecem sem validação.

## Como repetir as medições

Use os [ambientes e modelos do Studio](../krk-studio.md) e o arquivo MIR-1K local. A partir da raiz, execute os grupos na ordem abaixo. Os primeiros cinco formam o conjunto de 69 clipes. Os dois seguintes formam o conjunto de 28. O oitavo foi usado para a revisão dos finais fracos. O segundo grupo com `--segment 3` motivou uma revisão do detector de contexto vocal. O terceiro grupo ficou fora de todos os ajustes. A atenuação repete as primeiras 14 gravações, portanto deve ser avaliada à parte.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 4
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs --segment 2
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs --segment 2
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3 --segment 2
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs --segment 3
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs --segment 3
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3 --segment 3
.local/krk2/bin/python scripts/evaluate_studio.py --quiet
```

Na saída do [avaliador](../../scripts/evaluate_studio.py), use a coluna `voicing` para a versão instalada. Compare `false`, `soft - soft_targets`, `contour` e `soft_hits`. A coluna `acoustic` representa uma etapa intermediária da mesma execução. Para a comparação histórica foram reaplicados os filtros 2.4 e 2.5 às mesmas observações dos detectores. A execução completa de `--other-songs --segment 3` confirmou os 101 falsos alvos, os 48 quadros fracos sem alvo, os 3.191 acertos e o controle instrumental sem alvos.

Os [testes do filtro](../../workers/tests/test_voicing.py) cobrem a recuperação de início fraco com uma nota vizinha diferente, o fim de vogal seguido de ruído de volume semelhante, a última oscilação fraca e a diferença entre uma pausa acústica e uma falha temporária dos detectores. Passaram 113 testes de processamento, 62 dos scripts, 25 do serviço, um do núcleo C++ e 118 da interface.

Para repetir a verificação do placar com a publicação deste PC, use os comandos abaixo.

```bash
apps/web/node_modules/.bin/esbuild scripts/verify_studio_targets.ts --bundle --platform=node --outfile=.local/verify-studio-targets.cjs
node .local/verify-studio-targets.cjs .local/data/attempts/ea0b4876-8692-4d97-9107-0f72bd470615/prediction.json
```
