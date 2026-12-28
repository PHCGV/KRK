# ADR 0002 — Letras externas como referência experimental

## Status

Aceito para a preparação local da etapa 2; não é autorização de distribuição.

## Contexto

O reconhecimento automático de `MIRROR` omitiu trechos e produziu texto
incompatível com a letra publicada. O usuário forneceu a página do Genius como
referência e autorizou a pesquisa para este projeto pessoal. A consulta de uma
página pública não prova licença para copiar, redistribuir ou re-hospedar a letra.

## Decisão

Adicionar provedores explícitos e allowlisted (`workers/lyrics.py`) e um comando
de importação hash-keyed (`scripts/import_lyrics.py`). O manifesto preserva URL,
provedor, hash da gravação e condições de uso. O campo `authorized` permanece
`false` para texto externo até existir autorização verificável do titular ou
acordo do provedor. A preparação pode ler esse texto somente em modo técnico,
marcando a saída como experimental e mantendo a faixa bloqueada.

O Genius fornecido pelo usuário é uma referência experimental local. O Uta-Net
continua allowlisted apenas para identificação/entrada fornecida pelo usuário:
o fetch automático retorna `provider-restricted`, pois seus termos não autorizam
raspagem ou cache automatizado.

O conteúdo baixado fica apenas no armazenamento local ignorado pelo Git; nenhum
texto integral é incluído em código, documentação ou relatório versionado.

## Alternativas consideradas

- Usar somente ASR: rejeitado porque não corrige omissões e alucinações já
  observadas.
- Copiar uma letra de um site sem proveniência: rejeitado por não preservar a
  identidade da gravação nem as condições de uso.
- Marcar a letra externa como autorizada: rejeitado porque confundiria
  permissão do usuário para testar com licença de redistribuição.

## Consequências

O alinhamento experimental pode usar uma referência textual exata e o catálogo
mostra a origem e a incerteza. A publicação `Pronta` continua dependente de
revisão de precisão, tempos, leitura e melodia. O provedor deve ser substituído
ou desativado se o titular exigir remoção.
