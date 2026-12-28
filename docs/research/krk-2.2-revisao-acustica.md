# Studio 2.2 • Revisão acústica da melodia

22 de dezembro de 2026 · PC · [Guia de execução](../krk-studio.md) · [Linha de base 2.1](krk-2.1-consenso-melodico.md)

## O que mudou para quem canta

A análise voltou aos 15 intervalos originais. Os nove que ganharam tempo pontuável foram recuperados em parte. O sistema também retirou cinco sugestões sem evidência local. Uma lacuna de 340 ms continua sem alvo. Em **Biblioteca → MIRROR → Conferir lacunas e notas em revisão**, cada horário reproduz a pista escolhida a partir de um segundo antes do trecho.

| Medida em MIRROR | 2.1 | 2.2 |
| --- | ---: | ---: |
| Lacunas de pelo menos 250 ms | 4 | 1 |
| Barras com conflito de altura ainda visíveis | 11 | 0 |
| Propostas descartadas pela revisão acústica | — | 5 |
| Notas pontuáveis | 457 | 462 |
| Tempo pontuável | 91,014 s | 91,479 s |
| Tempo de voz principal provável | 99,730 s | 99,730 s |

O ganho de 465 ms combina 172 ms nas lacunas e 293 ms nos conflitos. A contagem muda quando o trecho contínuo sem alvo fica abaixo de 250 ms. Esses intervalos menores ainda existem e permanecem fora da avaliação de afinação. O tempo descartado vale zero no cálculo de recuperação. A contagem de notas inclui barras novas e extensões de barras existentes podem aumentar o tempo sem alterar a contagem.

## Como as decisões são tomadas

1. O [consenso](../../workers/consensus.py) identifica fragmentos que sobraram de um recorte. A [revisão acústica](../../workers/acoustic_review.py) trata conflitos automáticos de até 400 ms em regiões de voz principal provável. A [integração](../../workers/studio.py) preserva partituras importadas. Não há regras por artista, idioma, título ou tempo específico.
2. A cada janela de 50 ms, a análise verifica energia no centro e procura a repetição da forma de onda por diferença quadrática normalizada (NSDF). Uma borda só se estende quando encontra uma sequência compatível com o fim ou início da nota vizinha. Para decidir uma oitava grave, exige ao menos quatro observações, índice de 0,80 e vantagem de 0,08 sobre o período curto.
3. Uma nova curva local precisa de dois pontos de partida medidos. Para a voz principal, cobra contexto de canto e confirmação do RMVPE. Uma estimativa diferente na pista de todas as vozes pode ser usada com apoio local da onda e da proposta de nota. Repetir a mesma estimativa nas duas pistas não dá um segundo voto.
4. Um resíduo recortado de até 120 ms só é retirado quando a altura herdada perdeu apoio nos detectores e a onda não sustenta uma sequência periódica forte. Guardamos o intervalo e a altura rejeitada no diagnóstico. O [controle de publicação](../../workers/preparation.py) impede que o descarte libere uma música para pontuação definitiva.
5. Em lacunas livres de barras, a análise compara picos em janelas de 60 ms do vocal e do acompanhamento. Exige potência no vocal superior ao dobro da observada no instrumental nos picos usados e pelo menos duas notas aceitas com 500 ms somados na vizinhança. Para continuar uma nota procura mudança de altura e sequência harmônica. Para iniciar outra no interior usa a pista de todas as vozes como pista de busca e mede a curva na principal.

## Os 15 intervalos originais

Tempos em segundos desde o início da gravação, arredondados ao milissegundo. A coluna final mede a maior parte contínua ainda sem alvo dentro daquele intervalo.

| Tipo | Intervalo original | Decisão ou intervalo pontuável | Ganho | Maior parte sem alvo |
| --- | --- | --- | ---: | ---: |
| Lacuna | 57,435–57,765 | 57,445–57,545 · harmônicos | 100 ms | 220 ms |
| Lacuna | 109,080–109,420 | Sem altura estável | 0 ms | 340 ms |
| Lacuna | 115,673–116,020 | 115,915–115,957 · harmônicos | 42 ms | 242 ms |
| Lacuna | 117,005–117,272 | 117,005–117,035 · continuação | 30 ms | 237 ms |
| Conflito | 26,115–26,165 | Fragmento descartado | 0 ms | 50 ms |
| Conflito | 27,000–27,080 | 27,000–27,035 · continuação | 35 ms | 45 ms |
| Conflito | 29,600–29,690 | 29,635–29,690 · início da nota seguinte | 55 ms | 35 ms |
| Conflito | 30,695–30,770 | Fragmento descartado | 0 ms | 75 ms |
| Conflito | 35,910–36,030 | 35,945–35,995 · pista vocal alternativa | 50 ms | 35 ms |
| Conflito | 65,655–65,750 | Fragmento descartado | 0 ms | 95 ms |
| Conflito | 66,515–66,550 | Fragmento descartado | 0 ms | 35 ms |
| Conflito | 91,695–91,800 | 91,707–91,765 · oitava | 58 ms | 35 ms |
| Conflito | 91,985–92,070 | 91,985–92,025 · continuação | 40 ms | 45 ms |
| Conflito | 100,620–100,730 | 100,620–100,675 · voz principal | 55 ms | 55 ms |
| Conflito | 155,445–155,480 | Fragmento descartado | 0 ms | 35 ms |

