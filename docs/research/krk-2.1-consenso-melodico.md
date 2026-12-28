# KRK Studio 2.1 · As 14 lacunas e as 30 notas em conflito

Ensaio local de 22/12/2026. A pergunta central foi se o KRK conseguia mostrar e avaliar melhor a melodia sem criar notas em pausas ou no acompanhamento. A [análise dos cinco projetos](krk-2.0-analise-comparativa.md) dá o contexto da versão anterior. O [guia de uso](../krk-studio.md) explica como ouvir cada intervalo na prévia.

## O que mudou em MIRROR

| Medida na mesma gravação de 179,769 s | Studio 2.0 | Studio 2.1 |
|---|---:|---:|
| Voz principal provável | 99,730 s | 99,730 s |
| Tempo com alvo pontuável | 89,900 s | 91,014 s |
| Cobertura da voz provável | 90,14% | 91,26% |
| Barras com apoio acústico | 419 | 457 |
| Barras em revisão | 30 | 11 |
| Intervalos de pelo menos 250 ms sem alvo | 14 | 4 |

Recuperamos **1,699 s dentro das 14 lacunas**. Dez deixaram de conter um vazio contínuo de 250 ms. Houve recuperação parcial em outras duas. Nos dois intervalos restantes, não apareceu altura defensável. A cobertura total aumentou 1,115 s porque outras bordas perderam tempo sem sustentação acústica.

Das 30 notas em revisão, **26 ganharam algum tempo pontuável**. Em 19 delas não sobrou barra em revisão, sete ainda têm uma parte em dúvida e quatro continuam inteiras em revisão. Dos 5,029 s em conflito, 2,770 s ganharam alvo e 0,880 s continuam em lilás. Os demais 1,379 s ficaram sem alvo, incluindo regiões sem amostra vocal e fragmentos abaixo da duração mínima. Uma barra que desaparece da revisão não comprova a recuperação de toda a duração. Lacunas e notas podem se sobrepor. Os dois ganhos não devem ser somados.

## Diagnóstico e alterações

1. **Altura fixa durante uma descida.** A análise inicial comparava toda a nota de GAME a uma altura única. Em 88,210 s, SwiftF0 e RMVPE acompanham uma queda e a altura única falha. A [reconciliação](../../workers/consensus.py) recupera 185 dos 190 ms como curva. O [palco](../../apps/web/src/Stage.tsx) e o [placar](../../apps/web/src/solo-score.ts) consultam o mesmo alvo. Antes o placar podia rejeitar a parte da curva mais distante da mediana.
2. **Uma pequena sobreposição excluía toda a segunda estimativa.** O [processador](../../workers/studio.py) conserva as propostas corroboradas da pista de todas as vozes. Mesmo se uma parte coincidir com uma nota aceita, o restante pode dar apoio local ao RMVPE na voz principal. Uma segunda voz sozinha não autoriza esse reparo.
3. **Harmônicos fora do canto e bordas longas.** O [adaptador de RMVPE](../../experiments/stage-1/krk_lab/rmvpe.py) verifica o código e os pesos antes de carregá-los na CPU. Processa áudio a 16 kHz em blocos de 30 s com 3 s de contexto e mede a cada 10 ms. Uma nota já aceita precisa de pelo menos dois quadros com saliência mínima de 0,20 a até 1,5 semitom da altura proposta. Bordas de mais de 80 ms sem detecção de ambos os métodos são encurtadas com margem de 16 ms.
4. **Voz curta ou mudança rápida.** Para um reparo, o RMVPE precisa concordar com SwiftF0 no mesmo instante ou ter apoio local de uma proposta de nota. O processo exige pelo menos quatro medições, três com saliência de 0,40 ou mais e densidade de pelo menos 75%. Saltos acima de dois semitons entre medições ou interrupções acima de 21 ms separam sequências. Quando a proposta fixa diverge, só há substituição com concordância sustentada entre os detectores e distância mediana máxima de sete semitons. Não se troca de oitava automaticamente.
5. **Repetições.** Em 155,380 s o modelo propôs MIDI 58,5. Os dois detectores mediram valores próximos de 65. Uma barra já corroborada em 163,800 s mede 64,7. A semelhança espectral foi 0,742 considerando o menor resultado entre janelas de 640 ms e 1,2 s. Com limiar de 0,70 nas duas janelas, a repetição pode propor uma altura. A curva e a duração continuam vindo das medições locais. Foram recuperados 60 ms, e os últimos 35 ms seguem em revisão. Em 29,600 s um trecho parecido em 65,420 s apresentou outra altura e não foi copiado.
6. **Ritmo e transparência.** Uma continuação curta pode estender a nota anterior com dados contíguos. Uma curva recuperada a menos de 120 ms da anterior não exige outro ataque. O filtro de 35 ms para fragmentos em revisão considera erros de representação de ponto flutuante. A prévia diferencia ausência de altura estável, divergência e notas em dúvida. As partituras importadas passam pela verificação original, sem reescrita por consenso.

