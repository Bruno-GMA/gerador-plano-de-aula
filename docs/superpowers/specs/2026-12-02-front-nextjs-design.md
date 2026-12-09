# Design: front em Next.js (gerar, copiar e avaliar)

Data: 2026-12-02. Status: rascunho para aprovação do autor. Implementa o passo 5 do §12 do CLAUDE.md.

## Intenção

A professora monta o plano **no computador**, num sistema da rede em que preenche campo por campo. O front existe para
encaixar nesse fluxo: ela escreve em texto livre como pensou a aula, o plano aparece campo a campo enquanto o modelo
gera, e ela **copia cada campo com um clique**, troca de aba e cola no sistema. Ao terminar de colar, avalia o plano na
mesma tela (usável, esforço de uso 1–5, comentário). Essa avaliação é o dado principal da fase 2.

## Objetivos, não objetivos, antiobjetivos

- **Objetivo:** uma página com formulário → plano em streaming → botões de copiar → avaliação, gravando tudo pela
  tabela de log já existente (`plano/logs.py`).
- **Não objetivos:**
  - histórico de planos (a avaliação é feita logo depois de colar; decidido pelo autor);
  - edição do plano na tela;
  - exportar para DOCX ou PDF;
  - layout caprichado para celular (só precisa funcionar);
  - CI, imagem no GHCR e configuração do Easypanel (passo 6). Aqui só ficam registradas as exigências que o passo 6
    vai cumprir.
- **Antiobjetivos:**
  - o texto da professora em qualquer log do Next.js ou do contêiner, ou na linha de comando de um processo (§7);
  - uma rota de API sem autenticação;
  - o front escrever a descrição de uma habilidade (ela vem do banco, pelo pipeline);
  - uma geração que não vira linha de log.

## Abordagens consideradas

1. **(Escolhida pelo autor) O pipeline em Python roda dentro do contêiner do Next.js.**
   - A imagem leva Node e Python, e a rota de API inicia o `plano.gerar` como subprocesso.
   - O Easypanel monta, só para leitura, os caminhos do host de que as medidas dependem.
   - Vantagens:
     - um único artefato versionado, então o `app_commit` vale para a tela e para o pipeline;
     - nenhum serviço novo.
   - Custos:
     - a imagem fica maior;
     - o pipeline precisa receber caminhos e hostname por configuração.
2. **Serviço HTTP mínimo em Python no host, com o Next.js só de tela e proxy.** Não escolhida: é um serviço a mais e
   tem dois caminhos de deploy (imagem e rsync), com risco de a tela e o pipeline ficarem em versões diferentes.
3. **Reescrever o pipeline em TypeScript.** Descartada, como na spec do pipeline: duplicaria a recuperação e o corte e
   perderia o pico de memória.

## A tela (uma página, desktop primeiro)

```
┌─ Gerador de plano de aula ─────────────────────────────────────────────┐
│ Modelo:  (•) Plano de Unidade – Neópolis   ( ) Plano semanal – Penedo  │
│ Turma: [6º ano ▾]   Etapa: [2º bimestre ▾]      (semanal: Período: [__])│
│ Como pensei o bimestre:                                                │
│ ┌────────────────────────────────────────────────────────────────────┐ │
│ │                                                                    │ │
│ └────────────────────────────────────────────────────────────────────┘ │
│ ⚠ Não escreva nomes de alunos.                          [ Gerar plano ] │
├────────────────────────────────────────────────────────────────────────┤
│ Habilidades                                                            │
│   EF06LP01 [⧉]  descrição oficial…                                     │
│ Especificações                                                    [⧉]  │
│   texto do campo…                                                      │
│ Metodologia (escrevendo…)                                              │
├────────────────────────────────────────────────────────────────────────┤
│ Avaliação: Deu para usar? (•) Sim ( ) Não                              │
│ Esforço para usar: 1 2 3 4 5    Comentário: [______]   [ Enviar ]      │
└────────────────────────────────────────────────────────────────────────┘
```

