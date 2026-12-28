# Ensaio da beta interna no PC

Abra [KRK Studio](http://127.0.0.1:8770) no mesmo computador. Se encerrou a sessão do sistema e o serviço estiver desligado, execute `python3 scripts/run_studio.py` na raiz do projeto. Use a Biblioteca normal. A demonstração antiga de MIRROR desativa o placar e a calibração.

## Primeira rodada em MIRROR

1. Abra **Biblioteca → MIRROR → Ensaiar**. Escolha um perfil para conferir o Histórico depois. Como convidado, pode baixar o relatório do teste.
2. Abra **Áudio e fundo → Ativar teste de canto**. Confira **Dispositivo de captura** e ligue o microfone quando estiver pronto. Na preparação, o padrão era o HyperX Cloud Flight Wireless. Fale, sustente uma vogal e fique em silêncio. O medidor deve subir e voltar a cair. Se houver picos no limite, reduza o ganho. Mantenha o retorno e a gravação desligados na primeira rodada.
3. **Calibrar latência** pausa o instrumental e emite cinco pulsos. O microfone precisa ouvir os pulsos para medir o atraso. Com fones, pode ficar sem medida. Nesse caso, registre essa condição ao comparar o ritmo. Não aumente o volume para forçar a detecção.
4. Com um pouco de **Voz-guia** nos fones, volte ao palco. Posicione em **00:47**, pressione **Retomar** e acompanhe de **00:50 a 01:10**. Confira se a primeira sílaba coincide com o destaque, se as barras acompanham as mudanças de altura e se terminam junto com as vogais. O trecho foi escolhido por ter 15,4 s de sobreposição entre linhas e alvos.
5. Pause, zere a guia e repita cantando. Para comparar o placar, faça outra sessão com o mesmo trecho e atrase de propósito algumas entradas. Repetições na mesma sessão entram juntas no resumo. Entre **01:49,08 e 01:49,42**, o mapa deixa uma passagem sem altura definida. Confira de ouvido se a pausa faz sentido.
6. Para validar o Histórico, cante até o fim natural com o perfil. Confira afinação, ritmo e total, baixe o relatório antes de sair e compare com o Histórico. Uma passagem silenciosa inteira fica sem medida. Uma nota isolada sem ataque observável pode ficar sem ritmo e sem total.

## Segunda rodada em メーベル

Comece em **01:17** para acompanhar **01:20 a 01:40**. São 17 s de sobreposição entre letra e barras nesse intervalo. Use a guia para identificar se a transcrição corresponde ao canto. No mapa inicial há 371 barras, cinco lacunas melódicas e 37 de 48 linhas com tempo, quatro delas parciais. Marque os desvios antes de comparar a pontuação.

A reprodução automática da pista vocal isolada encontrou altura em 77,9% dos quadros com alvo e mediu 66 de afinação e 69,5 de ritmo. O controle ideal chegou a 100 nas duas medidas. Com 299 ms de atraso, o ritmo do controle caiu para 25,3. Esses controles verificam o cálculo, sem estabelecer uma nota mínima para o cantor.

## Durante o canto

| Tecla | O que marcar |
| --- | --- |
| L | Letra incorreta, destaque cedo ou tarde |
| N | Barra ausente, altura ou duração diferente da guia |
| M | Interrupção do sinal ou voz que o detector não acompanha |
| P | Pontuação inesperada para o que foi cantado |

Marque assim que perceber. O horário inclui seu tempo de reação. Em **Áudio e fundo**, **Rever** pausa três segundos antes do ponto. Use **Baixar relatório do ensaio** ali ou no resultado final. As marcações somem ao sair. O JSON contém título, referência local, versão da pontuação, última calibração, marcações, placar e contagens desde a ativação. A pontuação considera toda a sessão. O relatório não contém áudio, nome do cantor nem identificador do microfone. A gravação opcional e o Histórico são independentes.

Os quadros com altura incluem todos os momentos capturados na reprodução, inclusive intervalos instrumentais. Intervalos acima de 150 ms indicam descontinuidade de quadros. Perdas de captura são eventos separados. Compare uma vogal sustentada com o medidor e com o traço no palco antes de atribuir uma falha ao dispositivo.

## Verificações automáticas

A seleção de calibração contém MIRROR, メーベル, Alright, パメラ (self cover), うっせぇわ, アンノウン・マザーグース e i. Três arquivos ficam reservados para avaliação independente. Não há faixa em português neste conjunto. As faixas adicionadas usam transcrição automática. Em MIRROR a letra vem de uma fonte externa. A presença das 59 linhas com tempo, três delas parciais, e das 464 barras não comprova sincronização perceptiva.

Na raiz do projeto, com as dependências web instaladas, Python 3.11+, Node, FFmpeg e FFprobe, use os comandos abaixo para repetir a verificação. O segundo comando acompanha o catálogo enquanto houver trabalhos pendentes. Remova `--watch` para uma leitura única. A saída é diferente de zero se alguma faixa ficar sem auditoria.

```bash
mkdir -p .local/beta-pc
apps/web/node_modules/.bin/esbuild scripts/audit_pc_beta.ts --bundle --platform=node --outfile=.local/beta-pc/audit.cjs
.local/krk2/bin/python scripts/check_pc_beta.py --watch
```

Consulte `.local/beta-pc/checks.json`. O horário indica a última alteração observada. Cada música com `audit` passou por conferência dos hashes, duração das pistas, limites de tempo e controles de pontuação. Use `suggested.start` e `suggested.end` em segundos para repetir o ensaio. O estado `blocked` com `practice: true` permite ensaio experimental e mantém a homologação pendente. A verificação lê o catálogo sem criar sessões ou resultados.

| MIRROR em 48 kHz | Afinação | Ritmo |
| --- | ---: | ---: |
| Alvo ideal e uma oitava abaixo | 100 | 100 |
| Um semitom acima | 0 | 100 |
| Silêncio | sem medida | sem medida |
| Alvo atrasado em 14 quadros, cerca de 299 ms | 14,2 | 25,3 |
| Vocal isolado, sem microfone | 58,6 | 57,7 |
| Mesmo vocal atrasado | 10,8 | 45,8 |

No controle ideal anterior, o ritmo era 54 porque subdivisões das barras eram cobradas como novos ataques. A versão solo-v3 compara mudanças detectáveis no mesmo relógio. O detector tenta uma janela central de 512 amostras se a de 1024 não encontra altura. Na pista isolada, a cobertura dos quadros com alvo subiu de 52,5% para 68%. Esse número mede presença de uma estimativa, sem garantir que a frequência esteja correta. A separação, a presença de outras vozes e o próprio mapa podem influenciar o resultado. O teste físico continua necessário.
