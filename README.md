# Sistema de karaokê local

Aplicativo de karaokê para uso pessoal, inspirado nos fluxos do KARAOKE@DAM e do LIVEDAM, com identidade visual própria. A proposta é transformar músicas em faixas de karaokê, exibir letras e notas sincronizadas, avaliar o canto e manter um histórico individual, com processamento no computador do usuário.

O PC será responsável pela reprodução, pelo microfone e pela administração da sessão. Celulares na mesma rede poderão pesquisar músicas e participar da fila. Músicas já preparadas deverão funcionar sem internet.

## Recuperar a versão atual em outro PC

Siga o [guia de recuperação da alpha 3.0 e dos catálogos de teste](docs/recuperar-pc.md). Em um clone novo no Fedora 45 x86-64 com GitHub CLI autenticada, execute `python3 -B scripts/restore_pc.py` e depois `python3 -B scripts/run_alpha.py`. O primeiro comando baixa e verifica o pacote privado de 28/12/2026.

## Prévia 2.15 para PC

Abra a [prévia local](http://127.0.0.1:8771) e consulte o [roteiro e resultados da 2.15](docs/research/krk-2.15-ensaio.md). O catálogo de teste preserva a biblioteca principal e mantém a fila pausada.

## KRK Studio 2.14 no PC

Consulte o [roteiro da beta interna](docs/beta-interna-pc.md) para testar canto, sincronização, microfone e pontuação.

A versão de ensaio do produto usa a biblioteca local e a tela de canto com placar. Neste computador, execute `python3 scripts/run_studio.py` e abra [o KRK Studio](http://127.0.0.1:8770). Para cantar MIRROR, selecione **Biblioteca → MIRROR → Ensaiar**. Use **Áudio e fundo** para calibrar o microfone. Um perfil permite guardar o resultado ao terminar a faixa.

O [relatório do Studio 2.14](docs/research/krk-2.14-periodo-local.md) mostra o efeito da medição local de altura em 374 clipes, incluindo 43 gravações fora do treino.

O [relatório do Studio 2.13](docs/research/krk-2.13-bordas-swift.md) mede a recuperação de vogais fracas nas barras reconstruídas e registra os novos erros de borda nos testes fora do treino.

O [relatório do Studio 2.9](docs/research/krk-2.9-presenca-altura-tempo.md) descreve como o preparo distingue canto, afinação e duração das barras. Inclui os resultados separados por grupo de músicas e os limites dos testes.

O [relatório do Studio 2.8](docs/research/krk-2.8-periodicidade.md) rastreia os erros desde a transcrição até o placar e mede a verificação da periodicidade em 250 clipes.

O [relatório do Studio 2.7](docs/research/krk-2.7-falsos-alvos.md) localiza os falsos alvos nas bordas das notas, compara cinco projetos e mede a recuperação de voz fraca em 222 clipes.

O [relatório do Studio 2.6](docs/research/krk-2.6-curvas-e-pausas.md) acompanha as curvas de afinação e as perdas de voz fraca em diferentes músicas. O [relatório do Studio 2.5](docs/research/krk-2.5-continuidade-vocal.md) avalia o efeito de ataques fracos, consoantes e pausas nas barras e na afinação. O [relatório do Studio 2.4](docs/research/krk-2.4-bordas-vocais.md) mostra como o preparo trata vozes fracas e mede os erros no início e no fim das notas. O [relatório do Studio 2.3](docs/research/krk-2.3-atividade-vocal.md) explica o intervalo sem altura estável de MIRROR e mede o efeito do filtro nos falsos alvos. A [revisão acústica do Studio 2.2](docs/research/krk-2.2-revisao-acustica.md) detalha o que foi recuperado em MIRROR, os fragmentos descartados e o teste em outras gravações. O [diagnóstico das 14 lacunas e 30 conflitos](docs/research/krk-2.1-consenso-melodico.md) explica a análise anterior de altura e seus limites. Consulte o [guia do Studio](docs/krk-studio.md) para preparação, execução e testes e a [análise dos cinco projetos](docs/research/krk-2.0-analise-comparativa.md) para a trajetória e os resultados medidos. O ensaio permite pontuação provisória com referências corroboradas. A homologação musical e a medição com microfone físico continuam pendentes. Celulares e instaladores ficaram para uma etapa posterior.

## Histórico do laboratório e das versões anteriores

Os parágrafos seguintes descrevem a implementação anterior e seus critérios de validação. O perfil Studio substitui a geração e exibição de notas e o alinhamento de letras no PC.

**A etapa 1 está em validação, ainda não concluída.** Existe um [laboratório experimental](experiments/stage-1/README.md) com seis workers CPU, modelos locais, interface de ensaios e serviço mínimo C++/SQLite. Os dez MP3s iniciais foram decodificados; a preparação completa de `MIRROR` e `Kendrick Lamar — i`, além dos testes de software, passou. O modo `--technical` permite ensaios com a revisão jurídica adiada, sem alterar autorizações nem usar as faixas reservadas. Qualidade musical, captura física e funcionamento nativo Windows/Linux em 8 GB ainda precisam ser comprovados. Veja as [evidências e pendências](experiments/stage-1/VALIDATION.md).

Os ensaios experimentais de separação vocal e pitch em “MIRROR”, incluindo
configurações, hashes e limites de validação, estão em
[MIRROR — separação e notas](experiments/stage-1/MIRROR-VOCAL-PITCH-EXPERIMENT.md).
O benchmark reproduzível de separação e pitch com referências do MIR-1K está em
[ensaio MIR-1K](docs/research/mir1k-separation-pitch-benchmark.md).

O catálogo local da etapa 2 já possui importação, deduplicação, fila persistente,
prévia e preparação experimental. Letras externas podem ser importadas por
provedores allowlisted, sempre com URL, hash da gravação e `authorized=false`;
isso não equivale a licença nem a uma faixa `Pronta`. Ainda não há instalador ou
experiência completa de canto.

Uma descrição técnica completa do caminho entre importação e publicação,
incluindo contratos, fórmulas, algoritmos, segurança, cache e recuperação, está
em [Processamento de músicas no KRK](docs/processamento-de-musicas.md).

Desde 11/09/2026, a preparação do produto emite `krk.prediction/v2`: preserva
linhas e Unicode da letra, ancora somente texto observado no áudio e publica
eventos melódicos `krk.melody/v1` derivados sequencialmente de pYIN e
TorchCrepe. O rateio proporcional antigo permanece apenas na CLI compatível do
laboratório v1. MIRROR encontrou 20 de 59 linhas observadas (33,9%); por isso a
sincronização e as notas continuam bloqueadas até medição independente. No
ensaio real da melodia, os dois detectores geraram 55 eventos, mas divergiram em
60,56% dos frames comparáveis; a política conservadora deixou somente 6,86% dos
frames elegíveis, sem apresentar a curva bruta como referência validada.

| Categoria | Significado |
| --- | --- |
| Requisito definido | Comportamento ou restrição acordado para o produto. |
| Tecnologia proposta | Componente escolhido para orientar a implementação, cuja integração ainda precisa ser verificada. |
| Capacidade a validar | Meta que depende de experimentos e medições antes de ser declarada suportada. |

A primeira versão disponibilizada deverá reunir todo o escopo descrito aqui. As etapas de desenvolvimento serão entregas internas incrementais, usadas para validar o núcleo técnico antes de integrar a experiência completa.

## Decisões de produto

| Tema | Requisito definido |
| --- | --- |
| Público | Uso pessoal, com participantes em sessões locais. |
| Plataformas | Windows e Linux em computadores x86-64. |
| Hardware-alvo | 8 GB de RAM, sem GPU dedicada obrigatória; viabilidade ainda a medir. |
| Preparação | Antecipada, totalmente automática e sem prazo rígido por música. |
| Idiomas das músicas | Português, inglês e japonês; japonês com texto original e furigana. |
| Interface | Português inicialmente, com visual próprio inspirado nos fluxos do DAM. |
| Controle | PC administrador; celulares com busca e entrada na fila por QR code e PIN. |
| Avaliação | Um cantor por vez, afinação e ritmo, aceitando mudança de oitava. |
| Retorno de voz | Opcional, inicialmente desligado, com calibração. |
| Histórico | Perfis e resultados locais, com gravação opcional da performance. |
| Distribuição | Instalador e inicializador; Docker opcional para workers. |
| Conectividade | Sem conta online obrigatória no aplicativo, IA em nuvem ou exposição pública do serviço. |

## Requisitos funcionais

### Importação e escolha da gravação

- **RF-01 — Entradas:** aceitar arquivos locais e links de YouTube, Spotify e Apple Music. Validar o arquivo e sua decodificação antes de iniciar a preparação.
- **RF-02 — YouTube:** obter áudio e, por escolha do usuário, vídeo usando `yt-dlp`, quando a fonte estiver disponível e sua obtenção for permitida.
- **RF-03 — Spotify e Apple Music:** identificar a música e procurar uma gravação correspondente no YouTube. Apresentar o candidato antes do download e permitir confirmar, escolher outra versão ou cancelar.
- **RF-04 — Proveniência:** guardar o link solicitado e a fonte efetivamente utilizada, além de título, artista e duração disponíveis. Não apresentar uma correspondência como áudio extraído do Spotify ou Apple Music.
- **RF-05 — Falhas de aquisição:** distinguir link não suportado, fonte indisponível, falha de rede/download e ausência de correspondência. A falha de uma importação não poderá impedir o uso da biblioteca existente.

Uma correspondência por título e artista pode selecionar cover, versão ao vivo, remix ou videoclipe com introdução. A confirmação da gravação é parte obrigatória do fluxo para Spotify e Apple Music.

As integrações não pressupõem acesso universal aos arquivos das plataformas. A [API do Spotify](https://developer.spotify.com/documentation/web-api/reference/get-track) fornece informações da faixa e restringe downloads de conteúdo; o [MusicKit](https://developer.apple.com/musickit/) oferece catálogo e reprodução, sem um endpoint documentado para entregar o arquivo integral ao processamento local. O [spotDL](https://github.com/spotDL/spotify-downloader) é uma referência do padrão Spotify → identificação → fonte correspondente, não uma dependência obrigatória.

O download via `yt-dlp` é um caminho técnico sujeito a mudanças do site e não substitui a autorização para obter e processar a mídia. As [políticas da API do YouTube](https://developers.google.com/youtube/terms/developer-policies) restringem download, armazenamento e separação de componentes audiovisuais. Usar conteúdo próprio ou autorizado e verificar as condições da fonte; remoção de DRM não faz parte do projeto.

### Preparação automática

- **RF-06 — Artefatos:** produzir instrumental, vocal isolado, letra sincronizada e referência melódica a partir da gravação confirmada.
- **RF-07 — Idiomas:** priorizar uma letra conhecida de fonte autorizada, correspondente à gravação, e usar transcrição local quando ela não estiver disponível ou não puder ser utilizada. Alinhar o texto ao áudio em português, inglês e japonês; gerar furigana para o texto japonês.
- **RF-08 — Qualidade:** marcar a faixa como pronta somente depois de validar os artefatos obrigatórios. Bloquear resultados incompletos, inválidos ou reprovados pelos filtros de qualidade, informando o motivo.
- **RF-09 — Reprocessamento:** permitir tentar novamente uma faixa bloqueada ou com falha, sem exigir edição manual de letra, tempos ou furigana. Registrar configuração e versão usadas em cada tentativa.
- **RF-10 — Controle do trabalho:** exibir etapa e progresso disponível, permitir cancelamento e reaproveitar etapas concluídas e validadas após interrupção.

Automático não significa infalível: filtros de confiança não detectam todos os erros de transcrição, sincronização ou leitura japonesa. Algumas faixas poderão continuar bloqueadas; outras poderão passar com erros residuais. A qualidade em canto precisa ser medida, inclusive porque [Whisper pode produzir texto incorreto ou alucinado](https://github.com/openai/whisper/blob/main/model-card.md).

### Letras externas e músicas com Vocaloid

A preparação deverá separar **obtenção do texto**, **leitura cantada** e **alinhamento temporal**. Uma letra previamente conhecida reduz a dependência de reconhecer todas as palavras pelo áudio, mas não garante a sincronização nem a correspondência com a gravação escolhida. O benefício em Vocaloid será validado com exemplos reais.

Provedores de letras são substituíveis. O adaptador Genius já existe em modo
experimental para uma fonte fornecida pelo proprietário da gravação, sempre
com hash, URL e `authorized=false`; ele não declara licença nem promove a faixa.
Uta-Net permanece apenas como referência visual, pois seu acesso não autoriza
raspagem/cache automatizado:

| Fonte candidata | Utilidade no projeto | Condição de integração |
| --- | --- | --- |
| [Genius](https://genius.com/) | Fonte experimental fornecida pelo proprietário para uma gravação exata. | O adaptador conserva o HTML convertido em texto local, mas mantém `authorized=false` e exige revisão de correspondência/direitos; não é dependência nem integração licenciada. |
| [Uta-Net](https://www.uta-net.com/) | Conferir identidade e visualizar a referência japonesa. | Os [termos do Uta-Net](https://www.uta-net.com/info/kiyaku.html) proíbem scraping e reprodução sem autorização; o adaptador rejeita fetch automático com `provider-restricted`. |

Consultar uma página não pressupõe permissão para armazenar sua letra offline ou exibi-la no karaokê. Um provedor só poderá fornecer texto ao fluxo padrão quando as condições de uso permitirem essas operações. Não presumir que os sites entreguem timestamps ou furigana correto para todas as músicas.

A importação oficial aceita arquivos autorizados da fonte em **VTT, SRT, LRC, ELRC, TTML ou TXT**, por link HTTPS direto ou arquivo local que acompanhe o endereço da fonte. O KRK associa a letra ao SHA-256 do original confirmado e a prefere à transcrição na prévia e no canto. Os arquivos com tempos acompanham o áudio, e o TXT aparece como letra sem marcações. A cópia local funciona offline. [Como importar uma legenda oficial](docs/legendas-oficiais.md)

O fluxo deverá:

1. Identificar título, artista/produtor e versão da gravação; procurar uma letra em um provedor autorizado quando houver conexão.
2. Verificar a correspondência com o áudio. Rejeitar tradução, romanização usada como substituta do original e letra de outra versão, como edição curta, cover com alterações ou gravação ao vivo.
3. Preservar o texto original e registrar separadamente a leitura cantada e os tempos. Priorizar uma leitura fornecida pela fonte quando disponível e compatível com o áudio; usar o dicionário como alternativa, sem presumir equivalência entre um caractere e uma nota.
4. Fazer alinhamento local entre a letra e o vocal. Usar alinhamento forçado como candidato: localizar no áudio os sons de um texto conhecido, com modelo adequado ao idioma. Mesmo um alinhador pode encaixar texto incorreto; sua saída também precisará de validação.
5. Validar separadamente texto, sincronização, leitura japonesa e referência melódica. Registrar fonte, versão do texto e configuração do alinhamento para permitir reprocessamento e comparação.

Na ausência de provedor autorizado, sem internet, com fonte indisponível ou quando a letra encontrada não corresponder à gravação, continuar pela transcrição local. Não exigir edição manual nem tornar Genius ou Uta-Net dependências obrigatórias. Faixas preparadas deverão continuar funcionando offline com os artefatos que possam ser mantidos localmente; se nenhum caminho atingir a qualidade exigida, a faixa continuará bloqueada com motivo visível.

Para Vocaloid, testar o alinhamento japonês em trechos rápidos, vozes agudas, vogais prolongadas, coros e mudanças de idioma. Reprocessamento de trechos suspeitos, comparação entre vocal separado e áudio original e modelos alternativos são estratégias experimentais, executadas sequencialmente dentro do limite de memória. Não declarar que um modelo maior ou a separação vocal sempre produzirão resultados melhores. O [WhisperX](https://github.com/m-bain/whisperX) é candidato para investigar alinhamento, não uma solução já validada para canto sintético.

### Biblioteca, participantes e sessão

- **RF-11 — Biblioteca:** pesquisar por título, artista e idioma; mostrar estado de preparação e disponibilidade dos arquivos.
- **RF-12 — Perfis:** manter perfis locais, histórico individual, sessão ativa e associação entre participante e música na fila.
- **RF-13 — Celulares:** permitir entrada por QR code e PIN da sessão, escolha de perfil, busca e adição de músicas à fila.
- **RF-14 — Administração:** reservar ao PC importação, configurações, início/pausa/retomada da reprodução e reorganização da fila. As permissões deverão ser verificadas pelo serviço, não apenas pela interface.
- **RF-15 — Fundos:** oferecer fundo neutro, imagem ou vídeo local e vídeo opcionalmente importado da fonte. A troca de fundo deverá preservar a sincronização do canto.
- **RF-16 — Offline:** permitir cantar músicas prontas e acessar biblioteca e histórico sem internet. A conexão será necessária para novas aquisições online e obtenção inicial de modelos e dependências ainda ausentes.

### Canto, pontuação e relatórios

- **RF-17 — Captura:** avaliar um cantor por vez pelo microfone do PC, com escolha do dispositivo, indicação de captura e tratamento de permissão negada ou desconexão.
- **RF-18 — Visualização:** exibir letras, melodia de referência e altura vocal detectada ao vivo, usando a mesma linha temporal da reprodução.
- **RF-19 — Avaliação:** medir afinação e ritmo, aceitando a melodia em outra oitava. A referência será derivada da gravação preparada, não de uma partitura oficial presumida.
- **RF-20 — Calibração:** compensar a latência de captura/reprodução e oferecer retorno de voz opcional, inicialmente desligado. Reavaliar a calibração quando o dispositivo mudar.
- **RF-21 — Resultados:** mostrar pontuação final, medidas por trecho e histórico individual. Registrar versão do algoritmo e da referência para contextualizar comparações entre performances.
- **RF-22 — Gravação:** permitir ativar gravação local da performance, ouvi-la depois e excluí-la. Quando desativada, o áudio do microfone não deverá ser persistido; resultados poderão continuar sendo salvos.

Trechos sem referência confiável deverão ser identificados como não avaliáveis. Silêncio do cantor, falha de captura e ausência de referência são situações distintas. Critérios e pesos da pontuação serão documentados e versionados após a validação técnica, sem alegar equivalência ao algoritmo proprietário do DAM.

## Arquitetura proposta

| Componente | Tecnologia proposta | Responsabilidade |
| --- | --- | --- |
| Serviço local | C++20, CMake e Drogon | API, biblioteca, perfis, sessões, fila, persistência e supervisão dos workers. |
| Interface | React e TypeScript | Operação no PC e participação pelo celular, com telas e permissões distintas. |
| Preparação musical | Workers Python em processos isolados | Aquisição e etapas de processamento sob demanda. |
| Banco | SQLite | Metadados, proveniência, trabalhos, sessões, fila e histórico. |
| Mídia | Arquivos locais | Originais, instrumental, vocal, vídeo, letras, referência e gravações opcionais. |
| Áudio ao vivo | Web Audio e AudioWorklet | Captura, análise vocal e comparação com a referência no navegador do PC. |
| Distribuição | Instalador e inicializador local | Iniciar o serviço e abrir a interface; gerenciar dependências e modelos. |
| Conteinerização | Docker opcional | Executar workers em ambiente isolado, sem exigir Docker para o uso padrão. |

[Drogon](https://github.com/drogonframework/drogon) oferece suporte a Windows/Linux, HTTP, WebSocket e SQLite. C++ foi escolhido para o serviço e sua supervisão; Python permanece na preparação para aproveitar bibliotecas existentes. Isso não pressupõe que trocar a linguagem, por si só, acelere a inferência de um mesmo modelo.

SQLite mantém o armazenamento local sem instalar outro servidor. O acesso dos celulares ocorrerá pela API, não diretamente pelo banco, um [cenário compatível com SQLite](https://www.sqlite.org/whentouse.html). PostgreSQL não fará parte da primeira versão.

### Comunicação e contratos

- API HTTP com JSON para biblioteca, importações, perfis, sessões, fila e resultados; WebSocket para mudanças de estado, progresso e atualizações da sessão.
- Documentar os contratos em OpenAPI antes da implementação das telas. Identificar operações administrativas e operações permitidas aos participantes.
- Cada worker receberá identificador do trabalho, etapa, entradas, configuração e diretório de saída. Progresso, resultado e erro serão comunicados por mensagens JSON versionadas.
- Apenas o serviço C++ acessará o SQLite. Workers produzirão arquivos e manifestos; o serviço validará e registrará seus resultados.
- A análise ao vivo permanecerá no navegador do PC, sem enviar áudio aos workers. Quando habilitada, a gravação será enviada apenas ao serviço local para armazenamento.
- Identificar operações de fila para evitar duplicações ao repetir requisições após reconexão. Um celular reconectado deverá recuperar o estado atual da sessão.
- Registrar versões do protocolo dos workers, configuração de preparação, modelos, referência musical e algoritmo de avaliação.
- Isolar os provedores de letras em adaptadores que retornem origem, identificação da música/versão, idioma, texto, leitura quando disponível e condições de armazenamento/exibição. Distinguir ausência de resultado, indisponibilidade e acesso não autorizado para acionar a transcrição local; credenciais permanecerão no serviço local.

O navegador do PC deverá abrir a interface em `localhost`, com acesso permitido ao microfone. A participação por endereço da rede local não implica captura de microfone no celular. O serviço deverá distinguir a autorização administrativa do PC da autorização de participante concedida pelo PIN; não será publicado na internet.

### Pipeline de preparação

```text
Arquivo local ou link
        ↓
Identificação e confirmação da gravação, quando aplicável
        ↓
Aquisição → normalização → separação vocal
        ↓
Letra de fonte autorizada ou transcrição local
        ↓
Alinhamento local e validação da correspondência → referência melódica
        ↓
Furigana para japonês → validação → publicação na biblioteca
```

| Etapa | Candidato inicial | Validação necessária |
| --- | --- | --- |
| Aquisição online | [yt-dlp](https://github.com/yt-dlp/yt-dlp#dependencies) | Compatibilidade das fontes, dependências de JavaScript, download e atualização do adaptador. |
| Inspeção e normalização | [FFmpeg/FFprobe](https://ffmpeg.org/documentation.html) | Decodificação, duração e preservação da linha temporal dos artefatos. |
| Separação vocal | [audio-separator](https://github.com/nomadkaraoke/python-audio-separator) com ONNX Runtime CPU | Modelo compatível, qualidade dos stems e consumo de memória. |
| Obtenção de letra conhecida | Adaptadores de provedores autorizados; Genius e Uta-Net como candidatos | Acesso permitido, correspondência da gravação, texto original e permissão para uso offline e exibição. |
| Transcrição alternativa | [faster-whisper](https://github.com/SYSTRAN/faster-whisper), modelo `small` multilíngue em INT8 | Precisão em canto nos três idiomas quando não houver letra externa utilizável; tempos iniciais não serão considerados definitivos. |
| Alinhamento de letra e áudio | Alinhador por idioma; [WhisperX](https://github.com/m-bain/whisperX) como candidato | Compatibilidade com japonês cantado/Vocaloid, tempos válidos e rejeição de texto que não corresponda ao áudio. |
| Referência melódica | [librosa.pyin](https://librosa.org/doc/latest/generated/librosa.pyin.html) sobre o vocal separado | Altura fundamental, trechos sonoros e confiança da referência. |
| Furigana | [SudachiPy](https://github.com/WorksApplications/SudachiPy) e dicionário japonês | Leitura dos tokens, palavras desconhecidas e divergência entre leitura de dicionário e leitura cantada. |

Os candidatos não são benchmarks aprovados. A primeira etapa deverá fixar versões, modelos, hashes e licenças depois dos ensaios. A detecção vocal ao vivo será monofônica no AudioWorklet, comparada à referência pré-processada e compensada pela calibração.

### Execução, publicação e recuperação

- Executar uma etapa pesada por vez e liberar sua memória ao terminar, evitando manter vários modelos residentes.
- Preparar músicas antecipadamente, sem prometer tempo máximo. Antes do canto, interromper com segurança o processamento pesado e liberar recursos; etapas incompletas poderão ser reexecutadas depois.
- Produzir saídas temporárias e publicar uma faixa somente quando todos os artefatos obrigatórios estiverem validados. Arquivos parciais não poderão aparecer como prontos.
- Persistir o estado dos trabalhos. Após reinício, conferir os artefatos antes de reaproveitá-los e retomar a partir da primeira etapa não validada.
- Manter a biblioteca utilizável quando um worker falhar. Cancelamento e falha não deverão apagar mídia original nem resultados válidos de outras músicas.

| Estado | Significado e próximo passo |
| --- | --- |
| Importando | Identificando e validando a entrada; segue para confirmação ou fila. |
| Aguardando confirmação | Uma gravação correspondente depende da escolha do usuário. |
| Na fila | Aguarda recursos para aquisição ou preparação. |
| Processando | Uma etapa está em execução, com progresso quando disponível. |
| Pronta | Todos os artefatos obrigatórios passaram pela validação. |
| Bloqueada | O processamento terminou, mas o resultado não atende aos critérios de qualidade; nova tentativa disponível. |
| Falha | Erro técnico interrompeu o trabalho; motivo e possibilidade de nova tentativa visíveis. |
| Cancelada | O usuário interrompeu o trabalho; nova tentativa reaproveita somente saídas validadas. |

## Requisitos não funcionais e operação

### Hardware e desempenho

- **RNF-01:** atingir como meta computadores x86-64 com 8 GB de RAM, sem GPU dedicada. Registrar CPU, sistema, memória e dispositivos dos testes antes de confirmar requisitos mínimos.
- **RNF-02:** priorizar reprodução contínua e sincronização durante o canto. A preparação em CPU poderá exceder a duração da música.
- **RNF-03:** manter GPU como aceleração opcional; sua ausência não poderá impedir o caminho de preparação por CPU validado.
- **RNF-04:** medir o consumo do conjunto — sistema, serviço, navegador, banco e worker — e não apenas a memória do modelo isolado.
- **RNF-05:** medir atraso da visualização, erro de sincronização, interrupções de áudio e resposta da fila. Fixar metas numéricas a partir da validação, sem publicar números não medidos como garantias.

### Instalação, armazenamento e manutenção

- O instalador/inicializador deverá cuidar dos runtimes, dependências e modelos conforme suas licenças. O usuário não precisará configurar Python manualmente.
- O fluxo padrão será nativo. Docker será uma alternativa para workers e não uma exigência para reprodução ou uso do microfone.
- A matriz de versões de Windows/Linux, navegadores e dispositivos suportados será publicada após testes de instalação e áudio. O suporte ao microfone será validado no navegador principal.
- Definir diretórios separados para aplicativo, banco, mídia, modelos, temporários e backups. Documentar os caminhos efetivos quando o empacotamento estiver implementado.
- Verificar espaço antes de aquisições e processamento; informar falhas sem deixar entradas parcialmente publicadas.
- Atualizações deverão preservar biblioteca, perfis e histórico. Migrações do banco serão versionadas e precedidas de backup.
- O backup deverá reunir uma cópia consistente do SQLite e os arquivos referenciados. Modelos poderão ser obtidos novamente; dados pessoais e mídia não poderão depender desse redownload.
- Registrar falhas por trabalho e etapa, sem gravar PINs ou credenciais nos logs. Não haverá telemetria externa obrigatória.
- Integrações poderão exigir configuração ou credenciais próprias dos provedores. Isso não criará conta obrigatória no karaokê nem impedirá cantar arquivos locais já preparados.

**O laboratório da etapa 1 pode ser executado em desenvolvimento**, conforme seu [guia de comandos e testes](experiments/stage-1/README.md). Instalador, distribuição do aplicativo completo e fluxo Docker do produto ainda não estão disponíveis.

## Etapas de desenvolvimento

| Etapa | Trabalho | Critério de saída |
| --- | --- | --- |
| 1. Validar o núcleo técnico | Montar corpus autorizado com dez músicas por idioma; ensaiar o pipeline local e a captura/avaliação ao vivo. | Relatório de qualidade e recursos, modelos/versionamentos definidos e critérios de aprovação/bloqueio documentados. |
| 2. Importação e catálogo | Implementar adaptadores de mídia e de letras com acesso autorizado, confirmação de gravação, biblioteca, workers, persistência, cancelamento e recuperação. | Importação e recuperação verificadas, com transcrição local na ausência de letra externa utilizável e sem publicação de artefatos parciais. |
| 3. Experiência de canto | Integrar reprodução, letras, fundos, calibração, avaliação e resultados. | Sessão solo sincronizada, avaliação testada com sinais conhecidos e uso offline demonstrado. |
| 4. Participantes e histórico | Integrar perfis, QR code/PIN, fila compartilhada, relatórios e gravação opcional. | Fluxo PC/celulares e persistência de resultados e gravações funcionando após reinício. |
| 5. Empacotamento e validação completa | Implementar instalador, atualização, backup/restauração e opção de workers em Docker. | Instalação limpa e fluxo completo verificados em Windows/Linux, com matriz de compatibilidade publicada. |

Cada etapa depende dos resultados da anterior. Se a validação reprovar o alvo de 8 GB ou a qualidade exigida, registrar o resultado e revisar a solução antes de declarar a capacidade suportada. Não substituir automaticamente os requisitos aprovados por uma promessa de desempenho menor ou por processamento em nuvem.

### Medições da etapa inicial

O corpus terá 30 músicas, dez em cada idioma, com autorização de uso e referências verificadas para comparação. A revisão humana desse conjunto de testes não será uma etapa exigida do usuário ao importar suas próprias músicas.

O grupo japonês deverá incluir músicas com Vocaloid, cobrindo trechos rápidos, vozes agudas, coros, vogais prolongadas e mudanças de idioma. Comparar o caminho de transcrição local com o de letra conhecida e alinhamento, incluindo letras de versões incorretas para verificar sua rejeição. O suporte a Vocaloid não será inferido apenas de testes com voz humana.

Medir e registrar:

- Qualidade do instrumental e do vocal isolado, incluindo resíduos de voz e perda de acompanhamento.
- Erros de texto, alinhamento e cobertura das letras, separadamente por idioma.
- Correção do furigana em comparação com a leitura efetivamente cantada.
- Precisão e cobertura da referência melódica, identificando coros e trechos não avaliáveis.
- Duração de cada etapa, pico de memória do conjunto e estabilidade em CPU.
- Frequência de bloqueios e de resultados incorretos que passaram pelos filtros.

Os filtros deverão verificar presença e integridade dos arquivos, duração e ordem dos tempos, cobertura vocal e indicadores dos modelos. Limiares de confiança não serão tratados como probabilidade garantida de acerto; serão calibrados, documentados e versionados com base no corpus.

## Critérios de aceitação

| ID | Cenário | Resultado esperado |
| --- | --- | --- |
| CA-01 | Link → confirmação → preparação → fila → canto → relatório | Fluxo completo, com proveniência e resultado associados à música e ao perfil corretos. |
| CA-02 | Arquivo local e computador sem internet, com modelos disponíveis | Preparação local e reprodução possíveis; biblioteca pronta e histórico acessíveis offline. |
| CA-03 | Correspondência incorreta de Spotify/Apple Music | Usuário pode trocar ou cancelar o candidato antes do download, com origem real visível. |
| CA-04 | Rede interrompida, fonte indisponível ou link não suportado | Erro específico e nova tentativa disponíveis; biblioteca existente continua utilizável. |
| CA-05 | Arquivo corrompido, pouco espaço ou encerramento do worker | Nenhuma faixa parcial publicada; dados anteriores preservados e recuperação controlada. |
| CA-06 | Artefato ausente, tempos inválidos ou baixa confiança | Faixa bloqueada, com motivo visível e possibilidade de reprocessamento. |
| CA-07 | Cancelamento e reinício do aplicativo | Trabalhos não ficam indefinidamente como ativos; somente etapas concluídas e validadas são reaproveitadas. |
| CA-08 | Sinais conhecidos: afinação correta, desafinação e mudança de oitava | Medidas distinguem afinação/desafinação e aceitam oitavas conforme o critério documentado. |
| CA-09 | Entrada vocal atrasada, silêncio, referência ausente e microfone desconectado | Ritmo responde ao atraso; silêncio e impossibilidade de avaliar não são confundidos. |
| CA-10 | Pausa, retomada e troca de fundo | Áudio, letras, vídeo e notas permanecem sincronizados; sessão sem interrupções audíveis. |
| CA-11 | Preparação pendente durante o canto | Worker pesado não disputa recursos com a sessão; trabalho pode continuar posteriormente. |
| CA-12 | Vários celulares e reconexões | Fila consistente, sem perda nem duplicação por repetição de requisição; estado atualizado após reconexão. |
| CA-13 | Participante tenta ação administrativa | Serviço rejeita a ação; busca e adição à fila continuam permitidas conforme a sessão. |
| CA-14 | Gravação ativada e desativada | Áudio persistido apenas quando habilitado; reprodução, exclusão e resultados verificáveis após reinício. |
| CA-15 | Músicas em português, inglês e japonês | Preparação e visualização avaliadas em cada idioma, incluindo furigana no japonês. |
| CA-16 | Instalação limpa, atualização e restauração | Aplicativo inicia sem configuração manual de Python; backup recupera banco e mídia associados. |
| CA-17 | Computador-alvo de 8 GB sem GPU | Medições do conjunto comprovam ou reprovam explicitamente a meta, em Windows e Linux. |
| CA-18 | Letra autorizada correspondente à gravação | Texto e origem preservados; leitura e tempos validados separadamente, com reprodução offline dos artefatos permitidos. |
| CA-19 | Provedor de letras indisponível, não autorizado ou sem resultado | Transcrição local acionada automaticamente, sem dependência de Genius/Uta-Net ou exigência de edição manual. |
| CA-20 | Letra de outra versão, tradução ou romanização no lugar do original | Candidato rejeitado como letra original da gravação; outra fonte autorizada ou transcrição local utilizada. |
| CA-21 | Vocaloid com canto rápido, coro ou leitura japonesa divergente | Texto, tempos e leitura avaliados contra referência; resultado insuficiente bloqueado com motivo, sem presumir sucesso apenas porque o alinhador terminou. |

## Limites da primeira versão

Ficam fora do escopo:

- Uso comercial e operação de múltiplos estabelecimentos.
- Duetos com avaliação separada e múltiplos microfones avaliados simultaneamente.
- Geração de vídeos de fundo por IA.
- Equivalência ao algoritmo de pontuação do DAM ou uso de seus elementos proprietários.
- PostgreSQL, servidor público, contas obrigatórias na nuvem e IA remota obrigatória.
- Garantia de download de qualquer link ou de transcrição/furigana perfeitos para qualquer música.

Continuam sujeitos a validação: desempenho em 8 GB, qualidade da separação e transcrição de canto, alinhamento de Vocaloid, leitura japonesa, precisão da referência melódica, latência do navegador e compatibilidade de modelos e integrações. O acesso autorizado a Genius e Uta-Net permanece uma condição externa, sem garantia de disponibilidade. Essas limitações deverão permanecer visíveis até que os testes produzam evidência suficiente para declarar suporte.