**Formulário**
- Os campos vêm do `x-template` de cada schema:
  - `turmas`;
  - `etapas` (só no plano de Unidade) ou `periodo` (só no semanal; desde 2026-12-07 escolhido em dois campos de data, Início e Fim, e enviado como `dd/mm a dd/mm`; ver `web/lib/periodo.ts`), conforme `entradas`;
  - `prompt_texto_livre`, que dá o rótulo da caixa de texto ("Como pensei o bimestre" ou "Como pensei a semana").
- O aviso para não escrever nomes de alunos fica sempre visível, junto da caixa de texto.

**Plano**
- Os campos aparecem na ordem do schema, com os rótulos de `x-template.rotulos`.
- Durante a geração, o texto de cada campo cresce à medida que chega. Ao fim, ele é substituído pelo **plano final**
  que o pipeline devolve (já cortado no limite e com as descrições oficiais).

**Copiar**
- Cada campo de texto tem um botão com o ícone `Copy` do lucide-react, que copia **só o texto do campo**, sem o rótulo.
- Cada habilidade tem o seu próprio botão de copiar, que copia **só o código**. A descrição oficial fica visível ao
  lado. Decisão minha; se o sistema da rede pedir outra coisa, troca-se.
- Depois do clique, o ícone vira `Check` por ~2 s. Não há mensagem flutuante.
- Os botões de copiar só ficam ativos quando a geração termina com `ok`, para que ela nunca copie um texto antes do
  corte.

**Estados**
- Recuperando habilidades → escrevendo (os campos aparecem) → pronto.
- `sem_candidatas`: mensagem pedindo para descrever um pouco mais (gênero textual, atividades).
- `saida_invalida` e `erro_servidor`: mensagem simples pedindo para tentar de novo.
- O botão "Gerar" fica desabilitado durante a geração. Cada geração dura ~45 s, então a tela mostra que está
  trabalhando (o tempo decorrido, por exemplo).

**Avaliação**
- Fica no rodapé do plano e só aparece em geração `ok`, porque só esse plano chega a ser usado.
- Pede: usável (sim/não, obrigatório), esforço de uso (1–5, obrigatório) e comentário (opcional).
- Ao enviar, a tela agradece e trava a avaliação.
- Uma geração nova limpa a tela.

**Rodapé**
- Crédito do bncc-dados (CC BY 4.0): "Habilidades da BNCC: bncc.dev (mantido pela Profy)", com link para
  https://github.com/bncc-dev/bncc-dados. Fecha a pendência do §11.

**Visual:** feito pela skill impeccable (preferência do autor). A UI deve ser sóbria e legível ao lado de outra aba:
texto em tamanho confortável, sem decoração.

## Ligação Next.js ↔ pipeline

**Rotas de API do Next.js**
- `POST /api/gerar`:
  - recebe `{template, turma, etapa|periodo, texto}`;
  - inicia `python3 -m plano.gerar --stream-json --texto-stdin ...` com `execFile`/`spawn`, sem shell;
  - escreve o texto da professora no **stdin**, nunca na linha de comando;
  - repassa à tela o stdout do processo, que é NDJSON, como stream.
- `POST /api/avaliar`:
  - recebe `{log_id, usable, difficulty, comment}`;
  - chama `python3 -m plano.logs avaliar` também sem shell.
  - O Node nunca abre os bancos SQLite: quem grava é sempre o Python.

**Mudanças no Python**
- O pipeline ganha um callback de trecho em `gerar()`: `llama.chat_stream` repassa cada pedaço de conteúdo, e o resto
  continua igual.
- `plano.gerar` ganha:
  - `--stream-json`, que imprime um evento JSON por linha no stdout;
  - `--texto-stdin`;
  - `--proc-root`, `--build-info`, `--bench-lock` e `--host`. O `--host` sobrescreve o `socket.gethostname()`, que no
    contêiner daria o nome do contêiner.

**Eventos do `--stream-json`**
1. `{"tipo":"candidatas","habilidades":[{"codigo","descricao_oficial"}]}`: emitido depois da recuperação, para a tela
   mostrar a descrição assim que o código aparecer.
2. `{"tipo":"trecho","texto":"..."}`: os pedaços da saída do modelo.
3. `{"tipo":"fim","status","log_id","plano","erro"}`: sempre o último evento.

