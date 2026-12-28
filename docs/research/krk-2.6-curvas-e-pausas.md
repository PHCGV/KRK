# Studio 2.6 • Curvas de afinação e pausas

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Resultados da versão 2.5](krk-2.5-continuidade-vocal.md)

## Por que uma barra podia indicar a nota errada

O problema apareceu nas duas extremidades das barras e também dentro delas. A amplitude de uma cauda de som pode permanecer estável depois do fim do canto. Uma sílaba fraca pode começar antes de ganhar volume. E mesmo quando SwiftF0 e RMVPE acompanhavam uma mudança gradual de altura, a barra automática podia voltar à altura nominal se a diferença ultrapassasse 1,5 semitom. O erro afetava a nota vista e a afinação cobrada.

O [filtro vocal](../../workers/voicing.py) agora compara a energia de janelas de 20 ms com o pico de uma vizinhança de 1,5 s. Combina essa relação com as confianças dos dois detectores no entorno de cada borda. Esse indicador auxilia a decidir onde começar ou terminar uma barra. A frequência precisa ser medida. Não há ganho aplicado ao áudio de reprodução. O estudo exploratório comparou energia, periodicidade e confiança temporal em 84 clipes adicionais. A regra final é uma combinação explícita desses sinais e não precisa de um modelo treinado adicional.

Para seguir uma mudança de altura dentro da nota, são necessárias três medições consecutivas do RMVPE com variações de até 1,4 semitom por passo. Pelo menos duas precisam concordar com o SwiftF0 a menos de 0,8 semitom. Cada ponto que ultrapassa o limite normal precisa de concordância própria. Os pontos confirmados recebem `bend: true` e podem distar até cinco semitons da altura nominal de GAME. Inícios recuperados respeitam a barra anterior, os limites da voz principal e as decisões acústicas protegidas. Não se acrescenta um novo ataque rítmico.

O [palco](../../apps/web/src/Stage.tsx) desenha essas barras consultando a mesma função que o [placar](../../apps/web/src/solo-score.ts). Continuam valendo a distância temporal máxima de 25 ms, o limite comum de 1,5 semitom para pontos de GAME sem confirmação e a regra anterior de seis semitons para barras de consenso. A tolerância do canto do usuário não mudou. Partituras importadas não ganham essa extensão.

## O que mudou nos 69 clipes originais

Cada unidade representa um quadro de 20 ms. Os 17.864 quadros cantados e os 3.584 fracos foram definidos pela referência externa e pela energia do áudio. O grupo fraco inclui os quadros cantados abaixo do percentil 20 de energia de cada clipe. O acerto exige um alvo local a até meio semitom da referência. Todos os alvos em quadros sem canto são falsos, mesmo junto à borda de uma sílaba.

| Processamento | Falsos alvos | Fracos sem barra | Acertos totais | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 2.5 | 720 | 177 | 16.718 | 3.087 |
| Apenas energia e confiança nas bordas | 668 | 174 | 16.722 | 3.090 |
| Apenas continuidade da curva e do ataque | 727 | 170 | 17.328 | 3.189 |
| **2.6 em conjunto** | **675** | **167** | **17.332** | **3.192** |

As comparações usaram as mesmas observações de entrada. A análise das bordas retirou mais falsos alvos quando usada sozinha. A combinação preservou sete quadros fracos adicionais e acertou mais 610 alturas em relação à análise isolada das bordas.

- Saíram 71 falsos alvos e entraram 26. A contagem caiu em 26 clipes, não mudou em 32 e aumentou em 11. Dos 675 restantes, 607 estão a até 60 ms de um quadro cantado e 68 mais longe.
- Quinze quadros fracos recuperaram a barra e cinco perderam. Dos 167 ausentes, 79 já chegavam sem alvo e 88 foram perdidos na filtragem final.
- Houve 644 novos acertos e 30 perdas de afinação. O saldo foi positivo em 66 clipes, nulo em dois e negativo em um. O total de quadros cantados sem barra, incluindo todas as intensidades, passou de 218 para 200.

## Outros trechos

| Conjunto | Falsos alvos | Fracos sem barra | Acertos totais | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 84 clipes complementares de desenvolvimento | 685 → 625 | 285 → 269 | 22.165 → 22.951 | 4.018 → 4.168 |
| 14 clipes originais a −30 dB | 124 → 123 | 93 → 91 | 3.351 → 3.477 | 559 → 586 |
| 14 recortes novos, primeiro lote | 126 → 119 | 42 → 39 | 3.770 → 3.894 | 667 → 709 |
| 14 recortes novos, segundo lote | 103 → 93 | 31 → 31 | 4.181 → 4.322 | 779 → 820 |
| 13 recortes novos, lote final | 85 → 71 | 41 → 33 | 3.543 → 3.662 | 624 → 671 |

