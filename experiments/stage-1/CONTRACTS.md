# Contratos experimentais v1

`schema: "krk.stage1/v1"` identifica o contrato. JSON não aceita NaN/Infinity.
Frequência ausente é `null`. Datas de execução são UTC; tempos musicais são
segundos relativos ao início da gravação, incluindo silêncios.

| Documento | Campos e invariantes |
| --- | --- |
| Corpus | `kind: corpus`, `tracks[]`: ID SHA-256, hash, arquivo relativo, bytes, `media`, `decode`, autorização, gravação, idioma, split, revisão e características. |
| Referência | `kind: reference`, `track_id`, `version`, `reviewed`, `reviewer`, `duration`, `text_file`, três `excerpts`, `words`, `melody`, `reading`, `uncertainties`, `negative_candidates`; `note_events` requer `note_reference` v1 independente, revisado e ligado ao SHA-256 exato da gravação e do arquivo-fonte. |
| Letra conhecida | `kind: lyrics`, `authorized`, `source`, `version`, `text_file`. Campos adicionais são rejeitados para impedir entrada acidental de anotações. |
| Execução | `kind: execution`, etapa, comando, identidade completa das entradas/ambiente, status, exit code, duração, métricas de recurso e artefatos com hashes. |
| Eventos | JSONL com `event` (`start`, `complete`, `cancelled`, `error`) e `elapsed_seconds`. Saída/progresso nativo do modelo fica em stdout.log, sem percentuais inventados. |
| Artefato | `kind: artifact`, etapa, `time_base: recording-start-seconds`, versões dos pacotes e payload da etapa. |
| Previsão | `kind: prediction`, `track_id`, `version`, `duration`, `words`, `melody`, `reading`, decisão. Importável na interface. |
| Eventos melódicos | `melody_contract: krk.melody/v1`, `melody_events[]` com `start`, `end`, curva de `f0_hz`, confiança nativa, `lead_status` e `eligibility`. Frames brutos continuam em `krk.pitch-frame/v2`; eventos ambíguos ou sem voz principal não são elegíveis. |
| Resultado | `kind: result`, idioma, voz sintetizada, split, caminho, configuração, estágios, métricas, decisão e caminhos dos artefatos. `purpose` distingue `technical-validation` de `final-validation`; `technical_status` indica conclusão estrutural. Comparações são anexadas depois da preparação. |
| Congelamento | `kind: frozen-experiment`, corpus, configurações sem caminhos nativos, hashes de código/modelos/referências/assets e runtimes por sistema. |
| Áudio ao vivo | `kind: live-metrics`, referência/versionamento, configuração 70/30 ou pesos escolhidos, calibração, dispositivo, cenário, medidas e resultados por trecho. Nunca PCM. |

Exemplos de elementos de anotação (somente demonstrativos):

```json
{
  "words": [{"text": "teste", "start": 1.0, "end": 1.5}],
  "melody": [{"t": 1.0, "f0": 440.0, "confidence": 1.0}, {"t": 1.01, "f0": null, "confidence": 0.0}],
  "reading": [{"text": "日本", "reading": "ニホン", "start": 1.0, "end": 1.5, "reviewed": true}],
  "uncertainties": [{"start": 4.0, "end": 5.0, "reason": "coro sem voz principal isolável"}],
  "negative_candidates": [{"type": "wrong-version", "path": "negatives/versao.txt", "reviewed": true}]
}
```

Os trechos têm `kind` (`representative`, `difficult`, `transition`), `start`,
`end` e `reviewed`. Marque `instrumental: true` nos trechos explicitamente anotados
sem canto para medir texto alucinado. A comparação exclui regiões de incerteza.
Melodia deve ser amostrada densamente (recomendação: 10 ms); comparação usa até
50 ms de distância entre amostras, sem realinhar a performance. Pitch ao vivo usa
janela com tempo central e cobertura temporal de 60 ms, excluindo confiança <0,5.

