# Studio 2.3 • Quando cobrar afinação

22 de dezembro de 2026 · [Guia do Studio](../krk-studio.md) · [Resultado anterior](krk-2.2-revisao-acustica.md)

## Decisão sobre MIRROR

De **1:49,080 a 1:49,420** há energia sonora. A análise não encontrou uma altura que se sustente. O Studio mantém os 340 ms sem alvo, deixa o trecho disponível para escuta e o identifica como **sem altura estável**. Essa decisão diz o que o placar pode cobrar. Não estabelece se a cantora respirou, articulou um som sem altura ou se parte do canto se perdeu na separação.

| Medida na mesma gravação | 2.2 | 2.3 |
| --- | ---: | ---: |
| Tempo classificado como voz principal provável | 99,730 s | 99,730 s |
| Tempo com avaliação de afinação | 91,479 s | 84,818 s |
| Cobertura sobre a mesma duração | 91,73% | 85,05% |
| Barras elegíveis | 462 | 464 |
| Intervalos contínuos sem alvo ≥ 250 ms | 1 | 1 |
| Desses, classificados sem altura estável | sem classificação separada | 1 |
| Desses, ainda em investigação | 1 | 0 |
| Fragmentos descartados na revisão anterior | 5 | 5 |

A duração pontuável caiu **6,661 s em 115 cortes**. Duas barras foram divididas em torno de interrupções. Isso explica o aumento da contagem de barras com diminuição de tempo. A faixa não ganhou uma nota artificial no intervalo de 340 ms. Os nove trechos que haviam recuperado 465 ms na versão anterior conservaram esse tempo. A cobertura é uma medida de duração. Aderência à melodia exige referência independente.

### Por que a última lacuna mudou de classificação

A separação atribuiu o papel de voz principal a uma frase inteira, de aproximadamente 108,276 a 111,275 s. Esse rótulo inclui intervalos que não têm som periódico. Na lacuna, parte da pista acompanha o instrumental e outra parte concentra energia no vocal sem repetição estável. A medição de periodicidade em 34 janelas teve pico de 0,482. SwiftF0 não apontou frequência válida na voz principal nem no conjunto vocal. Nenhuma medição do RMVPE alcançou saliência de 0,20. O percentil 90 da atividade de fala estimada pelo Silero foi 0,052.

A regra exige uma lacuna integralmente examinada e classificada como aperiódica, com energia suficiente em pelo menos 80% das janelas e pico abaixo de 0,60. Exige também observações nas duas pistas de voz, ausência de frequência válida no SwiftF0, baixa saliência no RMVPE e percentil 90 de atividade de fala abaixo de 0,20. Se faltar uma pista, houver divergência ou não houver sinal para medir, a lacuna fica em investigação. O indicador bruto `lead_gaps` continua igual a um e participa da decisão de publicação.

### Por que havia alvos falsos

- Os detectores de altura podiam concordar sobre um instrumento. No [novo filtro](../../workers/voicing.py), o Silero VAD do faster-whisper mede atividade de fala na voz isolada. O sistema combina essa evidência com a estabilidade de RMVPE e SwiftF0 em janelas de 100 ms. Um alvo automático exige evidência vocal a até 1,5 s de seu centro. Uma vogal sustentada pode produzir pouca atividade de fala. Para esse caso, há uma verificação adicional do contraste entre voz e acompanhamento. Uma pista instrumental zerada não serve de confirmação.
- Uma barra do GAME podia começar com canto forte e atravessar uma interrupção. Nos primeiros 28 clipes, 895 dos 908 falsos alvos nas pistas vocais vieram dessas barras. O filtro examina o apoio local dos dois detectores e a repetição da onda. Procura pelo menos três medições fracas seguidas para cortar uma cauda e cinco para separar trechos internos. Mantém margem para a transição e confere o ataque da nota seguinte antes de remover a borda.
- Alterar o relógio global não corrigiu a concentração de erros nas caudas. Os tempos originais foram preservados. Também testei uma variante que retirava mais 10 ms de cada borda. Em 28 clipes ela retirou 53 falsos alvos adicionais, mas perdeu nove acertos dentro de meio semitom. A versão publicada preserva a margem.
- A [integração](../../workers/studio.py) ocorre depois da recuperação acústica. O diagnóstico de cada recuperação é ajustado ao tempo que sobreviveu ao filtro. Partituras importadas preservam o fluxo anterior. A classificação não depende do nome da música, do idioma, de um hash de MIRROR ou de uma posição fixa.