**O que fica com a tela**
- **Quando não há linha de log** (decisão minha)
- O Node valida a entrada antes de iniciar o processo: modelo conhecido, turma, etapa ou período e texto não vazio.
  Entrada inválida devolve 400 e não chama o Python, coerente com "entrada inválida não é uma geração".
- Se o processo terminar sem emitir `fim` (banco inacessível, mais de um `llama-server`, exceção, processo morto), o
  Node sintetiza um `fim` com `status: "erro_servidor"`, `log_id: null` e uma mensagem genérica. O stderr vai para o
  log do contêiner sem o texto da professora.
- **Log do servidor** (atualizado em 2026-12-09, branch `fix/melhoria-logs`): uma linha JSON por evento
  (`web/lib/registro.ts`), com `ts`, `nivel` (`info`, `aviso`, `erro`) e `evento`. É o que o Easypanel mostra.
  - `geracao_fim`: uma por geração, com `template`, `status` (também `sem_fim` e `nao_iniciou`), `log_id`,
    `codigo_saida`, `duracao_ms` e `erro`; o fim do stderr (até 2.000 caracteres) só quando o status não é `ok`.
  - `avaliacao_falhou`: `log_id` e o erro. O comentário da professora não entra.
  - `config_verificada`: na partida (`web/instrumentation.ts`), confere sem abrir os SQLite se `APP_RAIZ` tem o
    pipeline, se `BNCC_DB` pode ser lido, se `LOGS_DB` pode ser gravado e se `LLAMA_URL/props` responde, com os
    caminhos absolutos. Motivo: em 2026-12-09, `BNCC_DB`/`LOGS_DB` relativos (resolvidos em `/app/data`, que não
    existe na imagem) e `LLAMA_URL=127.0.0.1` (o próprio contêiner) só apareciam como "erro ao abrir um banco".
  - O texto da professora e o comentário dela nunca vão para esse log (CLAUDE.md §7).
- Banco inacessível agora vem no `fim` com qual banco e o caminho absoluto (`plano.pipeline.BancoInacessivel`).
- O antiobjetivo "uma geração que não vira linha de log" vale para toda geração que **chega à recuperação**, como na
  spec do pipeline.

A tela junta os trechos e lê o JSON parcial para mostrar cada campo enquanto ele cresce. A escolha do leitor
  incremental (biblioteca ou implementação própria) fica com quem implementar.
- O evento `fim` é a fonte da verdade.

**Geração simultânea**
- Só uma geração por vez. Uma trava em memória no servidor Next.js devolve 409 enquanto houver uma geração em curso.
  São dois núcleos e uma usuária só.
- Se a aba fechar no meio, o processo vai até o fim e grava o log. É uma geração real e conta como dado.
- Nesse caso, **a avaliação dessa geração se perde** (decisão minha). Recuperá-la exigiria guardar o resultado no
  servidor e uma rota de leitura, o que contraria "sem histórico" e "o Node não toca nos bancos". O caso deve ser raro.
  A trava 409 se solta quando o processo termina.

**Benchmark agendado** (decidido pelo autor)
- A rodada da tarde saiu das 15h e foi para as **22h** (BRT), para não disputar os núcleos com a professora. O
  `bench-nightly.timer` foi trocado no repositório e na VPS em 2026-12-02.
- Se mesmo assim ela gerar durante um benchmark, nada muda na tela: a coluna `bench_em_execucao` já marca o caso.

**Configuração**
- Por variáveis de ambiente, com `.env.example`:
  - `LLAMA_URL`;
  - `BNCC_DB` e `LOGS_DB`;
  - `PROC_ROOT`, `BUILD_INFO`, `BENCH_LOCK` e `GERADOR_HOST`;
  - `APP_USUARIO`, `APP_SENHA` e `APP_SEGREDO_SESSAO` (≥ 32 caracteres).