Nos 194 clipes distintos, sem duplicar o ensaio atenuado, os falsos alvos vocais passaram de 1.719 para 1.583 e os quadros fracos sem barra de 576 para 539. Foram 50.377 → 52.161 acertos de altura e 9.175 → 9.560 entre os quadros fracos. Uma segunda medição usou diretamente as funções de seleção de notas e altura do palco em TypeScript. Os totais coincidiram com a comparação em Python.

O segundo lote revelou que o acompanhamento de `khair_5_04` ainda podia parecer canto. Havia 214 quadros instrumentais pontuáveis em 2.5 e 215 no primeiro protótipo. Nenhum desses 215 coincidia com a altura cantada na referência. Um pico passageiro de fala podia habilitar uma passagem instrumental tonal. Por isso o segundo lote passou a fazer parte do desenvolvimento.

Agora as duas vias de detecção de contexto verificam uma vizinhança de quatro segundos de cada lado. A primeira procura simultaneidade de fala e altura em 200 ms. A segunda admite uma vogal com fala moderada se houver concordância forte e sustentada dos detectores de altura e atividade de fala sustentada na vizinhança. A confirmação por contraste entre as pistas permanece disponível. Exigir apenas a primeira via teria excluído 11 notas de MIRROR. A combinação preservou as 464 e reduziu a contagem instrumental dos 194 clipes para zero. Um instrumento sobreposto ao canto ainda pode ter características vocais.

Os 13 recortes finais foram medidos após os ajustes. Sete tiveram menos falsos alvos, cinco empataram e um piorou. A cobertura de voz fraca melhorou em sete, empatou em cinco e piorou em um. Todos ganharam acertos de altura. Esses recortes são dos mesmos intérpretes de calibração. Os cinco intérpretes reservados para homologação continuam fora da análise.

Nos recortes separados de 45 a 69 segundos, DARMA GRAND PRIX manteve 71 barras corroboradas e nenhuma lacuna aberta, com 15,730 → 15,810 s de alvos. Alright manteve 127 barras corroboradas e três lacunas em investigação, com 17,757 → 17,677 s. Falta uma referência independente para medir a precisão musical dessas gravações.

## MIRROR e testes do produto

O Studio 2.6 publicou MIRROR para ensaio, com SHA-256 da previsão iniciado por `daf0ecd3991d`. O instrumental 08 manteve o prefixo `c070d77b39c4`. Os arquivos conferem com os hashes do catálogo e a verificação de integridade SQLite retornou `ok`. As 59 linhas mantiveram a temporização anterior e três continuam parcialmente alinhadas.

A duração pontuável passou de 84,488 para 84,599 s. Há 136 cortes de voz e cinco fragmentos descartados. A única lacuna bruta de pelo menos 250 ms permanece entre 109,080 e 109,420 s, sem altura estável e sem pontuação. Não há lacunas em investigação nesse limite.

O reprocessamento completo precedeu o último ajuste de contexto vocal. Depois desse ajuste o serviço foi reiniciado com o perfil atualizado. A nova execução da melodia manteve as métricas e os diagnósticos e confirmou os tempos e as alturas dos 464 eventos com tolerância de 0,0001 semitom. A comparação com os dados intermediários não foi idêntica byte a byte. A diferença máxima de altura local entre esses dados e a publicação ficou abaixo de 0,00002 semitom.

Foram verificados 537 pontos de curva em 142 barras com alteração de altura. O [verificador do placar](../../scripts/verify_studio_targets.ts) usou a frequência medida de cada ponto como entrada e conferiu a pontuação. Foram 10.340 verificações sintéticas ao todo, incluindo 1.002 com alvo e 9.338 sem alvo. Alguns intervalos aparecem em mais de um diagnóstico. A contagem não corresponde à duração ou a novas notas.

Passaram 117 testes dos processadores, 62 dos scripts, 25 do serviço, um do núcleo C++ e 119 da interface. No Chromium, o ensaio pela biblioteca chegou ao resultado final como convidado com microfone simulado. O teste conferiu os 15 atalhos de revisão e a lista de 136 cortes e acionou o primeiro de cada grupo. A rota da demonstração antiga retornou 404. A biblioteca funcionou sem ela. O canto físico e a homologação musical continuam pendentes.

## Como verificar

Os comandos da [versão 2.5](krk-2.5-continuidade-vocal.md) reproduzem os 153 clipes anteriores e a atenuação. O [avaliador](../../scripts/evaluate_studio.py) usa a coluna `voicing` para o processamento final. A coluna `contour` mede a altura local, enquanto `correct` considera a altura nominal da barra. A diferença `soft - soft_targets` conta os quadros fracos sem barra. Para obter os resultados históricos é necessário aplicar o filtro anterior às mesmas medições.

Os comandos adicionais abaixo avaliam os quartos trechos por gravação e verificam a publicação local.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs --segment 4
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs --segment 4
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3 --segment 4
apps/web/node_modules/.bin/esbuild scripts/verify_studio_targets.ts --bundle --platform=node --outfile=.local/verify-studio-targets.cjs
node .local/verify-studio-targets.cjs .local/data/attempts/a1d88a07-4b65-44b3-b649-33116ccc2abf/prediction.json
```
