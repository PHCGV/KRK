# Studio 2.4 • Vozes fracas e falsos alvos

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Linha de base 2.3](krk-2.3-atividade-vocal.md)

## O que mudou no canto

Uma barra automática pode começar tarde quando a primeira sílaba é fraca. Também pode continuar depois que a voz acaba. Para distinguir essas situações, o [filtro vocal](../../workers/voicing.py) compara a energia de 20 ms com a dos 30 ms anteriores, mede a repetição da onda perto da altura esperada e verifica as estimativas locais de SwiftF0 e RMVPE.

- **Início da nota.** O filtro examina até quatro observações anteriores, com espaçamento de 10 ms. Só estende a curva se houver aumento de energia, altura medida e continuidade. Respeita a barra anterior, a região da voz principal e as decisões acústicas confirmadas. Uma lacuna ainda em investigação pode ganhar um ataque se houver apoio local. Uma passagem classificada sem altura estável permanece protegida.
- **Fim da nota.** Uma cauda do GAME pode ser encurtada se a amplitude cair para menos de 40% da anterior, a periodicidade perto da altura esperada ficar abaixo de 0,55 e a confiança dos detectores nessa altura não chegar a 0,50. Essa verificação é adicional ao recorte de interrupções da versão anterior.
- **Gravações de baixo volume.** O detector de atividade de fala recebe ganho limitado a 32 vezes para sinais baixos, considerando o percentil 99,9 da amplitude e o pico. Esse ganho atua apenas na entrada do Silero. As pistas ouvidas, as amostras usadas para medir altura e a proporção de volume entre voz e acompanhamento são preservadas.
- **Instrumentos.** Dois detectores de altura podem seguir a mesma guitarra ou outro instrumento. Para aceitar uma estimativa quando a atividade de fala é baixa, o filtro procura evidência de voz na vizinhança de quatro segundos. A alternativa para vogais sustentadas com contraste entre pistas continua disponível.
- **Diagnóstico e placar.** O tempo recuperado de um ataque sai da lista de cortes. A prévia pode indicar **Início da nota** em um intervalo antes sem decisão. A partitura importada permanece fora desses ajustes automáticos.

## Os 925 falsos alvos da versão anterior

Cada contagem representa quadros de 20 ms, não notas inteiras. Um falso alvo ocorre quando há uma barra pontuável em um quadro sem canto na referência externa. Um acerto exige que a altura local do placar esteja a até meio semitom da referência. Para verificar se o filtro prejudicava o canto fraco, separei em cada clipe os quadros cantados com energia abaixo do percentil 20. Baixa energia é uma aproximação e não identifica por si só um estilo de canto.

| Medida nos 69 clipes de MIR-1K | 2.3 | 2.4 |
| --- | ---: | ---: |
| Falsos alvos no canal vocal | 925 | 772 |
| Falsos alvos no canal instrumental | 0 | 0 |
| Quadros cantados com alvo, de 17.864 | 17.587 | 17.626 |
| Acertos de altura | 16.658 | 16.697 |
| Quadros fracos com alvo, de 3.584 | 3.380 | 3.386 |
| Acertos entre os quadros fracos | 3.054 | 3.069 |

A redução foi de 153 falsos alvos, **16,5%**. Em 57 clipes a contagem caiu, em oito ficou igual e em quatro aumentou. Houve 51 novos acertos de altura e 12 acertos perdidos. O saldo por clipe foi positivo em 32, neutro em 30 e negativo em sete. Entre os quadros fracos, 198 continuam sem alvo. O número inclui tanto as falhas anteriores à etapa de recorte quanto as decisões do filtro.

| Grupo | Falsos alvos | Acertos nos quadros fracos |
| --- | ---: | ---: |
| Dois primeiros grupos, 28 clipes | 385 → 330 | 1.143 → 1.152 |
| Terceiro grupo, 14 | 165 → 139 | 624 → 628 |
| Quarto grupo, 14 | 201 → 157 | 709 → 708 |
| Quinto grupo, 13 | 174 → 146 | 578 → 581 |

As quatro linhas representam os dois primeiros conjuntos da versão 2.3 agrupados na linha inicial e os três conjuntos seguintes. As medições usaram as mesmas segmentações e frequências de entrada das duas versões. A comparação reaplicou o consenso, a revisão acústica e a filtragem a partir dos dados locais dos detectores, sem mudar o relógio de referência ou filtrar os erros pelas previsões do Studio.

## Onde restam erros

