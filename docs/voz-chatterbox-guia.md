# Sua voz no Chatterbox Multilingual — primeiro teste em inglês

Preparado em 2026-11-02. Este guia prepara a narração do vídeo de karaokê; não altera o roteiro aprovado, o áudio musical ou o vídeo existente.

## Como funciona

O primeiro teste usa clonagem por referência (zero-shot): uma gravação sua, o texto desejado e o idioma `en`. Não exige treinamento nem gera automaticamente um novo conjunto de pesos exclusivo da sua voz. Guarde a referência para reutilizá-la nas próximas gerações.

Fontes: [repositório oficial](https://github.com/resemble-ai/chatterbox), [implementação multilingual](https://github.com/resemble-ai/chatterbox/blob/master/src/chatterbox/mtl_tts.py).

## 1. Gravação de referência

Grave três tomadas separadas do texto abaixo, com aproximadamente 20 segundos cada, no tom que deseja para o vídeo. O tempo é uma orientação prática para este teste, não um requisito universal do modelo.

> A familiar song can hide a surprisingly complex mixture of sounds. Listen closely to the voice, the rhythm, and the instruments around it. In this video, we will explore what happens when we try to separate them.

- Leia em inglês com seu sotaque natural, sem imitar outro locutor.
- Mantenha energia, volume e distância do microfone consistentes.
- Grave sem música, efeitos, eco perceptível ou outras pessoas falando.
- Comece a falar logo após iniciar; evite uma longa introdução silenciosa.
- Prefira guardar o original em WAV quando disponível; não converter um arquivo comprimido para WAV esperando recuperar qualidade.
- Nomeie as tomadas `reference-en-01.wav`, `reference-en-02.wav` e `reference-en-03.wav` se esse for o formato gravado. Preserve a extensão real.

Escolheremos a tomada mais limpa. Se necessário, separaremos um recorte contínuo de cerca de 10 segundos para comparar os resultados. O código atual usa os primeiros 6 e 10 segundos em partes do condicionamento, além de outra representação da voz; por isso, o começo da gravação precisa estar bom. Não é preciso gravar minutos para esse primeiro teste. Esses detalhes podem mudar conforme a versão.

## 2. Texto para gerar no primeiro teste

Este texto é diferente do texto gravado de referência:

> One audio file. How do you keep the band and remove the singer? The recording contains vocals and instruments mixed together into a single signal.

Avaliar: semelhança com sua voz, pronúncia, pausas, palavras omitidas ou repetidas e ruídos no início/fim. Comparar também com você lendo o mesmo texto naturalmente, se disponível. Não avaliar apenas se o áudio parece uma voz humana.

## 3. Opção sem instalação: demonstração oficial

Abra o [Space oficial da Resemble AI](https://huggingface.co/spaces/ResembleAI/Chatterbox-Multilingual-TTS).

1. Selecione o idioma `en` **antes** de enviar sua gravação: a interface de referência do projeto substitui o áudio ao mudar o idioma.
2. Envie uma das suas tomadas em Reference Audio; confirme que não permaneceu a voz de exemplo.
3. Cole somente o texto curto de teste.
4. Comece com os controles padrão. Na interface oficial de referência: Exaggeration `0.5`, CFG/Pace `0.5`, Temperature `0.8`.
5. Gere e baixe o resultado. Compare as três tomadas usando o mesmo texto e os mesmos parâmetros; uma seed fixa, por exemplo `42`, ajuda na comparação, sem garantir reprodução idêntica em todo hardware/versão.

Essa opção envia a gravação ao serviço hospedado; não é processamento local. Não se presume que o Space execute a mesma revisão do repositório ou V3. Filas e disponibilidade variam.

Fonte da interface e seus valores: [multilingual_app.py](https://github.com/resemble-ai/chatterbox/blob/master/multilingual_app.py).

## 4. Execução local

Na consulta inicial dentro do isolamento: Python 3.14.8; PyTorch 2.14.0+cu130; `torch.cuda.is_available()` retornou `False`; `nvidia-smi` não conseguiu se comunicar com o driver. A verificação posterior fora do isolamento encontrou uma NVIDIA RTX 4050 Laptop com 6 GB e driver funcionando. A consulta inicial não demonstrava defeito no driver.

Na execução das tomadas recebidas, foi encontrado Python 3.11.13 em `/home/city/.local/share/uv/python/cpython-3.11.13-linux-x86_64-gnu/bin/python3.11` e criado um ambiente isolado. As primeiras duas sínteses foram realizadas com PyTorch/torchaudio 2.6.0+cpu. Na segunda rodada, o runtime foi atualizado para 2.6.0+cu124 e a síntese CUDA foi verificada na RTX 4050 Laptop, sem alterar os ambientes principais do projeto.

O ambiente e os pesos agora ficam em `.local/chatterbox/` no disco, com os aliases de `/tmp/krk-chatterbox-*` preservados como links. `/tmp` é armazenado em memória neste computador e não é o destino adequado para os arquivos grandes. A instalação já foi realizada neste workspace; os comandos abaixo são um exemplo inicial, não precisam ser repetidos sobre o ambiente pronto.

Usar um ambiente isolado. O projeto declara ter desenvolvido/testado com Python 3.11. Não substituir o PyTorch do projeto principal para fazer este teste. CPU é um caminho previsto no aplicativo, mas sua velocidade não foi medida aqui.

Exemplo de instalação **a executar somente após disponibilizar Python 3.11**, em caminhos novos. Estes comandos não foram executados:

```bash
python3.11 -m venv /tmp/krk-chatterbox-venv
/tmp/krk-chatterbox-venv/bin/python -m pip install --upgrade pip
git clone https://github.com/resemble-ai/chatterbox.git /tmp/krk-chatterbox-src
/tmp/krk-chatterbox-venv/bin/python -m pip install /tmp/krk-chatterbox-src
CHATTERBOX_MULTILINGUAL_T3_MODEL=v3 /tmp/krk-chatterbox-venv/bin/python /tmp/krk-chatterbox-src/multilingual_app.py
```

O primeiro carregamento baixa pesos da internet e requer espaço em disco. Abra o endereço local informado pelo Gradio. Não habilitar compartilhamento público para este teste.

No código consultado, V3 precisa ser selecionado explicitamente: o aplicativo e a classe ainda usam V2 por padrão. Para integração por Python, o carregamento é `ChatterboxMultilingualTTS.from_pretrained(device="cpu", t3_model="v3")` ou `device="cuda"` quando CUDA estiver efetivamente disponível, e a geração recebe `language_id="en"` e `audio_prompt_path` com a gravação própria. A instalação e geração local em CPU foram verificadas com as tomadas recebidas.

## 5. Narração completa após aprovar a voz

Gerar cada bloco abaixo separadamente, reutilizando a referência escolhida. São as falas do roteiro revisado existente. Os tempos serão ajustados à duração real das falas e às pausas de demonstração, antes de concluir introdução e encerramento.

1. One audio file. How do you keep the band and remove the singer?
2. The recording contains vocals and instruments mixed together into a single signal.
3. The Short-Time Fourier Transform reveals how its frequency content changes over time.
4. But vocals and instruments overlap. Removing a frequency band can damage both.
5. A source-separation model estimates the vocals and accompaniment. We then reconstruct the accompaniment as audio.
6. Then we align the lyrics in a separate step, so each line appears when it is sung.
7. Listen again. Can you still hear traces of the singer?

O aplicativo de referência limita cada geração a 300 caracteres; cada bloco acima cabe nesse limite. Gerar o roteiro inteiro de uma vez nessa interface cortaria o texto. Ouvir cada arquivo antes de montar a narração final. As demonstrações de Marshall Maximizer devem manter os intervalos sem fala previstos no roteiro.

## Estado

Primeira rodada: quatro tomadas recebidas e dois testes locais, posteriormente rejeitados pelo usuário por naturalidade, identidade vocal e sotaque. Arquivos e parâmetros em [voice-clone/README.md](../brag-output/voice-clone/README.md).

Segunda rodada: cinco novas tomadas recebidas; comparação entre referência em inglês, transferência português → inglês e controle em português, com ajustes distintos e execução local na GPU. Detalhes em [voice-clone-v2/README.md](../brag-output/voice-clone-v2/README.md). Não foi usado um serviço remoto de clonagem. Transcrição correta não aprova a identidade da voz: a avaliação de timbre, naturalidade e sotaque depende da escuta do usuário antes da narração completa.

Escolha posterior do usuário: **manter B**, gerado a partir da tomada em português de 14:05:07, para preservar a naturalidade e sua forma pessoal de falar inglês como segunda língua. Perfil aprovado em [voice-profile-b.json](../brag-output/narration/voice-profile-b.json): Chatterbox Multilingual V3, `language_id=en`, `exaggeration=0.3`, `cfg_weight=0`, `temperature=0.65`, seed 42. Reutilizar também a referência e as versões fixadas nesse arquivo; não substituir por uma voz inglesa nativa.
