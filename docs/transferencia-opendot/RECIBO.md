# KRK no OpenBot

05/12/2026, America/Bahia. Os sete perfis persistentes foram criados, conferidos individualmente com `read_agent` e agrupados na seção **KRK**. A consulta inicial não encontrou perfis equivalentes. Cada integrante abriu os documentos da sua função no projeto original, registrou decisões e lacunas no próprio repasse e fez a primeira tarefa. O coordenador executou a verificação inicial e o primeiro cenário de recuperação após interrupção (CA-07).

## Equipe e evidências

| Perfil | ID | Trabalho entregue e prova de leitura |
| --- | --- | --- |
| KRK · Coordenador | `agent-d7df7936-2a36-4665-8fcd-51cf1596b6fa` | Verificação inicial, recuperação após interrupção e triagem dos repasses. [Coordenador](repasses/coordenador.md) |
| KRK · Áudio e melodia | `agent-74a6e8ed-caea-43a3-b6f8-4df143457083` | Diagnóstico de MIRROR, protocolo de anotação independente e 17 testes de software. [Áudio](repasses/audio.md) |
| KRK · Letras e japonês | `agent-00dd8b03-d68a-471c-a9ec-77db65a85aa2` | Leitura do fluxo até `prediction.json` e caso de teste proposto para Unicode e lacunas. [Letras](repasses/letras.md) |
| KRK · Serviço e persistência | `agent-3a0add0a-b293-457c-b0da-053b76875c8f` | Mapa do fluxo HTTP e teste de retomada com cache adulterado. [Serviço](repasses/servico.md) |
| KRK · Interface e canto | `agent-0162f4ce-1556-425d-bbe3-7b74edf22a35` | Mapa de importação até a prévia, lacunas de canto/LAN e 28 testes. [Interface](repasses/interface.md) |
| KRK · Qualidade e distribuição | `agent-9bb2e0c2-e949-4ea6-b1cb-f08debdebd77` | Inventário dos ambientes e testes, matriz de aceitação e proposta de medição independente. [Qualidade](repasses/qualidade.md) |
| KRK · Documentação e mídia | `agent-52ba62fc-90c4-4610-9aa5-5f5c6be2e8a5` | Índice de fontes, receita, pendências de revisão japonesa e primeiro teste do guia proposto. [Documentação](repasses/documentacao.md) |

## Configuração conferida

Os sete perfis usam Codex `gpt-6.2-sol`, esforço médio, conta de provedor `a92ea24c018abcfa9`; o identificador não é credencial. Todos herdaram acesso e permissões `full`, Computer Use e notificações habilitados, perfil de navegador compartilhado, e servidores Hugging Face e Computer Use. As listas de rotinas e skills instaladas estavam vazias e não havia modelo reserva ou retorno pós-limite configurado. Não foram concedidas pastas ou permissões adicionais. A equipe trabalha sob demanda.

A raiz de trabalho é `/home/city/ドキュメント/Proprio/krk`. O Git está em `master`, ainda sem commits. Projeto e originais continuam acessíveis pelo caminho local. A transferência usa o checkout e o contexto sintetizado no [ponto de entrada](LEIA-PRIMEIRO.md) e no [histórico de fontes](historico-e-fontes.json). Nenhuma cópia integral independente ou exportação de histórico, segredos, corpus reservado ou referências de voz foi feita. O Acclivitas ficou fora das alterações.

## Skills e preferências

**Instaladas nos perfis:** nenhuma. **Referenciadas:** os diretórios originais de skills e recursos. O instalador oficial aceita revisões já registradas na biblioteca local. A consulta à biblioteca não encontrou as revisões exatas do KRK. O acesso por referência mantém os recursos completos no checkout e permite consultar outras skills do projeto conforme a tarefa. O pstack do Eggbot faz parte da configuração do Eggbot. [Inventário](inventario.json), [Matriz de papéis](EQUIPE.md)

- **Coordenador:** `codebase-design`, `code-review`, `diagnosing-bugs`, `research`, `writing-for-agents`.
- **Áudio:** `diagnosing-bugs`, `research`, `tdd`, `prototype`.
- **Letras:** `research`, `tdd`, `diagnosing-bugs`.
- **Serviço:** `codebase-design`, `code-review`, `tdd`, `diagnosing-bugs`.
- **Interface:** `prototype`, `codebase-design`, `tdd`, `diagnosing-bugs`.
- **Qualidade:** `code-review`, `research`, `diagnosing-bugs`, `wizard`.
- **Documentação:** `writing-for-agents`, `research` e a receita completa em `video-recipes/video-explicativo/`, por referência local.

