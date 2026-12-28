# Por que o filtro preserva falsos alvos e corta vogais fracas

Investigação do Studio 2.8 · [Resultados de produção](krk-2.8-periodicidade.md) · [Reprodução dos controles](../../scripts/diagnose_studio_support.py)

## Diagnóstico

**O filtro usa a força da altura detectada para decidir até onde existe canto pontuável.** A mesma medida do RMVPE tem peso direto, influencia a vizinhança temporal e ainda pode receber um bônus quando supera a confiança anterior do SwiftF0. Um tom residual pode sustentar uma barra mesmo quando a referência já indica ausência de altura cantada. Uma vogal fraca pode perder essa sustentação mesmo com frequência estimada correta.

A investigação anterior encontrou 574 dos 634 falsos alvos presentes desde o primeiro mapa até a saída. Esse dado localiza quando a barra aparece. Ele não atribui a causa ao GAME. O teste decisivo desta rodada congelou as notas, os reparos, o consenso, a revisão acústica, a onda, o SwiftF0 e a atividade do Silero. Trocar somente o sinal do RMVPE entregue ao filtro final mudou centenas de decisões.

## Onde ocorre no código

1. [Adaptador do RMVPE](../../experiments/stage-1/krk_lab/rmvpe.py) grava o máximo de saliência da rede em `confidence`. O cálculo não compara a fonte com o canto principal nem estima a chance de aquele instante ser pontuável.
2. [Mapa inicial](../../workers/singing_notes.py) verifica se pelo menos 35% dos quadros têm altura e se pelo menos metade deles concorda com a nota. A decisão vale para o intervalo inteiro. O [consenso](../../workers/consensus.py) usa duas medições próximas à nota para confirmá-la, mas aceita como suporte de borda também medições de outras alturas.
3. [Filtro vocal](../../workers/voicing.py) confirma o contexto pelo centro da nota. Em `_boundary_support`, a contribuição do RMVPE inclui `4 * rm`, as medidas de ±20 ms e `1.8 * max(0, rm - swift[left])`. O bônus foi projetado para proteger ataques, mas a mesma soma também decide finais. Há uma compensação posterior que subtrai a confiança e considera a periodicidade e a fala. A periodicidade é medida no período proposto pelo próprio RMVPE. Isso testa a regularidade da onda sem identificar sua fonte.
4. Em `_refine_note`, a varredura do fim para no primeiro quadro com indicador acima de −1,45. Um único quadro pode impedir o recuo sobre toda a cauda anterior. A extensão também pode recuperar parte de um corte. O [placar](../../apps/web/src/solo-score.ts) considera a barra ativa até seu fim exclusivo. Quando nenhum ponto válido está a menos de 25 ms, usa a altura nominal. Só 76 dos 634 falsos alvos originais precisaram desse recurso.

## Prova em dois instantes reais

Retirei somente a parcela direta `4 * rm` da soma, mantendo os demais termos e limites. O relógio de avaliação tem passo de 20 ms. A janela contínua da nota decide se o quadro entra no placar.

| Recorte e instante | Saliência | Indicador original → sem a parcela | Fim da barra em segundos | Consequência |
| --- | ---: | ---: | ---: | --- |
| Kenshin_5_01, 2,500 s | 0,568 | 0,317 → −1,957 | 2,505 → 2,495 | Sai um alvo de 271,43 Hz onde não havia altura anotada |
| amy_15_01, 2,900 s | 0,640 | 0,098 → −2,461 | 2,905 → 2,895 | Perde-se um alvo correto de 52,464 MIDI para referência 52,743 |

Nos dois casos a mesma parcela mudou a decisão do corte. A margem de aproximadamente 0,28 semitom no segundo caso está dentro do critério de acerto. Isso explica o custo de simplesmente reduzir o peso.

## Experimentos controlados

Cada célula apresenta **falsos alvos / quadros fracos sem barra**. Os 250 clipes incluem os 69 originais. A coluna dos 28 sextos trechos é um subconjunto adicional para comparação com a rodada anterior. São os mesmos 14 intérpretes de calibração. Os cinco reservados permaneceram fora da análise.

