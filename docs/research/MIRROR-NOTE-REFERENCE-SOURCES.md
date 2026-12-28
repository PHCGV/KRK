# Referência independente de notas para Ado — “MIRROR”

Data da pesquisa: 2026-10-09.

## Resultado

**Não localizei, nas fontes públicas examinadas, um chart de notas vocal
temporizado que possa ser confirmado como referência independente e legítima
para a gravação exata de “MIRROR” usada no KRK.** Isto é um resultado negativo
limitado às fontes e consultas descritas abaixo; não prova que nenhum chart
exista em comunidades fechadas, contas autenticadas, serviços pagos ou arquivos
privados.

O arquivo local de referência é
`musicas para teste/Ado - MIRROR.mp3`, SHA-256
`9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142`. A
verificação local com `ffprobe` encontrou duração `179.768896 s` e tags
`title=MIRROR`, `artist=Ado`, `album=MIRROR`. Isso identifica com boa confiança
a faixa de estúdio pretendida, mas as tags não provam, sozinhas, qual serviço,
masterização ou edição originou os bytes. Hashes ligam evidência ao arquivo
local, não a um master externo.

As fontes oficiais identificam o single digital de Ado “MIRROR”, lançado em
31/05/2024 pela Universal Music Japan / Virgin Music ([cadastro do single](https://www.universal-music.co.jp/ado/products/uv1as-01474/),
[anúncio oficial](https://www.universal-music.co.jp/ado/news/2024-05-17/)). O
anúncio credita Ado como intérprete e natori como autor que forneceu a canção;
ele também associa o lançamento ao MV oficial. A identidade textual e duração (~3 min) do arquivo local são
compatíveis com essa versão de estúdio, mas não foi possível verificar uma
identidade criptográfica entre o MP3 local e um master oficial. A Universal
também lista [“MIRROR (Live At Kアリーナ横浜, 2024)”](https://www.universal-music.co.jp/ado/products/uv1aa-00497/)
como gravação distinta; uma
referência para a apresentação ao vivo não deve ser aplicada à faixa de estúdio
sem validação e alinhamento próprios.

## Fontes de charts examinadas

| Fonte primária | O que foi verificado | Licença/condições observáveis | Resultado para esta gravação |
| --- | --- | --- | --- |
| [UltraStar-Deluxe/songs](https://github.com/UltraStar-Deluxe/songs) e sua [pasta Creative Commons](https://github.com/UltraStar-Deluxe/songs/tree/master/Creative%20Commons) | README legal, estrutura do pacote e listagem atual da pasta. A pasta lista os pacotes publicados, sem entrada de Ado/MIRROR. | O README diz que o repositório é para músicas de licença aberta, exige `license.txt` em cada pacote e proíbe adicionar dados sem autoria própria ou autorização escrita válida. A licença deve ser verificada por faixa; não há licença transferível para outros repositórios. | Não há chart correspondente na pasta pública consultada. É a fonte examinada com política de licenciamento mais explícita, mas não fornece a referência desejada. |
| [USDB — License Agreement](https://usdb.animux.de/?link=lizenz) | Página própria de licença/registro do serviço. O texto informa que a página oferece somente arquivos `.txt`, e não áudio ou vídeo. Pesquisas no domínio por `Ado MIRROR`, `Ado - MIRROR` e combinações com “UltraStar” não apresentaram uma página exata; apareceram charts de outras músicas de Ado. | A página consultada não apresenta uma licença aberta individual para charts nem concede, por si, autorização para republicação/redistribuição. A ausência de áudio/vídeo não é uma declaração de licença das letras ou notas. | Nenhum item exato foi encontrado no conteúdo público indexado. O acesso ao TXT pode exigir autenticação; não foi possível confirmar a base completa ou inspecionar um arquivo de chart autenticado. Portanto, a inexistência global não está demonstrada. |
| [UltraStar España — catálogo de canções](https://ultrastar-es.org/en/canciones) | Páginas públicas/indexadas e consultas por Ado/MIRROR. O catálogo retornado exibe outros charts de Ado, como Usseewa, Vivarium, Value e Odo, mas não um item exato “Ado — MIRROR”. | Os resultados consultados expõem metadados de uploader, data, idioma, downloads e ação de baixar TXT; não encontrei licença por faixa para um chart de “MIRROR”. O material de outros envios não herda as licenças do repositório UltraStar-Deluxe/songs. | Nenhum item exato encontrado nas páginas e resultados consultados. A busca pública não garante cobertura de páginas não indexadas/indisponíveis, e não encontrei metadados de licença do candidato que permitissem chamá-lo de reutilizável. |
| [BowlRoll — “Mirror (安田レイ) half ver ust”](https://bowlroll.net/file/324935) | Item que parece coincidir pelo título “Mirror” e contém UST. A própria página identifica a artista como 安田レイ (Rei Yasuda) e observa que não é a música de Ado. | Página de distribuição de arquivo de usuário; a página examinada não fornece uma licença que autorizasse reaproveitamento no KRK. | **Falso positivo excluído:** é outra música e outro intérprete. Não deve ser pontuado contra o hash de Ado. |

### Limites da busca

- Pesquisei os catálogos e páginas acima por título e artista em inglês e japonês,
  incluindo as grafias `Ado MIRROR`, `Ado - MIRROR` e `MIRROR Ado`.
- No repositório oficial `UltraStar-Deluxe/songs`, verifiquei a listagem da pasta
  `Creative Commons` e o README de licenciamento; não fiz download do arquivo de
  charts nem de áudio.
- No workspace, verifiquei o hash e metadados do arquivo informado e procurei
  arquivos `.mid`, `.midi`, `.ust` e `.ust2` nas árvores `.local` e
  `experiments/stage-1`; não encontrei referência local nesses formatos.
- A pesquisa foi por páginas públicas indexadas. O site USDB sinaliza que o
  download TXT é uma função de usuário autenticado; não consegui consultar uma
  busca completa autenticada. Assim, a conclusão correta é “não encontrei
  referência verificável nas fontes acessíveis”, e não “o chart não existe”.
- Não baixei nem reproduzi áudio, letra integral ou chart protegido.

## O que contaria como ground truth de notas

O formato oficial [UltraStar v1](https://github.com/UltraStar-Deluxe/format/blob/main/The%20UltraStar%20File%20Format%20%28v1%29.md)
é apropriado para descrever eventos temporizados: cada nota tem início e
duração em beats, e pitch em semitons inteiros relativos a C4. `#BPM` define a
escala temporal (o valor do header representa um quarto do BPM efetivo), e
`#GAP` desloca beat zero em milissegundos a partir do início do áudio. Para
header BPM `B`, gap `G` milissegundos e beat `b`, o tempo da nota é:

```text
t_seconds = G / 1000 + b * 60 / (4 * B)
```

O cabeçalho opcional `#RENDITION` pode descrever uma versão específica
(por exemplo, estúdio ou ao vivo). Isso fornece um **formato capaz** de guardar
notas alinhadas, mas não certifica a correção musical de um arquivo nem a
identidade da gravação associada. A especificação v1 não estabelece um header
padrão de SHA-256 para o áudio; para este experimento, a associação à gravação
exata precisa ser registrada em manifesto separado e incluir o hash informado.

Para servir como referência de avaliação, um candidato ainda precisaria:

1. identificar explicitamente Ado, “MIRROR” e a versão de estúdio (não apenas
   nome/título; idealmente relação documentada ao lançamento/master e ao SHA-256
   do áudio usado para anotação);
2. fornecer eventos de pitch vocal com tempos/offset suficientes para alinhar a
   faixa inteira ou trechos avaliados;
3. especificar se os pitches são notas nominais de partitura, notas do chart de
   karaoke, ou F0 observado na execução vocal. Essas grandezas não são
   intercambiáveis: uma cantora pode deslizar entre semitons, sustentar vibrato,
   ornamentar ou divergir da nota nominal;
4. ter proveniência e permissão de uso compatíveis com a finalidade do estudo,
   além de revisão independente da transcrição;
5. registrar tolerâncias de início/fim, nota (por exemplo, cents), tratamento
   de slides/vibrato, regiões sem voz e critérios para marcar evento ambíguo.

Em UltraStar, a conversão de beat para tempo deriva de `#BPM` e `#GAP`; o próprio
formato admite que BPM seja uma escala quantizada escolhida para o chart e que
nota seja representada em semitons. Portanto, é necessário validar BPM/GAP e
execução contra o áudio: a sintaxe não substitui calibração nem prova de
alinhamento.

## Candidatos próximos que não são referência vocal temporizada

- [Mymusic5 — partitura/tablatura para tsugaru shamisen de “MIRROR”](https://www.mymusic5.com/FEI/213597)
  é uma arranjo instrumental pago (tablatura, sem letra), que afirma usar a
  tonalidade original B menor e duração compatível. Isso pode servir como
  contexto musical, mas não oferece a sequência temporal da melodia vocal de
  Ado e não foi disponibilizada aqui.
- Resultados de cifras/acordes para a faixa não fornecem pitch da voz principal
  em cada intervalo. Um MIDI exportado de cifra/acompanhamento também não seria
  ground truth de melodia vocal sem inspeção do conteúdo e proveniência.
- Catálogos oficiais de karaoke podem confirmar a disponibilidade comercial da
  música, mas uma entrada de catálogo não expõe necessariamente a sequência de
  notas nem concede uma licença para extraí-la. A existência de uma versão
  `MIRROR` ao vivo no catálogo da Universal identifica outra rendition, não uma
  referência da gravação de estúdio.

## Próximos passos recomendados

1. **Solicitar uma referência autorizada** ao titular/editora ou a um fornecedor
   de karaoke licenciado: partitura da linha vocal, MIDI/UST de notas ou
   exportação com BPM/GAP para a versão de estúdio. Guardar autorização e
   proveniência junto do arquivo.
2. **Se nenhuma referência puder ser obtida, criar uma anotação local revisada**
   com duas pessoas anotando independentemente a mesma gravação/hash. Registrar
   início/fim em segundos e nota nominal, manter desacordos como intervalos
   incertos, adjudicar discrepâncias e preservar o áudio fora do repositório
   público. Isso cria uma referência humana independente do detector, mas não
   automaticamente “verdade absoluta” ou licença para redistribuir a música.
3. **Separar dois alvos de avaliação:** (a) acurácia de pitch nominal/nota de
   karaoke e (b) erro do F0 contínuo observado. Uma tablatura, cifra ou nota
   nominal não pode validar a microvariação contínua da cantora.
4. **Tratar vídeo de karaoke como candidato, não ground truth imediato.** Antes
   de digitalizar notas exibidas, identificar a versão do acompanhamento,
   verificar deslocamento de vídeo/áudio e estabilidade de tempo, obter
   autorização aplicável e comparar notas amostradas por um revisor contra a
   gravação exata.
5. **Manter a métrica de notas como inconclusiva** até que os passos anteriores
   gerem eventos independentes associados ao hash
   `9b642f2b542f3ecfbde077fb1348bf2259d9116b98049122ab2637ee928e5142`.

## Aditamento (2026-10-09): partituras comerciais encontradas

Uma busca adicional encontrou partituras pagas identificadas como **Ado —
“MIRROR”**, incluindo uma listagem de piano e voz (8 páginas) e uma partitura
de piano solo. A página da partitura solo diz que o arranjo mantém tamanho e
tonalidade originais e que a melodia vocal começa na seção B; isso é uma pista
para possível conferência humana de notas nominais, não um chart vocal
temporizado. Nenhuma das páginas examinadas oferece MIDI, UltraStar/UST,
eventos de pitch com tempos ou vínculo ao hash do arquivo local. Tampouco
estabelecem identidade com o master/edição exata usada no KRK ou erro de F0
observado de Ado; portanto não alteram o resultado principal: **ainda não há
referência independente de notas temporizada e validada para esta gravação**.
([Piascore — busca de partituras “MIRROR / Ado”](https://store.piascore.com/search?n=MIRROR+%2F+Ado+),
[＠ELISE — partitura de piano solo](https://www.at-elise.com/elise/JPDPGP03709/))

As ofertas consultadas são comerciais, e os termos de ＠ELISE classificam os
PDFs como venda paga e proíbem copiar, distribuir, transmitir ou alterar os
arquivos adquiridos. Assim, não se deve extrair/publicar um chart derivado ou
incluir a partitura no corpus sem autorização que cubra esse uso. A compra pode
ser considerada somente como material de consulta humana, sujeita aos termos
aplicáveis; não foi feito download nem reprodução. ([＠ELISE — termos de uso,
arts. 2 e 7](https://www.at-elise.com/Music/kiyaku_page.html))

## Fontes primárias

- [Universal Music Japan — cadastro do single digital “MIRROR”](https://www.universal-music.co.jp/ado/products/uv1as-01474/) — artista, formato, selo e data de lançamento.
- [Universal Music Japan — anúncio oficial do single e do MV](https://www.universal-music.co.jp/ado/news/2024-05-17/) — data, créditos e anúncio do MV.
- [Universal Music Japan — lançamento de “MIRROR” e MV](https://www.universal-music.co.jp/ado/news/2024-05-31/) — lançamento em 31/05/2024.
- [Universal Music Japan — lançamento ao vivo “MIRROR (Live At K-Arena Yokohama, 2024)”](https://www.universal-music.co.jp/ado/products/uv1aa-00497/) — exemplo de rendition diferente.
- [UltraStar-Deluxe/songs — README e regras de licenciamento por pacote](https://github.com/UltraStar-Deluxe/songs/blob/master/README.md).
- [UltraStar-Deluxe/songs — listagem pública de Creative Commons](https://github.com/UltraStar-Deluxe/songs/tree/master/Creative%20Commons).
- [USDB — acordo/licença do serviço](https://usdb.animux.de/?link=lizenz) e [exemplo de ficha de chart de outra canção de Ado](https://usdb.animux.de/index.php?id=28357&link=detail). A segunda ficha documenta dados de chart/uploader, não “MIRROR”.
- [UltraStar España — catálogo público](https://ultrastar-es.org/en/canciones).
- [BowlRoll — item UST de Rei Yasuda, “Mirror”](https://bowlroll.net/file/324935) — falso positivo explicitamente distinto de Ado.
- [Especificação oficial do formato UltraStar v1](https://github.com/UltraStar-Deluxe/format/blob/main/The%20UltraStar%20File%20Format%20%28v1%29.md) — temporalidade, pitch e headers de rendition.
- [Mymusic5 — tablatura de shamisen de Ado “MIRROR”](https://www.mymusic5.com/FEI/213597) — candidato instrumental pago, não chart de melodia vocal.
