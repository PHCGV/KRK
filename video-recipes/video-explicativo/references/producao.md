# Produzir a partir da receita

## Cópia de trabalho

`<skill>` é a pasta que contém `SKILL.md`. O pacote usa caminhos relativos e pode ser movido. O destino precisa ser novo:

```bash
python <skill>/scripts/check_package.py
python <skill>/scripts/init_video.py /caminho/novo-video --topic "Tema do vídeo"
```

O comando copia o exemplo editável, não cria conteúdo para o novo tema. Preencha `brief.json`. MP4/storyboard de referência permanecem na skill para evitar cópia desnecessária.

## Adaptar

1. Registre pergunta, público, fontes, demonstração, cálculos e encerramento no brief. O projeto é base para ensinar um fenômeno. Adapte marca, capítulos, título HTML e texto de acessibilidade do canvas.
2. Edite `work/composition.template.html`: `starts`, títulos, subtítulos, desenhos e `mathDetail`. Animações são funções puras de tempo, com `window.VIDEO`, `window.seek(t)` e `window.ready` aguardando fontes/imagens.
3. Troque dados/fórmulas em `work/assets.json`. `work/math_assets.py` gera as seis equações e contas do exemplo de karaokê; adapte-o ao tema. Use PNGs transparentes de alta resolução ou vetor. Recalcule dados/espectrogramas quando o áudio mudar.
4. Grave ou sintetize os blocos da nova [narração B](voz-b.md), alinhando-os em `work/narration.wav`, com textos e tempos reais em `narration-schedule.json`. Adapte cenas às falas. Reutilize a pista antiga somente se o texto for o mesmo.
5. Edite `captions` (JA) e `captionsPt` (PT) em `assets.json`: cada cue é `[inicio, fim, [linha1, linha2_opcional]]`. Pares com mesmos tempos, até duas linhas. Exporte com `python work/export_captions.py`. Renove a fonte japonesa para novos caracteres.

O starter é fiel aos 64 s aprovados. Se mudar duração, atualize juntos: `window.VIDEO`, slider, limites/cenas, geradores/áudio, brief, contrato de duração e `N`/`-t` do renderer. `N = round(duração × fps)`. Adapte tempos dos stills e teste de seek. Os nomes `brag.*` são apenas o contrato de saída herdado.

Para atualizar os caracteres japoneses sem baixar fontes, use `nice -n 10 python <skill>/scripts/refresh_japanese_font.py /caminho/novo-video/work/assets.json --extra-text "rótulos japoneses extras"`. A fonte CJK completa acompanha o pacote; esta operação precisa de fontTools e Brotli. Depois execute `pack.py` novamente. `work/synth_example.py` preserva o gerador dos três áudios didáticos de quatro segundos, sem gerar voz.

## Mixar e empacotar

Para reproduzir o exemplo sem GPU/modelos:

```bash
cd /caminho/novo-video
nice -n 10 python work/groove.py
nice -n 10 python work/prepare.py
nice -n 10 python work/pack.py
```

`prepare.py` lê a própria narração da cópia, sem dependência de versões antigas. `groove.py` sintetiza 64 s a partir do acompanhamento incorporado de 4 s. A comparação A/B 43–48 s é específica do exemplo: adapte ou retire em outro tema. Preserve música contínua sob as falas. Risco de clipping exige ajuste deliberado e nova escuta. `pack.py` incorpora fontes, dados e áudio no HTML; a reprodução final funciona sem rede.

## Renderizar sem travar o computador

Dependências: Python com NumPy, SciPy, Pillow, Matplotlib; FFmpeg/ffprobe com libopenh264, AAC, libmp3lame; Node com WebSocket global (aprovado: v26.5.0); Google Chrome. Síntese de voz é separada/opcional. Scripts não instalam dependências nem baixam pesos automaticamente.

As versões efetivamente usadas, incluindo os pacotes do ambiente de voz, foram registradas em [environment.json](environment.json). O registro descreve o ambiente de referência; os scripts de edição não precisam carregar o ambiente de IA.

```bash
nice -n 10 node work/render.mjs stills
nice -n 10 node work/render.mjs
```

Inspecione stills antes do render completo e gere storyboard com quadros representativos. O renderer usa Chrome local/CDP, um worker, duas threads de raster/encoder, baixa prioridade herdada e pausa de 10 ms por frame. Qualidade: 1080 × 1920, 30 fps, JPEG 95, H.264 ~8 Mbps, yuv420p, AAC 192 kbps/48 kHz estéreo. `scale=in_range=pc:out_range=tv` preserva as cores na codificação. A capa vem do instante zero e é o primeiro quadro, sem acrescentar duração. Estabilize o encerramento antes do último quadro.

Use perfil Chrome exclusivo da cópia, nunca o pessoal. Em outro sistema, adapte `/usr/bin/google-chrome`. O navegador abre HTML local, mas a sandbox pode exigir permissão para a porta local de depuração. O bloco `finally` encerra Chrome. Renderize em série; preserve resolução/fps. Uma revisão somente de áudio permite remux sem renderizar gráficos de novo.

## Conclusão verificável

- Inspecionar pergunta, gráficos, contas, transições e encerramento; conferir cortes, contraste e caracteres CJK.
- Ouvir abertura, todas as falas, demonstrações e final; música perceptível, voz clara, sem estalos/clipping.
- Medir relação entre pistas separadas: referência de 11 dB RMS por fala. Texto inalterado exige preservar a voz aprovada.
- Verificar cálculos contra dados e identificar ilustrações.
- Conferir legendas simultâneas na imagem e exportar SRT EN/JA/PT.
- Testar seek fora de ordem, capa/frame zero, duração, resolução, fps e frames com ffprobe. Decodificar inteiro: `ffmpeg -v error -i brag.mp4 -f null -`.
- Entregar MP4, HTML, capa, storyboard, SRTs e fontes editáveis com registro das verificações. Checks arquivados certificam o exemplo aprovado, não uma nova edição.

Licenças MIT dos dois repositórios de referência e OFL das fontes: `assets/approved/work/licenses`. Áudios pessoais ficam locais. Uma nova música externa exige sua própria verificação de uso; esta receita não concede direitos sobre ela.
