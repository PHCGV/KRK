
# Etapa 1 — Validação técnica com as músicas disponíveis

## 1. Ponto de partida e objetivo

Desenvolver um laboratório reproduzível de preparação musical e avaliação vocal, utilizando como lote inicial os arquivos de [musicas para teste](<D:/Users/Pedro/Downloads/Trabalho/Projetos Pessoais/krk/musicas para teste>).

A inspeção encontrou **10 MP3s, aproximadamente 39 MiB e 37min44s de áudio**, segundo os metadados do Windows. Não há letras, anotações ou referências melódicas na pasta. A decodificação completa dos arquivos ainda deverá ser verificada.

| Arquivo disponível | Duração aproximada | Destinação inicial |
| --- | ---: | --- |
| `Ado - MIRROR.mp3` | 3:00 | Calibração; primeiro teste do pipeline |
| `Ado - うっせぇわ.mp3` | 3:23 | Calibração |
| `【Ado】メーベル 歌いました.mp3` | 3:13 | Calibração |
| `Hitorie - アンノウン・マザーグース.mp3` | 4:44 | Calibração |
| `パメラ／バルーン (self cover).mp3` | 3:16 | Calibração; conferência de versão |
| `Kendrick Lamar - i.mp3` | 5:37 | Calibração; primeiro teste candidato em inglês |
| `Alright.mp3` | 3:15 | Identificação; calibração após classificação |
| `【Ado】シャルル Prod. by キタニタツヤ.mp3` | 3:44 | Reservada para avaliação final |
| `【Ado】モンストロ（Monstruo）.mp3` | 3:13 | Reservada para avaliação final |
| `Yorushika - DARMA GRAND PRIX.mp3` | 4:20 | Reservada para avaliação final |

Os nomes sugerem oito candidatas ao grupo japonês. A classificação será confirmada por audição; `Alright.mp3` não possui título/artista nos metadados consultados.

O lote permite começar o desenvolvimento, mas a conclusão da etapa continua exigindo o conjunto previsto no [Todo.md](<D:/Users/Pedro/Downloads/Trabalho/Projetos Pessoais/krk/Todo.md>): dez músicas por idioma, incluindo casos reais de Vocaloid.

## 2. Entregas e ordem de execução

### Entrega 1 — Inventário e laboratório reproduzível

- Inventariar os arquivos existentes com identificador estável, caminho relativo, SHA-256, tamanho, duração, codec, canais e frequência de amostragem.
- Conferir origem, autorização, idioma cantado, intérprete e versão. Resolver a identificação de `Alright.mp3` antes de incluí-la nas métricas por idioma.
- Validar leitura completa com FFmpeg/FFprobe. Detectar truncamento e corrupção antes de executar modelos.
- Testar caminhos com espaços, caracteres japoneses, parênteses e símbolos usando diretamente os nomes existentes.
- Preservar os MP3s originais. Todas as conversões e saídas serão gravadas em diretórios de execução separados.
- Organizar o laboratório em `experiments/stage-1/`, com comandos de diagnóstico, execução, comparação e geração de relatórios.
- Utilizar ambientes Python isolados, inicialmente Python 3.11, verificando compatibilidade das dependências em Windows e Linux.
- Executar uma etapa pesada por processo, registrando configuração, eventos, consumo de recursos e código de saída.

**Critério de saída:** os dez arquivos estão inventariados, erros de mídia são identificados e um sinal sintético percorre o laboratório nos dois sistemas.

### Entrega 2 — Referências e complementação do corpus

- Conferir por audição os idiomas e as características das gravações, incluindo coro, canto rápido, voz aguda e mudanças de idioma.
- Preparar letras completas correspondentes às gravações, com sua revisão.
- Selecionar três trechos de aproximadamente 30 segundos por música: representativo, difícil e transição vocal/instrumental.
- Anotar nesses trechos texto, tempos, leitura japonesa, melodia e regiões sem referência confiável.
- Registrar incertezas; saída automática sem revisão não será tratada como referência verdadeira.
- Preparar candidatos negativos: letra de outra versão, tradução, romanização e texto incompatível.
- Identificar voz sintetizada pela gravação. Covers humanos de composições associadas a Vocaloid não contarão como evidência de suporte a canto sintetizado.

