# KRK 2.17 · Revisão de ritmo e transições

Abra a [prévia revisada](http://127.0.0.1:8777) ou reinicie com `python3 scripts/run_preview_217.py --revised`. A porta 8775 mantém o comportamento anterior. Os históricos são separados. Ambas usam o contrato experimental solo-v6. Para comparar resultados, identifique também a publicação e a revisão da interface.

## O que mudou no ritmo

Na versão anterior, um ataque capturado no instante exato da segunda de duas notas separadas por 300 ms podia ser consumido pela primeira, se esta fosse omitida. O cantor recebia 12,5 em vez de 50. O pareamento agora escolhe uma sequência cronológica de correspondências sem reutilização. O limite de 400 ms e a penalidade linear continuam iguais.

Um deslocamento repetido pode alinhar a voz à sílaba seguinte. A partir de seis ataques de referência no segmento, o algoritmo busca uma concentração de diferenças temporais numa janela de 80 ms. Para orientar o pareamento, o deslocamento deve alcançar pelo menos 80 ms, reunir mais da metade das referências e superar as coincidências no tempo certo em mais de 20% do total. O crédito usa o erro real, sem descontar o atraso. Sequências periódicas sem pontos de referência distintos podem continuar ambíguas.

A união visual também apagava informação de energia. O processamento agora marca as reentradas medidas na voz original, 18 em メーベル e 9 em MIRROR. Cada marca permite uma articulação extra em até 80 ms de distância sem obrigar quem sustenta a barra a reproduzi-la. Não concede pontos extras. Os eventos das duas prévias foram comparados campo a campo e diferem apenas nessa marca.

| Replay de ritmo | メーベル | MIRROR |
|---|---:|---:|
| 2.16 | 63,6 | 57,6 |
| 2.17 inicial | 61,7 | 60,4 |
| Pareamento cronológico isolado | 73,0 | 73,9 |
| Revisão completa | 74,3 | 73,9 |
| Voz isolada com atraso de 299 ms na revisão | 18,9 | 19,5 |
| Controle sintético ideal | 100 | 100 |
| Controle sintético atrasado em 299 ms | 24,6 | 24,5 |

O comparativo usa a mesma pista vocal por música. Afinação da voz isolada preservada em 57,1 e 48,1. A melhora do placar reflete uma mudança no cálculo. A experiência de canto físico continua pendente.

## Cinco intervalos sem barra

Os cinco intervalos brutos permanecem auditáveis. A documentação inicial contou indevidamente o intervalo de MIRROR entre as pendências. O catálogo já o classificava como sem altura estável. A revisão separa transições estimadas, pausas sem altura e lacunas sem explicação. Não se acrescentou tempo pontuável nem se diminuiu o limite de 250 ms.

| Música e intervalo em segundos | Evidência e decisão |
|---|---|
| メーベル 93,015–93,265 | Entrada em movimento no fim do intervalo. Quatro observações SwiftF0 e cinco RMVPE com suporte, sem estabilidade suficiente para criar uma barra. |
| メーベル 101,035–101,300 | Articulação provável entre sílabas. Nenhuma janela YIN periódica nas duas pistas e uma observação SwiftF0 com suporte. |
| メーベル 138,075–138,336 | Som tonal breve antes da sílaba. Sete janelas YIN em cada pista e 70 ms de suporte RMVPE, com divergência de altura entre detectores. Vale conferir pelo ouvido. |
| メーベル 144,975–145,285 | Final da nota anterior e começo de outra emissão. As observações nas bordas são descontínuas. |
| MIRROR 109,080–109,420 | Classificação anterior confirmada. Sem altura estável, nenhuma janela periódica nas duas pistas. |

Em **Biblioteca → Conferir lacunas e notas em revisão**, cada intervalo tem botão para ouvir. A nova regra exige barras nas duas bordas, duração entre 250 e 400 ms, entrada com letra temporizada, espaço entre sílabas e cobertura acústica. Bloqueiam a classificação uma altura sustentada, outra sílaba interna, áudio insuficiente ou um contorno fraco que persista por dois terços do intervalo. As classificações são estimativas e podem ser revistas.

## Validação fora das duas músicas

O teste local simulou lacunas de 300 ms com bordas e tempos de letra artificiais em clipes vocais anotados. A mesma voz ocupou as duas entradas de áudio nesse teste. É uma verificação de proteção contra perda de notas, sem validar separação ou alinhamento de letras. Uma janela sustentada contém pelo menos dez dos quinze quadros anotados com voz afinada.

| Conjunto | Clipes | Sustentadas classificadas como transição | Mistas classificadas | Sem altura classificadas |
|---|---:|---:|---:|---:|
| Desenvolvimento | 374 | 0 de 6.996 | 145 de 1.494 | 876 de 1.188 |
| Separado, sem identificadores repetidos | 56 | 0 de 1.000 | 18 de 204 | 85 de 134 |

Ao remover a proteção de contorno fraco, dois falsos encerramentos reapareceram no conjunto de desenvolvimento. As 163 janelas mistas classificadas ainda podem conter fragmentos vocais curtos. Não há anotação de intenção musical para decidir se cada um deveria ser cantado.

Passaram 169 testes dos workers, 85 de scripts e 139 da interface. O Chromium conferiu a seção de transições, as duas músicas e a gravação de resultado em cópia de teste com microfone simulado. O transporte Trantor registrou 27 erros de escrita em buscas de áudio, também observados nas versões anteriores. A sessão chegou ao fim.

Os registros locais ficam em `.local/217b` nos arquivos final.log, maps.log, browser3.log, qa3.log, blind.log e before.log. A reprodução usa `.local/217b/compare.py` e os testes de janelas usam `.local/217/debug/blind.py` e `.local/217/debug/independent.py` com os dados locais e o diretório workers no PYTHONPATH. Nenhuma etapa depende de retomar a fila.
