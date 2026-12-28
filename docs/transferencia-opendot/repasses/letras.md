# Repasse de Letras e japonês

## Status

Primeira etapa iniciada e concluída no escopo estático. Li as instruções de transferência, rastreei a entrada de letra até `prediction.json` e defini um teste sintético. Consultei as skills locais `research`, `tdd` e `diagnosing-bugs`. A memória nativa essencial com função, raiz, entrada, critérios e limites está efetivada e foi conferida na busca do OpenBot.

## Adendo de preferências permanentes

Leitura confirmada da [seção de preferências permanentes](../LEIA-PRIMEIRO.md#preferências-permanentes-do-usuário-a-preservar). Ela orienta duas revisões privadas antes da resposta, uma sobre intenção e resultado e outra sobre evidências e contradições. Também orienta relatar estados operacionais verificáveis, usar português e o fuso America/Bahia, e fechar com **Status** e **Melhorias/vulnerabilidades**.

Conferi a entrada nativa existente pela busca. O OpenBot aceitou a atualização da mesma entrada essencial para apontar para a seção, com consolidação ao concluir esta rodada.

## Três decisões vigentes

1. Preservar a superfície Unicode de cada linha recebida pelo alinhador. Manter texto-fonte, leitura e tempos em campos distintos. Na representação de linhas, espaços, pontuação e texto latino continuam visíveis e a leitura de dicionário é candidata à leitura cantada.
2. Em `krk.prediction/v2`, atribuir tempos de linha apenas quando há uma observação identificável e compatível com a ordem da letra. Linhas ausentes ou repetições sem âncora suficiente permanecem com início e fim nulos. Tokens sem observação própria não ganham tempos por rateio. A prévia depende de qualidade avaliada por dimensão.
3. Verificar separadamente autorização de uso, vínculo à gravação por SHA-256 e evidência técnica de sincronização. O vínculo exato permite ensaio técnico de uma referência Genius com `authorized=false`. O adaptador bloqueia a busca automática no Uta-Net e o produto prevê transcrição local como alternativa à referência conhecida.

## Diagnóstico e lacunas

- `align_observed()` normaliza uma chave para comparar com o reconhecimento automático, preserva a superfície recebida e projeta em `words` apenas as linhas ancoradas no caminho com letra conhecida. Sem letra conhecida, a implementação entrega segmentos observados em `words` e deixa `lyrics_lines` vazio. A rotina de montagem verifica os hashes das etapas e copia seus campos. O validador Python chamado por ela verifica tempos de `words` e dados melódicos, mas a leitura estática não mostra uma verificação equivalente de `lyrics_lines` para reconstrução dos tokens, coerência de estado/tempos ou vínculo a uma passagem de ASR.
- A preservação vale para a superfície recebida pelo alinhador. Na entrada, `load_lyrics()` usa `.strip()` no texto decodificado, o que pode apagar espaços na primeira e na última linha do arquivo. Já `source_lines()` omite linhas vazias ou só com espaços, mantendo os ordinais das demais. A garantia de preservação do arquivo inteiro ainda precisa de definição explícita.
- O produto chama `source_lines()` sem Sudachi. O estágio japonês usa Sudachi sobre unidades alinhadas e grava `reading[]` em separado. A projeção do furigana nos tokens preservados e a revisão da pronúncia cantada continuam pendentes, inclusive para nomes, ateji, coro e Vocaloid.
- MIRROR tem 20 de 59 linhas ancoradas (33,9%) no registro de 11/09/2026. A medição é estrutural. O aceite exige pelo menos 20 âncoras independentes, cobertura ≥90%, erro mediano ≤350 ms e P95 ≤750 ms. Destaque dentro da linha exige P95 ≤300 ms. A validação PT/EN/JA e Vocaloid exige referências independentes e revisão humana.

## Próximo teste leve

Usar um único caso sintético no limite entre `align_observed()` e a leitura de `prediction.json` produzido por `assemble()`. Reaproveitar os padrões de `test_sync_timeline.py` para as observações e de `test_quality.py` para preparar os artefatos em diretório temporário. Usar uma letra original curta com dakuten decomposto (`か\u3099`), acento latino decomposto (`cafe\u0301`), pontuação e espaços duplos. Incluir uma lacuna inicial, uma linha única observada e duas ocorrências idênticas disputando uma só observação no mesmo intervalo entre âncoras. Fixar no teste o texto e os tempos esperados e fornecer um ID explícito para a passagem sintética.

Após ler o JSON gravado, comparar `lyrics_text` e cada `surface` por pontos de código, conferir que os tokens recompõem as superfícies e verificar ordem e IDs distintos nas repetições. Exigir tempos exatos e referência à passagem sintética na linha observada. Exigir `start` e `end` nulos na lacuna e nas duas ocorrências sem resolução, sem correspondência em `words`. Conferir tokens sem tempos próprios e `synthetic_timing=false`. Com filtros sem revisão independente, a qualidade de texto e tempos deve permanecer `unverified`. Este teste começa na entrada textual do alinhador. O carregamento de arquivo, a pronúncia e a precisão musical ficam fora dele.

Próximo responsável é o KRK · Coordenador, para atribuir o teste no limite de publicação. Nesta rodada executei apenas leituras locais (`cat`, `sed`, `rg`, `ls` e `git status --short)) e conferi este repasse. O teste foi proposto. Nenhum código, corpus reservado, modelo, acesso ou publicação foi tocado.

## Fontes

- [Entrada da transferência](../LEIA-PRIMEIRO.md), [equipe](../EQUIPE.md), [ADR de proveniência](../../adr/0002-lyrics-provenance.md), [ADR de linhas observadas](../../adr/0003-timeline-v2.md) e [especificação de timeline](../../../.scratch/timeline-v2/spec.md).
- [OpenAPI](../../openapi.yaml), [processamento, seções 14–15 e 21](../../processamento-de-musicas.md), [estudo de proveniência de MIRROR](../../research/ado-mirror-lyrics.md), [validação da etapa 1](../../../experiments/stage-1/VALIDATION.md) e [critérios de produto](../../../README.md).
- [Adaptador de letras](../../../workers/lyrics.py), [carregamento](../../../experiments/stage-1/krk_lab/pipeline.py), [worker de alinhamento e leitura](../../../experiments/stage-1/krk_lab/worker.py), [timeline](../../../workers/timeline.py), [montagem](../../../workers/preparation.py), [validador](../../../experiments/stage-1/krk_lab/evaluation.py) e [prévia](../../../apps/web/src/preview-data.ts).
- [Testes de timeline](../../../workers/tests/test_timeline_v2.py), [teste do worker](../../../workers/tests/test_sync_timeline.py) e [testes de qualidade da publicação](../../../workers/tests/test_quality.py).

## Beta de letras — evidências locais em 05/12/2026

- **MIRROR no catálogo local.** Consulta somente leitura pelo SHA-256 exato da gravação encontrou uma faixa em estado `blocked` e sete previsões registradas, todas `krk.stage1/v1` e `inconclusive`. A previsão vigente está em `.local/data/attempts/e8fcacdf-959b-453a-8670-9a0de9529d3d/prediction.json`. O arquivo confere com o SHA-256 e o tamanho no catálogo, identifica a mesma faixa e marca texto, alinhamento e leitura como `unverified`. A busca nas tentativas locais e nas pastas técnicas consultadas tampouco localizou uma previsão `krk.prediction/v2`. O dado de 20/59 linhas segue como resultado histórico documentado. [Histórico da reavaliação](../../processamento-de-musicas.md#21-estado-real-de-mirror).
- **Proveniência.** Há manifesto local em `.local/data/lyrics/9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142.json`. Seu SHA-256 da gravação coincide com o do catálogo. O manifesto embutido na previsão v1 vigente coincide com o local, e o texto armazenado no artefato coincide com a leitura do arquivo pelo carregador. O provedor é Genius, com `authorized=false` e `candidate-mismatch` na previsão. O vínculo sustenta rastreabilidade técnica. A autorização para exibição da letra na beta continua pendente. [ADR de proveniência](../../adr/0002-lyrics-provenance.md).
- **Casos sintéticos disponíveis.** As letras originais de `test_timeline_v2.py` cobrem Unicode, espaços, pontuação, lacunas, repetições ambíguas e ausência de furigana em latim. `test_sync_timeline.py` alimenta o worker com observações simuladas. `test_quality.py` monta uma previsão sintética em diretório temporário e verifica os bloqueios por falta de evidência. As três baterias passaram em Python com `-B`, total de 20 testes. O diretório temporário da bateria de qualidade foi limpo pelo próprio teste. [Timeline](../../../workers/tests/test_timeline_v2.py), [worker](../../../workers/tests/test_sync_timeline.py), [qualidade](../../../workers/tests/test_quality.py).
- **Furigana e mínimo verificável.** A leitura de dicionário sai em `reading[]`, sem projeção nos tokens da linha v2. A prévia pode renderizar uma leitura incluída no token sem consultar `available.reading`. Isso foi constatado no código. Para a próxima atribuição, estender o caso sintético proposto acima com uma leitura esperada de kanji e um token latino sem leitura. Verificar a reconstrução Unicode, tempos apenas nas linhas ancoradas e furigana ausente quando a qualidade de leitura estiver `unverified`. Usar uma previsão simulada com qualidade de leitura aprovada para testar a exibição positiva. Esses testes verificam contrato e comportamento da interface. A precisão da leitura cantada continua dependente de revisão humana. [Geração de leitura](../../../experiments/stage-1/krk_lab/worker.py), [regras de qualidade](../../../apps/web/src/preview-data.ts), [renderização](../../../apps/web/src/Preview.tsx).

A conferência usou o catálogo local e testes existentes. A faixa permaneceu bloqueada. Não houve inferência, build, consulta ao corpus reservado, alteração do produto ou publicação.