A regra é a mesma para músicas novas e reprocessadas no perfil 2.1. Nenhum horário, artista, título ou arquivo de detecções de MIRROR entra na decisão. O instrumental 08 e a fonte de texto preservados continuam específicos da gravação por identificação do áudio.

## Onde ainda não há evidência suficiente

A checagem adicional com pYIN usou a mesma voz, janelas de 1.024 amostras a 16 kHz, passo de 160 e 400 ms de contexto. Foi uma verificação independente dos algoritmos do produto. A pontuação não usa pYIN. A ausência de frequência fundamental não determina sozinha se há pausa, consoante, efeito vocal ou falha de separação.

| Intervalo restante em segundos | SwiftF0 com voz | RMVPE com saliência ≥ 0,20 | Interpretação |
|---|---:|---:|---|
| 57,435–57,765 | 0 | 2 | Entre duas linhas. Os dois pontos estão isolados e pYIN tem pouca sustentação. |
| 109,080–109,420 | 0 | 0 | Há energia no áudio. Nenhum dos três métodos sustenta uma altura. |
| 115,673–116,020 | 0 | 0 | GAME também não propôs nota. O tom sugerido por pYIN tem probabilidade de voz próxima de 1%. |
| 117,005–117,272 | 14 | 1 | SwiftF0 alterna entre MIDI 90 e 36. O sinal de 62 na entrada não se mantém. |

As quantidades de quadros usam passos diferentes de 16 e 10 ms. Em 91,695 s, SwiftF0 e pYIN sugerem MIDI 50 enquanto RMVPE dá perto de 62. A periodicidade também sugere 50, mas não identifica qual componente pertence à voz principal. Em 35,910 s, a altura baixa perto de 42 diverge da proposta 57,7. Em 100,620 s a medição percorre alturas próximas de 63 e 55 em 110 ms. Forçar uma barra fixa nessas regiões poderia penalizar canto correto.

## Auditoria por intervalo

Os limites da primeira coluna estão em segundos desde o início da gravação. As demais medidas estão em milissegundos, arredondadas após o cálculo. O maior vazio contínuo é o maior pedaço que segue sem pontuação dentro do intervalo original.

### As 14 lacunas

| Intervalo original | Com alvo agora | Maior vazio contínuo | Continua ≥ 250 ms |
|---|---:|---:|---|
| 28,250–28,510 | 120 | 135 | Não |
| 30,480–30,770 | 135 | 80 | Não |
| 57,410–57,890 | 125 | 330 | Sim |
| 64,060–64,350 | 100 | 175 | Não |
| 65,480–65,750 | 175 | 95 | Não |
| 66,260–66,550 | 110 | 145 | Não |
| 91,670–92,070 | 165 | 150 | Não |
| 92,860–93,144 | 204 | 80 | Não |
| 93,840–94,130 | 105 | 185 | Não |
| 109,080–109,420 | 0 | 340 | Sim |
| 115,673–116,020 | 0 | 347 | Sim |
| 116,810–117,272 | 190 | 267 | Sim |
| 162,240–162,500 | 175 | 85 | Não |
| 167,870–168,130 | 95 | 165 | Não |

### As 30 notas em revisão

| Intervalo original | Com alvo agora | Ainda em revisão | Sem barra |
|---|---:|---:|---:|
| 26,060–26,300 | 170 | 50 | 20 |
| 27,000–27,080 | 0 | 80 | 0 |
| 27,750–27,860 | 55 | 0 | 55 |
| 28,250–28,390 | 120 | 0 | 20 |
| 29,600–29,690 | 0 | 90 | 0 |
| 29,860–29,970 | 25 | 0 | 85 |
| 30,480–30,580 | 35 | 0 | 65 |
| 30,580–30,770 | 100 | 75 | 15 |
| 35,910–36,030 | 0 | 120 | 0 |
| 55,660–55,770 | 105 | 0 | 5 |
| 55,920–56,090 | 155 | 0 | 15 |
| 57,770–57,890 | 95 | 0 | 25 |
| 64,060–64,350 | 100 | 0 | 190 |
| 64,430–64,560 | 100 | 0 | 30 |
| 65,480–65,750 | 175 | 95 | 0 |
| 66,380–66,550 | 110 | 35 | 25 |
| 71,930–72,030 | 95 | 0 | 5 |
| 88,210–88,400 | 185 | 0 | 5 |
| 91,670–91,800 | 25 | 105 | 0 |
| 91,800–92,070 | 140 | 85 | 45 |
| 93,840–94,130 | 105 | 0 | 185 |
| 100,620–100,730 | 0 | 110 | 0 |
| 101,000–101,160 | 95 | 0 | 65 |
| 118,521–118,670 | 40 | 0 | 109 |
| 153,900–154,080 | 145 | 0 | 35 |
| 154,550–154,700 | 45 | 0 | 105 |
| 155,380–155,480 | 60 | 35 | 5 |
| 162,240–162,500 | 175 | 0 | 85 |
| 164,610–164,850 | 220 | 0 | 20 |
| 167,870–168,130 | 95 | 0 | 165 |

## O que se repetiu em outras músicas

