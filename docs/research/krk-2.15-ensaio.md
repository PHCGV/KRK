# KRK Studio 2.15 · Prévia isolada para PC

23 de dezembro de 2026 · [Fundamentos e fontes primárias](krk-2.15-fundamentos.md) · [Roteiro da beta](../beta-interna-pc.md)

## Como cantar

Abra a [prévia local](http://127.0.0.1:8771) e escolha **Biblioteca → メーベル → Ensaiar**. Atualize a página se já estava aberta. O serviço é temporário e não inicia após reiniciar o sistema. Para reabrir a prévia preparada neste computador, execute `python3 scripts/run_preview_215.py` na pasta do projeto. O comando verifica o catálogo separado em `.local/215` e a pausa antes de iniciar. Não requer internet para cantar.

A biblioteca normal na porta 8770 preserva a versão 2.14. Os perfis, históricos, preferências e gravações da prévia são separados. Ambos os ambientes estão pausados para preparo. As cinco músicas da fila original permanecem aguardando. A seleção de outra letra só entra em vigor após novo alinhamento. Na prévia a fila não executa esse trabalho.

1. Em **Preferências**, escolha Guiado, Normal ou Minimalista. A assistência muda apenas o desenho. No modo Guiado, o próximo movimento aparece até 1,5 segundo antes, com símbolo e instrução.
2. Em **Áudio e fundo**, ligue o microfone quando estiver pronto. Verifique o nível, calibre se possível e ative o teste de canto. Compare com a voz-guia e depois cante com a guia desligada.
3. Em メーベル, comece em 00:21 para conferir a entrada em 00:24,28. Observe o vibrato sugerido em 00:54,06. No intervalo 01:20–01:40 há 17,3 s de sobreposição entre barras e linhas temporizadas. Em 02:15,40 e 02:17,08 confira a sustentação e o vibrato. Em MIRROR, compare 00:50–01:10 e o vibrato sugerido em 01:35,78.
4. Marque letra, notas, microfone ou pontos com L, N, M e P. Baixe o relatório antes de sair. Para gravar o resultado no histórico, escolha um perfil e deixe a reprodução chegar ao fim.

## Letras

A configuração gerada para 2.15 habilita `online_lyrics` separadamente dos modelos locais. Para impedir a consulta externa, defina essa opção como falsa. A busca envia o título normalizado ao [LRCLIB](https://lrclib.net/docs). Arquivos associados, legendas oficiais e referências locais válidas têm prioridade. Genius permanece disponível por importação explícita de URL com `scripts/import_lyrics.py`. O KRK não envia áudio nem dados do perfil na busca.

O alinhador compara até seis textos distintos com as emissões CTC locais e com a transcrição. A ordenação combina cobertura de linhas (45%), força acústica (30%), semelhança sequencial (15%), título (7%) e duração (3%). São pesos experimentais. A escolha automática exige índice de pelo menos 0,90 e vantagem de 0,10. Na dúvida, a Prévia exibe os candidatos para comparar e realinhar. O histórico de referências permite desassociar uma escolha. Sem rede ou candidatos, a transcrição local fica provisória.

Para o [cover da Ado](https://www.youtube.com/watch?v=CdcSSJZS89w), a busca pelo título retornou 19 registros, nenhum identificado como Ado. Cinco textos distintos foram comparados. Eve ficou com 0,9288 e [Keina Suda, registro 16975259](https://lrclib.net/api/get/16975259) com 0,9254. Os índices são heurísticos. O usuário escolheu Keina Suda e a prévia usa os tempos recalculados para a Ado. A letra integral e os artefatos de teste permanecem na pasta local ignorada pelo Git.

A segunda pista vocal pode substituir uma linha se conservar todas as âncoras, incluir mais unidades observadas e concordar no início de ao menos três unidades com erro máximo de 101 ms. A confiança precisa chegar a 95% da anterior e os tempos precisam caber entre as linhas vizinhas. Quatro linhas de メーベル foram refinadas, a entrada inicial passou de 24,98 para 24,28 s e a cobertura interna passou de 269 para 274 de 300 unidades com caracteres alfabéticos. As 26 restantes não receberam tempo artificial. Há 28 linhas com tempo em 28. As 48 linhas anteriores eram fragmentos da transcrição automática e tinham outra segmentação. Em MIRROR, 59 linhas têm tempo, três parciais.

## Notas e bônus

A prévia reaproveita as separações e os contornos contínuos já calculados. O decodificador opera dentro de intervalos vocais elegíveis. Estima afinação global por média circular, compara harmônicos em janelas centradas de 40, 80 e 160 ms e usa programação dinâmica com penalidade por duração e mudança de estado. Preserva os horários e ataques suportados, guardando a curva como evidência. Cada nova barra usa MIDI inteiro e um deslocamento global comum. As referências MIDI importadas mantêm a partitura original.

O mapa acrescenta `midi`, `tuning`, `attack` e `techniques` aos eventos reconstruídos. O palco usa barras retas e traço vocal contínuo. O sistema indica vibrato, subida inicial, queda, deslizes, sustentação, ataque, melisma e respiração. A respiração é apenas uma orientação. A detecção é experimental e ainda precisa de revisão por cantores.

A fórmula solo-v4 mantém 70% de afinação e 30% de ritmo. O bônus é cinco vezes a média dos créditos de gestos completos. O primeiro registro de cada oportunidade prevalece ao voltar no tempo. Sem ritmo ou afinação mensurável o total não é calculado. Sem oportunidades válidas o teto fica em 100. O servidor verifica os identificadores, intervalos, tipos e limites do crédito contra o mapa da sessão. A análise vocal ocorre no navegador e o servidor não reavalia o áudio. O [contrato](../openapi.yaml) admite até 32 trechos e 64 KiB para a versão nova. O histórico antigo preserva as fórmulas anteriores.

## Verificação e decisão de publicação

| Controle | MIRROR | メーベル |
|---|---:|---:|
| Barras elegíveis | 458 | 372 |
| Lacunas melódicas sem resolução | 0 | 5 |
| Alvo ideal, afinação e ritmo | 100 e 100 | 100 e 100 |
| Uma oitava abaixo, afinação | 100 | 100 |
| Um semitom acima, afinação | 0 | 0 |
| Atraso de 299 ms, ritmo | 25,3 | 25,3 |
| Vocal isolado, afinação e ritmo | 47,4 e 59,4 | 57,1 e 63,5 |

Em silêncio, o controle ficou sem medida. O ensaio sintético com vibrato reconhecido alcançou 105 e a mesma nota reta alcançou 100. Os testes do navegador em 1280 × 720 usaram captura simulada em outra cópia, com relatório e histórico solo-v4. A biblioteca pessoal não recebeu os resultados. O servidor Drogon registrou mensagens de callback de escrita durante interrupções de mídia no teste. O processo continuou atendendo até o encerramento normal. A causa dessas mensagens permanece em investigação.

Reavaliação em quadros de 20 ms do conjunto local, usando sinais armazenados e mapas 2.14. Não houve nova separação. O recorte de 123 clipes faz parte dos 374.

| Indicador | 374 clipes, 2.14 → 2.15 | 123 fora do treino, 2.14 → 2.15 |
|---|---:|---:|
| Falsos alvos | 2.306 → 2.306 | 822 → 822 |
| Voz fraca sem barra | 710 → 710 | 267 → 267 |
| Acertos até 50 cents | 105.063 → 77.026 | 34.579 → 24.876 |
| Acertos de voz fraca | 20.036 → 13.028 | 6.593 → 4.158 |
| Barras | 6.225 → 6.794 | 2.075 → 2.270 |

A versão discreta perdeu concordância com a frequência instantânea. A primeira configuração espectral chegou a 81.005 acertos com 7.953 barras. A configuração da prévia reduziu a fragmentação com custo adicional nessa medida. A comparação mede frequência por quadro, e não comprova a correção das notas da composição. Os resultados impedem promover automaticamente a prévia para a biblioteca principal.

O [vídeo indicado](https://www.youtube.com/watch?v=cJIDu-Idrp0) foi identificado como um arranjo produzido em MIDI. A guia não foi extraída nem confirmada como referência de notas independente. O comparador `scripts/compare_note_reference.py` aceita dois mapas JSON monofônicos e mede precisão, cobertura e F1 com pareamento exclusivo. O modo `--cover` estima transposição e correspondência temporal por DTW, separado do cálculo de precisão. Foi validado com exemplos sintéticos. A avaliação por nota, a escuta das cinco lacunas de メーベル e o ensaio físico permanecem pendentes.

Registros locais desta rodada estão em `.local/215`. Consulte `spectral2.log`, `compare.log`, `online2.log`, `browser.log` e os logs das suítes. O script `scripts/audit_discrete.py` pode repetir a comparação de contornos armazenados sem áudio. Para incluir as janelas espectrais, forneça os sinais à função `compare` como no ensaio local `.local/215/eval.py`.
