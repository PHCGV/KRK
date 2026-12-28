# Studio 2.9 • Presença vocal, altura e duração das barras

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Diagnóstico da 2.8](krk-2.8-diagnostico-causal.md)

## O que mudou no processamento

Na 2.8, a confiança de altura do RMVPE contribuía diretamente para a decisão de manter uma barra aberta. No teste de regressão, os rastreadores continuaram indicando 220 Hz durante uma interrupção de 250 ms. A barra atravessou o silêncio. A 2.9 divide a barra e registra a pausa. Uma proposta inteiramente silenciosa perde a elegibilidade mesmo com atividade de fala e altura fortes.

1. [Presença vocal](../../workers/vocal_presence.py). A cada 10 ms, o detector recebe a onda da pista vocal a 16 kHz, o relógio e a atividade estimada pelo Silero. Analisa janelas de 40 ms, com contexto de até 60 ms de cada lado, energia relativa, espectro e repetição da própria onda. Não recebe MIDI, notas, frequências nem confiança dos rastreadores. O rótulo de treinamento indica canto com altura anotada. Consoantes sem altura podem fazer parte da letra sem virar alvo de afinação.
2. [Altura musical](../../workers/target_pitch.py). O módulo verifica a periodicidade na frequência proposta e procura confirmação para deslizamentos. Depois de fixados os limites, completa a curva com medições próximas da nota, sem mudar horários nem sobrescrever curvas já medidas. Uma queda breve na confiança do rastreador pode coexistir com uma vogal audível.
3. [Tempo](../../workers/target_timing.py). O segmentador identifica pausas, protege ataques rápidos e confere a última oscilação antes de uma pausa. Para estender uma borda, exige presença e uma altura medida a cada passo, até 50 ms. Respeita notas vizinhas, regiões de voz principal e intervalos já auditados. A revisão preserva uma pausa sem periodicidade mesmo quando há frequência residual.

[O filtro](../../workers/voicing.py) ainda verifica o contexto da frase com evidência conjunta dos detectores e do áudio. A independência vale para a estimação de presença. A decisão de pontuar exige também uma altura utilizável. A preparação preserva partituras importadas. Em mapas automáticos, `voice_review` registra os cortes finais e `recovered_intervals` guarda o corte de origem, motivo, intervalo recuperado e identificador da nota. O placar usa a curva do mapa resultante.

## Comparação com a versão 2.8

Cada unidade representa 20 ms. Um falso alvo ocorre quando há barra elegível em um instante sem altura anotada. Voz fraca corresponde aos 20% de menor energia entre os instantes cantados de cada clipe. Um acerto de altura exige diferença de até meio semitom em relação à referência. A reprodução das duas versões usa o mesmo áudio, transcrição e estimativas de frequência. A conferência em TypeScript usa as funções de elegibilidade e de altura do placar.

| MIR-1K, canais vocais | Falsos alvos | Fracos sem barra | Acertos de altura | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 69 originais | 634 → 627 | 135 → 129 | 17.366 → 17.372 | 3.219 → 3.224 |
| 56 de desenvolvimento | 405 → 387 | 136 → 133 | 16.400 → 16.411 | 3.042 → 3.053 |
| 125 usados no treinamento | 806 → 782 | 301 → 274 | 34.886 → 34.904 | 6.415 → 6.419 |
| 28 trechos novos de músicas do treinamento | 189 → 188 | 66 → 63 | 7.827 → 7.837 | 1.448 → 1.458 |
| 13 trechos de músicas diferentes do treinamento | 95 → 96 | 44 → 46 | 3.643 → 3.648 | 669 → 671 |
| 26 trechos seguintes dessas músicas | 147 → 146 | 77 → 75 | 7.542 → 7.547 | 1.382 → 1.385 |
| 14 originais atenuados em 30 dB, fora dos totais | 115 → 117 | 75 → 71 | 3.493 → 3.502 | 597 → 605 |

O conjunto inclui 317 clipes únicos de 14 cantores. Ao excluir os 125 exemplos do treino, os 192 restantes passaram de 1.470 para 1.444 falsos alvos e de 458 para 446 quadros fracos sem barra. Os acertos passaram de 52.778 para 52.815. Parte desses 192 clipes orientou o desenvolvimento. Eles não comprovam desempenho em novos cantores.

Os 250 clipes históricos passaram de 1.845 para 1.796 falsos alvos e de 572 para 536 quadros fracos ausentes. Metade serviu ao treinamento. Nos 39 trechos de músicas diferentes dos exemplos de treino, o saldo foi de 242 falsos alvos e 121 ausências fracas em ambas as versões. Os acertos de altura aumentaram em 10. A redução de falhas vocais ainda varia por música. Os 14 clipes atenuados ganharam oito acertos fracos, com dois falsos alvos a mais. As cinco vozes reservadas permanecem fora dos testes.

## O acompanhamento que passou pelo filtro

Os 64 falsos alvos instrumentais estavam em oito barras de um único clipe, Ani_2_02, entre 7,365 e 9,165 s. A atividade de fala e os rastreadores subiam juntos. O classificador local de 40 ms também respondeu fortemente. A causa observável foi a autorização da frase por esse conjunto de sinais. A origem sonora exata das frequências continua sem confirmação.

