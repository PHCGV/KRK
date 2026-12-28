# Studio 2.11 • Pausas dentro das barras e vogais fracas

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Medição anterior](krk-2.10-transicoes-vocais.md)

## O erro que conseguimos reproduzir

Na versão 2.10, os detectores de altura podiam manter uma barra durante uma interrupção do canto. O teste reproduz uma vogal de 220 Hz, substitui 200 ms por resíduo de 300 Hz com ruído e mantém ambos os rastreadores em 220 Hz. A barra atravessava o resíduo. Na 2.11 o trecho central fica fora da pontuação. No controle, a mesma vogal com amplitude dez vezes menor continua pontuável.

Nos 317 clipes, 1.761 dos 2.155 falsos alvos anteriores estavam em trechos anotados sem voz. A mediana da correlação no período estimado ainda era 0,84. Isso explica o risco de confiar apenas na periodicidade. A análise não identifica quanto do resíduo é reverberação, vazamento ou divergência na anotação. A queda mediana de energia relativa ao canto bem rastreado era de 15,3 dB nesses falsos alvos e de 12 dB nas vogais fracas perdidas. As distribuições se sobrepõem. Um protótipo que normalizava seis bandas pelo perfil local de voz e fundo aumentou os falsos alvos em vários grupos. Mantivemos os pesos da 2.10.

## Decisões no processamento

1. [Presença vocal](../../workers/vocal_presence.py) continua avaliando a onda e a atividade de fala. O teste de contexto de canto e o veto de acompanhamento continuam ativos.
2. [Altura](../../workers/target_pitch.py) fornece medições e verifica a periodicidade na frequência candidata. Uma barra só cresce com uma observação de altura. Uma transição com evidência suficiente agora pode usar a continuidade medida mesmo com queda de confiança na presença.
3. [Tempo](../../workers/target_timing.py) identifica sequências de 3 a 25 amostras consecutivas do relógio de 10 ms com evidência de transição abaixo de 0,10. A janela de 250 ms acompanha a busca de retomada da sílaba. Quedas isoladas e finais longos seguem os testes de silêncio e término já existentes. Um período final medido ou uma sequência ligada à vogal com rastreamento sustentado e correlação de pelo menos 0,70 pode preservar a borda. O corte interno procura a retomada da voz.
4. [Integração](../../workers/voicing.py) mantém a presença original para decidir se há contexto vocal e usa a máscara temporal para os limites. Uma revisão de pausa aperiódica fixa as bordas. Impedimos que o corte do fim de uma barra ou a remoção de um prefixo silencioso desloque esses limites. Mapas importados continuam intactos.

A primeira tentativa aplicava o mesmo corte a pausas longas. Em MIRROR, duas etapas encurtavam o fim da barra, abrindo uma lacuna de 295 ms a partir de 105,875 s. Outra tentativa deslocou o intervalo auditado em 109,08–109,42 s. Os testes de regressão cobrem o resíduo, a vogal atenuada e a preservação dos dois limites auditados. O código de produção não recebe nome, idioma ou posição específica dessas músicas.

## Comparação com a versão 2.10

Cada quadro avaliado dura 20 ms. Falso alvo é um quadro sem altura anotada com alvo elegível. Fraco ausente pertence ao quinto de menor energia entre os quadros cantados de cada clipe e ficou sem barra. Acerto exige erro de até meio semitom na altura usada pelo placar. As duas versões receberam as mesmas propostas e observações. A conferência usou as funções de elegibilidade e altura do aplicativo.

| Conjunto | Falsos alvos | Fracos ausentes | Acertos | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 317 clipes originais | 2.155 → 1.954 | 695 → 660 | 87.735 → 87.763 | 16.220 → 16.246 |
| 57 recortes adicionais | 485 → 447 | 131 → 128 | 16.098 → 16.102 | 3.007 → 3.011 |
| Total de 374 | 2.640 → 2.401 | 826 → 788 | 103.833 → 103.865 | 19.227 → 19.257 |
| Dos 374, os 123 de 43 gravações fora do treino | 967 → 872 | 306 → 297 | 34.193 → 34.198 | 6.343 → 6.347 |
| Dos 57, os 34 de 16 gravações ausentes dos 317 | 276 → 252 | 70 → 68 | 9.068 → 9.072 | 1.712 → 1.715 |
| Controle de 14 clipes atenuados em 30 dB | 110 → 106 | 67 → 64 | 3.502 → 3.503 | 606 → 607 |

