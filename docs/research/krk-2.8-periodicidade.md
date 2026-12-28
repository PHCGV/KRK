# Studio 2.8 • Onde se perdem as bordas do canto

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Análise anterior](krk-2.7-falsos-alvos.md)

## O que explicava os 644 falsos alvos

A unidade de avaliação é um quadro de 20 ms. Nos 69 clipes originais, **os 644 quadros afetavam 380 das 1.079 barras elegíveis**. Dessas 380, 378 também cobriam algum canto com altura anotada. Só duas ficavam inteiramente fora do canto anotado na grade de avaliação. Remover as barras inteiras prejudicaria a cobertura vocal. Em 322 casos, o falso alvo durou apenas um quadro consecutivo.

Em cada instante contei a presença de uma barra elegível em cinco etapas. O primeiro mapa já inclui a validação inicial de GAME e SwiftF0. O teste verifica a cobertura temporal, sem exigir que o identificador da barra permaneça igual. Nos 69 clipes, 591 dos 644 erros já estavam presentes no primeiro mapa e persistiram nas quatro etapas seguintes. Nos 125 clipes complementares ocorreu o mesmo com 760 dos 842 erros. A persistência mostra onde o erro aparece, mas não identifica sozinha qual modelo ou qual fonte sonora causou o desvio.

| Caminho dos falsos alvos nos 69 clipes | 2.7 | 2.8 |
| --- | ---: | ---: |
| Ativos do mapa inicial ao fim | 591 | 574 |
| Iniciados na reparação do contorno | 8 | 8 |
| Iniciados no consenso | 10 | 10 |
| Ativos apenas após o filtro vocal | 31 | 37 |
| Removidos no consenso e depois reativados | 4 | 5 |
| **Total** | **644** | **634** |

O segundo problema se divide entre recuperar informação perdida e evitar cortes. Dos 158 quadros fracos ausentes na 2.7, 143 tinham uma borda de barra a até 30 ms. Em 148 havia frequência no RMVPE, mas só em 72 ela estava a até meio semitom da referência. Usar qualquer frequência disponível para cobrir a lacuna criaria alvos errados.

| Caminho dos quadros fracos sem barra | 2.7 | 2.8 |
| --- | ---: | ---: |
| Ausentes desde o início | 61 | 53 |
| Perdidos no consenso | 9 | 9 |
| Presentes desde o início e cortados no filtro vocal | 88 | 72 |
| Recuperados no consenso e cortados depois | 0 | 1 |
| **Total** | **158** | **135** |

## Mudança no processamento

O [filtro de voz](../../workers/voicing.py) agora verifica se a onda se repete no período da frequência proposta. Em uma janela de 40 ms a 16 kHz, subtrai a média e compara a onda consigo mesma, deslocada por um período arredondado à amostra mais próxima. A correlação normalizada usa as energias dos dois segmentos. A defasagem é determinada pela nota a verificar. Procurar a maior correlação entre várias defasagens poderia validar outra frequência.

O filtro combina periodicidade e atividade local do Silero com a energia da frase e os rastreadores já usados na 2.7. O ajuste do indicador de borda em quadros com altura é `4 × (periodicidade + atividade − 1,25) − confiança do RMVPE`. É uma heurística calibrada nos clipes de desenvolvimento. Com confiança de pelo menos 0,65 e periodicidade acima de 0,4, o ajuste fica limitado ao intervalo de −1 a 2. Isso reduz cortes quando uma vogal continua depois que o detector de fala perde confiança. No teste sintético, uma nota que deveria terminar aos 640 ms era interrompida aos 575 ms antes dessa proteção.

Uma borda pode recuperar até quatro observações consecutivas a cada 10 ms, com frequência medida e confiança a partir de 0,12. Mudanças entre 1,5 e cinco semitons precisam de continuidade com a altura vizinha e de confirmação do SwiftF0 ou periodicidade acima de 0,5. O teste de regressão verifica tanto uma curva fraca confirmada na onda quanto a rejeição de outro tom na mesma janela. A regra não altera a tolerância de afinação do cantor, o áudio, as partituras importadas ou os limites de pausas já revisadas.

