# KRK 3.0.0-alpha.1 • ensaio privado no PC

Em 26/12/2026 a versão está em prévia local. A distribuição da beta fechada continua bloqueada. O cliente Fedora foi empacotado para testar o lobby e o aquecimento. Não inclui músicas, modelos de separação nem o ambiente de processamento do anfitrião.

## Roteiro de ensaio

1. No computador de desenvolvimento, abra http://127.0.0.1:8780. Para reiniciar a prévia com o serviço parado, execute `python3 -B scripts/run_alpha.py` na raiz. O endereço só funciona no próprio PC. Não exponha a API local à rede.
2. Para solo, use a biblioteca. As duas faixas vieram da prévia 2.17b. Os mapas receberam novos identificadores, versão e referência ao hash anterior. Não houve uma nova extração musical. A pontuação solo é salva como solo-v7 no banco da prévia.
3. Para grupo, abra outra sessão ou o cliente Fedora. Entre em **Jogar em grupo**, escolha apelidos e avatares. O anfitrião cria sala livre ou competição e gera um convite por convidado. Envie o convite em privado. O convidado cola o texto e gera uma resposta. O anfitrião cola a resposta e aprova a entrada. O convite manual contém dados de conexão. Descarte-o após o uso.
4. Escolha o aquecimento. O anfitrião aprova o pedido e inicia o turno. A plateia clica em **Ouvir apresentação**. Com fones, o cantor ativa o microfone e sustenta a altura de referência. O exercício dura 11 segundos. Confira o traço, a voz e o resultado em todos os PCs.
5. Para a próxima rodada competitiva, cada pessoa precisa completar um turno. O ranking ordena a média por total, afinação e ritmo. A base usa 70% de afinação e 30% de ritmo, com bônus de até cinco pontos. A regra de consentimento para mapas de prática foi testada em memória. A tela só oferece gravações prontas e aprovadas e o aquecimento. O histórico de sala é volátil.

## Evidência local

| Verificação | Resultado e limite |
|---|---|
| Interface, processamento, scripts, núcleo C++ | 140, 171, 85 e 1 testes aprovados respectivamente. HTTP em execução separada com 28 aprovados e 1 ignorado. |
| Solo | Reprodução e saltos nas duas faixas, gravação de resultado em cópia de QA. Microfone simulado. |
| Sala manual | Oito contextos Chromium no mesmo PC. Um cantor e sete receptores com energia de áudio RTP positiva. Todos viram 96,3 no último ensaio. O valor varia entre execuções. A igualdade entre clientes foi verificada em cada ensaio. |
| Convites por código | Três contextos com Worker local. Áudio recebido no host e espectador, placar coincidente. Repetição imediata recusada com 409 e chave inválida com 403. Houve erros de exportação de telemetria do emulador em uma execução. |
| Fedora 45 x64 | Dependências conferidas nesta máquina, SHA-256 do cabeçalho e conteúdo verificados. O Electron extraído do RPM abriu a tela inicial. Falta assinatura, instalação e remoção em máquina limpa. |
| Letras | Escolha automática, LRCLIB, lyrics.ovh e modo local. Testes com respostas simuladas cobrem falha da primeira fonte e privacidade do modo local. A segunda fonte precisa de artista. Falta validar cobertura real, autorização, escolha manual e sincronização no fluxo completo. |

Os registros locais ficam em `.local/beta`, incluindo `room-final.log`, `cloudtest3.log`, `signal-final.log`, `desktop-final.log`, `solo.log` e `http2.log`. O teste `scripts/room_smoke.cjs` usa Playwright, KRK_MIC com WAV de teste, KRK_CHROMIUM, KRK_PLAYERS e KRK_ORIGIN. A opção BETA_KEYS seleciona o teste por código com uma única chave descartável. O teste de dados sozinho ocultava áudio unidirecional. A resposta WebRTC agora usa o transceptor associado à oferta e o teste verifica energia recebida. Isso ainda não mede inteligibilidade, sincronismo audiovisual ou latência real.

## Construção e implantação pendente

