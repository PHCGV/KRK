# KRK Studio 2.17 · Ensaio de PC

Atualização disponível na [revisão de ritmo e transições](krk-2.17-ritmo.md). A contagem inicial misturou intervalos brutos e pendências. MIRROR já tinha uma pausa classificada e zero pendências.

Em 26/12/2026, a [prévia isolada](http://127.0.0.1:8775) contém メーベル e MIRROR. Para reabrir neste computador, execute `python3 scripts/run_preview_217.py` na raiz. O comando exige os artefatos locais em `.local/217`, o marcador CANCEL e um perfil com processamento desativado. A biblioteca principal continua na configuração anterior. Resultados da prévia ficam no catálogo de ensaio.

## O que conferir ao cantar

- **メーベル, 0:35 a 0:41**. Entre 37,080 e 39,205 s, 11 barras viraram 6. Tente sustentar a primeira barra e depois cantar com e sem a pequena descida em 38,275–38,385 s. Ambas as leituras são válidas nesse intervalo. A recuperação fraca de 50 ms em 38,795 s ficou fora da pontuação.
- **メーベル, 1:18,775 a 1:19,695** e **MIRROR, 1:02,496 a 1:03,660**. A sequência rápida deve manter seis e sete barras respectivamente. Confira se há tempo para ler a próxima frase.
- **メーベル, 1:31,952 a 1:32,032**. O alvo subiu seis semitons após a recuperação da altura. Verifique se acompanha a voz principal. Em **MIRROR, 0:21,015**, confira a nova barra de 115 ms.

## Decisões de processamento

1. Quando a curva perdia o alvo, o decodificador podia manter a altura nominal do evento mesmo diante de uma mudança grande. Antes da segmentação, a 2.17 recupera amostras ausentes com pelo menos três observações próximas em que SwiftF0 e RMVPE concordam em até meio semitom, mais duas verificações de periodicidade por YIN no áudio. A redução da penalidade de duração fica restrita aos segmentos com esse suporte.
2. A simplificação exige retorno à mesma altura, desvio de um semitom por até 120 ms, intervalos de até 60 ms, predominância temporal das duas extremidades e voto de pelo menos dois entre mediana, histerese e duração. A multiescala pode vetar a mudança. Alternâncias e desvios com altura recuperada ficam protegidos. Consulte o [experimento](krk-2.17-experimento.md) e a [auditoria](krk-2.17-auditoria-91.md).
3. Partes iguais com linha de letra em comum e separação de até 120 ms compartilham uma barra. A janela de 8, 6 ou 5 segundos fica fixa durante a frase e muda nas pausas de pelo menos 350 ms. Com o cursor em 21,25%, a antecipação mínima é de aproximadamente 3,94 s.
4. O placar solo-v6 mantém os intervalos originais de canto. Um espaço interno não gera cobrança de afinação nem novo ataque obrigatório. A altura original só é alternativa durante o desvio absorvido. O teto continua em 100 mais 5 de técnicas.

## Comparação local

Foram reutilizadas as vozes, curvas e letras existentes, incluindo as 28 linhas escolhidas para メーベル. O ensaio não refez a importação e separação. Contagem por barra visual, com duração arredondada em milissegundos.

| Música | Barras 2.16 → 2.17 | Abaixo de 120 ms | Grupos recuperados | Lacunas pendentes |
|---|---:|---:|---:|---:|
| メーベル | 363 → 344 | 32 → 25 | 4 | 4 |
| MIRROR | 439 → 421 | 71 → 67 | 3 | 0 |

Os 91 casos do estudo eram uma simulação sobre a segmentação anterior. A reconstrução de MIRROR acrescentou uma barra curta e o total ficou em 92. Não houve acréscimo de tempo pontuável nas duas faixas. A concordância em até meio semitom com as amostras de alta confiança ficou em 3090/3991 para メーベル e passou de 2712 para 2711/3448 em MIRROR. Esses detectores também participam da reconstrução e não são uma referência musical independente.

| Voz isolada | Afinação 2.16 → 2.17 | Ritmo 2.16 → 2.17 |
|---|---:|---:|
| メーベル | 57,0 → 57,1 | 63,6 → 61,7 |
| MIRROR | 48,3 → 48,1 | 57,6 → 60,4 |

Os controles sintéticos das duas faixas deram 100 em afinação e ritmo para a barra reta, a variação absorvida e a oitava. Um semitom acima deu zero em afinação e o silêncio ficou sem nota. Com atraso, o ritmo caiu para 51,4 e 41,5 respectivamente. A reprodução das vozes isoladas mede o conjunto de rastreamento e pontuação. A queda de ritmo em メーベル requer comparação dos ataques com canto real.

## Verificação

Passaram 161 testes dos workers, 85 dos scripts, 132 da interface, um do núcleo e 27 HTTP. Um HTTP foi pulado. A compilação e a checagem TypeScript passaram. Os experimentos anteriores reproduziram o JSON e o CSV originais byte a byte. O Chromium em catálogo de teste separado verificou as prévias e gravou uma sessão solo-v6 com microfone simulado. O log registrou 26 ocorrências de erro de escrita do Trantor durante o teste com saltos de reprodução. A sessão terminou, mas a causa do erro continua em investigação. Microfone físico e experiência de canto ainda pendentes.

Os registros locais estão em `.local/217` nos arquivos compare.log, browser.log, qa2.log, maps.log e nos relatórios dos testes. Para comparar as barras novamente neste PC, use `PYTHONPATH=workers:experiments/stage-1:scripts .local/krk2/bin/python -B .local/217/stats.py`.