Um segundo classificador compara a variação de volume, a concentração de energia, a entropia do espectro e a mudança de espectro em janelas sobrepostas de até 12 s. Usa pares de pista vocal e acompanhamento dos mesmos 125 clipes. Só veta a região quando todas as janelas que a cobrem dão probabilidade vocal inferior a 1%. Em gravações menores que seis segundos, o veto longo fica desativado. A regra independe da identidade da música, idioma e instante. O clipe que revelou a falha passou a fazer parte do desenvolvimento. Os 26 trechos seguintes foram avaliados depois de fixar a regra.

Ao desativar somente o veto longo nos 39 acompanhamentos das músicas diferentes, os 64 quadros voltaram. Com o veto ativo, nenhum dos 317 acompanhamentos isolados recebeu barras pontuáveis. O teste de canais separados não mede todos os tipos de vazamento da separação de músicas completas.

## O que ainda limita a qualidade

Nos 28 clipes do sexto grupo, desativar a extensão de bordas reduziu os falsos alvos de 180 para 164, mas os quadros fracos ausentes subiram de 65 para 90. Em outra simulação, zerar a presença onde a referência indicava ausência de altura reduziu os falsos alvos de 180 para 10. Esse experimento usa a resposta correta, indisponível em uma música nova. A prioridade para a próxima validação é medir quais fins de vogal e consoantes o detector ainda confunde com canto pontuável.

Em dois recortes de 24 s, dos 45 aos 69 s, a etapa de melodia encontrou 71 notas sustentadas em 71 propostas na faixa japonesa de Yorushika. Em *Alright*, encontrou 127 em 131, com três lacunas pendentes. Os recortes usaram pistas locais já separadas. A medição verifica a estrutura das barras, sem referência manual de afinação nem validação da letra. O veto longo preservou integralmente as regiões desses dois recortes e de MIRROR.

## Como reproduzir neste PC

O [treinamento](../../scripts/train_vocal_presence.py) usa os pares de observações JSON de calibração em `.local/diagnosis/v24`. Recusa vozes reservadas e arquivos de saída existentes. A rede usa duas camadas de 24 e 12 unidades, semente 10 e limite de 28 épocas. O otimizador atingiu o limite antes da convergência. A regressão logística usa as duas pistas de cada exemplo. O ambiente de treino tinha NumPy 2.2.6, SciPy 1.17.1 e scikit-learn 1.9.1. No uso diário, os parâmetros são lidos de um arquivo NumPy local com validação SHA-256, sem carregar objetos Python serializados.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3
py=.local/krk2/bin/python
$py -B scripts/train_vocal_presence.py .local/presenca-reproduzida.npz
sha256sum workers/vocal_presence.npz .local/presenca-reproduzida.npz
$py -B scripts/diagnose_studio_support.py sixth
$py -B scripts/diagnose_studio_support.py other_songs --instrument
$py -B scripts/evaluate_studio.py --song-rank 4 --segment 3 --diagnose
python3 -B scripts/run_studio.py --check
```

O [diagnóstico](../../scripts/diagnose_studio_support.py) usa referências apenas em comparações offline. Confere se desligar o preenchimento da curva altera os tempos e mede separadamente o efeito de desligar extensões e o veto longo. Os resultados com referência perfeita são experimentos causais, sem uso na geração das barras.

## Publicação local e conferência do ensaio

A versão 2.9.0 publicou MIRROR para ensaio com o instrumental 08 preservado. A API entregou o mapa com SHA-256 `a575bf852ada9ab315249a3d992f22274a97144e80c5edd58cbcf403d5346033`. O modelo reconstruído coincidiu byte a byte com o modelo carregado, SHA-256 `9f041188316254c0e41c6e0016b8ca3a65a4e108173c6ad118a4e1d2f26e43c3`.

- O mapa contém 464 notas corroboradas, 82,696 s de alvos em 99,730 s de voz principal, cinco fragmentos descartados e nenhum conflito ou lacuna pendente de pelo menos 250 ms. A pausa de 109,080 a 109,420 s segue sem altura estável e fora da pontuação. Cada um dos 71 intervalos recuperados coincide com a interseção entre a nota elegível e o corte original. Os 180 cortes finais não se sobrepõem às notas elegíveis.
- As 59 linhas mantiveram seus tempos anteriores. Três têm alinhamento parcial. Ainda falta conferir a sincronização percebida por quem canta.
- Passaram 128 testes dos processadores, 67 dos scripts, 25 de integração do serviço, 119 da interface e um do núcleo C++. Os dois grupos com regressão na tabela falharam no critério experimental de melhora simultânea. Esse critério é separado dos testes de software.
- O placar passou por 12.591 verificações no mapa, incluindo 551 pontos de deslizamento. O Chromium abriu a biblioteca e a revisão, saltou até a pausa, iniciou um ensaio de convidado com dispositivo simulado, mostrou os pontos e chegou ao resultado final. A consulta opcional à demonstração antiga retornou HTTP 404. A faixa publicada na biblioteca funcionou. O ensaio não avaliou microfone físico nem salvou pontuação de perfil.
- O serviço está habilitado para preparar faixas. A avaliação musical permanece experimental. O serviço registra a preparação de MIRROR como `blocked` para homologação, com `practice=true` para o ensaio.
