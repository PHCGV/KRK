# Auditoria das 91 barras curtas · KRK

26 de dezembro de 2026 · Experimento offline posterior ao [comparativo de sete estratégias](krk-2.17-experimento.md)

## Conclusão

A multiescala funciona como triagem. Das 50 propostas de troca de altura, 32 atingiram notas com apoio acústico e outras 11 atingiram alternâncias protegidas. Aplicar diretamente o voto eliminou quatro das sete barras do controle de MIRROR. A configuração conservadora só mudou uma nota de 100 ms e essa nota não tem quadros acústicos de alta confiança. Não há base para aceitar automaticamente a alteração. Recomendo preservar as 91 no diagnóstico, revisar os cinco casos indicados e comparar escalas visuais antes de reduzir mais alvos.

## Universo e classificação

As 91 barras abaixo de 120 ms pertencem à simulação híbrida anterior, não ao aplicativo em produção. A auditoria reconstruiu o mesmo resultado a partir dos dois mapas publicados na prévia 2.16 e conferiu a identidade de todos os intervalos. As origens foram GAME principal (61), recuperação por consenso (21), GAME sobre todas as vozes (7), periodicidade (1) e recuperação por frase (1).

| Critério prioritário | メーベル | MIRROR | Total |
|---|---:|---:|---:|
| Alternância de quatro ou mais eventos A–B–A–B | 1 | 14 | 15 |
| Apoio acústico suficiente no teste | 19 | 37 | 56 |
| Sem proposta majoritária para altura vizinha | 3 | 10 | 13 |
| Intervalo acima de 60 ms até o vizinho mais próximo | 0 | 1 | 1 |
| Inconclusiva | 0 | 1 | 1 |
| Revisão prioritária | 2 | 3 | 5 |
| **Total** | **25** | **66** | **91** |

A classificação usa a primeira condição satisfeita. Contando sobreposições, 70 notas tiveram apoio acústico, inclusive 14 das 15 alternâncias. Houve 30 notas sem quadros selecionados pelo filtro de SwiftF0 e RMVPE. Isso não prova ausência de canto. YIN forneceu apoio em 15 casos que não atingiam o mínimo pelo primeiro critério.

## Procedimento

- Mantive as barreiras entre linhas, intervalos acima de 120 ms, eventos rejeitados e propostas anteriormente retiradas. A multiescala examina apenas os eventos curtos restantes, usando as alturas de origem e os vizinhos da híbrida. Cada voto é uma mediana ponderada por duração com raio de 90, 180 ou 300 ms. Dois votos iguais precisam indicar uma altura diferente da atual e igual à de um vizinho.
- Reutilizei os 7.439 quadros de alta confiança do estudo anterior. Em paralelo, calculei a periodicidade diretamente na pista vocal mono reamostrada a 16 kHz, pelo primeiro mínimo local abaixo de 0,18 da função normalizada de diferença do YIN. As janelas de 40 ms avançam 10 ms e ficam inteiramente dentro da nota. Uma barra de 35 ms não admite essa medição. As janelas se sobrepõem e as medições não são estatisticamente independentes.
- Duas medições dentro de 60 cents em um dos métodos dão apoio de triagem. A métrica comparativa global preserva o limite anterior de 50 cents e o denominador fixo. Não é uma avaliação contra partitura anotada nem uma medida de qualidade do canto.
- Entre os casos sem apoio ou alternância, a revisão prioriza propostas próximas a um vizinho, sem acertos pontuais e com duração até 60 ms, amplitude do contorno de pelo menos 1,5 semitom ou concordância SwiftF0 abaixo de 50%. Os indicadores de deslizamento e conflito são alertas adicionais.
- O CSV contém tempos em ms, MIDI, vizinhos, origem, votos, alternância, conflito, possível deslizamento, medições elegíveis e acertos dos dois métodos, amplitude do contorno, concordância SwiftF0 e decisão. O campo swift usa 1 como padrão herdado quando não informado. Não deve ser lido como confirmação nesses casos.

## Comparação das políticas

| Política | Curtas em メーベル / MIRROR | Total | Acertos em 7.439 | Controle de MIRROR |
|---|---:|---:|---:|---:|
| Híbrida anterior | 25 / 66 | 91 | 5.796 | 7 |
| Trocar pelo voto das escalas | 12 / 22 | 34 | 5.688 | 3 |
| Voto com veto de alternâncias | 12 / 34 | 46 | 5.709 | 7 |
| Trocar até dois semitons nos casos de revisão | 24 / 63 | 87 | 5.796 | 7 |
| Suspender da cobrança os cinco casos | 23 / 63 | 86 | 5.796 | 7 |
| Conservar conflito e deslizamento, mudar só um semitom em revisão | 25 / 65 | 90 | 5.796 | 7 |

