# ADR 0001 — Separar ensaio técnico de aprovação final

Status: aceito para o laboratório da etapa 1.
Data: 04/09/2026.

## Contexto

O usuário solicitou desenvolver a parte técnica e adiar a questão jurídica.
Os arquivos locais estão disponíveis, mas a revisão do corpus e os critérios de
qualidade também não estão completos. O bloqueio único anterior impedia testar
adaptadores e dependências sem declarar revisões que ainda não aconteceram.

## Decisão

Adicionar `--technical`, explicitamente limitado às faixas de calibração. A
preparação preserva os dados de origem e revisão, registra avisos e aceita um
idioma candidato ou um idioma informado na linha de comando. Letras continuam
restritas a manifestos somente de texto, sem anotações de avaliação.

`technical_status: completed` significa que as seis etapas terminaram e seus
artefatos passaram pelas verificações de estrutura e integridade. A decisão final
permanece `inconclusive`. Um relatório distingue esses ensaios das execuções finais.

Não alterar implicitamente `authorized`, `reviewed`, filtros ou faixas reservadas.
O modo final continua exigindo as revisões e o congelamento previstos no plano.

## Consequências

O desenvolvimento e os testes locais podem avançar com a pendência registrada.
Não se infere legalidade nem precisão musical de uma execução bem-sucedida.
Hashes, isolamento de processos, proteção dos originais e separação entre
calibração/avaliação continuam obrigatórios. Ensaios técnicos não liberam a etapa 2.

Alternativas descartadas: marcar autorizações/referências fictícias; remover todos
os filtros; usar reservas para desenvolvimento. Nenhuma seria necessária para
atender ao pedido de implementação técnica.
