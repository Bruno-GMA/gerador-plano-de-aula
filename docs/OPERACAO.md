# Operação: setup da VPS, benchmark, pipeline e deploy

> Manual técnico (antes era o README). Visão geral do projeto: [README](../README.md). Os caminhos abaixo são relativos à raiz do repositório.

Fase 1: benchmark de SLMs quantizados (llama.cpp / `llama-bench`) em uma VPS ARM
(Oracle Always Free, 2 OCPU, 12 GB) para decidir a viabilidade do projeto.
Veja `CLAUDE.md` para o contexto completo.

## Testes

Requer Python >= 3.11 (somente biblioteca padrão).

```
python3 -m unittest discover -s tests -v
cd web && npm ci && npm test          # front (Node >= 22)
```

## Setup da VPS

Ubuntu (aarch64) na Oracle Always Free. O commit do llama.cpp fica em `scripts/versions.env`.
Substitua `$VPS_USER` e `$VPS_HOST`.

A VPS mantém uma única cópia do código, em `/srv/gerador/app` (criada pelo `setup-vps.sh`).
O bootstrap abaixo só existe porque essa pasta ainda não existe na primeira vez.

```
# 1. no seu computador: enviar scripts/ e deploy/ para uma pasta temporária (só no bootstrap)
ssh $VPS_USER@$VPS_HOST 'mkdir -p ~/bootstrap'
scp -r scripts deploy $VPS_USER@$VPS_HOST:~/bootstrap/

# 2. na VPS: preparar (pacotes, swap desativado, diretórios, unidades do timer)
ssh -t $VPS_USER@$VPS_HOST 'sudo bash ~/bootstrap/scripts/setup-vps.sh'

# 3. no seu computador: sincronizar o código para /srv/gerador/app (a partir daqui, só essa cópia)
scripts/sync-code.sh

# 4. na VPS, dentro de tmux (compilação longa; sobrevive a queda do ssh): compilar o llama.cpp
ssh -t $VPS_USER@$VPS_HOST 'tmux new -A -s build "bash /srv/gerador/app/scripts/build-llamacpp.sh"'

# 5. no seu computador: trazer os --help reais para o repositório
SHA=$(sed -n 's/^LLAMACPP_REF=//p' scripts/versions.env)
mkdir -p docs/llamacpp-help/$SHA
scp $VPS_USER@$VPS_HOST:/opt/llama.cpp/$SHA/help/'*.txt' docs/llamacpp-help/$SHA/

# 6. preencher docs/vps/ambiente.md com a saída real (lscpu, os-release, região,
#    extensões da CPU) e conferir os --help contra a seção "Verificação de flags"
```

Depois do passo 3 (Setup da VPS), `~/bootstrap` pode ser apagado. Para rodar o setup de novo:
`sudo bash /srv/gerador/app/scripts/setup-vps.sh`. Os comandos seguintes usam sempre
`/srv/gerador/app/scripts/...`.

Resultado: binários em `/opt/llama.cpp/<commit>/bin/`, symlink `/opt/llama.cpp/current`
e `build-info.json` ao lado, lido por `bench/envinfo.py`. `swapon --show` deve ficar vazio.

## Reproduzir o benchmark

Requer `.env` (copie `.env.example` e preencha `VPS_HOST`/`VPS_USER`) e a VPS já preparada
(seção anterior). O swap precisa estar desligado: o runner aborta se estiver ativo
(`--allow-swap` só para depuração).

Espaço em disco: os modelos de `bench/grid.toml` somam ≈ 18,9 GB, fora o código-fonte e os
builds do llama.cpp. Confira com `df -h /` na VPS antes da primeira grade completa. Ao trocar o
commit do llama.cpp, os diretórios antigos `/opt/llama.cpp/src/build-<sha>` e `/opt/llama.cpp/<sha>`
podem ser apagados.