O worker de preparação pode executar pYIN e TorchCrepe sequencialmente no vocal
separado. TorchCrepe usa Viterbi, rejeição de silêncio e histerese; a política
de RMS, confiança, concordância entre detectores e segmentação é versionada.
Concordância entre detectores apenas torna um candidato menos ambíguo; não é uma
referência musical independente nem aprovação da voz principal.

WER/CER usam normalização NFKC e caixa, removendo pontuação; japonês usa caracteres.
Timings são comparados nas fronteiras textuais compartilhadas, sem inventar tempos
internos quando japonês é segmentado de forma diferente. Melodia reporta cents
absolutos e, separadamente, cents invariantes a oitavas. Leitura gerada por
dicionário permanece `reviewed: false` e não é referência verdadeira.

Uma referência com `note_events` só pode ser comparada quando declara origem,
alvo e proveniência auditável. O `track_id` deve ser `sha256:<64 hex>`;
`note_reference.recording_sha256` deve ser o mesmo hash sem prefixo. A comparação
também exige que `prediction.track_id` seja idêntico, evitando pontuar notas de
outra gravação ou masterização. `source_sha256` identifica o arquivo do chart ou
da anotação, não a gravação. `independent: true` é uma declaração revisada, não
uma prova automática de independência.

```json
{
  "track_id": "sha256:<hash SHA-256 da gravação>",
  "note_reference": {
    "schema": "krk.note-reference/v1",
    "recording_sha256": "<mesmo hash sem prefixo>",
    "source_type": "human-annotation",
    "source": "referencia-notas.json",
    "source_sha256": "<hash SHA-256 do arquivo-fonte>",
    "rendition": "studio",
    "target": "nominal-vocal-notes",
    "independent": true,
    "reviewed": true,
    "reviewer": "revisor identificado"
  },
  "note_events": [{"midi": 69, "start": 1.0, "end": 1.5}]
}
```

Alvos aceitos: `nominal-vocal-notes` (notas nominais de chart/partitura) e
`observed-vocal-f0` (frequência fundamental anotada da execução). Não comparar
esses alvos como se fossem equivalentes: slides, vibrato e ornamentações fazem
com que o F0 observado varie em torno da nota nominal.

O parecer `evidence/review.json` usa este formato por capacidade. Paths são
relativos à pasta do parecer e não podem sair dela:

```json
{
  "capabilities": {
    "melody": {
      "decision": "inconclusive",
      "reviewer": "responsável pela avaliação",
      "reason": "apenas sinais controlados; canto real pendente",
      "files": [{"path": "ensaio.json", "sha256": "hash SHA-256 real do arquivo"}]
    }
  }
}
```

Capacidades obrigatórias: `corpus`, `separation`, `text`, `alignment`, `reading`,
`melody`, `live-capture`, `resources-linux-8gb`, `resources-windows-8gb`, `offline`.
Cada parecer precisa de revisão e evidências acessíveis/inalteradas. Não declare
`approved` para capacidades que os arquivos não demonstram.

## Ensaios técnicos

`--technical` é uma opção explícita de execução, não uma alteração da autorização
do corpus. Permite somente `split: calibration`, sem congelamento. Registra
`metadata_warnings`, o estado original da autorização e o idioma candidato usado.
Letras podem manter revisão pendente, mas somente texto/proveniência entram no
worker; tempos, notas e leituras revisadas continuam proibidos como entrada.

`technical_status: completed` exige seis etapas concluídas. `partial` indica
subconjunto concluído; falhas/cancelamentos são distintos de `not-run`.
Mesmo após conclusão técnica, `decision` permanece `inconclusive`; um eventual
resultado dos filtros aparece separadamente em `quality_filter_decision`.
O relatório exclui ensaios técnicos da comprovação de reservas/benchmarks finais.

Cada benchmark recebe um `benchmark.id` comum às três repetições. Faixa,
configuração, sistema, caminho e congelamento também precisam coincidir.
