# Studio 2.12 • Cortes anulados e voz fraca sem nota proposta

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Resultados da versão 2.11](krk-2.11-pausas.md)

## O que mudou

Em `abjones_2_05`, a barra ia de 1,42 a 3,35 s. O segmentador encontrou duas pausas em 2,495–2,605 s e 2,745–3,285 s. Entre elas, uma correlação alta sugeria som periódico, mas não havia curva de altura. Ao tentar construir o fragmento vazio, a função devolvia a barra original sem nenhum dos cortes. O comportamento ficou reproduzível também com um tom sintético intercalado por dois silêncios.

A [segmentação](../../workers/target_timing.py) agora une os cortes quando o intervalo entre eles não tem amostra da curva, medição primária confiável nem crédito de uma revisão anterior. No mapa final, a exclusão contínua vai de 2,395 a 3,295 s, retirando 45 quadros de 20 ms. Nas caudas longas, uma estimativa tonal isolada também podia manter a barra depois de cair a atividade de fala, desaparecer a altura primária e cair a evidência de canto. A nova regra exige pelo menos dez observações consecutivas de 10 ms com essas três condições. A [integração](../../workers/voicing.py) preserva o último ciclo corroborado imediatamente antes dessa perda sustentada. Uma versão experimental que estendia a proteção a pausas comuns criou 12 novos falsos alvos em oito gravações fora do treino. Restringir a proteção removeu esses 12.

Em `annar_2_04`, a lacuna revisada de 0,87–1,56 s estava entre propostas do transcritor. A altura variava em torno de 193 Hz e o SwiftF0 não oferecia uma observação local. O [rastreador](../../workers/target_pitch.py) verifica o período exato de RMVPE na onda. Uma sequência precisa de pelo menos seis medições contínuas, com atividade vocal, transições compatíveis, variação de no máximo um semitom por salto e correlação mínima de 0,5. Só entra em lacuna classificada como aberta dentro de voz principal provável, perto de uma nota elegível, sem outra nota, corte, revisão concorrente ou observação de SwiftF0 no trecho. O mapa importado fica intacto. Em `annar_2_02`, a instabilidade e os saltos entre frequências impediram a recuperação do trecho completo.

A interface identifica o intervalo pontuável como **Contorno vocal medido**. A revisão de `annar_2_04` registra a nova barra de 1,255 a 1,335 s, com oito medições, mais os 15 ms do ataque vizinho que já estavam dentro do intervalo revisado. O restante da lacuna continua sem alvo. A recuperação não depende do nome da gravação, da letra ou de anotações externas durante o preparo.

## Medição com as funções do placar

Os dois processamentos receberam as mesmas observações. A unidade de avaliação é um quadro de 20 ms. Falso alvo é um alvo elegível sem altura anotada. Voz fraca corresponde ao quinto de menor energia entre os instantes cantados de cada clipe. Acerto exige erro de até meio semitom na altura que o placar usa.

| Conjunto | Falsos alvos | Fracos sem barra | Acertos | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 317 clipes originais | 1.954 → 1.910 | 660 → 656 | 87.763 → 87.767 | 16.246 → 16.250 |
| 57 recortes adicionais | 447 → 402 | 128 → 128 | 16.102 → 16.102 | 3.011 → 3.011 |
| Total de 374 | 2.401 → 2.312 | 788 → 784 | 103.865 → 103.869 | 19.257 → 19.261 |
| Entre os 374, 123 clipes de 43 gravações fora do treino | 872 → 827 | 297 → 293 | 34.198 → 34.202 | 6.347 → 6.351 |
| Primeiro controle de 14 outros recortes | 84 → 84 | 31 → 31 | 3.661 → 3.661 | 652 → 652 |
| Segundo controle de 14 outros recortes | 94 → 88 | 27 → 27 | 3.731 → 3.731 | 674 → 674 |
| 14 originais atenuados em 30 dB | 106 → 106 | 64 → 64 | 3.503 → 3.503 | 607 → 607 |

Nos 317, saíram 47 falsos alvos e entraram três. Restam 1.605 em trechos anotados sem voz e 305 em voz sem altura anotada. Nos 374, saíram 92 e entraram três. Não houve perda de quadros fracos antes cobertos. Os canais instrumentais dos 374 e dos dois controles adicionais produziram zero alvos elegíveis.

