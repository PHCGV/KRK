# Acurácia das letras geradas no KRK

Verificação local em 06/12/2026. As contagens abaixo foram recalculadas sobre transcrições já gravadas. O ensaio usou os arquivos técnicos fora do corpus reservado.

## Canto em japonês

Comparei duas transcrições de **MIRROR**, da Ado, com a mesma letra candidata local de 59 linhas. Os registros das duas execuções identificam a mesma gravação por SHA-256. Conferi o tamanho e o SHA-256 dos arquivos de transcrição contra os registros das execuções. A letra carregada também conferiu com o hash registrado na calibração de linhas. A candidata veio do Genius e permanece com `authorized=false`. É uma referência textual externa ao reconhecimento, ainda sem revisão do que foi efetivamente cantado na gravação. [Proveniência da letra](ado-mirror-lyrics.md#local-experimental-run-2026-09-10)

| Execução | Segmentos transcritos | Caracteres na saída | Edições para 1.018 caracteres de referência | Taxa de erro por caractere |
| --- | ---: | ---: | ---: | ---: |
| MIRROR técnica | 32 | 482 | 758 | 74,46% |
| Calibração técnica | 39 | 494 | 766 | 75,25% |

Comparei a transcrição bruta de cada execução, juntando os segmentos na ordem original. As sequências normalizadas coincidiram com o campo de texto completo de cada arquivo. Usei a função de avaliação do KRK, que aplica normalização Unicode NFKC, ignora diferenças de maiúsculas, espaços e pontuação e compara letras e números por caractere no japonês. A taxa divide o menor número de inserções, exclusões e trocas pelo tamanho da referência. Grafias diferentes para a mesma pronúncia também podem contar como erro nesta comparação. [Avaliador do KRK](../../experiments/stage-1/krk_lab/evaluation.py#L13)

A calibração de sincronização que reutilizou a primeira transcrição ancorou **21 de 59 linhas (35,6%)**. As outras 38 ficaram sem tempo. Essa é a cobertura de âncoras automáticas. O erro de sincronização ainda depende de tempos anotados a partir da gravação. A previsão legada do catálogo armazena o próprio texto da letra candidata, por isso comparar esse campo com a candidata seria circular. [Calibração e roteiro de escuta](../transferencia-opendot/repasses/coordenador.md#comparação-dos-inícios-revisados)

## Limites por idioma

- **Português.** As duas transcrições do mesmo controle de fala sintetizada tiveram zero edições nas 19 palavras e 88 caracteres normalizados do roteiro. A acurácia em canto em português permanece sem medição. [Controle de fala](../../experiments/stage-1/VALIDATION.md#ensaios-técnicos-atuais)
- **Inglês.** Há uma transcrição técnica de canto disponível. Os dez rascunhos de referência local estão sem palavras anotadas e sem revisão. A acurácia em canto em inglês permanece sem medição. [Estado das referências](../../experiments/stage-1/VALIDATION.md#arquivos-reais)
- **Japonês.** As duas taxas descrevem uma única faixa e a sua divergência em relação à candidata local. Uma letra revisada de ouvido é necessária para distinguir palavras omitidas, variações cantadas e grafias alternativas. A precisão do furigana fica em aberto.

## Comparação após a recuperação seletiva

Reexecutei o worker do produto no vocal separado completo de MIRROR, usando o mesmo SHA-256 do áudio das duas transcrições históricas. Registrei a passagem padrão e a saída com recuperação na mesma execução para medir o efeito das novas tentativas. A mesma letra de 1.018 caracteres normalizados, salva do Genius para essa gravação, foi usada apenas na comparação posterior. O alinhamento acústico de letra conhecida exige autorização, e o manifesto dessa letra continua com `authorized=false`.

| Saída | Segmentos | Caracteres | Trocas | Omissões | Inserções | Erro por caractere | Linhas ancoradas |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Histórica MIRROR | 32 | 482 | 164 | 565 | 29 | 74,46% | 21/59 |
| Histórica de calibração | 39 | 494 | 202 | 544 | 20 | 75,25% | 21/59 |
| Atual, passagem padrão | 31 | 479 | 162 | 569 | 30 | 74,75% | 22/59 |
| Atual, com recuperação | 44 | 681 | 307 | 400 | 63 | 75,64% | 24/59 |

A recuperação acrescentou oito segmentos do Small e cinco do Turbo. No caminho de edição calculado, houve 169 omissões a menos, 145 trocas a mais e 33 inserções a mais. No total, a divergência aumentou em nove edições, ou 0,88 ponto percentual sobre a passagem padrão da mesma execução. A distribuição entre tipos de erro corresponde a um caminho de edição mínimo; caminhos empatados podem distribuir as edições de outro modo. As linhas foram recontadas para todas as saídas com o mesmo alinhador atual. A cobertura de 24/59 (40,7%) indica linhas a que o algoritmo atribuiu tempo. A exatidão desses tempos permanece sem medição independente.

A transcrição completa levou 111,7 s nesta máquina. A verificação usou dados temporários removidos ao final, sem alterar o catálogo pessoal ou publicar a faixa. A redução de lacunas veio acompanhada de piora na fidelidade ao texto salvo. O resultado indica que o filtro de aceitação das tentativas adicionais precisa de calibração com referência revisada por escuta.