**Complementação prevista, caso a classificação inicial se confirme:**

| Grupo | Disponível | Complementação |
| --- | ---: | --- |
| Japonês | 8 candidatas | Mais 2, priorizando Vocaloid real |
| Inglês | 1 identificada e `Alright` a conferir | Mais 8 se `Alright` for confirmada |
| Português | Nenhuma identificada | Mais 10 |

O conjunto final terá **18 músicas de calibração e 12 de avaliação**, com seis e quatro por idioma, respectivamente. As três reservas da tabela inicial não participarão da escolha dos filtros.

Para japonês, as cinco candidatas de calibração receberão uma música Vocaloid adicional; as três reservas receberão outra. Se isso não cobrir os casos exigidos, revisar a composição do grupo antes de congelar o corpus.

**Critério de saída:** referências revisadas, dez músicas por idioma e divisão congelada. A infraestrutura e os experimentos iniciais poderão avançar enquanto o corpus é completado.

### Entrega 3 — Pipeline automático de preparação

Começar com `Ado - MIRROR.mp3`, depois `Kendrick Lamar - i.mp3`. Incorporar uma música em português e uma gravação Vocaloid assim que disponíveis.

Implementar:

1. Inspeção e normalização, preservando a linha temporal.
2. Separação vocal com `audio-separator`, ONNX Runtime CPU e `UVR_MDXNET_KARA_2.onnx` como candidato inicial.
3. Transcrição com `faster-whisper`, modelo multilíngue `small`, CPU/INT8 e execução sem lote.
4. Caminho alternativo com letra conhecida fornecida em arquivo local autorizado.
5. Alinhamento local por idioma, utilizando WhisperX como candidato.
6. Referência melódica com `librosa.pyin`.
7. Leitura japonesa com SudachiPy e dicionário `core`.
8. Validação independente de texto, tempos, leitura e melodia.

Comparar vocal separado e áudio original durante a calibração. Segmentar automaticamente quando necessário e preservar os deslocamentos temporais dos trechos.

As anotações de avaliação não poderão auxiliar a preparação automática. O caminho de letra conhecida recebe apenas o texto autorizado, sem os tempos ou a melodia revisados.

Implementar saídas temporárias, cancelamento e reaproveitamento por hash/configuração. Artefatos incompletos ou inválidos não poderão aparecer como resultados aprovados.

**Critério de saída:** processamento automático dos arquivos iniciais com relatórios reproduzíveis, incluindo motivos de falha ou bloqueio.

### Entrega 4 — Áudio ao vivo e pontuação experimental

- Criar interface mínima React/TypeScript em `localhost`, com reprodução, seleção de microfone, referência e altura detectada.
- Implementar YIN como candidato inicial de detecção monofônica em AudioWorklet.
- Usar o relógio do áudio para sincronização e compensar latência por calibração.
- Reavaliar a calibração após troca de dispositivo; manter retorno de voz inicialmente desligado.
- Calcular afinação em cents, aceitando mudança de oitava.
- Medir ritmo sem realinhar automaticamente a performance de modo a esconder atrasos.
- Diferenciar silêncio, falha de captura e ausência de referência.
- Mostrar afinação e ritmo separadamente; ensaiar agregado inicial de 70%/30%, versionado e ajustável durante a calibração.
- Persistir métricas, mantendo o áudio do microfone somente em memória nesta etapa.

**Critério de saída:** sinais controlados e captura real distinguem afinação, desafinação, oitava, atraso e impossibilidade de avaliação.

### Entrega 5 — Calibração e validação em 8 GB