## Medição contra as anotações de MIR-1K

O [avaliador](../../scripts/evaluate_studio.py) aplica as duas versões às mesmas propostas e observa o alvo do placar a cada 20 ms. Cada falso alvo é **um quadro com referência sem canto que recebeu uma altura pontuável**. Uma barra longa pode gerar muitos quadros. O teste do instrumental força o canal inteiro a entrar como voz provável, inclusive quando não há canto. A pista vocal isolada também é testada sem o auxílio de um instrumental real. O teste não mede a cadeia completa de separação.

| Conjunto | Clipes | Voz anotada | Acertos ±50 cents | Falsos na pista vocal | Falsos no instrumental |
| --- | ---: | ---: | ---: | ---: | ---: |
| Calibração | 14 | 3.704 | 3.392 → 3.393 | 485 → 197 | 170 → 0 |
| Outras músicas | 14 | 3.203 | 2.983 → 2.982 | 423 → 188 | 456 → 0 |
| Terceiro grupo | 14 | 3.592 | 3.370 → 3.372 | 388 → 165 | 174 → 0 |
| **Comparação original** | **42** | **10.499** | **9.745 → 9.747** | **1.296 → 550** | **800 → 0** |
| Quarto grupo | 14 | 3.976 | 3.736 → 3.740 | 555 → 201 | 754 → 0 |
| Quinto grupo | 13 | 3.389 | 3.169 → 3.171 | 439 → 174 | 398 → 0 |
| **Total** | **69** | **17.864** | **16.650 → 16.658** | **2.290 → 925** | **1.952 → 0** |

Em 28.601 quadros por canal, o controle instrumental caiu de 1.952 falsos alvos para zero. Na pista vocal os falsos alvos caíram 59,6%. Há um custo de cobertura. Entre os 17.864 quadros cantados, os que receberam algum alvo passaram de 17.676 para 17.587, uma queda líquida de 89. Os acertos da curva usada pelo placar passaram de 93,20% para 93,25%. Se for considerada somente a altura nominal da barra, os acertos caíram de 13.491 para 13.484. Essas diferenças pequenas não comprovam uma melhora geral de precisão melódica.

Os grupos adicionais usam músicas diferentes dos mesmos cantores. O quarto grupo expôs uma passagem instrumental que ainda passava pelo detector de fala. O quinto foi processado depois de fixar as regras e contém 13 clipes porque somente 13 vozes tinham uma quarta música adicional elegível. As cinco vozes reservadas para homologação ficaram fora desta avaliação.

Nos 42 clipes originais, os falsos alvos da pista vocal diminuíram em todos os clipes. Dos 550 que restaram, 327 estão a 20 ms de um quadro cantado, 163 a 40 ou 60 ms e 60 mais longe. Em 158, os dois detectores ainda apontam alturas próximas. As anotações foram mantidas como critério externo mesmo nesses casos. O filtro ganhou 16 acertos e perdeu 14 em outros instantes. Houve mais acertos em 11 gravações, empate em 24 e menos em sete. As observações são correlacionadas no tempo e não sustentam uma garantia universal de precisão.

## Conferência com outras gravações

Usei os mesmos recortes de 45 a 69 s e as mesmas separações de KARA2 e Demucs do teste 2.2. A etapa melódica foi executada novamente fora da biblioteca. Os números abaixo não representam as músicas inteiras.