Suspender os cinco casos exclui 393 ms adicionais de canto. Nenhum deles contribuía com acertos no indicador, inclusive quatro sem medições selecionadas. A igualdade no placar experimental não demonstra que retirar as notas é correto. A troca de até dois semitons deixa 88 barras com menos de 120 ms vocalizados, das quais 87 continuam visualmente curtas. Unir alturas pode esconder apoio escasso.

Os controles foram a sequência em 62,496–63,660 s de MIRROR e as seis notas de 78,775–79,695 s em メーベル. O veto preservou ambas nas três escalas testadas. Com raios multiplicados por 0,75, 1 e 1,25, a votação direta deixou 52, 34 e 27 barras curtas. Com veto foram 63, 46 e 39. A conservadora deixou 91, 90 e 90. O trecho de 0:38 de メーベル ficou como na simulação anterior, com seis barras, pois não havia mais eventos elegíveis abaixo do limiar nessa passagem.

## Cinco casos prioritários

| Música e início | Duração | Observação e recomendação |
|---|---:|---|
| MIRROR 0:57,445 | 100 ms | MIDI 65 após 64. O contorno salvo oscila próximo à fronteira. O replay de RMVPE e a série SwiftF0 não forneceram f0 no intervalo. Única fusão proposta pelo filtro conservador. Conferir origem do contorno antes de aceitar. |
| MIRROR 1:11,920 | 105 ms | A voz desce de aproximadamente 58,4 para 55. A multiescala propõe 59. Tratar como possível queda expressiva. |
| MIRROR 1:56,485 | 55 ms | RMVPE percorre aproximadamente 56,5–57,5. A proposta de 59 apagaria uma possível entrada grave. Preservar para escuta. |
| メーベル 1:27,505 | 35 ms | Dois valores SwiftF0 próximos de 65. A proposta é 60. Não atribuir automaticamente a altura seguinte. Conferir como ataque breve. |
| メーベル 1:31,952 | 98 ms | O mapa apresenta 67 e a multiescala sugere 66. Cinco observações conjuntas ficam entre 71,0 e 73,5. YIN mede 72,7–73,4. Investigar a reconstrução anterior à simplificação. |

### Teste de causa no intervalo de 1:31,952

Na entrada original GAME de 91,950 a 92,370 s, seis dos dez pontos iniciais até 92,050 s não têm target_midi. O reconstrutor substitui esses valores pela altura nominal próxima de 67. Reexecutei em memória os eventos de 91,015 a 92,790 s com a mesma pista vocal. Variei o preenchimento dos alvos ausentes por medições conjuntas até sete semitons da nominal e a penalidade de duração, mantendo o mínimo interno de 70 ms.

| Medições conjuntas usadas nas ausências | Penalidade | Resultado perto de 91,952 s |
|---|---:|---|
| Não | 170 | 67 por 98 ms |
| Não | 80 | 67 por 98 ms |
| Sim | 170 | A nota anterior 63 se estende até 92,020 s |
| Sim | 80 | 73 por 80 ms, seguida de 66 |

Trata-se de um contrafactual local. Não valida trocar o limite global para sete semitons ou a penalidade para 80. A passagem tem uma trajetória rápida e pode ser mais adequada como técnica. A redução isolada do mínimo interno de 70 para 40 ms também não recuperou a altura aguda.

## Visibilidade

A geometria atual usa largura de 1.000 unidades, altura de barra 10 e desconta uma unidade por ataque. Todas as 91 barras estudadas têm ataque no mapa. A largura em unidades é a duração em ms dividida pela janela em segundos, menos um. As contagens abaixo não são medições em pixels. O aplicativo dimensiona os eixos separadamente e o resultado depende da tela.

| Janela | Barras com largura inferior a 10 unidades em メーベル / MIRROR | Total |
|---|---:|---:|
| 8 s | 5 / 23 | 28 |
| 6 s | 4 / 11 | 15 |
| 5 s | 3 / 3 | 6 |
| 4 s | 1 / 2 | 3 |

A janela de 5 s é candidata para teste de legibilidade com escala fixa durante cada frase. Se mantidos 1,7 s de passado, a antecipação cai de 6,3 para 3,3 s. É preciso avaliar esse custo no canto real.

## Reprodução

Na raiz, com os arquivos locais do estudo anterior disponíveis:

```sh
PYTHONPATH=scripts .local/krk2/bin/python -B scripts/experiment_short_notes.py
PYTHONPATH=scripts .local/krk2/bin/python -B -m unittest discover -s scripts/tests -p test_experiment_short_notes.py
```

A saída padrão contém o inventário CSV. A saída de diagnóstico inclui os hashes dos mapas, contagens e sequências de controle. Os arquivos locais notes.csv, notes.log e 91-barras.html ficam em .local/experiment217. O painel é uma comparação esquemática centrada na nota. A fila, os mapas publicados, a captura e a pontuação do aplicativo não foram modificados.
