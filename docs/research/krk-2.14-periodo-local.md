# Studio 2.14 • Altura medida na onda vocal

23 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Versão anterior](krk-2.13-bordas-swift.md)

## Onde o sistema errava

Nos 317 clipes anteriores, 1.028 dos 1.904 falsos alvos estavam a até 10 ms do início ou do fim de um conjunto de barras separado dos vizinhos por mais de 10 ms. Um veto baseado só em confiança de transição inferior a 0,2 atingiria 248 falsos alvos e 58 quadros cantados, dos quais 56 fracos. Essa contagem de quadros não simula o efeito de cortar uma nota inteira.

A [medição de altura](../../workers/target_pitch.py) já verificava se a onda se repetia no período proposto pelo rastreador. Essa verificação sozinha não informava qual período predominava. No teste de regressão, os detectores informavam 220 Hz sobre uma vogal de 232 Hz e o placar mantinha MIDI 57. A nova medição aproxima o alvo de MIDI 58. No controle de 330 Hz, o algoritmo preserva a nota anterior e impede que a frequência concorrente substitua o alvo.

## Como a correção funciona

- **Presença vocal.** O modelo, os pesos e a decisão sobre o contexto vocal permanecem iguais. Uma onda periódica sozinha não habilita uma nota.
- **Altura musical.** Em janelas completas de 40 ms a 16 kHz, a autocorrelação procura o pico local dominante entre 25 e 214 amostras. A normalização usa a energia da janela inteira e o pico é interpolado entre amostras. A correção interna exige força mínima de 0,35 e divergência acima de 0,25 e até 1,25 semitom em relação ao ponto existente. Permanecem os limites da curva e da nota. O teste do período exato original continua independente.
- **Tempo.** A [segmentação](../../workers/target_timing.py) admite uma extensão medida quando a via habitual falha, há continuidade com a altura vizinha, presença de pelo menos 0,10 e evidência temporal de pelo menos 0,45. Uma frequência concorrente forte pode interromper uma saída com evidência temporal abaixo de 0,30. O veto respeita a oitava, as revisões e os pontos protegidos. Um protótipo que vetava também ataques eliminou vogais válidas. Mapas importados ficam fora da alteração.

## Comparação com a 2.13

Mesmas observações e propostas nas duas versões. A unidade é um quadro de 20 ms. Um falso alvo é uma posição pontuável sem altura anotada. Fraco indica o quinto de menor energia dos quadros cantados do clipe. Acerto exige até meio semitom de erro no alvo utilizado pelo placar. Os subconjuntos se sobrepõem.

| Recorte | Falsos alvos | Fracos sem barra | Acertos | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 317 originais | 1.904 → 1.903 | 606 → 594 | 87.846 → 88.780 | 16.289 → 16.915 |
| 57 adicionais | 403 → 403 | 117 → 116 | 16.118 → 16.283 | 3.019 → 3.121 |
| 374 juntos | 2.307 → 2.306 | 723 → 710 | 103.964 → 105.063 | 19.308 → 20.036 |
| Entre os 374, 123 clipes de 43 gravações fora do treino | 823 → 822 | 268 → 267 | 34.241 → 34.579 | 6.368 → 6.593 |
| Controle 31, 14 clipes | 84 → 84 | 27 → 27 | 3.667 → 3.707 | 655 → 679 |
| Controle 32, 14 clipes | 88 → 88 | 24 → 23 | 3.733 → 3.788 | 676 → 717 |
| Controle 33, 14 clipes | 60 → 60 | 36 → 34 | 3.495 → 3.536 | 624 → 658 |
| Controle 34, 14 clipes inéditos | 67 → 67 | 24 → 24 | 3.971 → 4.006 | 735 → 757 |
| 14 trechos atenuados em 30 dB | 105 → 105 | 62 → 61 | 3.507 → 3.543 | 609 → 632 |

Em 374 clipes, três falsos alvos saíram e dois apareceram, em `amy_14_01` a 7,70 s e `fdps_5_07` a 4,86 s. Treze quadros fracos ganharam cobertura e nenhum perdeu. Houve 1.189 novos acertos de altura e 90 perdas. Os canais instrumentais isolados ficaram sem alvos. As funções reais do placar e o avaliador offline concordaram nas somas gerais, fora do treino e nos quatro controles.

