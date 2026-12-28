# ADR 0003 — Linhas observadas e referência da voz principal

Status: aceito em 11/09/2026 pelo plano de correção.

O produto passa a emitir `krk.prediction/v2`. Texto-fonte, leitura, tempos de
linhas e eventos musicais são distintos. O ASR sugere âncoras por correspondência;
texto não observado permanece sem tempo. Rateio proporcional e pontuação
isolada do modelo não provam alinhamento. Leituras latinas e pontuação não
recebem furigana nem tempos inventados. A interface oculta dimensões sem
validação e não usa frames de F0 como barras de notas.

Referências opcionais são dados de entrada confirmados pelo usuário, com hash,
origem e vínculo explícito à gravação. Não são referências independentes de
avaliação: medir uma saída contra sua própria entrada não comprova precisão.
Vídeos de outra gravação são apenas comparativos. Esta decisão estende a ADR
0002 no produto; o isolamento das referências de avaliação da ADR 0001 permanece
no laboratório. Autorizações e revisões existentes não são alteradas.

Cada etapa tem assinatura de configuração, código e entradas. Trocar letra ou
referência invalida dependentes, preservando originais/stems e publicações
anteriores utilizáveis. Remoção de referência é lógica; artefatos históricos
continuam recuperáveis para auditoria.

As metas de precisão do plano são critérios de aceitação; parâmetros iniciais
de confiança são experimentais até haver calibração independente. Concordância
entre pYIN e CREPE limita candidatos, mas não identifica sozinha voz principal
nem demonstra exatidão musical.
