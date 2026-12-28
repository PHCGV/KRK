# Studio 2.10 • Onde o canto termina e quando a barra deve continuar

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Estudo da versão 2.9](krk-2.9-presenca-altura-tempo.md)

## Resultado principal

No mesmo conjunto de 317 clipes, o processamento passou de **2.226 para 2.155 falsos alvos vocais** e de **720 para 695 quadros fracos sem barra**. O saldo esconde mudanças em ambos os sentidos. A versão 2.10 retirou 121 falsos alvos, mas criou 50 em outras posições. Recuperou 55 quadros fracos e perdeu 30. Em 37 das 69 gravações os falsos alvos diminuíram e em dez aumentaram. As ausências fracas diminuíram em 27 gravações e aumentaram em 11. Os demais totais por gravação ficaram iguais.

Cada unidade da avaliação dura 20 ms. Um falso alvo é um instante sem altura anotada coberto por uma barra elegível. Para medir voz fraca, usamos o quinto de menor energia dos instantes cantados de cada clipe. Acerto exige que a altura usada no placar fique a até meio semitom da anotação. A comparação usou as mesmas observações de áudio e de altura em ambas as versões e confirmou os resultados com as funções de elegibilidade e afinação do aplicativo.

## Separar por gravação muda a interpretação

O treinamento usou os mesmos 125 clipes de 42 gravações da versão 2.9. Vários arquivos de teste são recortes diferentes das mesmas gravações. A divisão estrita agrupa todos os recortes e canais pelo par cantor e gravação do MIR-1K. Evita contar um refrão como música nova quando a estrofe participou do treino. Ainda pode haver interpretações da mesma composição por pessoas distintas. As cinco vozes reservadas não participaram.

| Recorte dos 317 clipes | Falsos alvos | Fracos ausentes | Acertos de altura | Acertos fracos |
| --- | ---: | ---: | ---: | ---: |
| 125 de treinamento | 782 → 746 | 274 → 261 | 34.904 → 34.912 | 6.419 → 6.425 |
| 69 originais | 627 → 617 | 129 → 125 | 17.372 → 17.373 | 3.224 → 3.225 |
| 56 de desenvolvimento | 387 → 382 | 133 → 130 | 16.411 → 16.412 | 3.053 → 3.052 |
| 28 de outras partes de músicas do treino | 188 → 180 | 63 → 59 | 7.837 → 7.838 | 1.458 → 1.459 |
| 39 das 13 gravações adicionais da 2.9 | 242 → 230 | 121 → 120 | 11.195 → 11.200 | 2.056 → 2.059 |
| **Total** | **2.226 → 2.155** | **720 → 695** | **87.719 → 87.735** | **16.210 → 16.220** |

Nos 192 arquivos fora do treino, houve 1.444 → 1.409 falsos alvos e 446 → 434 faltas fracas. Apenas **66 clipes de 27 gravações** não compartilhavam a gravação com o treino. Nesse recorte, houve **495 → 482** falsos alvos e **177 → 175** faltas fracas. Essas gravações participaram do diagnóstico. A melhora não comprova generalização universal. O teste adicional com 14 clipes atenuados em 30 dB, fora dos totais, teve 117 → 110 falsos alvos e 71 → 67 faltas fracas.

## Prova com arquivos adicionais

Após fixar a implementação, processei mais 57 clipes sem reutilizar arquivos da comparação original. O primeiro lote continha 30 clipes de 15 gravações, 22 da mesma cantora. O segundo acrescentou 27 clipes, incluindo quatro de uma gravação para a qual o arquivo local só oferece os trechos 07 a 10. Os demais 23 são trechos inéditos de gravações já diagnosticadas. Os 57 clipes representaram os 14 cantores de calibração e ficaram fora do treinamento.

| Grupos sobrepostos, sem somar linhas | Clipes | Gravações | Falsos alvos | Fracos ausentes | Acertos de altura |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gravações ausentes do treino e dos 317 clipes anteriores | 34 | 16 | 281 → 276 | 72 → 70 | 9.067 → 9.068 |
| Todos os trechos adicionais | 57 | 28 | 495 → 485 | 136 → 131 | 16.096 → 16.098 |
| Todas as gravações fora do treino | 123 | 43 | 990 → 967 | 313 → 306 | 34.187 → 34.193 |
| Acervo avaliado completo | 374 | 85 | 2.721 → 2.640 | 856 → 826 | 103.815 → 103.833 |

Os 34 clipes mais independentes representam quatro cantores, dos quais uma cantora contribuiu com 22 clipes. O número de acertos de altura em voz fraca nesse recorte permaneceu em 1.712 nas duas versões. Portanto, recuperar duas posições com barra não demonstrou melhora na afinação fraca nesse recorte. Nenhum dos 374 canais instrumentais isolados recebeu alvo nas duas versões. Os canais isolados não reproduzem toda a interferência de uma separação automática.

## Causas investigadas