- Ajustar modelos e filtros exclusivamente com as músicas de calibração.
- Com sua revisão, definir limites numéricos de qualidade e usabilidade antes da avaliação final.
- Priorizar redução de aprovações incorretas, apresentando também a taxa de bloqueio.
- Congelar versões, modelos, configurações, filtros e pesos antes de avaliar as músicas reservadas.
- Executar os dois caminhos de texto em Windows e Linux nativos com 8 GB, usando CPU.
- Medir músicas completas para desempenho; medir precisão nos trechos anotados e identificar essa abrangência nos relatórios.
- Repetir três vezes os ensaios de desempenho de uma faixa representativa por idioma, distinguindo carregamento inicial e arquivos em cache.
- Incluir serviço experimental mínimo C++20/Drogon e SQLite na medição do conjunto, sem implementar catálogo ou API do produto.
- Encerrar o processamento pesado antes do canto e verificar liberação de recursos e recuperação posterior.
- Demonstrar execução offline após obter todos os modelos e recursos auxiliares.

**Critério de saída:** medições completas nos dois sistemas e resultados de qualidade calculados sobre músicas não utilizadas para ajustar os filtros.

### Entrega 6 — Relatório e decisão

- Consolidar resultados por idioma, Vocaloid, sistema e caminho de preparação.
- Publicar versões, hashes, licenças, configurações, falhas e limitações observadas.
- Classificar capacidades como aprovadas, reprovadas ou inconclusivas.
- Relacionar cada tarefa concluída da etapa 1 à sua evidência.
- Liberar a etapa 2 somente quando os requisitos obrigatórios tiverem validação suficiente.

## 3. Contratos internos do laboratório

Não haverá API pública nesta etapa. Os contratos experimentais serão versionados:

| Contrato | Conteúdo |
| --- | --- |
| Corpus | Identificador, arquivo/hash, idioma, gravação, autorização, características e grupo de avaliação. |
| Referência | Texto revisado, trechos, tempos, leitura, melodia, incertezas e versão da revisão. |
| Execução | Etapa, entradas, modelos, configuração e diretório de saída. |
| Eventos | Início, progresso disponível, conclusão, cancelamento e erro em JSONL. |
| Artefatos | Tipo, caminho, hash, duração, base temporal e validação. |
| Resultado | Ambiente, métricas, versões, decisão dos filtros e comparação com referências. |

Tempos serão relativos ao início da gravação, em segundos. Ausência de frequência ou referência será explícita. Identificadores estáveis permitirão trabalhar com arquivos de nomes semelhantes sem depender do título como chave.

## 4. Verificação e critérios de conclusão

| Área | Testes principais |
| --- | --- |
| Arquivos existentes | Decodificação completa, metadados ausentes, caminhos Unicode e preservação dos originais. |
| Separação | Resíduos vocais, perda de acompanhamento e artefatos por audição comparativa; métricas com stems verdadeiros apenas onde houver essas referências. |
| Texto | Erros por palavra/caractere, omissões e alucinações em regiões instrumentais. |
| Alinhamento | Erro mediano e percentil 95, cobertura e rejeição de letras incompatíveis. |
| Japonês/Vocaloid | Leitura efetivamente cantada, divergência do dicionário, coro e trechos rápidos. |
| Melodia | Precisão em cents, cobertura e regiões não avaliáveis. |
| Pontuação | Desvios de ±25/50/100 cents, oitavas de ±12 semitons e atrasos de 50/100/200/400 ms. |
| Captura | Permissão negada, desconexão, troca de dispositivo, silêncio e clipping. |
| Recursos | Memória do conjunto, CPU, paginação, duração, liberação de processos e continuidade do áudio. |
| Recuperação/offline | Cancelamento, saídas parciais, configurações incompatíveis e funcionamento sem rede. |

As dez músicas atuais são um **lote inicial de desenvolvimento**. Resultados nelas não comprovarão português, Vocaloid ou cobertura equivalente ao corpus completo.

Permanecem as decisões anteriores: sua revisão das referências, validação nativa nos dois sistemas, CPU como caminho obrigatório e prioridade à qualidade. Não será prometido prazo máximo de preparação. Limiares serão fixados após a calibração e não serão relaxados para fazer a avaliação final passar.