- Sem valor definido, cada variável assume o padrão do computador do autor, para o desenvolvimento local.
- **No contêiner (Easypanel)**, os padrões relativos não servem: `BNCC_DB=/srv/gerador/data/bncc.sqlite`,
  `LOGS_DB=/srv/gerador/data/logs.sqlite` (o bind do host) e `LLAMA_URL=http://172.17.0.1:8080` (o llama-server
  escuta na ponte `docker0`). Conferir a linha `config_verificada` no log depois de cada deploy.

## Autenticação

> Atualizado em 2026-12-07: o Basic Auth foi substituído por login próprio (spec `2026-12-02-melhorias-futuras-design.md`, seção 1).

- Página `/entrar` e cookie `sessao` assinado (HMAC-SHA256 com `APP_SEGREDO_SESSAO`, `HttpOnly`, `SameSite=Lax`,
  `Secure` fora do desenvolvimento, 30 dias). O `proxy.ts` exige a sessão em **todas** as rotas, página e API; as rotas
  de API conferem de novo, como pede o §4. Usuário e senha (`APP_USUARIO`/`APP_SENHA`) são comparados em tempo constante.
- 5 erros por IP em 15 min dão 429 (contador em memória). No Traefik o IP é a última entrada do `X-Forwarded-For`. Sob `next start`/`next dev` o
  cabeçalho sempre existe (o Next o preenche com o IP do socket); a espera de 1 s é só um fallback. A porta 3000 não
  pode ser exposta direto: o cliente mandaria o próprio `X-Forwarded-For` e trocaria a última entrada a cada tentativa,
  escapando do bloqueio.
- O Basic Auth do Easypanel **não é mais usado**: retirar da aba Security no deploy.
- Sem `APP_SENHA` ou sem `APP_SEGREDO_SESSAO` válido, tudo responde 500, a menos que seja `next dev` sem `APP_SENHA`
  (tudo liberado).

## Exigências para o passo 6 (deploy), registradas aqui

**Imagem**
- Imagem linux/arm64 com Node e Python 3, contendo `web/` já compilado, `plano/` e `schemas/`.
- `app_commit` gravado na imagem pelo CI (arquivo `VERSION`, como o `sync-code.sh` já faz).

**Montagens do host no contêiner, só para leitura salvo indicação**

| Caminho no host | Para quê |
|---|---|
| `/proc`, montado em `/host/proc` | `PROC_ROOT=/host/proc` (pid, linha de comando e pico de memória do llama-server) |
| `/opt/llama.cpp/current/build-info.json` | commit do llama.cpp |
| `/tmp/gerador-bench.lock` | benchmark em execução |
| `/srv/gerador/data/` (**leitura e escrita**) | `bncc.sqlite` e `logs.sqlite` |

**Outras exigências**
- `GERADOR_HOST` com o hostname da VPS.
- O contêiner alcança o `llama-server` pela interface interna do host.
- `loadavg` vem de `os.getloadavg()`, que já mostra a carga do host dentro do contêiner.
- A montagem do lock deve ser do **diretório** ou de um caminho que exista sempre. Quem implementar o passo 6 confere
  como o lock é criado.

## Estrutura

- `web/`: app Next.js (App Router, TypeScript, lucide-react). A versão é a estável atual, conferida na hora.
- O Python fica onde está.
- Testes:
  - Python: os modos novos do `plano.gerar`, com o `fake_llama_server` existente;
  - Next.js: a leitura incremental do JSON, a montagem do formulário a partir do schema e as rotas, com o processo
    Python simulado;
  - pelo menos uma verificação de ponta a ponta, rodando a página contra o servidor falso.

## Minhas decisões (para o autor conferir)

- O botão de copiar da habilidade copia só o código.
- Os botões de copiar só ficam ativos no plano final, depois do corte.
- A avaliação só aparece em geração `ok`.
- Uma geração por vez (409). A geração continua se a aba fechar.
- O texto vai por stdin. O Node não toca nos bancos.
- O Next.js tem login próprio por cookie de sessão (2026-12-07); o Basic Auth do Easypanel não é mais usado.

## Deixado para quem implementar

- O leitor de JSON parcial.
- O visual detalhado (pela skill impeccable).
- A organização dos componentes.
- A forma exata de testar o stream no navegador.
