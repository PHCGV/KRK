# Redução de vazamento vocal no instrumental de MIRROR

O relato atual aponta 0:26–0:31 e ocorrências semelhantes. A [revisão auditiva anterior do KRK](../../experiments/stage-1/reviews/mirror-instrumental.json) identifica voz principal aguda ainda audível no instrumental de MIRROR em 0:27–0:31 e 1:03–1:06. Também registra duas respostas vocais que devem permanecer, em 0:11–0:14 e 0:46–0:50. A identificação do relato atual com MIRROR é uma hipótese baseada nesses horários. Antes do ensaio, confirmar a gravação e o instrumental exatos pelos hashes.

A escuta histórica das variantes A/B/C/D registrou ausência de melhora perceptível. Há [prévias RoFormer e BVE posteriores](mir1k-separation-pitch-benchmark.md#comparação-auditiva-pendente-em-ado---mirror), ainda sem aceite. O KARA2 segue como referência da comparação. A média de separação em gravações com fontes isoladas não estabelece a qualidade de MIRROR nem distingue voz principal de respostas do refrão.

## 1. Reprocessar os trechos com mais contexto

Reprocessar o original de 0:26–0:31 e 1:03–1:06 com áudio antes e depois de cada ocorrência. Com o mesmo KARA2, variar a posição das janelas mantendo a sobreposição fixa. A comparação histórica já incluiu variantes com 50% de sobreposição, com e sem o processamento adicional do separador. Deslocar a grade mantendo os parâmetros fixos testa uma hipótese diferente. O [worker local](../../experiments/stage-1/krk_lab/worker.py) expõe a configuração de sobreposição, cujo padrão é 25%. O [adaptador MDX](https://github.com/nomadkaraoke/python-audio-separator/blob/main/audio_separator/separator/architectures/mdx_separator.py#L1635-L1725) combina blocos sobrepostos com uma janela de ponderação.

Se o resíduo variar com as bordas, testar a reconstrução com contexto maior e usar somente o centro confiável. Se continuar nas mesmas sílabas, testar um separador de arquitetura diferente nos mesmos recortes, por exemplo Hybrid Demucs, e tratar sua saída como candidata para escuta. Reintegrar apenas candidatos aprovados, com alinhamento por amostra, ganho compatível e transição gradual. Esta é a primeira opção da equipe porque reaproveita o modelo instalado e testa com baixo custo se a segmentação contribui para o vazamento. A troca de arquitetura exige medir tempo e memória. [API do Demucs](https://github.com/facebookresearch/demucs/blob/main/docs/api.md)

## 2. Atenuar o resíduo com Fourier e uma máscara suave

Comparar os espectrogramas de tempo e frequência do vocal e do instrumental. Gerar uma máscara limitada no tempo e em amplitude onde o resíduo acompanhe a voz principal em frequência e fraseado. Usar coerência entre os canais ou concordância com uma segunda estimativa da voz como apoio, incluindo controles com instrumentos e respostas vocais. Aplicar a atenuação de forma gradual e reconstruir o áudio pela transformada inversa. Ouvir também o sinal retirado para detectar perda de instrumentos e de vozes de apoio.

O filtro pode tirar instrumentos que dividem os harmônicos da voz e pode deixar consoantes ou caudas de reverberação. Restringir a intervenção às regiões com evidência suficiente. [Open-Unmix](https://joss.theoj.org/papers/10.21105/joss.01667.pdf#page=4) documenta o uso de filtragem no domínio de tempo e frequência em separação musical. O [estudo ISMIR sobre máscaras suaves de voz](https://archives.ismir.net/ismir2014/paper/000177.pdf#page=1) descreve os limites de usar harmônicos isoladamente. A máscara proposta ainda precisa de protótipo e validação no KRK.

## 3. Separar voz principal, apoio e instrumentos

Testar a configuração completa do UVR BVE, incluindo atribuição de papéis e o ajuste de saída do modo original. O ensaio local com entrada vocal mais 10% de instrumental reproduziu apenas parte do fluxo. Somar um provável apoio ao instrumental inicial deixa audível a voz principal que já vazou para ele. Comparar com um sistema treinado para produzir três pistas, usando as estimativas da mixagem original para formar o karaokê com instrumentos e apoio. [Ensaio local e limites](lead-backing-separation.md#variante-f-entrada-condicionada-pela-redução-de-instrumental) · [Implementação UVR](https://github.com/Anjok07/ultimatevocalremovergui/blob/master/separate.py#L2864-L2901) · [Estudo VocalRep, tabela 2](https://aclanthology.org/2026.findings-acl.1785.pdf#page=6)

É o caminho para casos recorrentes em que o papel vocal importa, com custo maior de integração. A capacidade de manter respostas quando a mesma pessoa grava a voz principal e as harmonias exige verificação por escuta. Disponibilidade e licença dos pesos precisam ser verificadas antes de escolher um candidato. Medir o consumo em CPU com 8 GB antes de integrar.

## Aceite

Áudio prepara candidatos em série e mantém os recortes no relógio da gravação. Qualidade compara em escuta cega e com volume equiparado, com uma avaliação para vazamento da voz principal e outra para preservação das respostas e dos instrumentos. O comparativo deve incluir os quatro recortes acima, as transições antes e depois e, antes de generalizar a mudança, outras gravações fora da calibração. Medir também duração, alinhamento, tempo de processamento e pico de memória. Medidas objetivas de vazamento e perda de instrumentos exigem referências separadas. [Estudo de erros perceptivos em separação](https://zenodo.org/records/17811573)

Pesquisa documental concluída. Nenhuma inferência, escuta nova ou alteração no pipeline foi realizada nesta rodada.

## Separação automática por frases

A versão 07 aplicava Demucs com horários manuais. O usuário ouviu a expressão
“もう一回！” cortada. O [modo experimental do worker](../../experiments/stage-1/krk_lab/worker.py)
usa o vocal estimado pelo Demucs para localizar regiões cantadas e o vocal
estimado pelo separador de karaokê para avaliar se pertencem à voz principal.
A decisão vale para a região inteira, com transições suaves. Mudanças
persistentes de papel vocal podem separar regiões mesmo durante canto contínuo.
Apoio provável ou papel incerto mantém o áudio de referência.

O perfil é selecionado por `"separation": {"method": "phrase-demucs"}` na
configuração experimental. Requer o arquivo local `955717e8-8726e21a.th` no
diretório de modelos. O adaptador confere o SHA-256 antes de carregar o modelo
oficial na CPU. A configuração padrão continua com o separador de karaokê. O
teste integrado usou o caminho normal do worker em um recorte isolado de 18 s.

Na inferência da faixa inteira, o algoritmo escolheu oito regiões para reduzir
o vocal principal, sem receber os horários relatados como entrada. Em torno
das ocorrências relatadas, tratou como incertas as regiões 1:28,760–1:29,934 e
1:37,056–1:38,430. Esses limites vieram do áudio e não certificam a posição
exata da expressão japonesa. Os dois modelos fornecem estimativas e podem
confundir apoio simultâneo, duetos e instrumentos. A avaliação por escuta
continua pendente. [WAV e comparativo](../../.local/listening/mirror-frases-toxB5S/index.html)