Nos 317, saíram 275 falsos alvos e apareceram 74. Recuperamos 48 quadros fracos e perdemos 13. Restam 1.641 falsos alvos em trechos sem voz e 313 em trechos vocais sem altura anotada. Nos canais instrumentais isolados dos 374 clipes, ambas as versões produziram zero alvos elegíveis.

Fora do treino, saíram 134 falsos alvos e apareceram 39. Houve melhora em 18 gravações e piora em dez. Recuperamos 15 quadros fracos e perdemos seis, com melhora em 12 gravações e piora em quatro. As demais empataram em cada indicador. Reamostrando as 43 gravações com reposição 10 mil vezes, o intervalo descritivo de 95% do saldo foi de 34 a 164 falsos alvos removidos e de zero a 19 quadros fracos recuperados. A evidência de ganho em voz fraca é mais incerta. Esses conjuntos já participaram da avaliação de desenvolvimento. Gravações distintas ainda podem compartilhar intérprete ou composição. As cinco vozes reservadas ficaram de fora.

## Verificação adicional depois de congelar a implementação

Selecionamos um recorte ainda não usado de cada um dos 14 cantores de calibração, sempre de gravações ausentes do treinamento. Escolhemos o último identificador disponível por cantor, sem consultar o áudio ou a anotação. São trechos novos de gravações já avaliadas. O diagnóstico rejeita duplicatas entre canais e gravações do treinamento.

| Processamento nos 14 recortes | Falsos alvos | Fracos ausentes |
| --- | ---: | ---: |
| 2.10 | 95 | 30 |
| 2.11 | 84 | 31 |
| 2.11 sem máscara de pausas | 103 | 30 |
| 2.11 sem extensão das bordas | 72 | 47 |

Houve 3.661 acertos de altura contra 3.660, com 652 acertos fracos em ambos. Os dois processamentos deixaram 40 quadros cantados sem barra. Os instrumentais continuaram zerados. A redução de falsos alvos ficou concentrada em uma gravação, com aumento em quatro e empate em nove. A máscara removeu 19 falsos alvos em relação à mesma versão sem máscara, ao custo de um quadro fraco em 1,20 s de `heycat_2_07`. O rastreador primário caiu de 416 para 372 Hz em 30 ms e a correlação caiu de 0,94 para 0,49. O alvo antigo já errava a altura em cerca de 0,8 semitom. A perda de cobertura é real. Uma avaliação de periodicidade que acompanhe a variação da frequência durante a janela merece investigação independente. Não ajustamos os limites em função desse recorte.

Para reproduzir a comparação por componente com as observações locais, use os comandos abaixo. O primeiro também calcula contrafactuais que consultam a referência apenas para diagnóstico. A preparação nunca usa essas anotações.

```bash
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent --outside-training
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent --outside-training --instrument --baseline-only
```

Os arquivos de áudio e o cache local de observações não acompanham o código. Os controles em japonês e inglês reutilizaram a separação existente dos segundos 45 a 69. Yorushika manteve 71 de 71 notas e nenhuma lacuna. Alright manteve 127 de 131 e duas lacunas sem explicação. Esses controles avaliam a execução e a consistência do mapa, sem referência manual de afinação.

## Publicação de MIRROR no PC

O Studio 2.11 reprocessou a faixa com o instrumental 08 e publicou o mapa de ensaio. Verificamos a integridade dos artefatos e a igualdade das notas, curvas e limites entre a prévia e a publicação. As 59 linhas conservaram os tempos, três com alinhamento parcial. Há 464 notas corroboradas, cinco fragmentos descartados, 177 cortes e 88 recuperações auditadas. A cobertura passou de 83,170 para 83,335 dos 99,730 segundos de voz principal provável. A pausa de 340 ms permaneceu fora do placar. Nenhuma lacuna de pelo menos 250 ms ficou em investigação.

Passaram 132 testes dos processadores, 70 dos scripts, 119 da interface, 25 de integração e um do serviço em C++. A verificação do mapa percorreu 12.178 posições. No navegador, a sessão de convidado com microfone simulado chegou à tela final. O serviço está habilitado para processamento local. A homologação musical permanece pendente e o ensaio não valida a experiência de cantar com microfone físico.