- **DARMA GRAND PRIX** manteve 71 barras elegíveis e nenhuma lacuna longa. Foram retirados 681 ms do placar.
- **Alright** passou de 125 a 126 barras elegíveis e perdeu 1,225 s de alvos. As lacunas de pelo menos 250 ms passaram de duas para três. Uma cauda terminou 21 ms antes, ampliando um intervalo de 244 para 265 ms. Perto de 0,85 s do recorte, SwiftF0 perdeu a altura, a saliência do RMVPE caiu para 0,16 e a correlação da pista com o instrumental chegou a 0,89. Mais adiante, as frequências candidatas divergem. O sistema conserva a passagem em investigação. Nenhuma dessas duas gravações tem anotação independente de afinação no projeto.

## Verificação da entrega

O catálogo local publicou a previsão do Studio 2.3 com SHA-256 iniciado por `30d43c7b957a`. A faixa, a duração, o relógio da gravação, as 59 linhas e a temporização dos tokens foram comparados com a versão 2.2. Três linhas continuam parcialmente alinhadas. O instrumental 08 manteve o prefixo `c070d77b39c4`. Todos os arquivos registrados foram verificados contra os respectivos hashes e o SQLite retornou `ok` na verificação de integridade.

Os 105 testes dos processadores, 62 de scripts, 25 do serviço, um do núcleo C++ e 118 da interface passaram. A compilação do serviço e da interface também passou. Os [testes do filtro](../../workers/tests/test_voicing.py) cobrem um instrumento com frequência consistente, a retomada de outra nota, o recorte de pausas internas, a proteção de partituras importadas, o contraste de uma vogal fraca, a ausência de uma das pistas e a atualização do diagnóstico depois de uma exclusão.

No Chromium, com microfone simulado e perfil de convidado, foram conferidos os 15 atalhos de revisão anteriores e os 115 cortes em uma seção separada. O primeiro atalho de cada seção foi acionado. A reprodução começou com um segundo de antecedência e o ensaio alcançou o placar final. A rota opcional da demonstração antiga retornou 404. O teste usou a música da biblioteca. A precisão com uma pessoa cantando ao microfone físico continua sem medição.

O [verificador de afinação](../../scripts/verify_studio_targets.ts) executa o mesmo avaliador do palco em posições inteiras de milissegundo, com uma entrada sintética. Na publicação real foram 9.169 verificações, das quais 465 com alvo e 8.704 sem alvo. Intervalos presentes em mais de um diagnóstico são verificados mais de uma vez. A contagem não representa duração. Uma cópia de teste com uma nota prolongada artificialmente sobre a lacuna falhou logo em 109,080 s. A publicação real permaneceu intacta.

### Como reproduzir

Com os ambientes e os modelos descritos no [guia](../krk-studio.md), execute a partir da raiz do projeto. O arquivo final é específico deste PC e pode ser substituído pelo de outra gravação preparada no Studio 2.3.

```bash
.local/krk2/bin/python scripts/evaluate_studio.py
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 3
.local/krk2/bin/python scripts/evaluate_studio.py --song-rank 4

apps/web/node_modules/.bin/esbuild scripts/verify_studio_targets.ts \
  --bundle --platform=node --outfile=.local/verify-studio-targets.cjs
node .local/verify-studio-targets.cjs \
  .local/data/attempts/cc405515-4992-48a8-b2b7-7551a410c043/prediction.json
```

Compare as colunas `acoustic` e `voicing`. O campo `contour` mede o alvo local de afinação. O campo `correct` usa a altura nominal da barra inteira. O campo `both` conta quadros cantados com qualquer alvo, inclusive uma altura incorreta. A melhora de uma dessas medidas não implica melhora das demais.

**Limite de uso.** O modo Ensaio mantém o placar provisório. O reconhecimento de fala pode subestimar vogais sustentadas, vozes processadas e vozes frágeis. Um instrumento sobreposto ao canto ainda pode passar dentro de uma janela com evidência vocal. A avaliação de 69 clipes não certifica músicas ou intérpretes inéditos. O diagnóstico continua disponível para escuta, e os filtros de aprovação permanecem ativos.
