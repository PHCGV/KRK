# KRK — repasse para OpenBot / dr eggbot v2

Preparado em 05/12/2026, America/Bahia. Pedido: “Poderia transferir esse projeto e todo seu contexto, habilidades e etc para o Opendot aberto? Trabalhe com o dr eggbot v2 para fazer isso e criar um esquadrão de agentes capacitados para levar o projeto ao produto final”. O aplicativo local encontrado é OpenBot e contém exatamente o agente solicitado.

## Fonte oficial e preservação

- Projeto: `/home/city/ドキュメント/Proprio/krk`. Conservar este caminho como checkout oficial compartilhado. A transferência é de continuidade, contexto e equipe; os originais continuam neste local.
- Em 05/12/2026, `git log -1` confirma que `master` ainda não tem commits. `git status --short` mostra o conteúdo como não rastreado. Não limpar, reinicializar, trocar branch, presumir backup Git ou criar outro checkout vazio.
- A pasta ocupa aproximadamente 32 GB, incluindo modelos, ambientes, mídia e caches. Disponibilizar por referência local evita cópia desnecessária. Uma cópia independente integral não foi criada.
- Não exportar segredos, perfis de navegador, tokens, bancos pessoais ou áudio de referência de voz para serviços externos. Manter gravações, pesos, corpus reservado e ativos da receita em seus locais atuais.
- `AGENTS.md` contém as convenções locais de skills, tickets, domínio e vídeos. As preferências permanentes fornecidas pelo usuário neste chat estão registradas abaixo para serem preservadas no destino.

## Preferências permanentes do usuário a preservar

- Antes de cada resposta, realizar duas revisões internas distintas: intenção/resultado (pedido original, correções, objetivo operacional e autorização já concedida) e evidência/contradições (estado real, etapas essenciais, coerência e prova da conclusão). Manter o raciocínio interno privado.
- Conclusão exige estado operacional verificável. Distinguir configuração salva, implantação, serviço habilitado, execução iniciada e resultado confirmado. Usar estados claros: concluído e verificado, parcial, pausado/não operacional, bloqueado, configurado para execução futura ou não verificado.
- Para horários ou automações futuras, conferir fuso, ativação, próxima execução e dependências do fluxo completo. Uma alteração salva ou um teste isolado não comprova operação. Esta migração não solicita automação recorrente.
- Concluir o que já estiver autorizado; em bloqueios, executar partes independentes e solicitar apenas a ação indispensável. Não declarar o objetivo alcançado enquanto faltar etapa essencial.
- Toda resposta final termina com dois campos curtos: **Status:** resultado real, verificação e pendências (ou nenhuma ação executada); **Melhorias/vulnerabilidades:** achados relevantes, impacto e estado, distinguindo confirmado, suspeita a validar e melhoria opcional.
- Sem achados adicionais no escopo verificado, declarar “nenhuma melhoria ou vulnerabilidade adicional identificada no escopo verificado”. Se não houve avaliação de sistema, declarar “não avaliado” ou “não se aplica”. Não prometer ausência de vulnerabilidades ou auditoria não realizada.
- Preferências são contexto permanente, sem autorização para armazenar conversas completas ou segredos. Idioma de comunicação: português. Fuso fornecido: America/Bahia.

## Leitura inicial obrigatória da equipe

1. `AGENTS.md`, `README.md` e `Todo.md`: escopo integral e situação documentada.
2. `plan-phase1.md`, `.scratch/stage-2/spec.md` e `.scratch/timeline-v2/spec.md`: planos e autorizações posteriores. A etapa 2 foi autorizada com homologação externa pendente, embora a checklist original condicione avanço à etapa 1. Preservar essa distinção; não declarar a etapa 1 aprovada.
3. `docs/agents/issue-tracker.md`, `docs/agents/triage-labels.md`, `docs/agents/domain.md` e os três documentos em `docs/adr/`.
4. `docs/processamento-de-musicas.md` e `docs/openapi.yaml`: arquitetura, algoritmos e contratos.
5. `experiments/stage-1/VALIDATION.md`, `MIRROR-VOCAL-PITCH-EXPERIMENT.md`, `runs/mirror-melody-v1.md` quando disponível, e `docs/research/mir1k-separation-pitch-benchmark.md`: evidências e limites.
6. `EQUIPE.md`, `historico-e-fontes.json` e `inventario.json` nesta pasta: funções, fontes consultadas, caminhos e hashes.

Os caminhos acima são relativos ao projeto. Os arquivos permanecem a fonte oficial; este repasse orienta a leitura e não substitui suas especificações.

## Produto final esperado

Karaokê pessoal local, PC administrador e celulares na mesma LAN com QR/PIN, interface inicialmente portuguesa e músicas PT/EN/JA, incluindo furigana. Windows/Linux x86-64, alvo de 8 GB e CPU, músicas preparadas utilizáveis offline. Preparação antecipada e automática, sem edição manual obrigatória nem prazo rígido por faixa. Canto individual, afinação/ritmo com tolerância de oitava, perfis/histórico locais e gravação opcional. Retorno de voz começa desligado. Primeira versão disponibilizada reúne o escopo aprovado; etapas intermediárias são internas.