```
# 1. no seu computador: sincronizar o código para /srv/gerador/app/ (se mudou algo)
scripts/sync-code.sh

# 2. na VPS: fumaça com o menor modelo (esperado: 4 linhas status=ok, peak_rss_mb preenchido)
ssh $VPS_USER@$VPS_HOST
cd /srv/gerador/app
python3 -m bench.run --grid bench/grid.toml --models-dir /srv/gerador/models \
  --llama-bench /opt/llama.cpp/current/bin/llama-bench \
  --build-info /opt/llama.cpp/current/build-info.json \
  --out-dir /srv/gerador/results --only qwen3.5-2b-q4_0

# 3. grade completa em dois horários (horário de Brasília), ex.: madrugada e meio da tarde,
#    cada um dentro de tmux (mesmo comando, sem --only)
tmux new -s bench
python3 -m bench.run --grid bench/grid.toml --models-dir /srv/gerador/models \
  --llama-bench /opt/llama.cpp/current/bin/llama-bench \
  --build-info /opt/llama.cpp/current/build-info.json \
  --out-dir /srv/gerador/results

# 4. no seu computador: trazer os resultados (backup local em results/)
scripts/pull-results.sh

# 5. copiar docs/benchmark/TEMPLATE-resultados.md para docs/benchmark/AAAA-MM-DD-resultados.md
#    e preencher só com números medidos
```

Saída: `bench-<run_id>.csv` e `env-<run_id>.json` em `/srv/gerador/results`.

## Teste de fumaça do modelo de plano

O modelo de plano fica em `schemas/plano-unidade-neopolis.schema.json` (plano de Unidade = bimestre;
design em `docs/superpowers/specs/2026-11-26-modelo-plano-unidade-design.md`). O teste abaixo gera um
plano real no `llama-server` e confere que os códigos saem só das candidatas (1 a 3) e que nenhum texto
passa de 300 caracteres. Não é benchmark. Rode com nenhum benchmark em execução (lock
`/tmp/gerador-bench.lock` livre). As candidatas de exemplo (`plano/exemplos/candidatas-noticia.json`)
vêm do bncc-dados e ainda não foram conferidas contra o PDF do MEC.

```
# 1. no seu computador: sincronizar (inclui plano/ e schemas/)
scripts/sync-code.sh

# 2. na VPS: subir o servidor em segundo plano e esperar ficar pronto
tmux new -d -s server "/opt/llama.cpp/current/bin/llama-server -m /srv/gerador/models/Qwen3.5-2B-Q4_0.gguf \
  -t 2 -c 4096 -np 1 --host 127.0.0.1 --port 8080 --reasoning-budget 0"
until curl -sf 127.0.0.1:8080/health; do sleep 2; done

# 3. na VPS: gerar um plano (saída 0 = ok)
cd /srv/gerador/app && python3 -m plano.smoke --url http://127.0.0.1:8080 \
  --template schemas/plano-unidade-neopolis.schema.json \
  --candidatas plano/exemplos/candidatas-noticia.json --turma "6º ano" --etapa "2º bimestre" \
  --texto "No bimestre vou trabalhar notícia: leitura de jornais, identificar fato e opinião, e no fim a turma escreve uma notícia sobre a escola."

# 3b. na VPS: plano semanal (Penedo): troca o schema e passa o período em vez da etapa
cd /srv/gerador/app && python3 -m plano.smoke --url http://127.0.0.1:8080 \
  --template schemas/plano-semanal-penedo.schema.json \
  --candidatas plano/exemplos/candidatas-noticia.json --turma "6º ano" --periodo "30/11 a 04/12" \
  --texto "Nesta semana a turma revisa a notícia sobre a escola e entrega o trabalho na sexta-feira."
# No semanal, a gramática aceita até 90/135 caracteres e o código corta em 60/90 (limite da professora):
# `aparados` lista os campos cortados, `output_final` traz o texto final e o stderr traz um aviso.
# `no_teto` lista campos que bateram no teto da gramática (corte do modelo). As duas taxas são métricas a acompanhar:
# o primeiro teste real (2B Q4_0) já passou do limite de 60 no `desdobramentos`.

# 4. na VPS: derrubar o servidor (não disputar CPU com os benchmarks)
tmux kill-session -t server
```

## Recuperação das habilidades

