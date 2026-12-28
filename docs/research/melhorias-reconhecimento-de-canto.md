# Reconhecimento de canto no KRK — segmentação e modelos

Pesquisa e ensaio de 06/12/2026. A verificação parte de MIRROR, da Ado. A transcrição padrão anterior teve **74,754% de erro por caractere** contra a letra candidata salva do Genius. A recuperação seletiva subiu para **75,639%**, apesar da redução de omissões. A letra está vinculada ao hash da gravação e ainda carece de revisão por escuta. Ela foi usada apenas para medir a divergência. [Medição anterior](acuracia-letras-geradas.md#comparação-após-a-recuperação-seletiva)

## 1. Segmentar pelo envelope de energia da voz

Syed e colaboradores delimitam trechos pela amplitude eficaz, ou RMS, dos vocais separados. Em Jam-ALT e MUSDB-ALT, as novas fronteiras reduziram o erro por palavra em relação aos cortes nativos do Whisper, inclusive quando o áudio decodificado era a gravação original. O recorte por idioma em Jam-ALT cobre alemão, inglês, espanhol e francês. [Artigo, seções II-F e III-B](https://arxiv.org/html/2506.15514v1#S3.SS2)

### Ensaio local controlado

Usei o vocal separado completo com o mesmo SHA-256 da execução anterior e o Whisper Small local, forçado a japonês, em CPU, INT8, duas threads, busca com largura cinco e limiar de silêncio 0,6. Executei duas segmentações em série. As duas forneceram ao reconhecedor os mesmos dados de áudio original do vocal separado, limitados pelas fronteiras de cada método. Nenhuma filtragem espectral foi aplicada ao áudio enviado ao reconhecedor. Não usei a letra como instrução do modelo.

| Método | Janelas | Áudio enviado | Caracteres emitidos | Edições sobre 1.018 | Erro por caractere |
| --- | ---: | ---: | ---: | ---: | ---: |
| Passagem padrão anterior | — | Faixa completa | 479 | 761 | 74,75% |
| Recuperação seletiva anterior | — | Faixa e recortes adicionais | 681 | 770 | 75,64% |
| Cortes por RMS de banda inteira | 8 | 176,51 s | 520 | 736 | **72,30%** |
| Cortes por RMS de Fourier, 250–4.000 Hz | 11 | 163,91 s | 567 | 794 | 78,00% |

No ensaio atual, o RMS de banda inteira evitou **25 edições** frente à passagem padrão anterior. O método por banda gerou **58 edições a mais** do que o RMS de banda inteira. Os tempos de decodificação das janelas foram 22,9 s e 40,5 s, respectivamente, medidos após carregar o modelo. As duas segmentações foram testadas em uma faixa. Os tempos e a precisão no hardware-alvo de 8 GB permanecem em aberto.

### Cálculo

Para cada quadro de 512 amostras a 16 kHz, com janela Hann e avanço de 160 amostras, calculei:

\[
\operatorname{RMS}_m = \sqrt{\frac{1}{512}\sum_{n=0}^{511}(w[n]x_m[n])^2}.
\]

Na variante de Fourier de tempo curto, somei a energia das frequências positivas entre 250 e 4.000 Hz. Dobrei essa energia para contar as frequências negativas e dividi por 512 antes de tirar a raiz. Verifiquei a identidade de Parseval na banda inteira dos **17.977 quadros**. Para ambas as variantes, normalizei pelo máximo, usei limiar de amplitude 0,1 (−20 dB), uni intervalos separados por até 1 s, acrescentei margem de 200 ms, descartei sobras inferiores a 350 ms e dividi intervalos longos no menor nível de energia entre 22 e 28 s. A variante espectral mudou só a escolha dos cortes. A densidade de energia ajuda a localizar eventos acústicos, mas ainda inclui consoantes, harmônicos e resíduo instrumental. Um filtro projetado com Laplace faria sentido se surgisse uma hipótese específica de resposta ou reverberação; o ensaio mediu limites no tempo.

## 2. Comparar um reconhecedor treinado para cantar

HeartTranscriptor adapta o Whisper Medium a letras cantadas. Na tabela 20 dos autores, o modelo registrou **18,01% de erro por caractere em japonês**, ante **26,30%** do Turbo, em 200 recortes de até 30 s com vocais separados por Demucs. O teste é do próprio grupo, em recortes de japonês. Ele não mede MIRROR, faixa japonesa completa, Vocaloid ou português. Os pesos são publicados com licença Apache-2.0 e configuração Whisper padrão. A execução oficial ensina CUDA. A conversão CTranslate2 INT8 é candidata para o KRK offline sem GPU, com compatibilidade, latência e pico de memória ainda a verificar. [Artigo, tabela 20](https://arxiv.org/html/2601.10547v2#S5.SS3), [Configuração do modelo](https://huggingface.co/HeartMuLa/HeartTranscriptor-oss/blob/main/config.json), [Execução oficial](https://heartmula.com/models/hearttranscriptor), [Quantização CTranslate2](https://opennmt.net/CTranslate2/quantization.html)

## 3. Usar início de notas e evidência acústica para selecionar candidatos

Deng e colaboradores combinaram espectrograma, altura e início de notas em um modelo de transcrição. O erro por palavra passou de **69,22% para 68,29%** no DALI e de **77,3% para 76,2%** no Jamendo. O ganho foi modesto e dependeu da qualidade das pistas. No KRK, experimentaria usar começos de notas e transições espectrais para marcar janelas duvidosas e exigir evidência acústica para aceitar palavras extras. Silêncio e apoio vocal precisam de casos de teste separados. A pontuação de melodia existente de MIRROR ainda carece de homologação. [Deng et al., tabela 1](https://archives.ismir.net/ismir2022/paper/000076.pdf#page=5), [Estado da referência melódica](../transferencia-opendot/repasses/audio.md)

## Ordem de avaliação

Manter RMS de banda inteira como candidato de segmentação e comparar um reconhecedor treinado em canto usando as mesmas janelas. Medir taxa de erro por caractere em japonês, taxa de erro por palavra em português e inglês, omissões, inserções em instrumentais e pico de memória. Congelar recortes revisados antes da escolha do candidato. Usar MIRROR para calibração e manter o corpus reservado fora dessa seleção. O resultado de 72,30% continua alto. Nenhuma variante foi ativada no produto e nenhuma faixa foi alterada no catálogo.
