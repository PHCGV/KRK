# Três soluções para a transcrição de letras no KRK

Verificação local em 06/12/2026. As duas transcrições históricas de MIRROR divergiram da letra candidata em 74,46% e 75,25% por caractere. Nesta rodada comparei os experimentos armazenados e executei novamente o alinhamento textual com as saídas existentes. [Medição da divergência](acuracia-letras-geradas.md)

## 1. Reprocessar apenas janelas vocais omitidas

No recorte inicial de 30 s, o mesmo áudio vocal e o mesmo `small` passaram de 0 para 7 segmentos e 93 caracteres normalizados ao desativar a regra de silêncio. Seis segmentos vieram com baixa confiança. O código de decodificação usa essa regra mesmo com o detector de atividade vocal separado desativado. Há evidência de que a regra suprimiu a saída; a presença de palavras corretas continua sem revisão. [Worker](../../experiments/stage-1/krk_lab/worker.py#L64), [Decodificação do Faster-Whisper](https://github.com/SYSTRAN/faster-whisper/blob/v1.2.0/faster_whisper/transcribe.py)

Proposta: manter a passagem padrão e repetir apenas janelas sem texto onde haja sinal vocal no áudio separado. Usar pequenas margens nas bordas, restaurar o relógio da gravação e resolver sobreposições antes de aceitar os trechos. O caminho sem letra conhecida hoje concatena os segmentos de todas as passagens. A deduplicação temporal é necessária antes de usá-lo como saída de recuperação. Medir as omissões recuperadas e o texto indevido em trechos instrumentais. [Entrada do alinhador](../../experiments/stage-1/krk_lab/worker.py#L169)

No alinhador atual, os dois passes completos existentes ancoraram 20 e 21 linhas separadamente, e 24 de 59 em conjunto. Acrescentar a saída do teste sem descarte por silêncio conservou 24. Essa reexecução mede só âncoras que o algoritmo atribuiu. Os dois passes completos identificam o mesmo áudio de entrada, mas registram versões distintas do código. O teste de silêncio é a comparação que isolou a mudança de configuração.

## 2. Usar um modelo maior como segunda tentativa

Colocar `large-v3-turbo` como primeiro candidato para recuperar as janelas em que o `small` continuar fraco. Comparar em série com `small` e `large-v3` nos mesmos recortes do vocal separado e da gravação original, com texto revisado usado apenas para avaliação. O comparador local já executa as seis combinações e valida a identidade e os limites do recorte de referência. [Comparador do KRK](../../scripts/compare_models.py), [Modelos Whisper](https://github.com/openai/whisper#available-models-and-languages)

No vocal de 25 a 55 s, os três modelos produziram nove segmentos cada. Os tempos foram 13,1 s, 20,6 s e 38,8 s, e os picos de memória do processo foram 1,18 GiB, 2,00 GiB e 3,70 GiB, respectivamente, em CPU com quantização inteira de 8 bits. No original de 0 a 30 s, `large-v3` chegou a 5,71 GiB no processo. Os recortes ainda carecem de texto revisado, portanto os números sustentam uma ordem de teste por custo, e a precisão relativa permanece em aberto. O limite de 8 GB precisa ser medido com o sistema completo.

## 3. Alinhar uma letra conhecida diretamente ao áudio

Quando existir letra autorizada para a gravação exata, usar o texto como entrada do alinhamento acústico. O reconhecimento livre pode localizar pontos de partida. O alinhador procura evidência no áudio para cada ocorrência da linha, preserva a ordem e pode saltar linhas ausentes ou ambíguas. O texto exibido conserva a grafia original. Os campos de tempo e leitura têm validação própria. [Pesquisa de alinhamento de letras em áudio polifônico](https://arxiv.org/abs/2102.09202), [Alinhamento multilíngue](https://docs.pytorch.org/audio/stable/tutorials/forced_alignment_for_multilingual_data_tutorial.html)

O alinhador japonês local é um Wav2Vec2 CTC. Na sondagem do vocabulário, 510 dos 597 caracteres latinos normalizados da candidata de MIRROR ficaram sem correspondência direta, mesmo aceitando maiúsculas ASCII. Isso mede compatibilidade de entrada e indica a necessidade de tratar trechos em inglês dentro de músicas japonesas. Um protótipo deve comparar alinhamento multilíngue com escolha de modelo por trecho. Precisa rejeitar uma letra incompatível, deixar repetições ambíguas sem tempo e preservar a associação à gravação. [Seleção por idioma no worker](../../experiments/stage-1/krk_lab/worker.py#L250)

## Ordem recomendada para validação

Usar as soluções 1 e 2 como tentativas seletivas do fluxo local sem letra disponível. Priorizar a solução 3 para entregar qualidade de karaokê quando houver texto autorizado da gravação. O primeiro ensaio deve congelar referências de trechos com voz, sobreposição e instrumental. Medir taxa de erro por caractere em japonês, taxa de erro por palavra em português e inglês, omissões, inserções em trechos instrumentais, custo e memória. O texto de validação precisa vir de escuta independente. A comparação contra a candidata atual continua diagnóstica.

Para sincronização de MIRROR, usar o aceite existente de pelo menos 20 inícios revisados, cobertura de pelo menos 90%, erro mediano de até 350 ms e P95 de até 750 ms. Os limiares são próprios da sincronização. O projeto ainda não tem um limiar homologado para o erro de transcrição de canto. [Especificação](../../.scratch/timeline-v2/spec.md), [Roteiro de escuta](../transferencia-opendot/ROTEIRO-ESCUTA-MIRROR.md)

## Implementação e resultado desta rodada

O worker do catálogo usa recuperação localizada no vocal separado, Small com o filtro de silêncio desativado nas lacunas e Turbo local para as lacunas restantes ou observações fracas. Segmentos fortes existentes são preservados. O alinhamento de letra conhecida aceita evidência acústica adicional em lacunas curtas e isoladas, com modelos por idioma e exigência de ordem temporal para trechos mistos. Esse caminho requer manifesto autorizado para o hash exato. O catálogo distingue a revisão de preparação para que um novo reprocessamento não reutilize o cache da versão anterior. [Transcrição](../../experiments/stage-1/krk_lab/worker.py#L82), [Alinhamento acústico](../../experiments/stage-1/krk_lab/acoustic_lyrics.py#L29), [Adaptador do produto](../../workers/preparation.py#L45)

**Ensaio com modelos locais.** No vocal já arquivado dos primeiros 30 s de MIRROR, o Small recuperou quatro segmentos em duas janelas e o Turbo acrescentou um em uma janela restante. O ensaio não mede quantas palavras estão certas. No controle de fala em inglês, o Wav2Vec2 alinhou o texto correto a 0–1,128 s, com escore interno médio de 0,9092, e recusou o texto incompatível. A combinação japonês e inglês foi exercitada com evidência simulada. O ensaio com WAV sintético foi isolado e seus temporários foram removidos. Não houve mudança no catálogo pessoal ou no estado de aprovação de MIRROR. Ainda falta o ensaio cantado com letra autorizada e revisada, além da medição no hardware-alvo.

**Regressões.** Passaram os 65 testes dos workers, os 21 testes HTTP e de ciclo de vida, os 99 testes da interface e a verificação de tipos TypeScript. No laboratório, 79 testes passaram e 3 foram pulados. A compilação serial do serviço e a verificação do contrato OpenAPI passaram.
