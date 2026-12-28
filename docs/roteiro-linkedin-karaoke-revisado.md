# Da música ao karaokê — roteiro e direção revisados

Revisão de 2 de novembro de 2026.

Base editorial: `roteiro_karaoke_sinais_sistemas_linkedin.md`, fornecido pelo usuário. Preserva o tema, o público técnico, a narração em inglês, as legendas em japonês e o percurso áudio → STFT → separação → reconstrução → letras sincronizadas. O projeto fornece a demonstração; a narrativa explica o funcionamento do karaokê.

Direção visual: narração em off acompanhada de gráficos e animações em tela inteira. A referência principal de apresentação é o vídeo do muro de arrimo: a cena evolui enquanto a voz explica cada transformação.

## Referências efetivamente analisadas

Foram extraídos quadros ao longo dos três arquivos locais e transcrições automáticas com tempos, usando recursos já disponíveis no computador. As transcrições foram confrontadas com o texto visível nas aberturas; não são transcrições certificadas. Os tempos abaixo são aproximados. Não há dados de retenção desses vídeos, portanto os efeitos sobre a atenção são hipóteses editoriais, não resultados medidos.

| Arquivo / identificação | Observação concreta | Recurso transferido ao roteiro |
| --- | --- | --- |
| `Download.mp4` — DesmontandoOMundo, muro de arrimo; arquivo de aproximadamente 2min27s | 0–7s: a escavação para uma vaga resulta em desmoronamento. 13–21s: um muro de tijolos também falha. 22–34s: surge uma solução em concreto e sua explicação. A mesma cena é modificada em sequência. Setas e cortes do terreno tornam forças e componentes visíveis. | Apresentar um problema e mostrar por que uma solução intuitiva é insuficiente antes de introduzir o método adequado. Manter o mesmo trecho musical como objeto da explicação. |
| `Download (1).mp4` — Matheus Fonseca, Claude/Instagram; aproximadamente 54s | 0–2s: frase provocativa acompanhada por telefone que passa de ativo a quebrado. 2–7s: conexão e tarefas são representadas por controles e cartões. Ao longo do vídeo, o rosto alterna com gráficos em tela inteira; a legenda acompanha a fala em blocos curtos. 30–40s: uma funcionalidade é reservada como destaque posterior. | Usar uma transformação sonora verificável como gancho; variar o enquadramento dos gráficos quando muda a informação; fazer a imagem executar o verbo da narração. As alegações comerciais da referência não são adotadas como fatos. |
| `Download (2).mp4` — @umsardinharaiz, três regras; aproximadamente 26s | 0–2s: promessa delimitada por três regras e 90 dias. Aproximadamente 2–7s, 7–11s e 12–15s: as três regras são identificadas visualmente. Apresentador na metade inferior, ilustrações na superior. 21–25s: torneira e conta materializam a metáfora final. | Delimitar o percurso em três capítulos visíveis: ANALYZE, SEPARATE, SING. Reservar cada região da tela para uma função estável e concluir entregando a transformação prometida. |

O vídeo do muro orienta tanto a progressão da explicação quanto a apresentação por animação com voz em off. O de IA contribui com gráficos que acompanham a fala e mudanças de escala; o das três regras orienta a sinalização dos capítulos. A tela é ocupada pelos elementos da explicação em todas as etapas.

## Mudanças em relação ao roteiro-base

1. A comparação sonora passa para os quatro primeiros segundos. A explicação começa depois dessa demonstração.
2. Os blocos longos viram ações visuais menores: revelar, sobrepor, destacar, estimar, reconstruir e sincronizar.
3. O limite da filtragem aparece como obstáculo concreto: voz e instrumentos ocupam regiões de frequência comuns.
4. A reconstrução e o alinhamento da letra continuam explícitos, como no anexo.
5. O vídeo usa somente a equação aditiva simples; as fórmulas completas ficam no carrossel técnico previsto no original.

## Roteiro de aproximadamente 60 segundos

Título/capa: **How a Song Becomes Karaoke**.

Formato de direção: vertical 9:16. Narração em off em inglês. Gráficos e animações em tela inteira. Legendas em japonês em blocos curtos. Duração a ajustar após uma leitura gravada; os tempos são um mapa de edição.

