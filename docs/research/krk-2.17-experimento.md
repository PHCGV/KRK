# Sete estratégias para simplificar as barras de canto

26 de dezembro de 2026 · Experimento offline sobre mapas 2.16 · Sem alteração do aplicativo

## Decisão

Recomendo a estratégia híbrida como candidata a ensaio. Foi a única das sete, com os parâmetros centrais, que preservou as seis alturas alternadas perto de 1:19 e simplificou o retorno de 0:38 sem alterar o salto maior em 37,750 s. A amostra é pequena e inclui o exemplo usado para formular a regra. O resultado não homologa a 2.17.

## O que ocorreu em メーベル

| Intervalo | Original | Simulação híbrida |
|---|---|---|
| 37,080–37,750 | Dois Dós, intervalo de 120 ms | Uma barra MIDI 60 com 550 ms de alvo |
| 37,750–37,920 | Sol3 | Mantido. A mudança é grande demais para o filtro de um semitom |
| 37,920–38,135 | Dois Fás consecutivos | Uma barra MIDI 65 de 215 ms |
| 38,180–38,558 | 63 → 62 → 63 | Uma barra MIDI 63, 308 ms de alvo e 70 ms de intervalos internos |
| 38,795–38,845 | MIDI 54, recuperação com concordância SwiftF0 de 40% | Proposta de revisão sem cobrança |
| 38,875–39,205 | 58 → 60 | Mantidas as duas alturas |

Os tempos foram arredondados ao milissegundo. As 11 barras viraram 6. A união de alturas iguais sozinha chega a 9. As duas interrupções de 30 e 40 ms da excursão ficam sem pontuação. O ponto de 50 ms não teve quadros selecionados para a métrica acústica. A retirada dele é uma decisão experimental de usabilidade.

Os quatro quadros selecionados da descida em 38,275–38,385 coincidem com MIDI 62 dentro de meio semitom. Em MIRROR, a excursão de 27,215–27,305 s, de MIDI 59 para 58 e de volta a 59, também tem sustentação acústica. Duas das três amostras selecionadas coincidem com 58. Essas notas são candidatas a simplificação expressiva. Sua existência na voz não é erro comprovado. O [estudo do vídeo](krk-2.16-frases.md) identificou limitações na guia polifônica. Ela não entrou no cálculo dos acertos.

## Comparação nos mapas inteiros

| Método | Curtas em メーベル | Curtas em MIRROR | Tempo com altura alterada nas duas | Concordância | Barras no controle de 1:19 |
|---|---:|---:|---:|---:|---:|
| Original | 32 | 71 | 0 | 77,99% | 6 |
| Só unir iguais | 28 | 67 | 0 | 77,99% | 6 |
| Média ponderada | 19 | 40 | 63,506 s | 52,43% | 4 |
| Mediana ponderada | 13 | 22 | 17,784 s | 70,83% | 4 |
| Histerese | 22 | 62 | 0,894 s | 77,67% | 4 |
| Pontos de mudança | 24 | 64 | 1,589 s | 77,26% | 2 |
| Multiescala | 12 | 20 | 16,722 s | 71,46% | 2 |
| Semi-Markov | 20 | 59 | 1,104 s | 77,63% | 4 |
| Híbrida | 25 | 66 | 0,200 s | 77,91% | 6 |

A comparação usa os 363 e 439 eventos elegíveis. Barras curtas duram menos de 120 ms. A concordância mede distância de até 50 cents da média em MIDI de SwiftF0 e RMVPE, com confiança mínima de 0,80 e 0,65, diferença temporal de até 6 ms e divergência máxima de 50 cents. Denominador fixo de 3.991 e 3.448 quadros originalmente cobertos. Eles também participam da geração dos mapas. Essa medida serve para identificar distorções, sem constituir validação musical independente. Não é comparável aos 374 clipes da auditoria da 2.16.

A híbrida conserva 5.796 de 5.802 acertos originais, em 7.439 quadros. Em メーベル e MIRROR, respectivamente, produz 344 e 421 barras e atravessa visualmente 906 e 859 ms sem criar alvos. Nenhum método preenche silêncios na máscara de avaliação. As cinco lacunas originais do estudo anterior não foram reprocessadas.

## Método e sensibilidade

Os protótipos trabalham com eventos publicados. Uma nota rejeitada, troca de linha sem identificador comum ou intervalo superior a 120 ms interrompe o grupo. O controle e os sete métodos unem alturas finais contíguas dentro de cada grupo. Essa é uma hipótese visual que pode ocultar reataques. Deve-se preservar a articulação em uma camada própria no futuro.

1. Média e mediana usam o tempo vocalizado que cai numa janela de raio 180 ms em torno do centro de cada evento. O arredondamento da média é feito no final.
2. A histerese mantém a nota anterior para deslocamentos de um semitom com permanência inferior a 120 ms.
3. A detecção de mudanças minimiza erro quadrático ponderado por duração com penalidade de 70 ms·semitom² por segmento.
4. A multiescala usa a mediana de três medianas com raios de 90, 180 e 300 ms.
5. O modelo semi-Markov simplificado usa programação dinâmica com penalidade de 48 por segmento e 1,6 por milissegundo de suporte abaixo de 140 ms, na mesma escala de custo.
6. A híbrida trabalha sobre propostas simultâneas, sem reaplicar a regra ao resultado. Exige retorno de um semitom em até 120 ms, intervalos internos até 60 ms e 60% ou mais da duração na altura externa. A média local arredondada precisa da concordância de dois entre mediana, histerese e semi-Markov. Uma alternância vizinha veta a fusão. Uma recuperação por consenso com até 60 ms e concordância SwiftF0 abaixo de 50% é encaminhada à revisão.

Testei três fatores (0,75, 1 e 1,25) nos raios, permanências ou penalidades e, na híbrida, também nos limites de duração das propostas. Abaixo do central a híbrida deixa a descida de 0:38 e o ponto de 50 ms. Acima dele o tempo com altura alterada passa de 200 para 1.163 ms nas duas músicas, com apenas uma barra curta a menos. Variar o espaço permitido de 80 para 120 ms resolve a divisão em 37,415. Aumentar para 160 ms não reduz mais as barras curtas.

## Como reproduzir

Na raiz do KRK, com os dois catálogos e testemunhos locais já disponíveis, execute:

```sh
.local/krk2/bin/python -B scripts/experiment_simplification.py
PYTHONPATH=scripts .local/krk2/bin/python -B -m unittest discover -s scripts/tests -p test_experiment_simplification.py
```

O script abre o catálogo da prévia em modo de leitura e imprime JSON com hashes dos mapas, recortes e métricas. O material local em .local/experiment217 inclui result.json e comparacao.html. A visualização é uma simulação de barras e não reproduz áudio. Os testes não executaram o placar do aplicativo, microfone físico ou ensaios humanos.

## Risco a resolver antes da implementação

Um jogador que reproduza a queda da gravação pode perder pontos se a barra reta se tornar o único alvo aceito. No próximo ensaio, comparar uma interpretação reta e outra com a excursão original, permitindo ambas apenas no intervalo absorvido e conservando o silêncio fora da avaliação. Separar o teste de legibilidade do teste de articulação. Validar com exemplos que não participaram da escolha das regras.