## Resultados comparáveis

O [avaliador](../../scripts/evaluate_studio.py) usa o mesmo relógio e a mesma referência externa do MIR-1K nas duas versões. Voz fraca corresponde a energia abaixo do percentil 20 entre quadros com altura anotada no próprio clipe. Acerto exige diferença de até meio semitom. Os resultados abaixo reutilizam as mesmas transcrições e medições dos detectores. A seleção de alvo foi repetida com o código TypeScript do placar e coincidiu com a contagem em Python.

| Clipes da versão 2.7 para a 2.8 | Falsos alvos | Fracos sem barra | Acertos de altura | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 69 originais | 644 → 634 | 158 → 135 | 17.345 → 17.366 | 3.200 → 3.219 |
| 125 complementares | 842 → 806 | 338 → 301 | 34.863 → 34.886 | 6.393 → 6.415 |
| 28 quintos trechos já conhecidos | 226 → 214 | 71 → 68 | 8.038 → 8.041 | 1.475 → 1.478 |
| 28 sextos trechos fora do ajuste | 194 → 191 | 77 → 68 | 8.350 → 8.359 | 1.558 → 1.564 |
| **250 clipes distintos** | **1.906 → 1.845** | **644 → 572** | **68.596 → 68.652** | **12.626 → 12.676** |
| 14 vocais repetidos a −30 dB, fora da soma | 122 → 115 | 88 → 75 | 3.479 → 3.493 | 587 → 597 |

- **69 originais.** Saíram 42 falsos alvos e entraram 32. Houve redução em 23 clipes, empate em 29 e aumento em 17. Nos quadros fracos, 32 recuperaram a barra e nove perderam. Considerando todas as intensidades, a ausência de barra caiu de 185 para 162.
- **28 sextos trechos.** Oito melhoraram, oito pioraram e 12 empataram em falsos alvos. A cobertura fraca melhorou em nove e piorou em quatro. A quantidade de barras com algum falso alvo subiu de 110 para 113, apesar da redução em quadros. Uma sequência de 23 quadros consecutivos, 460 ms, continuou presente. A melhora em falsos alvos foi pequena nesse grupo.
- **250 acompanhamentos isolados.** Nenhum alvo pontuável nas duas versões. Os 250 recortes usam 14 intérpretes de calibração. Os cinco intérpretes reservados continuam fora da análise. Os resultados não demonstram generalização a todas as vozes ou misturas.

### O que ainda está errado

Dos 634 falsos alvos originais restantes, 577 estão a até 60 ms do canto. A anotação de atividade vocal identifica 519 em regiões sem voz e 115 em sons vocais sem altura, incluindo 91 fricativas ou africadas, contra 89 antes. A nova extensão também elevou de 35 para 42 os falsos alvos ausentes imediatamente antes do filtro. O ganho líquido veio principalmente dos casos herdados. O próximo ponto de investigação é a duração inicial das notas e a recuperação que atravessa consoantes. Os 53 quadros fracos ausentes desde o primeiro mapa exigem atenção especial, pois não basta evitar o corte final.

## Como repetir a medição