| Tempo | Narração em inglês | Imagem e edição | Texto de apoio |
| --- | --- | --- | --- |
| 00:00–00:04 | Sem narração. | Escolher um trecho com voz claramente audível. Ouvir dois segundos do original e repetir exatamente os mesmos dois segundos com o instrumental estimado. Alternar o rótulo e preservar a posição visual da onda. Usar volumes comparáveis e evitar estalos no corte. | `ORIGINAL` → `INSTRUMENTAL · ESTIMATE`. Pergunta curta: `Where did the voice go?` |
| 00:04–00:10 | “One audio file. How do you keep the band and remove the singer?” | A câmera virtual recua da onda da abertura, revelando que ela pertence a um único arquivo de áudio. A pergunta em off acompanha a identificação desse arquivo. | `ONE AUDIO FILE` |
| 00:10–00:16 | “The recording contains vocals and instruments mixed together into a single signal.” | Formas ilustrativas de voz e acompanhamento se combinam. Laranja identifica voz e azul identifica acompanhamento; rótulos também distinguem as duas partes. Explicitar que a decomposição é um modelo ilustrativo, não a visualização de componentes já conhecidos. | `x[n] = v[n] + a[n]` |
| 00:16–00:25 | “The Short-Time Fourier Transform reveals how its frequency content changes over time.” | Capítulo ANALYZE. A onda dá lugar ao espectrograma do trecho. Primeiro mostrar os eixos; depois aproximar uma região. Tempo horizontal, frequência vertical, intensidade em cor. O nome técnico aparece junto da mudança visual. | `1 · ANALYZE` e `STFT` |
| 00:25–00:33 | “But vocals and instruments overlap. Removing a frequency band can damage both.” | Destacar uma faixa que contenha contribuições de ambos. Ilustrar o efeito de apagar toda a faixa e mostrar que ela inclui informação instrumental. Usar um esquema identificado como ilustração para atribuições que não forem medidas. | `SHARED FREQUENCIES` |
| 00:33–00:43 | “A source-separation model estimates the vocals and accompaniment. We then reconstruct the accompaniment as audio.” | Capítulo SEPARATE. Mostrar mistura → modelo → componentes estimados. Para o caminho didático em espectrograma do anexo, revelar a representação estimada e a síntese por ISTFT. Dar destaque à forma de onda reconstruída. | `2 · SEPARATE`; `ESTIMATED STEMS`; rótulo breve `ISTFT → AUDIO` |
| 00:43–00:48 | Sem narração. | Repetir o mesmo trecho da abertura: dois segundos de original e três de instrumental estimado. A parte extra é a continuação do instrumental. Identificar as fontes a cada troca e manter volumes comparáveis. Sem efeitos ou trilha adicional sobre a comparação. | `ORIGINAL` → `INSTRUMENTAL · ESTIMATE` |
| 00:48–00:56 | “Then we align the lyrics in a separate step, so each line appears when it is sung.” | Capítulo SING. Mostrar instrumental e texto como entradas distintas; uma linha temporal une ambos. Em seguida, exibir uma frase realmente alinhada ao trecho demonstrado. Caso só exista uma animação conceitual, identificá-la como ilustração. | `3 · SING`; `LYRICS + TIMING` |
| 00:56–01:00 | “Listen again. Can you still hear traces of the singer?” | Reaparecer a comparação visual da abertura. Abaixar o instrumental durante a pergunta, deixando a escuta principal nos trechos sem fala. Encerrar com a transformação entregue. | `WHAT CAN YOU STILL HEAR?` |

## Direção visual e sonora

### Enquadramento e hierarquia

- Dedicar o quadro inteiro à animação explicativa, com a narração em off conduzindo o olhar. A composição reserva espaço para legendas e rótulos.
- Construir uma cena que evolui: arquivo → onda → espectrograma → componentes estimados → instrumental → letra sincronizada. Cada transformação prepara a próxima, como as alterações sucessivas do terreno e do muro na referência.
- Usar uma visão geral para situar cada etapa e aproximações para examinar seus detalhes. Ao concluir um detalhe, retornar à visão geral para mostrar o avanço do percurso.
- Usar a mesma gravação e o mesmo recorte em todas as etapas. O observador deve reconhecer o objeto que está sendo transformado.
- Reaproveitar a mesma linguagem gráfica do começo ao fim: rótulos, cores, espessuras e fundo. Usar texto e posição além das cores.
- Mostrar um destaque por vez. Uma seta deve apontar o elemento citado naquele instante.
- Preferir animação 2D clara para áudio e espectrograma. A contribuição do vídeo do muro é tornar o mecanismo visível; não exige reproduzir sua estética 3D.

### Ritmo e cortes

