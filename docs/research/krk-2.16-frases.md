# KRK Studio 2.16 · Reconstrução por frase

23 de dezembro de 2026 · Prévia experimental de PC · [Versão anterior](krk-2.15-ensaio.md)

## Ensaio local

Abra a [prévia 2.16](http://127.0.0.1:8773) e escolha **Biblioteca → メーベル → Ensaiar**. Posicione em 02:10 e acompanhe até 02:20 com voz-guia. Repita sem guia. A tecla N marca problemas de notas durante o teste de canto. O perfil e os resultados são locais ao catálogo. Para reabrir a prévia preparada neste PC após encerrar o processo, use `python3 scripts/run_preview_216.py` na raiz. A porta 8771 continua reservada à 2.15. A biblioteca principal em 8770 conserva a 2.14 e a fila pausada.

Os mapas de メーベル e MIRROR reutilizam as pistas e eventos acústicos da 2.14, os textos e tempos da 2.15 e uma nova leitura RMVPE das vozes. Foram conferidos os intervalos de voz principal usando os registros da separação. A escolha de Keina Suda com 28 linhas foi preservada. A separação e o alinhamento completo de novas importações não foram reexecutados.

## Como o mapa é produzido

O perfil experimental usa `studio-2.16`. O trabalhador separa grupos em pausas, ataques medidos e evidência rejeitada. Uma fronteira de mora sozinha não cria ataque. No grupo, a trajetória semi-Markov considera a duração real entre medições, o desvio tonal, o apoio espectral de janelas Hann de 40, 80 e 160 ms e a estabilidade dos degraus. F0 sem alvo validado usa a altura nominal do evento, evitando promover um harmônico descartado.

O algoritmo evita criar subdivisões internas abaixo de 70 ms. Preserva ataques isolados e admite degraus rápidos estáveis. O limite de 120 ms serve para diagnóstico e revisão de saltos isolados. A barra pontuável contém MIDI inteiro, fontes em `source_ids`, contorno de análise e técnicas. Continuação curta sem ataque pode ter conector pontilhado. O intervalo vazio não pontua. As propostas em revisão ficam disponíveis nos detalhes técnicos.

O serviço vincula `solo-v5` ao mapa 2.16 e preserva a leitura dos placares anteriores. A base continua até 100 com até 5 pontos adicionais. A verificação HTTP inclui rejeição de versões trocadas e de técnicas ausentes, duplicadas ou fora do mapa.

## Evidência musical independente

O [arranjo sintetizado](https://www.youtube.com/watch?v=cJIDu-Idrp0) forneceu áudio. A faixa de imagem retornou HTTP 403 e o formato MP4 alternativo não estava disponível. O extrator usa o acompanhamento do cover como relógio, sem acessar as notas do KRK. Em 18 janelas, a transposição estimada foi zero e os deslocamentos foram 1,20 ou 1,24 s. Subtraíram-se 1,20 s do relógio do vídeo.

Para reproduzir com os arquivos locais, use o Python de .local/krk2 com a raiz do repositório como diretório atual.

```sh
OPENBLAS_NUM_THREADS=1 .local/krk2/bin/python scripts/guide_reference.py \
  .local/216/guide.wav \
  .local/data/attempts/7137c4e4-7c07-4835-947d-2239922645d9/instrumental.wav \
  .local/216/reference.json
```

O rastreamento das componentes 2, 4 e 6 da fundamental proposta encontrou 188 segmentos provisórios. O campo confidence mede ocupação temporal, sem garantia de identidade melódica. A polifonia pode destacar acompanhamento ou outra oitava. Os limites representam apenas os recortes com suporte. Nenhum segmento foi copiado para a geração das barras.

Na comparação exploratória um para um, com tolerância de 50 ms e 50 cents, o F1 de ataque e altura caiu de 5,71% para 5,44%. Incluindo término com tolerância de 50 ms ou 20% da duração, o F1 passou de 2,14% para 2,54%. Possíveis divisões passaram de 6 para 4, fusões de 3 para 4. Essa referência parcial não permite homologar o mapa. Ainda é necessária uma melodia monofônica ou anotação independente dos ataques e finais.

## Cinco lacunas originais

| Intervalo original em segundos | Resultado |
|---|---|
| 47,695–48,028 | 16 quadros concordantes. Restaurado 47,776–48,028. A guia também sustenta MIDI 63. Restam 81 ms sem cobrança. |
| 93,015–93,265 | Três quadros concordantes e mudança de frase. O arranjo sugere 60, sem confirmação sustentada no cover. |
| 101,035–101,300 | Nenhum quadro concordante. A proposta de 60 no arranjo diverge dos detectores vocais. |
| 138,075–139,137 | A rejeição por contexto atingiu três eventos. Com 41 quadros concordantes foram recuperados 138,336–138,448 e 138,544–139,088. A sequência reconstruída é 67, 66 e 63. Restam 261 ms iniciais, uma interrupção e a cauda. |
| 144,975–145,285 | Quatro quadros concordantes. Possível pausa entre frases, ainda sem confirmação. |

A recuperação exige região de voz principal, proximidade de unidade textual alinhada e concordância temporal e tonal entre SwiftF0 e RMVPE. O diagnóstico preserva os intervalos originais em `phrase_review`. A soma recuperada é 908 ms. Quatro intervalos ainda atingem o limiar de 250 ms. A lacuna de MIRROR em 109,08–109,42 permanece sem confirmação.

## Resultados e limites

| Indicador | 2.15 | 2.16 |
|---|---:|---:|
| Barras de メーベル | 372 | 363 |
| Abaixo de 120 ms | 64 | 32 |
| Barras de MIRROR | 458 | 439 |
| Abaixo de 120 ms | 124 | 71 |
| Acertos em 106.343 quadros comparáveis | 77.026 | 81.388 |
| Acertos nos 123 clipes fora do treino | 24.876 | 26.347 |
| Falsos alvos nos 374 clipes | 2.306 | 2.306 |
| Quadros fracos sem alvo | 710 | 710 |

O ensaio de 374 clipes mede a reconstrução dos mapas salvos com sinais locais. Não mede o efeito da recuperação por letra e dois detectores em todo o corpus. A precisão de 76,53% permanece abaixo da meta de 90%. A curva contínua da 2.14 atingia 105.063 acertos. O novo decodificador gerou 7.855 notas nos clipes, ante 6.794 da 2.15. A redução de fragmentos nas duas músicas não comprova generalização. A contagem de notas curtas inclui notas legítimas.

Na captura em 02:12, as propostas de 131,515 e 133,495 s foram para revisão, a queda em 134,620 foi absorvida e o conflito lilás saiu do palco. O alvo de 133,790 foi mantido pela estabilidade vocal. A retomada em 132,435 tem ataque de energia e a pausa não foi preenchida.

Em ambas as músicas, a voz sintética ideal e a oitava tiveram 100 em afinação e ritmo. Um semitom de erro teve afinação zero e o silêncio ficou sem medida. O replay da voz isolada de メーベル obteve 57,0 de afinação e 63,6 de ritmo, ante 57,1 e 63,5. O ganho no corpus ainda não corresponde a uma melhora perceptível demonstrada no canto. O ensaio de navegador percorreu os cinco intervalos e o trecho da imagem, usou microfone simulado e persistiu o resultado solo-v5 em cópia de teste. Durante buscas de áudio o transporte Drogon/Trantor registrou erros de escrita também observados na 2.15. O ensaio chegou ao fim. A causa desses registros e o canto físico continuam pendentes.

Verificação automatizada com 156 testes dos trabalhadores, 77 de scripts, 129 da interface, 26 do serviço e 1 de núcleo C++ aprovados. Um teste de serviço foi ignorado. Os relatórios, a captura e a referência ficam em .local/216. A promoção automática para a biblioteca principal permanece desativada.