### Evidência acústica

- **91,730 s.** SwiftF0 apontava aproximadamente 147 Hz e RMVPE, 294 Hz. Os índices de repetição foram aproximadamente 0,97 e 0,80. A gravação original também favoreceu a oitava grave. O controle sintético com apenas a frequência aguda manteve a disputa sem pontuar.
- **35,910 s e 100,620 s.** No primeiro caso, a onda apoiou a segunda pista perto de MIDI 57, em vez do salto para 42. No segundo caso, a curva da voz estava perto de MIDI 63 e a proposta original perto de 55,5. Em 29,6 s, repetir uma estimativa ao variar a velocidade ainda produzia uma altura incompatível com a onda. Apenas o início da nota seguinte ganhou tempo.
- **57,435 s, 115,673 s e 117,005 s.** Na primeira passagem apareceram componentes perto de 339, 684 e 1016 Hz. Na segunda, os picos iniciais de 94, 188 e 141 Hz também estavam no instrumental. Já perto de 115,94 s apareceram componentes vocais perto de 427, 569, 711 e 856 Hz, compatíveis com uma fundamental fraca de cerca de 142 Hz. Na terceira, os componentes de 1448 e 1739 Hz apoiavam a continuação perto de 290 Hz.
- **109,080–109,420 s.** Há energia nas 34 janelas. O pico de periodicidade ficou em 0,482, abaixo de 0,60. SwiftF0 e RMVPE não encontraram sequência na voz principal nem no conjunto de vozes. Também foram pesquisadas outras separações locais e variações de velocidade com compensação. Na mistura original houve uma estimativa isolada. Nenhuma unidade de letra alinhada confirma um ataque dentro do intervalo. Esses dados são compatíveis com som aperiódico, mas não permitem distinguir com certeza respiração, articulação e perda na separação. Ligar as notas vizinhas por interpolação criaria uma exigência de afinação sem evidência.

## Verificação em outras músicas

O [comparador de melodia](../../scripts/evaluate_studio.py) agora inicializa GAME por gravação, como o processo isolado do Studio. Reutilizar a sessão fazia as fronteiras dependerem da ordem dos clipes. As duas colunas abaixo usam os mesmos dados de entrada, antes e depois da etapa acústica. Não se deve comparar diretamente os totais com as execuções antigas que compartilhavam uma sessão.

Foram avaliados três grupos de 14 clipes de MIR-1K, com músicas distintas por cantor. O terceiro grupo foi incluído depois da primeira revisão das regras. Os três usam as mesmas 14 vozes. As cinco vozes reservadas para homologação permanecem fora do teste. Cada quadro tem 20 ms. O acerto usa o alvo da curva que o placar consultaria, com tolerância de meio semitom.

| Grupo | Quadros com voz anotada | Acertos 2.1 → 2.2 | Alvos em quadros sem voz | Alvos no instrumental |
| --- | ---: | ---: | ---: | ---: |
| Inicial | 3.704 | 3.388 → 3.392 | 485 → 485 | 170 → 170 |
| Outras músicas | 3.203 | 2.983 → 2.983 | 423 → 423 | 456 → 456 |
| Terceiro grupo | 3.592 | 3.370 → 3.370 | 388 → 388 | 174 → 174 |
| Total | 10.499 | 9.741 → 9.745 | 1.296 → 1.296 | 800 → 800 |

Os acertos passaram de 92,78% para 92,82% dos quadros cantados. Dos cinco quadros adicionais com alvo, quatro passaram no critério. O quinto, no terceiro grupo, ficou fora da tolerância. O ganho é pequeno. Os resultados não demonstram melhora universal nem medem a precisão absoluta do canto de MIRROR, que não tem partitura independente validada.

