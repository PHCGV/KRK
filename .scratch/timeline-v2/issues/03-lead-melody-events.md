# Eventos da melodia principal

Status: ready-for-human

Produzir eventos monofônicos a partir de pYIN e TorchCrepe sem tratar
concordância entre detectores como verdade musical.

## Answer

O contrato `krk.melody/v1`, fusão, filtros e segmentação estão implementados.
O sinal controlado de 440 Hz passou. A execução real de MIRROR gerou 55 eventos,
com 60,56% de divergência/ambiguidade e apenas 6,86% de frames elegíveis;
backing vocal e referência independente ainda exigem homologação humana.

## Comments

Eventos não aprovados permanecem ocultos da prévia normal.

Em 09/10/2026, o parser local também passou a aceitar charts UltraStar v1 como
notas MIDI nominais temporizadas, exigindo seleção de voz em duetos e rejeitando
timing fora da gravação. A pesquisa de referência não encontrou chart público
verificável para o SHA exato de MIRROR; a acurácia real continua inconclusiva e a
revisão auditiva do candidato D ainda está pendente.
