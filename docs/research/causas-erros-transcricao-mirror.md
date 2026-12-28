# Causas possíveis dos erros de transcrição em MIRROR

Pesquisa e conferência local de 06/12/2026. O melhor ensaio de segmentação do KRK obteve **72,30% de erro por caractere** contra a letra candidata salva do Genius. O resultado mede divergência textual na mesma gravação. A causa de cada erro ainda depende de revisão por escuta. [Ensaio de segmentação](melhorias-reconhecimento-de-canto.md#ensaio-local-controlado)

## Efeitos demonstrados em MIRROR

**O descarte por silêncio suprimiu a saída.** Nos primeiros 30 s do mesmo vocal separado, o Whisper Small emitiu zero segmentos com o limiar padrão e sete quando apenas esse limiar foi desativado. Seis tinham baixa confiança. Na faixa inteira, a recuperação seletiva reduziu as omissões de 569 para 400, mas acrescentou trocas e inserções suficientes para subir de 74,75% para 75,64% de erro. O primeiro teste isola a influência do limiar sobre a emissão de texto. Os dois testes ainda precisam de escuta para classificar palavras corretas, vocalizações e texto inventado. Um estudo com áudio sem fala confirmou que o Whisper pode emitir texto sem correspondência acústica. Os autores excluíram música desse conjunto, então o resultado não fornece uma taxa para karaokê ou para MIRROR. [Comparação local do limiar](alternativas-transcricao-letras.md#1-reprocessar-apenas-janelas-vocais-omitidas), [Faixa completa](acuracia-letras-geradas.md#comparação-após-a-recuperação-seletiva), [Estudo de Barański et al.](https://arxiv.org/html/2501.11378v1)

**A posição dos cortes muda o resultado.** No mesmo vocal com o mesmo Whisper Small, a segmentação por energia total reduziu o erro para 72,30%, enquanto os cortes pela energia de 250–4.000 Hz levaram a 78,00%. O experimento mudou a segmentação sem aplicar o filtro diretamente ao sinal decodificado. Syed et al. também observaram melhora ao cortar pela energia do vocal em dois conjuntos, mas o estudo não estabelece uma taxa para pop japonês. [Ensaio local](melhorias-reconhecimento-de-canto.md#ensaio-local-controlado), [Estudo de Syed et al.](https://arxiv.org/html/2506.15514v1)

## Hipóteses que ainda precisam ser isoladas

**Canto fora do domínio do reconhecedor.** Vogais sustentadas, alterações de articulação e variações expressivas exigem um reconhecimento menos dependente das durações comuns da fala. Em *Winterreise*, Berendes et al. relataram cerca de 56% de erro por palavra em canto e 14% nas letras faladas. A separação do acompanhamento teve efeito pequeno naquele estudo. O repertório é canto clássico alemão, por isso a comparação sustenta a hipótese sem medir seu peso em MIRROR. [Estudo de Berendes et al.](https://aclanthology.org/2024.nlp4musa-1.3/)

**Alternância de idioma ou representação escrita.** Os dois registros históricos fixaram `ja` para a faixa. Recalculei a contagem após a mesma normalização Unicode usada no CER. A referência tem 597 caracteres latinos no total de 1.018. A primeira transcrição histórica tem 120 caracteres latinos de 482. A segunda tem 114 de 494. São contagens globais de escrita, sem pareamento por trecho. Uma frase equivalente em katakana muda as contagens, assim como uma frase omitida. Estudos com alternância de idioma na fala mostram dificuldades do Whisper, incluindo efeito do idioma inicial sobre a língua secundária. A contribuição de `ja` fixo para o erro em MIRROR ainda precisa de um teste pareado. [Estudo de alternância mandarim–inglês](https://arxiv.org/html/2412.16507v1#S4.SS2)

**Voz de apoio e artefatos da separação.** Um vocal separado pode reter coros ou instrumentos e enfraquecer partes da voz principal. Em MUSDB-ALT, Syed et al. observaram menos omissões com os vocais de referência do que com os vocais separados por modelo. Isso torna pertinente comparar a mixagem com o vocal separado nas mesmas janelas. O KRK ainda carece de anotação de voz principal e apoio que permita atribuir os erros de MIRROR a esse fator. [Estudo de separação e transcrição](https://arxiv.org/html/2506.15514v1), [Diagnóstico local de vozes](../transferencia-opendot/repasses/audio.md#diagnóstico-e-lacunas)

**Diferença entre a letra publicada e o cantado.** A contagem literal pode penalizar a grafia em kana onde a referência usa kanji. Também pode contar uma resposta de coro, repetição ou vocalização conforme a convenção da referência. Karita et al. mostraram que admitir grafias equivalentes reduz o CER em avaliação de fala japonesa. O Jam-ALT revisou suas referências para tratar voz de apoio e vocalizações de forma consistente. Esses achados justificam medir a grafia e a pronúncia revisada em separado, mantendo o CER estrito para a letra exibida. [Avaliação de grafias japonesas](https://aclanthology.org/2023.cawl-1.8/), [Protocolo do Jam-ALT](https://arxiv.org/abs/2311.13987)

## Teste que melhor distingue as causas

Revisar de ouvido os mesmos recortes da gravação, incluindo japonês, trechos em inglês ou mistos a confirmar, coros e instrumental. Marcar o texto cantado, os inícios de linha e as regiões incertas antes de abrir as previsões. Em cada comparação, mudar somente uma condição: idioma fixado ou detectado, mixagem ou vocal separado, ou modelo de fala ou de canto. Manter o CER estrito e acrescentar uma contagem de variantes de pronúncia validadas e de inserções sem voz. A atribuição causal pode então usar quais erros mudam por condição, e não apenas o número total de caracteres emitidos.

## Aplicação experimental no KRK

Implementei a segmentação por energia do vocal, a detecção de idioma por janela e a escolha da mixagem apenas na etapa de transcrição. O perfil experimental mantém o relógio da gravação e registra os idiomas por janela. O avaliador por recortes exige a identidade SHA-256 e uma referência revisada de forma independente. Calcula erro literal, erro com variantes registradas e quantifica texto emitido em trechos instrumentais. [Perfil e contrato da avaliação](../processamento-de-musicas.md#sistema-e-configuração), [Roteiro de escuta atualizado](../transferencia-opendot/ROTEIRO-ESCUTA-MIRROR.md#3-texto-cantado-e-mudanças-de-idioma)

Executei as três condições na faixa completa com o Whisper Small local, o mesmo conjunto de oito janelas RMS, o limiar de silêncio 0,6 e temperatura zero. Comparei a saída com a mesma letra candidata de 1.018 caracteres normalizados. Conferi o SHA-256 dos áudios e a igualdade das fronteiras entre as condições.

| Condição | Segmentos | Caracteres emitidos | Edições | Erro por caractere |
| --- | ---: | ---: | ---: | ---: |
| Vocal separado, japonês fixo | 38 | 500 | 754 | **74,07%** |
| Vocal separado, idioma detectado em cada janela | 40 | 522 | 776 | 76,23% |
| Mixagem original, japonês fixo | 42 | 659 | 821 | 80,65% |

A detecção selecionou inglês em uma janela e japonês nas outras sete. O CER global subiu; a referência categorizada por escuta ainda é necessária para saber se a janela em inglês melhorou isoladamente. A mixagem também piorou nesta faixa com estes cortes. O ensaio inicial de exploração por RMS resultou em 72,30%. O perfil implementado com os controles atuais não repetiu esse número. A transcrição nativa continua como padrão. O perfil RMS e as variantes ficam disponíveis para ensaios; o catálogo pessoal e a aprovação musical de MIRROR permaneceram intactos.

O serviço foi compilado. Após corrigir um erro de sintaxe no adaptador, passaram 69 testes dos workers, oito testes de avaliação e 21 testes do serviço. O ensaio da fila com dados temporários confirmou que a escolha de mixagem altera apenas a entrada da transcrição e mantém o vocal disponível para os cortes e para as demais etapas.