Cada perfil aponta de forma permanente para `LEIA-PRIMEIRO.md`. Os sete repasses confirmaram a leitura do adendo: revisões privadas de intenção/resultado e evidências/contradições, verificação do estado, português, fuso America/Bahia e fechamento com Status e Melhorias/vulnerabilidades. Cada um dos sete agentes confirmou pela busca nativa que sua entrada essencial foi gravada. Os repasses registram essa confirmação e a referência permanente para função, raiz, critérios e limites. [Preferências permanentes](LEIA-PRIMEIRO.md#preferências-permanentes-do-usuário-a-preservar)

## Verificações novas

| Execução | Resultado observado e limite |
| --- | --- |
| Coordenador e Eggbot: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s workers/tests -p test_sync_timeline.py -v` | 3/3 testes de alinhamento com entradas simuladas passaram nas duas execuções. [Coordenador](repasses/coordenador.md) |
| Coordenador: `PYTHONDONTWRITEBYTECODE=1 python3 apps/service/tests/test_lifecycle.py ServiceLifecycleTests.test_service_sigkill_reaps_tree_and_restart_resumes_unfinished_stage -v` | 1/1 passou em 1,787 s. O serviço encerrou os processos da tentativa de teste, retomou a separação simulada e preservou o WAV e a normalização válidos. Em Linux, com binário existente, FFmpeg e catálogo temporário. A equivalência do binário ao fonte atual não foi comprovada por reconstrução. [Coordenador](repasses/coordenador.md) |
| Serviço: `python3 -B -m unittest apps.service.tests.test_lifecycle.ServiceLifecycleTests.test_restart_revalidates_completed_upstream_cache_before_resuming -v` | 1/1 passou em 3,602 s. A normalização com um byte adulterado foi refeita; o original ficou intacto. [Serviço](repasses/servico.md) |
| Áudio: `python3 -m unittest discover -s tests -p test_melody_events.py -v` e `test_evaluation.py` no laboratório | 7/7 e 10/10 com dados de teste. Diagnóstico de MIRROR por leitura de artefatos históricos. [Áudio](repasses/audio.md) |
| Interface: `npm test -- src/preview.test.ts` em `apps/web` e `npm test -- src/audio.test.ts` em `experiments/stage-1/web` | 6/6 de prévia e 22/22 com áudio sintético. Vitest atualizou caches locais `.vite`. [Interface](repasses/interface.md) |
| Eggbot: conferência local de tamanho e SHA-256 do inventário, e existência de entradas de skills | 290/290 arquivos compatíveis e 38/38 entradas acessíveis após atualizar tamanho e hash de `LEIA-PRIMEIRO.md` pelo adendo. Escritas próprias no projeto: este recibo e a entrada correspondente no inventário. [Inventário](inventario.json) |

As verificações novas cobrem software e dados controlados. As inferências reais registradas antes da migração seguem como evidência histórica. A qualidade musical e a homologação humana/física seguem em aberto. Também faltam confirmação de Windows nativo, hardware de 8 GB, microfone, LAN real e instaladores. [Escopo e aceites](../../README.md), [Matriz de verificação](repasses/qualidade.md)

**Próximo responsável** — KRK · Coordenador, com Serviço e Qualidade. Executar o teste de cancelamento explícito e conferir encerramento dos processos e ausência de saída parcial. Verificar Windows e examinar a janela entre promoção de arquivos e a transação SQLite antes de concluir CA-07. Manter um escritor por arquivo e builds e inferências em série. [Próximo incremento](repasses/coordenador.md)

**Status** — Transferência operacional concluída e verificada. Sete perfis, sete confirmações de leitura e memória e primeira rodada executada. O produto segue em desenvolvimento.

**Melhorias/vulnerabilidades** — Permanecem pendentes as referências independentes de MIRROR, a confirmação de cancelamento e de recuperação no Windows, o controle de exibição do furigana e as rotas de referências descritas no OpenAPI. O checkout segue sem histórico Git. [Triagem](repasses/coordenador.md), [Interface](repasses/interface.md), [Serviço](repasses/servico.md)
