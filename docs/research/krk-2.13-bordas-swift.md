# Studio 2.13 • Recuperação das bordas em barras reconstruídas

23 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Medição da versão 2.12](krk-2.12-contornos.md)

## Causa confirmada

A [reconstrução inicial](../../workers/singing_notes.py) exige concordância entre o SwiftF0 e a periodicidade da onda. Quando o rastreador perde a vogal, o trecho recuperado termina ali. A [segmentação final](../../workers/target_timing.py) ignorava o método `swift-periodicity`, mesmo se a segunda medição e a própria onda sustentassem mais alguns períodos.

Dos 656 quadros fracos ausentes nos 317 clipes anteriores, 72 estavam a até 50 ms de uma barra desse tipo, sem outra nota naquele instante. Em 49, a evidência do modelo de transição passava de 0,70. Essa classificação por proximidade serviu para localizar o problema. O teste de regressão e a comparação entre versões mediram o efeito real.

O [teste da vogal de 220 Hz](../../workers/tests/test_voicing.py) passa pela reconstrução e depois pelo filtro de alvos. A versão anterior terminava em 0,598 s. Com a vogal até 0,650 s, a nova barra chega a 0,645 s. Nos controles com silêncio ou troca para 330 Hz aos 0,600 s, a barra termina em 0,605 s.

A revisão admite até cinco passos de 10 ms, com medição de altura, evidência temporal de pelo menos 0,60 e correlação no período proposto de pelo menos 0,25 em cada passo. Permanecem os limites de região, nota vizinha e pausa revisada. O [placar e o palco](../../apps/web/src/solo-score.ts) e a [avaliação offline](../../scripts/evaluate_studio.py) aceitam variações locais de até cinco semitons apenas nos pontos marcados como curva medida dessas barras. Pontos comuns mantêm o limite de 1,5 semitom. Mapas importados mantêm as regras anteriores.

## Comparação com a versão 2.12

A avaliação usa o mesmo áudio, observações e propostas nas duas versões. Cada quadro dura 20 ms. Falso alvo significa referência sem altura coberta por uma nota pontuável. A voz fraca corresponde ao quinto de menor energia dos quadros cantados de cada clipe. O acerto de altura exige erro de até meio semitom. Os totais foram conferidos pelo avaliador Python e pelas funções reais do placar TypeScript.

| Recorte | Falsos alvos | Fracos sem barra | Acertos | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 317 originais | 1.910 → 1.904 | 656 → 606 | 87.767 → 87.846 | 16.250 → 16.289 |
| 57 adicionais | 402 → 403 | 128 → 117 | 16.102 → 16.118 | 3.011 → 3.019 |
| Total de 374 | 2.312 → 2.307 | 784 → 723 | 103.869 → 103.964 | 19.261 → 19.308 |
| Dos 374, 123 clipes de 43 gravações fora do treino | 827 → 823 | 293 → 268 | 34.202 → 34.241 | 6.351 → 6.368 |
| Controle 31, 14 outros trechos | 84 → 84 | 31 → 27 | 3.661 → 3.667 | 652 → 655 |
| Controle 32, 14 outros trechos | 88 → 88 | 27 → 24 | 3.731 → 3.733 | 674 → 676 |
| Controle 33, 14 trechos inéditos | 59 → 60 | 37 → 36 | 3.494 → 3.495 | 624 → 624 |
| 14 trechos atenuados em 30 dB | 106 → 105 | 64 → 62 | 3.503 → 3.507 | 607 → 609 |

Nos 317 clipes, foram recuperados 51 quadros fracos e perdido um. Desapareceram 11 falsos alvos e surgiram cinco. Nos 374, a cobertura aumentou em 139 posições novas. Destas, 132 tinham canto anotado e 94 acertaram a altura. Houve também remoções de alvos e mudanças de altura em posições já cobertas. Em todos os canais instrumentais isolados avaliados, a contagem continuou em zero.

Fora do treino, 13 das 43 gravações reduziram as ausências fracas, nenhuma teve aumento líquido e as demais empataram. A recuperação de 26 quadros veio com uma perda em `Kenshin_2_01` a 1,02 s. A onda ainda tinha correlação de 0,90, mas a confiança de altura estava em 0,28 e a de transição em 0,24. Em falsos alvos, cinco gravações melhoraram e uma piorou. A reamostragem por gravação, com 10 mil repetições e semente 42, deu intervalo descritivo de 95% de 11 a 43 quadros fracos recuperados e de −1 a 9 falsos alvos removidos. O ganho mais consistente é de cobertura fraca.