- Na raiz, com as dependências nativas instaladas, configure `cmake -S apps/service -B .local/beta/build -DCMAKE_PREFIX_PATH="$PWD/.local/native/prefix"` e execute `cmake --build .local/beta/build -j3`. Em apps/web execute `npm ci` e `npm run build -- --outDir ../../.local/beta/web`. Instale as dependências de apps/desktop com `npm ci`. Na raiz execute `bash apps/desktop/build-fedora.sh`. O RPM local usa a ABI do Fedora 45 e o serviço de participante na porta 8782. A soma SHA-256 identifica os bytes produzidos e não autentica o editor.
- O pacote gerado usa troca manual. Para a variante online, em apps/signaling autentique o operador com `npx wrangler login`, confira a conta e o plano gratuito e configure o subdomínio [workers.dev](https://developers.cloudflare.com/workers/configuration/routing/workers-dev/). Verifique se krk-signal está livre. Configure BETA_KEYS como segredo do Worker, com uma chave aleatória por convite de distribuição, separadas por vírgula, 32 a 100 caracteres base64url sem preenchimento. Não inclua chaves no bundle. A implantação sem segredo recusa conexões. Publique com Wrangler e valide /health e a rejeição de chaves inválidas. Recompile serviço e web com a mesma variável VITE_KRK_SIGNAL apontando para wss://krk-signal.SUBDOMINIO.workers.dev, substituindo SUBDOMINIO pelo valor real. Refaça o pacote.
- O Worker intermedeia ofertas e respostas por até dois minutos. O tráfego de mídia passa pelo host via WebRTC. Para redes que exigem retransmissão, falta instalar e validar coturn na VPS. TURN_HOST recebe o nome ou IP público do retransmissor e TURN_SECRET deve coincidir com o segredo REST do coturn. Configure ambos como segredos do Worker. Credenciais temporárias de duas horas foram verificadas com `node apps/signaling/turn.test.mjs`. Antes de expor o serviço, limitar portas e cotas, impedir acesso a redes privadas e metadados da nuvem e validar conexão forçada via relay, expiração e custo zero. Testar sessões longas e renovação. O login da Cloudflare só é necessário ao operador.
- O acesso SSH na porta 22 expirou antes da autenticação. Não houve alteração na VPS. Não houve publicação na Cloudflare. O subdomínio da sinalização não fornece o serviço TURN.

## Critérios ainda abertos

1. Confirmar permissões e mecanismo de aquisição do YouTube. O perfil da prévia bloqueia a confirmação do download. Testar mídia autorizada do início ao fim, com busca e seleção das letras, reprocessamento, falha de rede e recuperação. Não habilitar globalmente com base em uma única permissão.
2. Empacotar o processamento local do host, implementar sugestões de links, entrega privada dos recursos autorizados e verificação da versão exata do mapa. Hoje a gravação correspondente deve existir em cada PC. O hash do áudio por si só não garante mapas iguais. Não há envio de biblioteca para convidados.
3. Completar a interface de instalação, importação e recuperação de sala. Validar participação experimental por unanimidade no fluxo real. O host calcula o resultado a partir de medidas enviadas pelo cantor. Um cliente modificado pode falsificar essas medidas. Usar somente entre pessoas de confiança.
4. Homologar PCs distintos, LAN, internet e CGNAT, canto físico, troca de cantor, desconexão, cancelamento, reconexão, sincronismo e carga de oito PCs. Validar instaladores Windows 10/11 x64 e Linux em máquinas limpas, assinatura, atualização e desinstalação antes de distribuir.

## Isolamento

A fila original conserva 5 trabalhos em espera, 28 bloqueados e 1 falha. Os perfis de prévia têm bancos separados e marcadores CANCEL. Para voltar à 2.17b, feche a prévia 3.0 e use o serviço anterior em http://127.0.0.1:8777 enquanto estiver ativo. Não copie o banco novo sobre o antigo. A cópia anterior em `.local/backups/pre-beta-PKjqAs` está no mesmo disco. Ela não protege contra perda do dispositivo.