O [ensaio reproduzível](../../scripts/evaluate_studio.py) usa [MIR-1K, CC BY 4.0](https://doi.org/10.6084/m9.figshare.5802891.v1). Comparei a versão anterior com a nova no primeiro clipe de cada uma das 14 vozes de calibração. Em seguida, escolhi o primeiro clipe de outra música de cada cantor, a de maior índice disponível diferente da inicial. O segundo conjunto tem outras gravações dos mesmos cantores. Os cinco cantores reservados ficaram fora.

| Medida | 14 iniciais, antes → agora | 14 adicionais, antes → agora |
|---|---:|---:|
| Altura a até 50 cents da anotação | 3.319 → 3.382 de 3.704 | 2.924 → 2.990 de 3.203 |
| Quadros cantados com alvo, certo ou errado | 3.622 → 3.646 | 3.143 → 3.175 |
| Falsos alvos em partes sem canto do canal vocal | 561 → 481 de 2.125 | 515 → 436 de 2.237 |
| Falsos alvos no canal instrumental | 913 → 215 de 5.829 | 677 → 489 de 5.440 |

A altura correta subiu de 90,39% para 92,25% dos 6.907 quadros cantados. O critério exige a oitava da anotação. O teste usa o ponto válido mais próximo a menos de 25 ms, como o placar. O relatório 2.0 usava o ponto mais próximo mesmo que ele não tivesse altura de referência e então recorria à mediana. Por isso, recalculamos a linha de base. A contagem provisória de 3.334 acertos no conjunto inicial também usava aquele cálculo.

Em 11.269 quadros instrumentais, os falsos alvos caíram de 1.590 para 704. O ganho no segundo conjunto foi menor. Também restam 917 de 4.362 quadros sem canto marcados no canal vocal. A medição força toda a região a ser tratada como voz provável para expor erros da análise de notas. Não mede o desempenho da separação, da classificação de papéis, da letra, da captação física ou da cadeia completa em novas músicas.

## Reprodução

Na raiz do projeto, com os ambientes do [guia](../krk-studio.md) e os dados locais, use os comandos abaixo. O último recebe dois arquivos de previsão da mesma faixa, compara os tempos e não exporta a letra.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs
python3 scripts/compare_studio_charts.py CAMINHO_ANTERIOR/prediction.json CAMINHO_ATUAL/prediction.json
```

O [comparador](../../scripts/compare_studio_charts.py) verifica identificador, duração e base de tempo. Para outra faixa, preserve a previsão original antes do reprocessamento e confira também a identidade da gravação no catálogo. Um gráfico mais denso pode conter notas erradas. A avaliação de MIRROR continua provisória até existir uma referência independente para altura e tempos.

## Verificação da versão publicada no PC

- A tentativa final `3acaf833-a759-48a4-914d-fcc2b047dabb` gerou a previsão com prefixo SHA-256 `6f0a3c791bc0`. A previsão 2.0 tinha prefixo `e939b4d86558`. O instrumental permaneceu `c070d77b39c4`. O catálogo SQLite passou na conferência de integridade e os artefatos publicados conferem com os hashes registrados.
- Os 468 eventos publicados têm identificadores únicos, tempos ordenados, curvas internas às barras e nenhuma sobreposição. As 457 barras pontuáveis vêm de GAME na pista principal (400), GAME na pista vocal conjunta (8), periodicidade (11) e consenso (38). O comparador reproduziu os 44 intervalos das tabelas. A repetição do processamento com os sinais dos detectores preservou os tempos e a elegibilidade. O maior desvio na curva em relação ao recálculo completo foi inferior a 0,002 cent.
- A etapa melódica levou 74,0 s e usou pico observado de 2,33 GiB. O alinhamento levou 137,8 s com outros testes em execução. Os tempos das 59 linhas e os dados dos tokens coincidiram com a versão anterior. A confiança numérica das linhas variou menos de 0,000003. Três linhas continuam com alinhamento parcial.
- O Studio registrou `decision=inconclusive`, `practice=true` e preparação `blocked` para aprovação plena. A biblioteca permite **Ensaiar**. O serviço permaneceu ativo e com processamento habilitado. A referência de texto experimental continua restrita ao ensaio local.
- No Chromium, conferi os 15 atalhos, o salto para um segundo antes da lacuna em 109,080 s, a curva em 88,210 s, a tela de canto em 720p, 1080p e 4K, o placar e o resultado como convidado. A sessão usou microfone simulado e saltos na faixa. O teste não avalia a experiência acústica de um cantor real.
- Passaram 116 testes web, 89 dos processadores, 62 dos scripts, 25 do serviço, um do núcleo nativo e 82 do laboratório. Três testes opcionais de leitura japonesa foram pulados por ausência de Sudachi e do dicionário naquele ambiente. O perfil Studio usa outro leitor. O build web, a compilação nativa e a verificação dos modelos passaram.

Para priorizar a próxima revisão musical, escute a voz isolada junto ao original entre 91,695 e 91,800 s e entre 117,005 e 117,272 s. São os casos em que há presença de sinal e forte divergência de oitava ou registro. O recurso de partitura de referência permanece disponível quando houver transcrição validada da mesma gravação.
