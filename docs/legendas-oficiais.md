# Legendas oficiais no KRK

Use a letra original fornecida pelo artista, gravadora ou catálogo licenciado para a versão exata da gravação. Registre a condição que permite guardar a letra localmente e exibi-la no KRK. O programa registra a autorização informada pelo operador. A escolha da fonte, da versão da música, do idioma e a confirmação do relógio cabem a quem importa.

## Importar no catálogo local

Importe primeiro a gravação pela biblioteca. Use o próprio arquivo original como `--source` ou o caminho de original gerenciado pelo KRK. O importador registra a identidade pelos bytes do áudio. Use `--root` se o serviço estiver em uma raiz personalizada, passando a pasta `lyrics` dentro dessa raiz.

Para um arquivo autorizado já obtido da fonte, use o comando a seguir com seus próprios caminhos. A URL e a licença abaixo são exemplos.

```bash
python3 scripts/import_lyrics.py --official \
  --source '/caminho/gravacao-original.wav' \
  --url 'https://artista.example/lancamento' \
  --file '/caminho/legenda.vtt' \
  --permission 'Licença que permite guardar e exibir a letra no KRK' \
  --confirm-recording
```

Para baixar um arquivo público autorizado, use o endereço HTTPS direto, como `https://artista.example/lancamento/legenda.vtt`, e omita `--file`. O importador aceita o arquivo final sem redirecionamento e sem credenciais no endereço. Uma importação posterior só substitui a letra oficial se passar `--replace`.

Ao reabrir a faixa, a prévia usa a letra oficial sem repetir a separação ou a transcrição. Uma nova sessão solo usa a mesma fonte quando a faixa já está apta para cantar. São aceitos VTT, SRT, LRC, ELRC e TTML em UTF-8 que usem o relógio da gravação. O LRC pode informar somente inícios de linha. Nesses casos, o fim é inferido a partir da próxima marcação ou da duração do áudio. O TXT fica disponível para leitura, sem horários gerados. A disponibilidade de letra, o aceite de melodia e o estado geral da faixa são conferências separadas.

## Fontes na prática

- **YouTube.** Legendas exportadas com autorização podem entrar como arquivo. A API oficial exige permissão de edição para descarregar legendas. Uma página pública do clipe pode ser registrada como origem de um arquivo autorizado já obtido. [API de download de legendas](https://developers.google.com/youtube/data/reference/rest/v3/captions/download)
- **Musixmatch.** O fornecedor oferece uma API de letras licenciadas. Um arquivo obtido por esse meio pode ser importado quando o acordo aplicável permitir guardar e exibir a cópia local. O KRK ainda não consulta automaticamente esse catálogo. [SDK oficial](https://github.com/musixmatch/musixmatch-sdk)
- **Uta-Net e a página de MIRROR da Universal.** O Uta-Net descreve um serviço de exibição em seu site. A página da Universal identifica o lançamento e não disponibiliza uma legenda nessa página. A cópia experimental antiga de MIRROR continua com a autorização pendente. [Guia Uta-Net](https://www.uta-net.com/info/contents_info.html) · [Catálogo Universal](https://www.universal-music.co.jp/ado/products/uv1as-01474/)
