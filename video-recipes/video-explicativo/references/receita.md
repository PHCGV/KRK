# Receita do vídeo explicativo aprovado

Modelo aprovado em 02/11/2026: “FICOU PERFEITO! BOA!”. Referência exata: `../assets/approved/brag.mp4`. Fonte editável: `../assets/approved/work/composition.template.html`. O exemplo tem 64 segundos; essa duração não é uma obrigação para outros assuntos.

## Linguagem narrativa

Uma pergunta concreta abre uma transformação observável. O espectador acompanha um objeto evoluir: arquivo → sinal → análise → operação → resultado. A voz explica o que muda; gráficos e pequenas contas mostram por que muda. O projeto fornece o exemplo; o assunto é o fenômeno explicado, sem relato de desenvolvimento do projeto.

Vídeo inteiramente gráfico, sem apresentador, narrado em inglês com a voz B do usuário e sua maneira de falar inglês como segunda língua. Legendas em japonês e português aparecem juntas. A trilha genérica original acompanha desde o primeiro instante. Abertura visual suave, pergunta legível no primeiro quadro e conclusão completa, com cartão final estável.

Essas escolhas são padrões pessoais. Um novo pedido pode mudar tema, duração, idioma ou formato.

| Tempo do exemplo | Função | Apresentação |
| --- | --- | --- |
| 0–4 s | Gancho | “How does a song become karaoke?”, onda crescendo, batida desde o início |
| 4–10 s | Objeto familiar | Um arquivo contém a banda inteira |
| 10–16 s | Modelo mínimo | Soma de fontes; pequena conta numérica |
| 16–25 s | Mostrar o invisível | Espectrograma/STFT; parâmetros calculados |
| 25–33 s | Obstáculo | Frequências compartilhadas; filtro afeta duas fontes |
| 33–43 s | Processo | Estimar componentes e reconstruir áudio |
| 43–48 s | Evidência | A/B original/instrumental, sem trilha adicional |
| 48–56 s | Aplicação | Letra/tempo alinhados; relação matemática |
| 56–60 s | Observação | Convite para ouvir resíduos da voz |
| 60–64 s | Conclusão | Transformação completa e encerramento estável |

Em outro tema, preserve essas funções e adapte tempos à voz real. Cada cena avança uma ideia. Reutilize o objeto visual e as relações de cor para dar continuidade. A referência é a explicação por gráficos do vídeo de muro de arrimo. Use easing cúbico e movimentos com começo e fim claros. Transição de referência: 0,65 s; os primeiros 40% retiram o conteúdo antigo e os 60% restantes introduzem o novo, reduzindo sobreposição.

O texto da postagem deve ser curto e ter um gancho específico. A demonstração sustenta o interesse. Evite introdução genérica à disciplina.

## Identidade visual

Canvas 1080 × 1920. Cores: papel `#efede7`, branco `#fbfaf7`, azul escuro `#172d47`, texto secundário `#687689`, linhas `#d7d9d7`, azul `#2462de`, coral `#e56c4b`, azul claro `#e0e8f8`, fundo escuro `#102039`.

Fontes incorporadas em `assets.json`: Geist (títulos/texto), Geist Mono (parâmetros/rótulos), Noto Sans CJK (japonês). Licenças acompanham a composição. O subconjunto japonês cobre o texto atual: ao mudar legendas, gere outro subconjunto ou incorpore fonte CJK completa e confira caracteres ausentes.

| Elemento | Referência em pixels |
| --- | --- |
| Margens | x = 88 a 992; largura útil 904 |
| Marca discreta | x = 88, baseline y = 118; adapte “SOUND, UNPACKED.” ao tema |
| Capítulos | y = 211, altura 57; três blocos de 292 |
| Título | baselines y = 380/490; Geist 94, peso 650 |
| Subtítulo | baseline y = 570; Mono 24 |
| Gráfico | x = 88, y = 692, 904 × 620; raio 32 |
| Equação e conta | faixa y = 1320–1500 |
| Japonês | 36; baselines 1558/1602 ou 1580 para uma linha |
| Separador | x = 205–875, y = 1620 |
| Português | 36; baselines 1662/1704 ou 1683 para uma linha |
| Progresso | y = 1750; cronômetro y = 1820 |

Legendas: japonês acima, português abaixo, mesmos tempos, até duas linhas por idioma. Faça quebras manuais; redução automática da fonte é proteção final. O japonês do exemplo ainda não teve revisão nativa.

Foram removidos por pedido do usuário: “Draft”, “Audio explainer”, “Generated audio sample” e a marca “Signals & Systems”. Preserve a apresentação limpa. Identificações necessárias à honestidade da demonstração, como “illustrative”, permanecem próximas ao dado correspondente.

## Mixagem aprovada

| Decisão | Padrão |
| --- | --- |
| Voz | B; referência, identidade, cadência e ganho preservados |
| Música | Genérica original, 120 BPM; bateria, baixo, chimbal, arpejos |
| Entrada | Primeiro tempo; fade de 80 ms para evitar clique |
| Falas | Voz aproximadamente 11 dB RMS acima da música, por trecho completo |
| Entre falas | Música contínua; referência RMS 0,030 em amplitude linear |
| Ducking | Rampa de 200 ms antes e 350 ms depois das falas |
| A/B do exemplo | 43–48 s; mesmo excerto comparado, sem trilha por cima |
| Final | Fade musical de 1 segundo |
| Master | Estéreo 48 kHz; pico do exemplo −8,15 dBFS |

11 dB é o ponto de partida aprovado para esta voz/trilha, não garantia universal de inteligibilidade. Escute em volume normal e alto-falante pequeno. Música quase inaudível nas falas já foi rejeitada: o ritmo precisa ser percebido desde o início. Corrija a relação entre pistas antes de aumentar a voz. Amplificação excessiva já fez a voz parecer grave/pesada. Pitch, velocidade e articulação não corrigem volume.

`narration.wav`, `music.wav` e `mixed.wav` preservam voz, trilha com A/B e master separadamente. “Marshall Maximizer” não integra esta versão. O exemplo genérico e seu instrumental são sintéticos/didáticos; a separação mostrada não é inferência real de modelo.

## Cálculos e rigor

No exemplo: `x[n] = v[n] + a[n]`; uma amostra dá `0,184 + 0,026 = 0,210`. STFT com `fs=24000 Hz`, `N=1024`, `H=128`: bins de `23,4375 Hz`, salto `5,333 ms`, janela `42,667 ms`, sobreposição `87,5%`.

Fourier descreve a mistura; a máscara é uma etapa distinta de estimação. `0,8 × 0,25 = 0,20` é ilustração identificada. ISTFT reconstrói áudio; alinhar letras é outra etapa. O teste STFT/ISTFT sem modificação verifica reconstrução numérica, não qualidade de separação.

Para novos assuntos, derive equações e números dos dados usados. Associe uma equação e uma pequena conta ao gráfico daquele instante. Distinga valores medidos, estimados e hipotéticos. O [roteiro original](original-outline.md) é fonte histórica, sujeito às revisões posteriores registradas nesta receita.

## Reutilizar

Peça: “Use $video-explicativo para criar um vídeo sobre [tema], no mesmo estilo aprovado do karaokê. Use [fonte/projeto] como base e explique [pergunta ou transformação].”

O pacote inclui vídeo aprovado, fontes editáveis, pistas, legendas, voz B e licenças. `manifest.json` verifica integridade. Consulte [produção](producao.md) para comandos e [voz B](voz-b.md) para síntese. Ambiente Python e pesos de vários GB não estão incluídos.