C++20/Drogon + SQLite para serviço/supervisão; apenas o serviço acessa o banco. React/TypeScript, Web Audio/AudioWorklet no PC; Python com ambientes separados para modelos. Preparação pesada sequencial, encerrada antes do canto. Nenhum requisito de conta online, IA remota ou servidor público. Importação por arquivo/YouTube e identificação Spotify/Apple com confirmação da gravação correspondente, preservando origem e autorização.

## Estado documentado e lacunas

- Existem catálogo/importação/deduplicação/fila persistente/prévia experimental, serviço C++, workers e frontend. Ainda não há instalador nem experiência completa de canto. Relatos de testes anteriores são históricos, não execução atual.
- Produto usa `krk.prediction/v2`: linhas Unicode preservadas e tempos somente para texto observado. CLI v1 do laboratório permanece compatível. `krk.melody/v1` publica eventos melódicos; saída não aprovada permanece oculta na prévia normal.
- MIRROR: 20/59 linhas observadas (33,9%). pYIN/TorchCrepe produziram 55 eventos, 60,56% de divergência/ambiguidade e apenas 6,86% dos frames elegíveis. Isso sustenta bloqueio, não precisão musical. Concordância dos detectores não é referência independente.
- O README/Todo dizem que modelo D não melhorou perceptivelmente segundo o proprietário; um comentário de ticket posterior ainda cita revisão pendente. Reconciliar com os arquivos de revisão antes de decidir; não promover o candidato por inferência documental.
- Etapa 1 continua em validação: qualidade de separação, texto, alinhamento, melodia, leitura japonesa/Vocaloid, microfone físico, latência, corpus e desempenho nativo Windows/Linux em 8 GB permanecem pendentes ou inconclusivos.
- Metas de timeline v2: >=20 âncoras independentes, cobertura >=90%, mediana <=350 ms/P95 <=750 ms; destaque interno só P95 <=300 ms. Melodia: mediana independente de oitava <=50 cents, erros de oitava <2%, P95 dos limites <=250 ms, cobertura >=80%. São critérios, não resultados obtidos.
- Letra externa vinculada ao hash exato não implica licença. Genius experimental conserva `authorized=false`; Uta-Net rejeita fetch automático. Modo `--technical` permite ensaios com revisão jurídica adiada, sem alterar autorização nem usar reservas científicas.

## Habilidades e memória

Todas as skills locais do projeto e seus recursos estão em `.agents/skills/`; `skills-lock.json` registra instalação/origem. Instalar pelo mecanismo oficial do OpenBot as pertinentes a cada função, com referências e scripts. Não copiar apenas `SKILL.md`. Se o OpenBot não conseguir instalar alguma, conservar acesso por caminho e registrar como referenciada, não instalada. Ferramentas de plugins do Codex não são transferidas só pela cópia das skills; verificar disponibilidade no destino.

Para vídeos no estilo aprovado, usar `video-recipes/video-explicativo/SKILL.md` e seus recursos completos. A receita preserva voz B, música/mixagem, legendas PT/JA e renderização em série com baixa prioridade, 1080×1920/30 fps. Referências pessoais de voz ficam locais. Esse vídeo é uma explicação editorial com áudio sintético e não comprova sincronização automática do produto. Japonês ainda carece de revisão nativa.

Gravar memória nativa curta em cada agente com sua função, projeto, este ponto de entrada, critérios de conclusão e limites. Detalhes ficam nos arquivos compartilhados, consultados por tarefa. Não armazenar conversas completas nem segredos como memória.

## Entrega solicitada ao dr eggbot v2

1. Ler seu próprio perfil e skills de Agent Designer; inspecionar agentes existentes e reutilizar qualquer KRK equivalente, evitando duplicatas. Preservar os demais projetos.
2. Criar e verificar os agentes persistentes de `EQUIPE.md` usando ferramentas oficiais (`create_agent`, `read_agent`, instalação de skills, memória e mensagens). Usar configuração herdada adequada, sem trocar provedor/modelo/conta do Eggbot ou ampliar permissões. Registrar a configuração real de cada perfil, sem presumir herança de reservas.
3. Disponibilizar este projeto a todos pelo caminho oficial e registrar a leitura de contexto. Criar seção KRK se houver suporte. Não habilitar rotinas recorrentes, Local scripts ou permissões adicionais sem necessidade explícita.
4. Cada especialista confirma papel, leitura, principais pendências e uma primeira tarefa delimitada, por repasse em `docs/transferencia-opendot/repasses/`. O coordenador controla um escritor por arquivo e recebe os resultados. Usar mensagens/tarefas nativas para continuidade; não pedir ao usuário que aprove novamente a criação já solicitada.
5. Coordenador inicia baseline e triagem das pendências musicais e de produto, executa verificações pertinentes aos recursos disponíveis e define o próximo incremento verificável rumo ao escopo integral. Homologação humana/física ausente é pendência explícita; trabalhos independentes podem continuar.
6. Salvar `RECIBO.md` nesta pasta com nomes/IDs, skills instaladas/referenciadas, memórias, leitura comprovada, tarefas efetivamente iniciadas, testes novos e limites. Distinguir mensagem enfileirada, agente executando e entrega concluída. Também responder ao encaminhamento para permitir conferência pelo Codex.

Conclusão desta transferência exige perfis existentes, habilidades acessíveis, contexto confirmado pelos destinatários e coordenador executando uma tarefa concreta. Produto final exige os aceites de `README.md`/`Todo.md`; sua conclusão não será presumida pela criação da equipe.