| Única intervenção por execução | 69 originais | 28 sextos trechos | 250 no total |
| --- | ---: | ---: | ---: |
| Controle 2.8 | 634 / 135 | 191 / 68 | 1.845 / 572 |
| Retirar o termo direto `4 * rm` | 472 / 223 | 135 / 107 | 1.326 / 928 |
| Desativar apenas a extensão final | 592 / 181 | 176 / 98 | 1.728 / 772 |
| Ocultar RMVPE sem altura anotada só em `_boundary_support` | 393 / 136 | 123 / 68 | 1.145 / 576 |
| Ocultar RMVPE sem altura anotada no filtro final inteiro | 288 / 138 | 92 / 69 | 857 / 579 |
| Elevar a confiança das medições existentes a 1 apenas nos quadros fracos anotados | 679 / 77 | 199 / 45 | 1.972 / 332 |

**Os três últimos controles consultam deliberadamente a resposta correta.** Usam o centro anotado mais próximo, empates em direção ao próximo quadro. Servem para localizar o efeito causal dentro do software. Não medem um novo modelo, uma taxa alcançável ou uma correção disponível em produção. Os efeitos das linhas se sobrepõem e não devem ser somados.

Entre os 69 originais, ocultar as leituras do RMVPE no filtro final retirou 347 falsos alvos e criou um. Aumentar a confiança nos trechos fracos recuperou 70 quadros e perdeu 12, mas só 17 dos 70 recuperados acertaram a altura a meio semitom. Recuperar a duração sem verificar a melodia pode piorar a experiência de canto.

Como controle separado, limitei cada proposta de GAME ao primeiro e último quadro com canto anotado dentro dela, com meia janela de 10 ms em cada ponta, removendo propostas sem canto. Reexecutei as etapas posteriores. Restaram 510 falsos alvos e 143 quadros fracos sem barra. Esse controle não divide silêncios internos. Ocultar as leituras do SwiftF0 sem altura anotada desde a entrada manteve 579 e 140. Os controles mostram por que a simples presença de erros no primeiro mapa não determina qual intervenção é mais eficaz.

## Decisões que se desfazem

Nos 69 clipes, a extensão final reabriu 24 quadros falsos anteriormente retirados, além de 29 quadros fracos legítimos. Em Kenshin_5_01, a janela retirada de 1,645 a 1,725 s acabou parcialmente coberta pela barra seguinte iniciada em 1,715 s. O quadro de 1,720 s voltou a ser cobrado. Em Ani_1_01, o mesmo mecanismo devolveu o quadro cantado de 3,200 s. A lista final de cortes subtrai esses intervalos recuperados. Para observar a sequência é necessário inspecionar também o estado anterior à extensão.

## Limite da constatação e direção de correção

A dependência causal do filtro foi demonstrada. A origem física de cada frequência residual continua em aberto. Em 252 dos 634 quadros falsos, os dois detectores tinham confiança de pelo menos 0,5 e concordavam a menos de um semitom. Em 102 dos 135 quadros fracos ausentes, nenhum dos dois atingia esse nível. Exigir concordância ou aumentar o corte global não separa essas populações.

A mudança estrutural indicada é tratar a presença de canto pontuável e a altura como decisões separadas. A primeira precisa de evidência temporal de início e fim de voz que não seja apenas uma transformação da mesma saliência. A segunda pode continuar acompanhando a frequência. A decisão de reabrir cortes deve preservar o motivo da rejeição anterior para auditoria. A próxima comparação deve contabilizar falsos alvos, cobertura fraca e acertos de altura em conjunto.

## Reprodução local

O diagnóstico lê apenas as observações de calibração em JSON já presentes em `.local/diagnosis`. Recria o mapa do começo ao fim a partir das saídas dos detectores, confere a repetibilidade do controle e imprime contagens. Não grava músicas, não publica mapas nem altera o serviço. Os arquivos de áudio e observações locais não integram o relatório.

```bash
for grupo in original additional fifth sixth
do
  .local/krk2/bin/python -B scripts/diagnose_studio_support.py "$grupo"
done
```

A tabela de seis intervenções corresponde ao código 2.8. O [diagnóstico atual](krk-2.9-presenca-altura-tempo.md) testa a presença independente e a extensão das barras, pois o termo direto de saliência foi removido. As inspeções pontuais, o teste com os limites do GAME e as demais sondagens desta rodada estão no diretório local `.local/diagnosis/root-cause`.
