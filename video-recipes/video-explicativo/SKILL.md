---
name: video-explicativo
description: Crie ou revise vídeos técnicos com gráficos animados seguindo o modelo de karaokê aprovado pelo usuário, inclusive ao adaptar essa receita a outros temas e projetos.
---

Use a receita pessoal aprovada em 02/11/2026. Novas instruções do usuário prevalecem sobre os padrões do modelo.

1. Leia [a receita](references/receita.md) para manter linguagem visual, ritmo, legendas e mixagem aprovados. Veja `assets/approved/storyboard.jpg` e, quando necessário, o vídeo ou HTML dessa pasta.
2. Crie uma cópia com `python <skill>/scripts/init_video.py <destino-novo> --topic "<tema>"`. O comando copia o exemplo completo; **o conteúdo ainda precisa ser adaptado**. Preencha o `brief.json` gerado.
3. Adapte explicação, gráficos, dados, equações, narração e ambas as legendas. Preserve a identidade do modelo, não o conteúdo de karaokê. Leia [produção](references/producao.md) ao editar/renderizar e [voz B](references/voz-b.md) ao gerar novas falas.
4. Verifique áudio, cálculos, legendas, cenas e transições antes de entregar MP4, HTML independente, capa, storyboard e SRTs. Renderize em série e com baixa prioridade; mantenha 1080 × 1920 a 30 fps, salvo nova orientação.

`assets/approved` é a referência congelada, não o diretório de edição. `assets/voice-b` contém a referência pessoal e os controles de voz aprovados; mantenha esses áudios locais. Autorização para criar um vídeo não implica publicar a referência de voz.

Verifique a integridade com `python <skill>/scripts/check_package.py`.
