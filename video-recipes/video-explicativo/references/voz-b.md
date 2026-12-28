# Voz B preservada

`../assets/voice-b/profile.json` guarda os parâmetros. `reference.wav` é a tomada pessoal em português; `approved-en.wav` é o inglês escolhido; `approved-pt.wav`, o controle em português. Preserve essa referência.

O usuário escolheu B por naturalidade, identidade e sensação de inglês como segunda língua. Clareza sem forçar sotaque nativo. A voz anteriormente grave/pesada foi corrigida na mixagem: a pista aprovada atual não recebeu alteração de pitch, velocidade ou nova síntese.

Chatterbox Multilingual V3: `language_id=en`, `exaggeration=0.3`, `cfg_weight=0.0`, `temperature=0.65`, seed 42. Snapshot e commit estão no profile. A mesma seed não garante áudio idêntico entre ambientes/hardware.

Para o mesmo texto, reutilize `assets/approved/work/narration.wav`, com ganho final aprovado. Para novas falas, sintetize blocos curtos com pontuação natural e compare ao controle B. Faça uma amostra primeiro quando houver incerteza. Mantenha termos técnicos corretos; não use inglês errado ou grafias fonéticas para impor sotaque.

## Ambiente e execução

No projeto original: `.local/chatterbox/krk-chatterbox-venv` (Python 3.11, torch 2.6/CUDA 12.4) e pesos `.local/chatterbox/krk-chatterbox-hf`. Esses diretórios grandes não foram copiados. Em outra máquina, prepare ambiente compatível e snapshot registrado. Editar/renderizar o exemplo não requer esse modelo.

Crie JSON com lista de blocos `{"id":"01-intro","text":"English narration here."}`, IDs únicos e até 300 caracteres por bloco:

```bash
/caminho/venv/bin/python <skill>/scripts/generate_voice.py \
  --runtime /caminho/chatterbox \
  --script /caminho/blocos.en.json \
  --output /caminho/novas-falas
```

Runtime: `krk-chatterbox-hf/hub/models--ResembleAI--chatterbox/snapshots/<snapshot>`. Geração local, uma instância, duas threads CPU, blocos sequenciais. Produz WAVs crus e registro; não altera automaticamente ganho, velocidade ou pitch. Execute separadamente do render pesado.

Alinhe blocos aos tempos de cena em pista estéreo 48 kHz, com silêncio entre falas. Ajuste nível comparando ao controle. A preparação antiga normalizou blocos para −18 LUFS/−3 dBTP, somou 1 dB e depois reduziu 4 dB na voz. Esse histórico não é regra universal de normalização: a referência é a pista final junto à música.

[Notas históricas da sessão](voice-session-notes.md) registram instalação/testes. Caminhos antigos documentam a sessão; arquivos relativos empacotados e profile são a referência portátil atual.