Execute na raiz com os modelos e o arquivo local verificado do MIR-1K, ffmpeg e unrar. O primeiro trecho usa o manifesto padrão mais as quatro posições de música. Do segundo ao quarto trecho use as três primeiras posições. Para o quinto e o sexto use as duas primeiras.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py --diagnose
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs --segment 6 --diagnose
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs --segment 6 --diagnose
.local/krk2/bin/python scripts/evaluate_studio.py --quiet --diagnose
```

Os campos `false_kept`, `false_removed`, `false_added`, `soft_lost` e `soft_recovered` comparam cada etapa à anterior. Com `--diagnose`, cada dígito de `false_path_11111` ou `soft_missing_path_11110` mostra presença (1) ou ausência (0) na ordem mapa inicial, reparo de contorno, consenso, revisão acústica e filtro vocal. As anotações são lidas apenas para avaliação. A reprodução com o código atual mede a 2.8. A tabela registra a comparação pareada executada com o filtro anterior preservado localmente.

## Exame dos intervalos longos

Comparei quatro trechos com mais de dez falsos alvos consecutivos. A correlação entre pistas é o maior valor absoluto da correlação cruzada, normalizada pela energia das duas janelas, com deslocamentos de até 20 ms para cada lado. É um teste exploratório de semelhança entre a pista vocal e o acompanhamento. Não é a medida de periodicidade usada em produção.

| Recorte e intervalo em segundos | Quadros | Atividade de fala média | Confiança média RMVPE / SwiftF0 | Correlação entre pistas |
| --- | ---: | ---: | ---: | ---: |
| abjones_5_01, 7,62 a 7,84 | 11 | 0,549 | 0,769 / 0,886 | 0,080 |
| geniusturtle_8_01, 4,18 a 4,42 | 12 | 0,204 | 0,580 / 0,814 | 0,099 |
| khair_1_01, 1,36 a 1,74 | 19 | 0,821 | 0,874 / 0,859 | 0,040 |
| davidson_5_06, 6,32 a 6,78 | 23 | 0,023 | 0,924 / 0,838 | 0,381 |

Em davidson_5_06, o vocal ficou 23 dB abaixo do acompanhamento. A altura mediana estimada no vocal foi 122 Hz, próxima de uma oitava abaixo dos 247 Hz do acompanhamento. A correlação passou de 0,147 nos 460 ms anteriores para 0,381. Isso justifica investigar vazamento ou confusão de oitava. Em khair_1_01, a atividade vocal seguiu alta com baixa correlação entre pistas. Os quatro casos não sustentam um corte global baseado no volume, na presença de fala ou na oitava. A causa física desses resíduos ainda precisa de confirmação.

## Conferência com o áudio e no produto

A execução dos dois lotes novos desde o áudio, sem reutilizar as transcrições do teste pareado, confirmou os 191 falsos alvos, 68 quadros fracos sem barra, 8.359 acertos de altura e zero alvos instrumentais no código do placar. No segundo lote, o diagnóstico rastreou todos os 96 falsos alvos e os 22 quadros fracos sem barra até suas etapas de origem.

Em recortes de 45 a 69 segundos de músicas da biblioteca de testes, DARMA GRAND PRIX conservou 71 notas corroboradas e zero lacunas em investigação, com 15,757 s de alvos. Alright conservou 127 notas corroboradas e três lacunas em investigação, com 17,289 s de alvos. Foram reutilizadas as separações anteriores. As duas músicas e MIRROR não têm mapa independente de referência para certificar a afinação de cada nota.

Os testes automatizados passaram em cinco grupos, com 123 testes de processamento, 67 de scripts, 25 de integração do serviço, 119 da interface e um de núcleo. A pontuação com microfone físico e a homologação musical continuam pendentes.

MIRROR foi reprocessada e publicada para ensaio no Studio 2.8. O mapa servido pela biblioteca correspondeu ao arquivo validado (SHA-256 iniciado em `d6d042248c8c`). O instrumental 08 e os tempos das 59 linhas permaneceram iguais. Há três linhas parciais, 464 notas corroboradas, cinco fragmentos descartados, zero conflitos de prévia e zero lacunas em investigação de pelo menos 250 ms. O intervalo de 109,08 a 109,42 s continua classificado como sem altura estável. A duração com alvos passou de 84,234 para 83,483 s. Os 175 intervalos retirados não se sobrepõem às barras elegíveis.

O verificador do placar executou 11.828 checagens. No navegador, o ensaio como convidado chegou ao resultado com saltos de reprodução e microfone simulado. A rota opcional da demonstração antiga retornou 404. A biblioteca e a sessão de ensaio funcionaram. O serviço ficou com processamento habilitado e sem tarefa ativa. O estado `blocked` com `practice=true` impede a homologação automática e permite ensaiar.