**A melhora ainda é concentrada.** Nas 43 gravações fora do treino, uma responde pelos 45 falsos alvos removidos e outra pelos quatro quadros fracos recuperados com altura correta. As outras 41 empataram. Nenhuma piorou nesses dois indicadores. Nos dois controles há novos trechos, mas os cantores e as gravações já haviam aparecido em avaliações. O segundo controle ajudou a comparar revisões da proteção das bordas. As cinco vozes reservadas continuam fora da análise.

## O que ainda causa erros

Dos 827 falsos alvos fora do treino, 494 aparecem sozinhos, entre dois instantes que não são falsos alvos. Desses, 340 estão a até 5 ms de um limite de barra. Dos 293 quadros fracos ausentes, 180 aparecem sozinhos e 106 desses ficam a até 5 ms de uma borda. A proximidade indica onde investigar. Não prova erro na anotação. Essa análise manteve todos os erros na contagem, sem tolerância temporal adicional.

O experimento de periodicidade com fase variável integrou a frequência de cinco observações ao redor de cada centro. A correlação do trecho `heycat_2_07` em 1,20 s passou de 0,493 para 0,518. Entre os 660 quadros fracos ausentes da versão anterior, apenas seis passaram de abaixo de 0,60 para acima desse valor. Nove falsos alvos também cruzaram o limiar. A hipótese explica pouco do total.

## Treinamento e reprodução

A versão publicada conserva os modelos anteriores. Em uma cópia experimental, ampliamos de 125 para 252 os recortes de treinamento das mesmas 42 gravações. Verificamos a separação por cantor, gravação e recorte, incluindo os dois canais. Nos 69 clipes originais, trocar só o modelo de transições elevou os falsos alvos de 567 para 587, com queda de 120 para 116 ausências fracas. Treinar simultaneamente com as etiquetas de presença vocal e de altura levou a 613 e 109. Nos 56 clipes de desenvolvimento, foram 345 e 127 no modelo atual, 353 e 123 no ampliado e 378 e 115 no conjunto. O custo em falsos alvos impediu a adoção.

O script de treinamento aceita observações adicionais opcionais e recusa recortes já avaliados ou de gravações externas ao treino. A reprodução local do modelo ampliado confirmou o SHA-256 `faa10fff9d498871e4b1d9ab0cb982891d43e5e306c84a78ae242e3da00cb04e`. Os comandos pressupõem os caches locais, que não acompanham o código. O treinamento grava um novo arquivo sem substituir o modelo ativo.

```bash
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent32 --outside-training --baseline-only
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent32 --outside-training --baseline-only --instrument
.local/krk2/bin/python -B scripts/train_studio_transitions.py /tmp/krk-transicoes-experimento.npz --extra-training .local/diagnosis/v32/more
```

Os campos `false_runs` e `weak_missing_runs` separam ocorrências consecutivas por clipe. A contagem longa inclui quadros de sequências de 13 ou mais amostras, equivalentes a pelo menos 260 ms.

## Validação no Studio local

Os testes passaram nas cinco suítes, com 136 casos dos processadores, 72 dos scripts, 119 da interface, 25 da integração e um do núcleo C++. Os controles de 24 segundos reutilizaram as separações existentes. Yorushika manteve 71 notas corroboradas e nenhuma lacuna. Alright manteve 127 de 131 notas e duas lacunas em investigação.

MIRROR foi reprocessada no perfil final com o instrumental 08. O serviço entregou o mapa verificado, com SHA-256 `721e2e3bcae20615044b41032627872a458defbbdf011ba97917f64a2f1f58ba`. A conferência de 12.178 posições preservou 464 notas, nenhum conflito e nenhum intervalo pendente de pelo menos 250 ms. A pausa de 109,08 a 109,42 s permanece fora do placar. Das 59 linhas com tempo, três têm alinhamento parcial. O mapa registra 177 cortes, 88 recuperações e cinco fragmentos rejeitados.

A homologação permanece pendente. O estado interno da preparação é `blocked` com `practice=true`. A publicação para ensaio está acessível pela biblioteca. A rota da demonstração antiga respondeu 404, sem impedir a navegação na faixa publicada. O ensaio de convidado chegou à tela final com o microfone simulado. A experiência com canto físico permanece sem validação nesta rodada.
