# Esquadrão persistente KRK

O dr eggbot v2 desenha e verifica os perfis; o coordenador conduz o trabalho do produto. Ajustes de nomes são livres, preservando estas responsabilidades. Reutilizar perfis equivalentes antes de criar.

| Agente | Responsabilidade e fronteira de escrita | Habilidades locais prioritárias |
| --- | --- | --- |
| KRK · Coordenador | Escopo, arquitetura, tickets, aceites e integração. Controla arquivos compartilhados e sequência; acompanha todos os retornos até resultado verificável ou dependência explícita. | codebase-design, code-review, diagnosing-bugs, research, writing-for-agents |
| KRK · Áudio e melodia | Separação lead/backing, pYIN/TorchCrepe, eventos e benchmarks com referência independente; código DSP delimitado pelo coordenador. | diagnosing-bugs, research, tdd, prototype |
| KRK · Letras e japonês | Proveniência/hash, parsers, texto Unicode, alinhamento PT/EN/JA, furigana e Vocaloid; código de texto delimitado. | research, tdd, diagnosing-bugs |
| KRK · Serviço e persistência | C++20/Drogon/SQLite, API, supervisão dos workers, importação e recuperação; nenhum acesso concorrente ao banco pelos workers. | codebase-design, code-review, tdd, diagnosing-bugs |
| KRK · Interface e canto | React/TypeScript, AudioWorklet, captura/calibração/avaliação, prévia e participantes LAN; distingue software/simulação de microfone real. | prototype, codebase-design, tdd, diagnosing-bugs |
| KRK · Qualidade e distribuição | Validação independente, offline, Windows/Linux, alvo 8 GB, segurança LAN, instalador e aceites. Produz evidência sem promover qualidade musical por testes sintéticos. | code-review, research, diagnosing-bugs, wizard |
| KRK · Documentação e mídia | Documentação do usuário e vídeos técnicos com receita aprovada; afirmações compatíveis com produto observado. Trabalha em diretórios próprios e mantém referências pessoais locais. | writing-for-agents, research; video-recipes/video-explicativo completo |

Todas as funções podem consultar o acervo integral, mas carregam somente o contexto pertinente à tarefa. Skills listadas são candidatos existentes no projeto; o recibo precisa distinguir instalação efetiva de mera referência. Skills de plugins ou globais adicionais são opcionais e dependem de ferramentas disponíveis no destino.

## Primeira rodada

1. Cada perfil lê `LEIA-PRIMEIRO.md`, os documentos da própria área e registra três decisões vigentes, lacunas relevantes e próximo teste útil.
2. Áudio e Letras fazem diagnóstico estático/seleção do experimento antes de qualquer inferência pesada. Não iniciam modelos simultâneos. Corpo reservado de avaliação permanece reservado.
3. Serviço e Interface mapeiam o fluxo importação → preparação → prévia/canto e identificam as lacunas até RF/CA do README. Nenhum writer começa alterações compartilhadas sem divisão pelo coordenador.
4. Qualidade verifica quais testes/ambientes realmente existem e propõe medição independente das falhas prioritárias. Builds e inferência em série, com limites de recursos.
5. Documentação indexa material existente e receita; não renderiza vídeo nem publica sem demanda concreta.
6. Coordenador consolida os retornos, registra baseline atual e escolhe o primeiro incremento de maior dependência técnica. Depois divide código/testes em arquivos exclusivos e segue rumo aos aceites sem reduzir o escopo aprovado.

## Regra de entrega por tarefa

Repasse curto com objetivo, arquivos lidos/editados, decisões, comandos realmente executados, resultados, limites e próximo responsável. Escrita isolada por arquivo; testes sintéticos, inferências reais e aprovação humana têm estados distintos. Encaminhar bloqueios ao coordenador e continuar partes independentes autorizadas. Publicação, campanhas pagas e ampliação de acessos não fazem parte desta migração.