Dados da BNCC: [bncc.dev](https://github.com/bncc-dev/bncc-dados) (mantido pela Profy), licença CC BY 4.0, versão
`dados-2026.08` (commit `7f70ff1de33c4a1cc2ed18604a45fa5c4678494f`). Design em
`docs/superpowers/specs/2026-12-02-recuperacao-habilidades-design.md`.

```
# 1. baixar o arquivo do commit fixado (o hash do blob deve ser fd4250a52f2d9e605e612fada873ee478972154e)
mkdir -p /tmp/bncc && curl -sL -o /tmp/bncc/ef.json \
  https://raw.githubusercontent.com/bncc-dev/bncc-dados/7f70ff1de33c4a1cc2ed18604a45fa5c4678494f/dados/bncc-2018/ensino-fundamental.json
git hash-object /tmp/bncc/ef.json

# 2. importar o recorte (120 habilidades de LP do 6º/7º ano) para data/bncc.sqlite (ignorado pelo git)
python3 -m plano.bncc --json /tmp/bncc/ef.json --db data/bncc.sqlite

# 3. candidatas para um texto livre; --saida grava {codigo: descricao} (aceito por `plano.smoke --candidatas`)
python3 -m plano.recuperacao --db data/bncc.sqlite --turma "6º ano" -k 8 --saida /tmp/cand.json \
  --texto "No bimestre vou trabalhar notícia: leitura de jornais e produção de uma notícia sobre a escola."

# 4. medir a pertinência com exemplos rotulados pela professora (recall@k e algum@k)
python3 -m plano.avaliar_recuperacao --db data/bncc.sqlite --exemplos exemplos.json --k 5 8
```

`exemplos.json` é uma lista de `{"texto": "...", "turma": "6º ano", "codigos": ["EF67LP09", ...]}`. O gabarito precisa
vir da professora (textos reais, sem nome de aluno): sem ele não se afirma que as candidatas são pertinentes. Sem nenhum
casamento, `plano.recuperacao` sai com código 1 e pede mais detalhes; código 2 = turma ou exemplos inválidos; código 3 =
banco ou arquivo ilegível.

## Pipeline de geração (com logs)

Gera um plano de ponta a ponta e grava uma linha por geração em `logs.sqlite` (CLAUDE.md §6 e §7). Design em
`docs/superpowers/specs/2026-12-02-pipeline-geracao-logs-design.md`. **Só as gerações feitas na VPS contam como dado
da fase 2** (tempo, memória e carga são lidos do host do `llama-server`; a coluna `host` separa os testes locais).

```
# 1. no seu computador: sincronizar o código (grava /srv/gerador/app/VERSION com o commit)
scripts/sync-code.sh

# 2. na VPS, uma vez (ou ao trocar a versão do dataset): importar a BNCC do commit fixado, com hash conferido
bash /srv/gerador/app/scripts/importar-bncc.sh

# 3. na VPS: subir o servidor (fora das janelas do benchmark: 03:00–04:40 e 22:00–23:40, horário de Brasília)
tmux new -d -s server "/opt/llama.cpp/current/bin/llama-server -m /srv/gerador/models/Qwen3.5-2B-Q4_0.gguf \
  -t 2 -c 4096 -np 1 --host 127.0.0.1 --port 8080 --reasoning-budget 0"
until curl -sf 127.0.0.1:8080/health; do sleep 2; done

# 4. na VPS: gerar (plano de Unidade com --etapa; semanal com --template plano-semanal-penedo e --periodo)
cd /srv/gerador/app && python3 -m plano.gerar --template plano-unidade-neopolis --turma "6º ano" \
  --etapa "2º bimestre" --bncc-db /srv/gerador/data/bncc.sqlite --logs-db /srv/gerador/data/logs.sqlite \
  --texto "No bimestre vou trabalhar notícia: leitura de jornais, fato e opinião e uma notícia sobre a escola."

# 5. registrar a avaliação da professora (usável; dificuldade = esforço de uso, 1 a 5)
python3 -m plano.logs avaliar --db /srv/gerador/data/logs.sqlite --id 1 --usavel sim --dificuldade 2 \
  --comentario "usou com poucos ajustes"

# 6. no seu computador: backup fora da VPS (backup/ não vai para o git) e exportação para CSV
scripts/pull-logs.sh
python3 -m plano.logs exportar --db backup/logs-<data>.sqlite --saida logs.csv
```

Saída do `plano.gerar`: 0 ok; 1 sem candidatas ou saída inválida (as duas ficam no log); 2 entrada inválida (não
grava); 3 servidor ou banco inacessível.

## Front (Roteirize)

App Next.js em `web/`: a professora escreve como pensou a aula, o plano aparece campo a campo, cada campo tem um
botão de copiar e, no fim, ela avalia (usável, esforço 1–5, comentário). O Next.js roda o pipeline Python como
subprocesso (`python3 -m plano.gerar --stream-json --texto-stdin`; o texto vai pelo stdin, nunca na linha de comando)
e nunca abre os bancos: a avaliação também passa por `python3 -m plano.logs avaliar`. Design:
`docs/superpowers/specs/2026-12-02-front-nextjs-design.md`; produto e visual: `PRODUCT.md`.

```
# sem modelo: llama-server falso (scripts/llama_falso.py) e logs em data/logs-dev.sqlite (não é dado da pesquisa)
scripts/dev-web.sh --fake            # abre em http://localhost:3000

# com um llama-server de verdade em LLAMA_URL (padrão http://127.0.0.1:8080)
scripts/dev-web.sh
```

Variáveis: `.env.example` (no computador, copie para `web/.env.local`). Em `next dev` sem `APP_SENHA` o login é
dispensado e `/entrar` redireciona para `/`; para ver a tela de login localmente, defina `APP_USUARIO`, `APP_SENHA` e
`APP_SEGREDO_SESSAO` em `web/.env.local`. Em produção, sem `APP_SENHA` ou sem `APP_SEGREDO_SESSAO` válido (≥ 32
caracteres, `openssl rand -base64 48`) tudo responde 500.

Login: página `/entrar` com `APP_USUARIO`/`APP_SENHA` e cookie de sessão assinado (HMAC-SHA256, `HttpOnly`,
`SameSite=Lax`, `Secure` fora do `next dev`, 30 dias); todas as páginas e rotas de API exigem a sessão. Botão "Sair" na
barra superior. Depois de 5 erros por IP em 15 min, a 6ª tentativa recebe 429; o contador fica em memória e zera quando o
app reinicia. O IP é a última entrada do `X-Forwarded-For` (a do Traefik); o Next sempre preenche o cabeçalho (com o IP do
socket, se faltar), então a porta 3000 nunca pode ficar exposta direto: o cliente mandaria o próprio `X-Forwarded-For`,
trocando a última entrada a cada tentativa, e escaparia do bloqueio. Só atrás do Traefik. "Sair" apaga o cookie só
neste navegador (a sessão não tem estado no servidor): para derrubar todas as sessões (cookie vazado), troque
`APP_SEGREDO_SESSAO`. No deploy: retirar o Basic Auth da aba Security do Easypanel, comparar o IP que o app vê com o IP
real do cliente (se o Traefik estiver em modo ingress no Swarm, ele pode ver um único IP interno para todos, e 5 erros de
qualquer pessoa trancariam a professora por 15 min) e confirmar que o Traefik não confia em `X-Forwarded-For` mandado
pelo cliente; usar HTTPS (o cookie `Secure` não funciona sem ele fora de `localhost`).
Uma geração por vez (a segunda recebe 409).

Para o deploy (passo 6), o contêiner precisa do `/proc` do host montado só leitura (`PROC_ROOT=/host/proc`), do
`build-info.json` do llama.cpp, do lock do benchmark, de `/srv/gerador/data/` com escrita e de `GERADOR_HOST`; a
lista está na spec do front.

## Créditos

Habilidades da BNCC: [bncc.dev (mantido pela Profy)](https://github.com/bncc-dev/bncc-dados), dados sob CC BY 4.0
(versão `dados-2026.08`, commit `7f70ff1de33c4a1cc2ed18604a45fa5c4678494f`).

## Timer noturno (manter a VPS ativa)

O `setup-vps.sh` (rodado a partir do bootstrap, que inclui `deploy/`) instala (sem habilitar) `deploy/systemd/bench-nightly.{service,timer}`, que rodam a grade às
03:00 e 22:00 (America/Sao_Paulo) como carga útil. Detalhes, decisões pendentes (PAYG vs carga
agendada) e o checklist de verificação na VPS (ainda não feita): `docs/ops/keepalive.md`.
Habilite o timer só depois do build do llama.cpp e da primeira execução manual completa ("Reproduzir o benchmark", passo 3):

```
sudo systemctl enable --now bench-nightly.timer
systemctl list-timers bench-nightly.timer
```

Uma execução manual concorrente sai com código 3 (mesmo lock `/tmp/gerador-bench.lock`).