Dos 925 falsos alvos anteriores, 180 desapareceram e 745 persistiram. Surgiram outros 27. Dos 772 atuais, 473 ficam a 20 ms de um quadro cantado, 222 a 40 ou 60 ms e 77 mais longe. Essa proximidade indica onde investigar, mas não prova que a anotação ou o detector esteja errado. Todos esses quadros continuam na conta. Encurtar sistematicamente as barras em 60 ms também atingiria sílabas válidas.

Dos 198 quadros fracos sem alvo, 95 já estavam sem barra após a revisão acústica. Os outros 103 tinham alvo nessa etapa e perderam a barra no filtro vocal. Recuperar apenas os cortes do filtro deixaria os primeiros 95 sem solução. A referência de canto confirma a presença da voz, mas não garante que a altura da barra retirada estivesse correta.

## Gravações adicionais

| Experimento de 14 clipes cada | Falsos alvos vocais | Acertos de altura | Fracos com alvo | Fracos com altura correta |
| --- | ---: | ---: | ---: | ---: |
| Desenvolvimento, segundo trecho | 145 → 122 | 3.740 → 3.754 | 756 → 756 | 679 → 684 |
| Teste separado após os ajustes, segundo trecho | 163 → 125 | 3.739 → 3.755 | 761 → 759 | 671 → 674 |
| Primeiros 14 clipes com volume reduzido em 30 dB | 138 → 124 | 3.181 → 3.349 | 605 → 646 | 516 → 558 |

No desenvolvimento, os falsos alvos instrumentais caíram de 87 para zero. No teste separado permaneceram em zero. Nesse último teste os falsos alvos vocais caíram em 12 clipes e ficaram iguais em dois. Houve 17 acertos novos e uma perda. A cobertura fraca caiu dois quadros entre 806. Os recortes eram inéditos no ajuste, mas pertencem às mesmas vozes de calibração. Os cinco intérpretes reservados seguem fora da análise. A atenuação foi aplicada antes da transcrição e mede sensibilidade ao nível da gravação. Ela não reproduz todas as características de uma voz naturalmente fraca.

Em recortes de 45 a 69 s com separação de pistas, DARMA GRAND PRIX de Yorushika manteve 71 notas corroboradas, com 15,692 → 15,645 s e nenhuma lacuna aberta. Alright manteve 126 notas corroboradas, com 17,977 → 17,901 s e três lacunas abertas. Esses testes verificam estabilidade do processamento. Falta anotação independente para medir acertos nessas duas gravações.

## MIRROR no PC

A biblioteca local recebeu a previsão de hash SHA-256 iniciado por `fca39304041b`. Uma nova execução da etapa de melodia com a revisão final confirmou os diagnósticos e as curvas das 464 notas. A duração pontuável passou de 84,818 para 84,789 s. Há 119 cortes que somam 6,770 s e cinco fragmentos descartados. A única lacuna bruta de pelo menos 250 ms, entre 109,080 e 109,420 s, segue classificada sem altura estável. Não há lacunas em investigação nesse limite. O instrumental 08 e a temporização das 59 linhas foram preservados. Três linhas continuam parcialmente alinhadas.

Passaram 108 testes dos processadores, 62 dos scripts, 25 do serviço, um do núcleo C++ e 118 da interface. O avaliador do palco passou em 9.279 verificações sintéticas, 465 com alvo e 8.814 sem alvo, incluindo posições repetidas. No Chromium foram conferidos os 15 atalhos de revisão e a lista de 119 cortes, com reprodução pelo primeiro atalho de cada seção. O ensaio de convidado chegou ao placar final com microfone simulado. A rota opcional da demonstração antiga retornou 404. O ensaio usou a biblioteca. A avaliação continua provisória e o canto físico não foi medido.

## Reprodução

Na raiz do projeto, com os dados e ambientes locais, os primeiros cinco comandos avaliam os 69 clipes. Os três seguintes correspondem às linhas da tabela adicional.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 4
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs --segment 2
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs --segment 2
.local/krk2/bin/python scripts/evaluate_studio.py --quiet
apps/web/node_modules/.bin/esbuild scripts/verify_studio_targets.ts --bundle --platform=node --outfile=.local/verify-studio-targets.cjs
node .local/verify-studio-targets.cjs .local/data/attempts/76b02763-5ca7-43c8-a6ab-255326d215c9/prediction.json
```

O [avaliador](../../scripts/evaluate_studio.py) mostra a versão atual em `voicing` e a etapa imediatamente anterior em `acoustic`. A comparação histórica requer o filtro 2.3. Na coluna `voicing`, `soft_lost` mede os cortes fracos do filtro e `soft_missing_before_and_after` mede os ausentes nas duas etapas. A soma de `false_within_60ms` e `false_farther` deve coincidir com `false`. A divisão foi conferida contra uma contagem independente por distância na referência dos 69 clipes.
