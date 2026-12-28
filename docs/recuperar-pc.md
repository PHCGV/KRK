# Recuperar o KRK após perder o PC

A [release privada de 28/12/2026](https://github.com/PHCGV/KRK/releases/tag/snapshot-2026-12-28) contém o estado de ensaio desse dia. O código sozinho não inclui a biblioteca. Mantenha o repositório privado. Quem tiver acesso à release também poderá baixar os áudios, as configurações e o histórico local.

## Iniciar a alpha 3.0

Use Fedora 45 x86-64 com pelo menos 10 GB livres, Python 3.11 ou posterior, Git e GitHub CLI. Instale as bibliotecas de execução com o comando abaixo se necessário.

```bash
sudo dnf install git gh python3 openssl-libs jsoncpp libuuid sqlite-libs zlib-ng-compat libstdc++
gh auth login
gh repo clone PHCGV/KRK KRK-restaurado -- --branch recuperacao-pc-2026-12-28
cd KRK-restaurado
python3 -B scripts/restore_pc.py
python3 -B scripts/run_alpha.py
```

Abra [a biblioteca da alpha](http://127.0.0.1:8780). Confira MIRROR e メーベル e abra **Ensaiar**. O preparo de músicas novas permanece pausado nessa versão. Encerre com Ctrl+C. Para iniciar novamente basta repetir o último comando.

O restaurador baixa `krk-pc.zip` (788 MiB), confere o SHA-256, verifica os seis bancos e seus artefatos, ajusta os caminhos e apaga o download temporário. O resultado ocupa cerca de 8,6 GB. Se já baixou o arquivo da release manualmente, use `python3 -B scripts/restore_pc.py --archive ~/Downloads/krk-pc.zip` em um clone novo. O programa recusa sobrescrever uma instalação existente. Não é necessário instalar os modelos para ouvir as faixas preparadas.

## Outras versões

Execute uma por vez na raiz do clone restaurado.

| Versão | Comando | Porta local |
| --- | --- | --- |
| Studio 2.14, catálogo principal em modo de reprodução | `python3 -B scripts/run_studio.py --playback-only` | 8770 |
| Prévia 2.15 | `python3 -B scripts/run_preview_215.py` | 8771 |
| Prévia 2.16 | `python3 -B scripts/run_preview_216.py` | 8773 |
| Prévia 2.17 | `python3 -B scripts/run_preview_217.py` | 8775 |
| Revisão 2.17b | `python3 -B scripts/run_preview_217.py --revised` | 8777 |

O catálogo principal contém três registros, 34 trabalhos e 25 sessões. Alright não tinha publicação preparada. Os outros cinco catálogos contêm as duas faixas de ensaio. O pacote preserva também os originais de teste. Não inclui gravações do navegador, preferências e fila do navegador, credenciais, ambientes virtuais, caches ou toda a pesquisa local. A cópia não se atualiza automaticamente.

## Processamento opcional do Studio

Para recuperar os pesos usados na preparação, execute `python3 -B scripts/restore_models.py` após a restauração, com curl e internet. O script usa [fontes e hashes fixados](../scripts/studio-models.json) e preserva arquivos locais divergentes. Reserve espaço adicional para vários GB. Os modelos dependem dos provedores externos.

Para processar novas faixas, reinstale também os dois ambientes Python com uv, FFmpeg, FFprobe e as dependências de compilação C++ (CMake, Drogon, SQLite e OpenSSL). Siga os comandos de [instalação do Studio](krk-studio.md) em uma cópia de desenvolvimento. Recompile o serviço no novo caminho porque o binário original contém o endereço dos workers no PC antigo. Preserve o perfil restaurado `.local/studio.json` e dispense a geração de um novo perfil. Confira com `python3 -B scripts/run_studio.py --check` antes de iniciar o processamento. Essa etapa é independente da reprodução e não foi validada de ponta a ponta em outro PC.