O teste força cada canal isolado a ser tratado como voz provável em toda a duração. Sem uma segunda separação, reutiliza observações de frequência para localizar possíveis lacunas e usa acompanhamento zerado. Isso retira a proteção da comparação com o instrumental. O controle negativo expôs uma regressão de cinco quadros em uma proposta de 90 ms no segundo grupo. Exigir contexto de canto para recuperação pela voz principal eliminou esse acréscimo. Os falsos alvos anteriores persistem. O teste força condições diferentes das de uma separação real.

### Duas misturas reais da pasta de testes

Também recortei de 45 a 69 s de cada gravação, em estéreo a 44,1 kHz, fora do catálogo. Rodei KARA2 e Demucs com a seleção por frase do Studio. Comparei os dois processadores melódicos com as mesmas pistas e sem partitura ou letra. Os tempos abaixo são relativos ao recorte.

| Música | Notas pontuáveis | Tempo pontuável | Barras em revisão | Lacunas ≥ 250 ms |
| --- | ---: | ---: | ---: | ---: |
| Yorushika · DARMA GRAND PRIX | 71 → 71 | 16,373 → 16,373 s | 0 → 0 | 0 → 0 |
| Alright | 124 → 125 | 19,137 → 19,202 s | 7 → 4 | 2 → 2 |

Na primeira, tempos e alturas nominais das 71 notas permaneceram idênticos. Em Alright, uma extensão de 20 ms e uma curva de 45 ms elevaram o tempo pontuável em 65 ms. Duas propostas foram descartadas e parte do primeiro conflito recuperado ainda ficou em revisão. As duas lacunas continuaram com divergência entre detectores. Isso comprova a aplicação do método em outra gravação e a preservação dos casos incertos. Esses dois recortes não têm anotações independentes para medir erro em cents.

## Verificação local e reprodução

- O serviço 2.2.0 reprocessou MIRROR no catálogo. Conferi os arquivos registrados, a integridade SQLite, o relógio de gravação, os identificadores das notas e o alinhamento. A previsão anterior tem SHA-256 iniciado por `6f0a3c791bc0` e a atual, por `ca607ba96e51`. O instrumental 08 manteve o prefixo `c070d77b39c4`. As 59 linhas mantiveram a temporização, três com alinhamento parcial.
- Uma simulação local consultou o avaliador de afinação em 2.164 posições espaçadas de 1 ms nos intervalos originais. As posições pontuáveis coincidiram com os 465 ms registrados. As cinco propostas descartadas e os 340 ms da lacuna aberta ficaram de fora. Essa verificação mede a seleção do alvo, sem avaliar a captura física da voz.
- Chromium com microfone simulado, como convidado, confirmou as contagens dos 15 atalhos, a reprodução do primeiro a partir de aproximadamente 108,08 s, o placar, a mensagem do palco e o resultado final. A consulta à demonstração antiga opcional retornou 404. O ensaio utilizou a publicação da biblioteca.
- Passaram 98 testes dos processadores, 62 dos scripts, 25 do serviço, um do núcleo C++ e 117 da interface. A compilação web também passou. Os [testes acústicos](../../workers/tests/test_acoustic_review.py) incluem oitavas, silêncio, ruído, sinais duplicados, contexto, recorte e vazamento instrumental.

Para repetir a comparação com os artefatos deste PC, a partir da raiz do projeto, use os comandos abaixo. Os arquivos de áudio não são distribuídos com o relatório. Os ambientes e comandos das demais suítes estão no [guia do Studio](../krk-studio.md).

```bash
python3 scripts/compare_studio_charts.py \
  .local/data/attempts/bca1c88f-6374-4a07-8f3a-1704ff915f26/prediction.json \
  .local/data/attempts/b7418b7e-7997-4fa3-91ab-6361c14af5d0/prediction.json
.local/krk2/bin/python scripts/evaluate_studio.py
.local/krk2/bin/python scripts/evaluate_studio.py --other-songs
.local/krk2/bin/python scripts/evaluate_studio.py --new-songs
```

**Decisão de uso.** O modo Ensaio está ativo com avaliação provisória. A homologação musical continua pendente. Uma transcrição de referência independente ou uma tomada vocal mais limpa pode esclarecer a última lacuna. O teste com microfone físico permanece pendente.

**Disponibilidade após o teste.** Durante as trocas de mídia, a biblioteca de rede registrou erros de escrita em conexões de arquivo. O navegador chegou ao resultado nas duas execuções. Mais tarde o serviço recebeu SIGTERM, de origem não identificada. A sequência temporal não estabelece relação causal. Após reiniciá-lo, consultei a API, confirmei o processamento habilitado, a interface atual e o SHA-256 completo da previsão servida. Não foi configurada inicialização automática no sistema.
