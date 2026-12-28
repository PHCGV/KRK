# MIRROR · Barra de afinação do KRK e guia EdKara

06/12/2026 · America/Bahia. Comparação local com a barra servida em
`127.0.0.1:8769`. O vídeo é uma versão de karaokê com melodia-guia do EdKara.
A outra publicação do autor oferece o acompanhamento sem guia.
[Vídeo indicado](https://www.youtube.com/watch?v=K_AUVdyCi8Q) ·
[Acompanhamento sem guia](https://www.dailymotion.com/video/x9gptqu)

## Resultado

Os dois guias ficaram a até meio semitom em **499 de 581 amostras de 10 ms**
comparáveis (**85,9%**, com a oitava preservada). O erro absoluto mediano foi
**12,5 cents**, cerca de um oitavo de semitom. As amostras comparadas somam
**5,81 s**. São 19,4% dos 29,93 s de barras do KRK. A comparação cobriu
50 das 220 barras por pelo menos 70 ms cada.

O sinal EdKara produziu 33,15 s de referência sob os filtros usados.
Em 27,34 s dessa referência o KRK não exibe barra. Em 24,12 s de barras do KRK,
a análise do EdKara não produziu uma medição acima dos filtros naquele instante.
A ausência de correspondência pode decorrer da diferença de performance,
do arranjo, da janela de análise ou da filtragem. A cobertura avaliada é
parcial e a proporção de concordância se restringe à sobreposição.

Cruzamento das lacunas com a classificação provisória da gravação do KRK.
Dos 27,34 s com referência EdKara e sem barra, 14,01 s caem em regiões
de voz principal provável, 10,01 s em apoio provável, 2,70 s em regiões
incertas e 0,62 s em regiões sem evidência de frase. A lacuna de 0:28,34
pertence ao primeiro grupo. A de 2:11,47 pertence ao grupo de apoio provável.
Os rótulos vêm da classificação do KRK. A escuta pode confirmar ou mudar
a função musical de cada trecho.

| Tempo no KRK | KRK | EdKara | Resultado |
| --- | --- | --- | --- |
| 0:28,34 | Sem barra | Ré4 | Lacuna na barra |
| 0:33,99 | Fá♯4 | Fá♯4 | Mesma nota e oitava |
| 0:54,85 | Dó♯4 | Ré4 | Cerca de 79 cents abaixo no KRK |
| 0:59,85 | Mi4 | Ré4 | Cerca de 155 cents acima no KRK |
| 1:56,92 | Ré4 | Ré4 | Mesma nota e oitava |
| 2:11,47 | Sem barra | Fá4 | Lacuna na barra |

As seis observações da tabela preservaram a nota arredondada ao variar o
alinhamento em ±40 ms. As diferenças em cents nas duas linhas divergentes
usam a mediana do trecho comparável da barra. Para procurar no YouTube,
subtraia aproximadamente 1,10 s dos tempos acima.

## Método

1. Decodifiquei os dois áudios em mono a 22.050 Hz. Nas dez janelas de
   acompanhamento comparadas, o vídeo com guia ficou 57,9 ms depois da
   versão sem guia. A correlação no grave foi de 0,993 a 0,998. Ajustei
   ganho e fase por banda e subtraí o acompanhamento comum.
2. Comparei classes de altura e ataques do acompanhamento EdKara com o
   instrumental aprovado do KRK, em 12 janelas distribuídas na faixa.
   As classes de altura deram o maior alinhamento sem transposição,
   com a versão sem guia 1,16 s antes do KRK em 11 janelas e 1,18 s
   antes na restante. O vídeo com guia começa musicalmente cerca de
   1,10 s antes. A medição de altura não foi usada para ajustar o tempo.
3. Estimei alturas em intervalos de 10 ms sobre o sinal residual, usando
   pYIN, RMVPE e conferência espectral. Exigi RMVPE ≥0,50, pYIN ≥0,30,
   concordância em até 45 cents, RMS ≥0,025 e pico espectral proeminente
   a até 32 cents do RMVPE. O pico deveria ter pelo menos 45% da amplitude
   do maior pico entre 100 e 1.000 Hz e 8% da energia espectral medida
   entre 100 e 2.600 Hz em sua vizinhança. Excluí sequências com menos
   de 70 ms. Comparei a estimativa com a altura da barra visível na tela.

A variação de ±40 ms no alinhamento mudou o resultado de 74,1% a 90,6%
dentro de meio semitom. Com o alinhamento fixo e filtros mais estritos
ou mais flexíveis, os resultados foram 88,0% em 3,74 s e 87,3% em 8,30 s.
Isso mostra sensibilidade às fronteiras curtas. Nenhuma das amostras
comparadas caiu até 50 cents de um erro de oitava exato. A amostra é
insuficiente para estimar uma taxa de erro de oitava para a faixa.

O vídeo traz a melodia de um arranjo de prática, enquanto a barra do KRK
deriva da interpretação vocal da gravação local. A diferença entre as duas
fontes indica um trecho para escuta. A comparação é experimental, sem
anotação humana independente das notas e sem mudança na barra em uso.

## Identidade dos insumos

- Guia KRK conferido na predição servida na porta 8769, com 220 eventos.
  SHA-256 do guia `22eb1c20284d20bf1fea042daf50557ad3287bd19eef8442d9c9ce4e6cb001d5`.
- Áudio do vídeo indicado, SHA-256
  `91ab0a1e5f0a5d46d068e298d8c80c9601e679ce6ec7e7a6a6184838ab78d87a`.
- Versão sem guia, SHA-256
  `2ef284f99a2530926e8b8fd6705533fa4752f8b28d70f4c029958987990304b7`.