Em 41 das 43 gravações fora do treino houve ganho líquido de altura e em duas houve empate. A reamostragem de gravações com reposição, 10 mil repetições e semente 42, deu intervalo descritivo de 95% de 237 a 450 acertos adicionais. Para falsos alvos removidos e quadros fracos recuperados, os dois intervalos foram de 0 a 3. **O ganho consistente foi de altura. A redução dos erros de tempo ainda é pequena.**

O controle 34 usa um recorte ainda não avaliado de cada um dos 14 cantores de calibração, em gravações fora do treino, depois de fixar as regras. São outras partes de gravações conhecidas. Os cinco cantores reservados não participaram. Dessas 67 falhas, 51 tinham barra nas quatro etapas observadas. Dez dos 24 quadros fracos sem alvo ficaram sem cobertura nas quatro etapas.

## Verificação independente

Os períodos das alturas anotadas no conjunto se concentram em números inteiros de amostras a 16 kHz. Isso pode favorecer uma medição por autocorrelação. O [teste sintético](../../workers/tests/test_voicing.py) gera sinais com frequências conhecidas de 85 a 550 Hz, com e sem vibrato, duas intensidades, dois níveis de ruído e erros induzidos de 0 e ±0,7 semitom. Os 15.360 pontos avaliados ficaram a até meio semitom da curva gerada. O erro máximo foi de 0,32 semitom. O teste isola a altura dentro de uma barra e não mede a detecção de canto.

Com as observações locais do MIR-1K, execute na raiz do projeto.

```bash
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent34 --outside-training --baseline-only
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent34 --outside-training --baseline-only --instrument
```

## Limite da evidência de altura

Entre os 822 falsos alvos fora do treino, 674 tinham barras em todas as quatro medições do processamento. Em 633, o período dominante estava a até meio semitom do alvo publicado pelo avaliador. Em 521 havia também um pico de força pelo menos 0,50. Em 276 desses casos, presença e transição atingiram pelo menos 0,60. Esses números medem concordância entre sinais que compartilham a mesma onda. Não comprovam canto e não permitem distinguir reverberação, vazamento e diferença de anotação.

Dos 267 quadros fracos ausentes, 130 ficaram sem barra nas quatro medições, 90 perderam a cobertura antes da segmentação final e 47 durante essa etapa. Em 206 dos 267 foi possível medir um pico próximo da altura anotada, mas somente 80 tinham força de pelo menos 0,50. Usar todo pico como prova de canto exporia também os 521 falsos alvos com forte periodicidade. O próximo teste precisa discriminar o início e a interrupção da emissão vocal independentemente da frequência.

## Publicação local

O Studio respondeu como 2.14.0, com preparação habilitada e homologação musical pendente. Foram aprovados 359 testes distintos, sendo 141 do processamento, 73 dos scripts, 119 da interface, 25 do serviço e um do núcleo C++. O teste opcional da demonstração foi executado com o instrumental 08 em instância temporária.

A publicação de ensaio de MIRROR tem SHA-256 `4655fe6219912799047eee6c2e9c2f091bec364150e6e0746475629a3b106c8c`. As quatro pistas mantiveram seus hashes. O novo mapa coincidiu com a prévia em limites e curvas. São 464 notas corroboradas, 59 linhas com tempo (três parciais), 83,511 s de alvo para 99,730 s de voz principal, 180 cortes, 93 recuperações e cinco fragmentos rejeitados. Não há conflito nem lacuna pendente pelo critério de 250 ms. O intervalo de 109,080 a 109,420 s permanece fora da pontuação por falta de altura estável.

Passaram 12.143 verificações do alvo no placar. O ensaio como convidado pelo navegador chegou à tela de resultado com microfone simulado, com passagem por 720p, 1080p e 4K. O caminho de uso é a biblioteca local. O endereço antigo da demonstração devolveu HTTP 404 nessa instância. Canto físico não foi avaliado.

Nos trechos de 45 a 69 s com as separações anteriores, Yorushika manteve 71 de 71 notas corroboradas e nenhuma lacuna pendente. Alright manteve 127 de 131 notas corroboradas e duas lacunas pendentes.
