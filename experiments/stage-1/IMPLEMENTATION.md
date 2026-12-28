# Implementação da etapa 1

Escopo: `../../plan-phase1.md`. Os dez MP3s foram disponibilizados e decodificados
integralmente em 04/09/2026. As sete faixas de calibração passaram pela normalização;
os hashes dos dez originais permaneceram iguais. As três reservas não foram usadas
para calibração. Evidências e limites estão em [VALIDATION.md](VALIDATION.md).

Os seis ambientes CPU e os modelos locais estão instalados. O pipeline completo
de MIRROR e de Kendrick Lamar — i concluiu normalização, separação, transcrição,
alinhamento, melodia e leitura japonesa quando aplicável; testes de software e
sinais controlados também passaram.
Fala própria em português passou pelas seis etapas com transcrição automática e
texto conhecido, usando o áudio original; não equivale a validação de canto.
O modo `--technical` preserva revisões pendentes sem bloquear esses ensaios.
Não há referências revisadas, corpus completo, máquina Windows nem medições do
alvo de 8 GB disponíveis; a validação científica permanece incompleta.

Ordem de execução e verificação:

1. Inventário, contratos, diagnóstico e sinal sintético — testes com FFmpeg real,
   corrupção e nomes Unicode; hashes dos originais preservados.
2. Supervisão e pipeline CPU — processos sequenciais, cancelamento, cache validado,
   modelos locais, checagem prévia de imports/integridade e modo técnico;
   recuperação, cache e encerramento de descendentes com testes de regressão.
3. Corpus e comparação — referências revisadas, métricas independentes,
   congelamento e separação calibração/avaliação; testes de vazamento e métricas.
4. Interface local — captura AudioWorklet, YIN, relógio de áudio, latência e
   pontuação; testes com sinais conhecidos e build TypeScript.
5. Serviço mínimo e recursos — C++20/Drogon/SQLite, medição do conjunto e protocolo
   de ensaios nativos; build Linux e teste integrado do serviço passaram.
6. Relatório — evidências implementadas/testadas separadas das validações pendentes.

Interfaces sob teste: inventário/normalização, executor de etapas, validação e
comparação de referências, congelamento do corpus, detector de altura e pontuação.
O plano já autoriza esses testes; não é necessária nova aprovação intermediária.