O controle 33 foi selecionado após congelar a regra, um recorte ainda não avaliado de cada cantor de calibração, excluindo gravações de treino e recortes dos controles anteriores. O novo falso alvo ocorreu em `davidson_2_08`, a 0,06 s, cinco milissegundos depois do início da barra. Também houve um quadro fraco recuperado, sem ganho de acerto fraco. São outras partes de gravações conhecidas. As cinco vozes reservadas continuam fora desses ensaios.

## Reprodução local

O diagnóstico verifica identidade de gravação e duplicação de recortes entre canais. Os comandos dependem das observações locais extraídas do MIR-1K.

```bash
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent33 --outside-training --baseline-only
.local/krk2/bin/python -B scripts/diagnose_studio_support.py independent33 --outside-training --baseline-only --instrument
```

## Onde os erros aparecem

O diagnóstico com `--baseline-only` observa quatro momentos da mesma execução, em ordem. São a entrada do filtro vocal após a revisão acústica, o instante anterior a `segment_targets`, sua saída e o resultado após `recover_contours`. Cada dígito indica se há uma barra pontuável naquele instante. A trajetória acompanha cobertura, sem exigir que a identidade da nota seja preservada. As anotações são usadas apenas para avaliar as saídas.

| Trajetória dos erros finais | 317 originais | 123 fora do treino | 374 juntos |
| --- | ---: | ---: | ---: |
| Falso alvo presente nas quatro medições (1111) | 1.597 | 674 | 1.905 |
| Falso alvo adicionado antes da segmentação final (0111) | 86 | 51 | 117 |
| Falso alvo removido e depois restaurado (1011) | 128 | 52 | 159 |
| Falso alvo novo na segmentação final (0011) | 93 | 46 | 126 |
| Voz fraca sem barra nas quatro medições (0000) | 256 | 131 | 308 |
| Voz fraca perdida antes da segmentação final (1000) | 244 | 90 | 289 |
| Voz fraca perdida na segmentação final (1100) | 106 | 47 | 126 |

Fora do treino, 774 dos 823 falsos alvos ficam a até 60 ms de algum quadro com altura anotada. O ajuste temporal final remove 168 falsos alvos e introduz 98. Recupera também 150 quadros fracos e perde 47. A recuperação de contornos encontra outros quatro. Esses números medem etapas da versão atual, separadamente da comparação entre versões. Apertar apenas o corte final coloca em risco os quadros recuperados e não cria propostas para os 131 casos ausentes desde a entrada.

No novo erro de `davidson_2_08`, a borda passou de 72 para 55 ms. Aos 60 ms a presença era 0,34, a evidência de transição 0,65 e a correlação 0,55. O rastreador mediu 108 Hz. O primeiro quadro anotado fica aos 80 ms. Há suporte periódico antes do início anotado. O erro continua contabilizado integralmente.

## Verificação local

A compilação passou, assim como 355 testes (137 do processamento, 73 dos scripts, 119 da interface, 25 de integração do serviço e um do núcleo C++). O serviço local respondeu como 2.13.0 com processamento habilitado e homologação pendente.

MIRROR foi reprocessada a partir do alinhamento com as pistas existentes. A publicação local de ensaio tem SHA-256 `03ec6217adb6e37e5027372b060451a774e7c3876285ac8902d5086bfebeefe5`. A conferência dos cinco artefatos, do banco e de 12.176 verificações do alvo no placar passou. As 59 linhas têm marcação temporal, três ainda parciais. São 464 notas corroboradas, 83,446 s de alvo em 99,730 s de voz principal, 179 cortes, 90 recuperações e cinco fragmentos rejeitados. Não há conflito nem lacuna pendente pelo critério de 250 ms. O intervalo de 109,080 a 109,420 s continua sem altura estável e fora da pontuação.

O ensaio como convidado no navegador chegou ao resultado com microfone simulado. Foram verificados o acesso pela biblioteca, a navegação pelos cortes e o palco em 720p, 1080p e 4K. O endereço antigo de demonstração retornou HTTP 404. Não houve avaliação com canto físico nem aprovação musical. Nos recortes de 45 a 69 s com separações existentes, Yorushika teve 71 de 71 notas corroboradas e nenhuma lacuna pendente. Alright teve 127 de 131 e duas lacunas pendentes.