- Cortar na mudança do raciocínio ou na ação gráfica que introduz uma nova informação. Os nove intervalos do roteiro são blocos de edição, não nove planos obrigatórios.
- Dentro de ANALYZE: onda → espectrograma → eixos → região destacada. Dentro de SEPARATE: mistura → estimativa → reconstrução. Assim, o bloco continua evoluindo sem saltar de assunto.
- Transições e movimentos devem acompanhar a explicação: aproximar para examinar, dividir para comparar, destacar para localizar.
- Fazer o obstáculo aparecer na própria cena: a faixa de frequência destacada contém informação de voz e instrumentos; a tentativa de apagá-la evidencia a perda de ambos; em seguida, a animação introduz a estimativa por separação de fontes. Essa progressão aplica a relação problema → tentativa → limite → solução observada no vídeo do muro.
- Preservar as pausas de escuta. O espectador precisa conseguir avaliar a transformação sonora.

### Texto e idiomas

- Manter narração em inglês e legendas em japonês, como no anexo. O SRT complementar é um rascunho de tradução com tempos provisórios, sujeito à revisão linguística e ao ajuste após a gravação.
- Usar palavras-chave em inglês perto do gráfico; reservar uma área própria, com contraste, para as legendas japonesas. Evitar dois parágrafos simultâneos em idiomas distintos.
- Não copiar a legenda de uma palavra por vez das referências para as frases japonesas: preferir unidades curtas de sentido.
- Manter textos importantes afastados das bordas e verificar o resultado na prévia do feed.

### Áudio

- A voz em off conduz toda a explicação e entra em sincronia com as ações gráficas. As pausas de demonstração previstas no roteiro deixam o áudio musical em primeiro plano.
- Os trechos de demonstração são a prova principal. Sem narração, efeitos ou música adicional nesses momentos.
- Nas explicações, reduzir o instrumental para que a fala fique clara. Efeitos curtos só quando identificarem uma ação visual útil.
- Comparar versões em volumes semelhantes. A transformação deve ser julgada pelo conteúdo sonoro, sem confundir maior volume com maior qualidade.
- Evitar prometer voz completamente removida ou acompanhamento intocado. A pergunta final convida a perceber os limites do resultado.

## Precisão técnica preservada

- Fourier/STFT representa o sinal; não realiza sozinha a separação vocal.
- O encadeamento espectrograma → estimativa → ISTFT é o exemplo didático do vídeo. Modelos que operam diretamente na forma de onda podem usar outro caminho de síntese.
- Rótulos semânticos em gráficos devem distinguir esquemas ilustrativos de componentes efetivamente estimados. A cor de um espectrograma representa intensidade, não a identidade automática de cada fonte.
- Separação e sincronização da letra são etapas diferentes.
- Usar áudio e texto próprios ou autorizados, como já previsto no documento-base.

## Legenda curta para a publicação

You have one audio file.
You want everything except the singer.
Where do you start?

Vocals and instruments share frequencies, so filtering can damage both.

This video follows the path from a recording to karaoke: a spectrogram, source separation, reconstructed accompaniment, and synchronized lyrics.

Fourier analysis helps reveal the mixture. A source-separation model estimates its components.

Listen to the before-and-after. Can you still hear traces of the singer?

#SignalProcessing #AudioEngineering #MachineLearning

## Carrossel complementar

Manter o carrossel técnico de 6–8 páginas do anexo. Nele entram a definição da STFT, a máscara tempo-frequência, a ISTFT, a equação da sincronização e os limites de cada etapa. O vídeo entrega a experiência e a intuição; o carrossel desenvolve as equações.

## Skills e referências de apoio

A skill local **find-skills** foi aplicada antes do processamento para descoberta e verificação de recursos. A pesquisa comparou **media-use** e **remotion-best-practices**: a primeira contém orientação operacional para mídia/transcrição; a segunda atende implementação e renderização. Nenhuma delas substitui a observação das referências. Não foi necessário instalar software ou conectar serviços para esta revisão.

Método e fontes primárias estão em [karaoke-video-reference-methods.md](research/karaoke-video-reference-methods.md), incluindo o [guia de vídeo do LinkedIn](https://www.linkedin.com/business/talent/blog/talent-acquisition/how-create-videos-for-linkedin-feed) e [TikTok Creative Codes](https://ads.tiktok.com/business/en-US/creative-codes). Os Creative Codes orientam anúncios; não estabelecem garantia de retenção orgânica para esta publicação.