- **Barras que atravessam ruído.** Na versão 2.9, a confiança de qualquer rastreador podia dispensar a verificação de periodicidade dentro de uma nota. O teste manteve os dois em 220 Hz durante uma interrupção de 200 ms preenchida com ruído. Uma barra atravessava a interrupção. Agora, quando a presença e o contexto temporal são fracos entre duas regiões cantadas, a correlação da onda verifica se existe período. O teste exige duas barras com uma pausa auditável entre elas.
- **Vogais cortadas por falha de um detector.** Se o RMVPE deixava de informar frequência, o processamento encerrava a extensão mesmo com uma leitura válida do SwiftF0. Agora a segunda leitura só pode sustentar uma extensão próxima da nota quando há presença e a onda confirma o período. A contraprova troca apenas o áudio por uma frequência conflitante. O teste não aceita a continuação falsa. No primeiro lote inédito, desligar só essa recuperação não mudou a contagem de erros. O caso sintético comprova o defeito, sem explicar todos os ganhos na base.
- **Fins de notas e ataques têm riscos diferentes.** Em 1.703 dos 2.226 erros antigos, a borda mais próxima era o fim da nota. Deslocar todas as barras em 5 ms para trás ou para frente piorou os dois indicadores nos lotes de 69, 56 e 39 clipes. No lote de 39, os falsos alvos passaram de 242 para 260 ou 293 e as faltas fracas de 121 para 136 ou 186. O relógio do produto foi preservado.

A [presença vocal](../../workers/vocal_presence.py) continua independente das frequências estimadas. O [modelo de transição](../../workers/transition_evidence.py) recebe os atributos acústicos e a evolução dos dois rastreadores. Compara a onda a um período de distância antes e depois do centro e mede mudanças no espectro. Cinco convoluções temporais consideram até 160 ms de observações de cada lado. O modelo ajuda o [segmentador](../../workers/target_timing.py) a distinguir a entrada de uma vogal da cauda de uma nota. A [altura](../../workers/target_pitch.py) continua vindo de medições. O modelo não inventa notas nem usa referências de avaliação no preparo.

## O que falta resolver

Dos 2.155 falsos alvos restantes, as anotações separadas de atividade e consoantes classificam 1.761 como ausência de voz, 270 como fricativas ou africadas, 66 como oclusivas, 57 como aspirações e um como inspiração. A categoria de referência não identifica a fonte física. Há casos com sinal periódico forte e anotação sem altura. Cortar toda frequência grave ou toda vogal em queda também retiraria canto válido.

No primeiro lote inédito, desligar todas as extensões reduziu os falsos alvos de 261 para 241 e aumentou as ausências fracas de 60 para 80. Simular uma decisão perfeita apenas sobre os instantes sem altura deixou sete falsos alvos e 67 ausências fracas. A simulação consulta anotações indisponíveis no produto. O próximo diagnóstico deve separar os finais com ressonância periódica dos casos em que a voz permanece audível apesar da ausência de anotação.

## Verificação no computador

A instalação usa o [modelo de transições](../../workers/transition_evidence.npz) produzido pelo [treinamento local](../../scripts/train_studio_transitions.py). O treino empregou 28 épocas, semente 15 e dois threads de CPU. Os parâmetros de normalização foram incorporados aos filtros para execução em NumPy. A reconstrução gerou o mesmo SHA-256, `f8949091176c747a4de74afa0c949dec66f7437e5908067f5ccd4b26788d028d`. A diferença máxima entre a execução PyTorch e a versão exportada em 10.001 observações foi de 0,00000042. Isso verifica a exportação, sem medir qualidade musical.

O serviço publicou MIRROR para ensaio com o instrumental 08 preservado. A API entregou o mapa `9e198985e0b0c7550e2089c4bc45193cd0a44e55c093ac11859dcbceed71239b`. O mapa tem 464 notas corroboradas, 83,170 s pontuáveis em 99,730 s de voz principal, cinco fragmentos descartados, 176 cortes e 79 recuperações. Os cortes não se sobrepõem aos alvos. Não houve conflito nem lacuna pendente de pelo menos 250 ms. A pausa de 109,080 a 109,420 s permanece fora da pontuação. Os tempos das 59 linhas foram preservados, três com alinhamento parcial.

Passaram 130 testes dos processadores, 69 dos scripts, 25 do serviço, 119 da interface e um do núcleo C++. A verificação direta do placar percorreu 12.235 casos, incluindo 569 pontos de deslizamento. No Chromium, o ensaio com dispositivo simulado exibiu a revisão, abriu o palco e chegou ao placar final como convidado. A rota opcional da demonstração antiga retornou HTTP 404. A biblioteca entregou a música normalmente. A homologação artística e o teste com microfone físico permanecem pendentes.

Nos testes de melodia com áudio já separado dos 45 aos 69 segundos, o trecho de Yorushika teve 71 de 71 notas corroboradas e nenhuma lacuna pendente. Em *Alright*, houve 127 de 131 notas corroboradas e duas lacunas pendentes, ante três na versão 2.9. A duração pontuável de *Alright* passou de 17,442 para 17,247 s. Sem anotação independente dessas duas músicas, a cobertura por si só não demonstra acerto de altura.

## Reprodução com o acervo de calibração local

O [diagnóstico](../../scripts/diagnose_studio_support.py) requer as observações JSON locais em `.local/diagnosis` e recusa o inventário de treino incompleto. A opção `--outside-training` exclui a gravação inteira, mesmo quando o trecho ou canal é diferente. A opção `--baseline-only` mede o perfil instalado sem executar intervenções. O treino requer um caminho de saída ainda inexistente.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=3
py=.local/krk2/bin/python
$py -B scripts/train_studio_transitions.py .local/transicoes-reproduzidas.npz
sha256sum workers/transition_evidence.npz .local/transicoes-reproduzidas.npz
for grupo in original other_songs novel extra
do
    $py -B scripts/diagnose_studio_support.py "$grupo" --outside-training --baseline-only
done
$py -B scripts/diagnose_studio_support.py novel --outside-training --instrument
python3 -B scripts/run_studio.py --check
```
