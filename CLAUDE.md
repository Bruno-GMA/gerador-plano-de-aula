# Contexto do projeto: Gerador de Planos de Aula com SLM (BNCC) em VPS ARM

> Arquivo de contexto para o Claude Code. Leia inteiro antes de escrever código.
> Idioma do projeto: português (código e identificadores podem ficar em inglês).

## 1. Objetivo

Uma professora de Língua Portuguesa (6º e 7º ano) descreve **em texto livre** como pensou a aula.
O sistema devolve um **plano de aula estruturado em tabela**, com as **habilidades da BNCC corretas**
para aquele ano e componente, usando um **SLM (Small Language Model) rodando localmente em CPU ARM**,
sem GPU e sem API paga.

### Fases
- **Fase 1 (atual) – Portfólio/LinkedIn:** resolver o problema real de uma professora conhecida,
  com as ferramentas que o autor já domina e **custo zero de infraestrutura** (Oracle Always Free).
- **Fase 2 (futura) – Pesquisa para a SBC (alvo: SBIE/CBIE):** mais professoras, avaliação às cegas,
  comparação com um LLM na nuvem. **A fase 1 já deve registrar os dados que a fase 2 vai precisar** (ver §7).

### Fora do escopo
- Nenhum dado sensível: nada de dados de alunos, notas, laudos ou nomes. A interface deve avisar
  a professora para não digitar nomes de alunos.
- Fine-tuning (se um dia acontecer, será fora da VPS, em GPU externa).
- Outros componentes curriculares ou outros anos (por enquanto só Língua Portuguesa, 6º/7º ano).

## 2. Diferencial (para não virar "mais um gerador de plano de aula")

Já existem trabalhos com LLM + RAG + BNCC na SBC (por exemplo, WEI 2025 e iLuminIA no SBIE 2026) e produtos
comerciais (Profez, Khanmigo, Genspark). O diferencial deste projeto é:
**viabilidade de um SLM quantizado em CPU ARM de 2 núcleos, de custo zero, com garantia de códigos BNCC válidos
por construção (decodificação restrita).**
Toda decisão técnica deve preservar a capacidade de medir: **tempo, qualidade e custo**.

## 3. Hardware e restrições

- VPS **Oracle Cloud Always Free**, Ampere A1 (ARM64/aarch64), **2 OCPU = 2 núcleos físicos (sem SMT)**, **12 GB RAM**.
- CPU provavelmente Neoverse N1: NEON + dotprod; **i8mm/SVE provavelmente ausentes**. Confirme com `lscpu` e registre.
- Inferência é limitada pela largura de banda de memória e pelos 2 núcleos. **O processamento do prompt também é lento
  em CPU**: mantenha os prompts curtos (o RAG aumenta o prompt).
- **Não fazer build do Next.js na VPS.** Build no GitHub Actions → imagem Docker **arm64** no GHCR → o Easypanel
  só puxa a imagem (fonte "Docker Image", com tag imutável; nunca a fonte que compila a partir do GitHub).
- Swap desativado durante os benchmarks (para não contaminar as medições).

## 4. Stack (fase 1)

```
Next.js (front + rotas de API, TypeScript)
   ├─ SQLite: BNCC filtrada (Língua Portuguesa: EF06LP, EF07LP, EF67LP, EF69LP)
   ├─ SQLite: tabela de logs de geração e avaliação (§7)
   └─ llama-server (llama.cpp), API compatível com OpenAI, com gramática/JSON schema
Easypanel (Docker Swarm + Traefik) publica o Next.js: domínio e HTTPS (sem Basic Auth; o login é do app).
llama-server fica FORA do Easypanel: serviço systemd na VPS, mesmo binário do benchmark.
```

- **Easypanel:** gerencia só o app Next.js (imagem arm64 do GHCR). A imagem oficial `easypanel/easypanel` tem
  versão arm64 (conferido no Docker Hub em 2026-11-26). Requisitos da doc: Ubuntu, ≥ 2 GB de RAM, portas 80/443 livres.
- **llama-server nativo, não em contêiner:** o binário compilado na VPS com `-DGGML_NATIVE=ON` é otimizado para o
  Neoverse-N1 e é o que o benchmark mede; uma imagem compilada no CI não teria isso. Escuta só em interface interna
  (alcançável pelo contêiner do app), **nunca em porta pública**.
- Benchmark, timers e llama.cpp continuam no host (`/srv/gerador`, `/opt/llama.cpp`), fora do Easypanel.
- O Easypanel/Swarm/Traefik consome RAM/CPU o tempo todo: registrar em `docs/vps/ambiente.md` e considerar ao
  comparar benchmarks de antes e depois da instalação.

- **Sem Nest.js e sem FastAPI na fase 1.** O FastAPI pode entrar na fase 2, para scripts de avaliação em Python.
- llama.cpp compilado nativamente em aarch64 (`-DGGML_NATIVE=ON`). **Registrar o commit/build** em todo log.
- Autenticação simples (a usuária é uma só), mas nada de endpoint aberto na internet sem proteção.
  O app tem login próprio (página `/entrar`, cookie de sessão assinado); todas as páginas e rotas de API exigem a
  sessão. O Basic Auth do Easypanel não é mais usado.

## 5. Dados da BNCC

- Fonte candidata: projeto **bncc-dev/bncc-dados** (GitHub), com 1.721 aprendizagens em JSON/SQLite/CSV
  e fonte oficial e página em cada registro.
- **Antes de usar:** verificar a licença e conferir uma amostra (por exemplo, 20 habilidades) contra o PDF oficial do MEC.
- Importar só o recorte de Língua Portuguesa do 6º/7º ano. Campos mínimos: `codigo`, `ano(s)`, `componente`,
  `pratica_de_linguagem`, `campo_de_atuacao`, `objeto_de_conhecimento`, `descricao_oficial`.
- **Regra inviolável:** o modelo **nunca** escreve a descrição de uma habilidade. Ele só escolhe códigos,
  e o front busca a descrição oficial no banco.

## 6. Pipeline de geração

1. **Extração (saída curta):** o SLM converte o texto livre em JSON `{ano, tema, genero_textual, pratica, duracao_aulas, ...}`.
   Use gramática/JSON schema.
2. **Recuperação filtrada:** um filtro SQL por ano e componente reduz o universo. Depois vem um ranqueamento leve
   (BM25 ou embeddings pequenos) até ~5–8 habilidades candidatas.
   Não usar banco vetorial dedicado na fase 1: com poucas centenas de itens, seria exagero.
3. **Geração com decodificação restrita:** o JSON schema/GBNF do plano limita o campo `habilidades`
   a um **enum com os códigos candidatos**. Resultado: 0% de códigos inexistentes por construção.
   O que precisa ser medido é a **pertinência** do código escolhido.
4. **Streaming:** renderizar as linhas da tabela conforme chegam (parse incremental do JSON).
5. **Modo de raciocínio ("thinking"):** tratar como variável (ligado ou desligado) e medir o impacto no tempo.
   Não assumir que vale a pena.

**Modelo de plano:** o primeiro é o plano de **Unidade** (um bimestre) da rede de Neópolis/SE, em
`schemas/plano-unidade-neopolis.schema.json`: até 3 habilidades (códigos; descrição vem do banco) e 6 textos de
~230 caracteres (especificações, metodologia, atividades/avaliações, recursos didáticos, referências, registro de
adaptação). Turma e etapa vêm do formulário. **UX:** a professora escreve em texto livre e o modelo gera o plano;
ela não preenche campo por campo. Um arquivo por modelo; o **segundo modelo é o plano semanal `plano-semanal-penedo`** (`schemas/plano-semanal-penedo.schema.json`: período e turma
vêm do formulário; o modelo gera habilidades, desdobramentos didático-pedagógicos (limite 60) e resultado da
avaliação (limite 90), sem campo de status; a gramática aceita 90/135 e o código corta no limite). Design: `docs/superpowers/specs/2026-12-01-modelo-plano-semanal-penedo-design.md`.
Não inventar campos.
Design: `docs/superpowers/specs/2026-11-26-modelo-plano-unidade-design.md`.

## 7. Logs (obrigatório: são os dados da fase 2)

Cada geração grava uma linha com:

| Campo | Para quê |
|---|---|
| `id`, `timestamp` | Identificação |
| `input_text` | Texto livre da professora |
| `extracted_params` (JSON) | Avaliar a etapa de extração |
| `candidate_codes`, `chosen_codes` | Medir a pertinência das habilidades |
| `model`, `quantization`, `llamacpp_commit`, `threads`, `ctx_size`, `thinking` | Reprodutibilidade |
| `prompt_tokens`, `gen_tokens`, `ttft_ms`, `tokens_per_s`, `total_ms`, `peak_rss_mb` | Métricas técnicas |
| `output_json` | Resultado bruto |
| `template_id`, `turma`, `etapa` | Qual modelo de plano e contexto da geração |
| `field_lengths` (JSON) | Medir o respeito ao alvo de ~230 caracteres por campo |
| `status`, `erro` | `ok`, `sem_candidatas`, `saida_invalida`, `erro_servidor` e a mensagem |
| `periodo`, `raw_codes`, `output_final_json`, `aparados`, `no_teto` | Plano semanal e corte no limite da professora |
| `host`, `app_commit`, `bncc_versao`, `loadavg_1m`, `bench_em_execucao` | Onde e com que versão rodou; carga da VPS e benchmark noturno |
| `usable` (bool), `difficulty` (1–5), `comment` (texto opcional) | Avaliação da professora |

- `difficulty` (1–5) mede **o esforço de uso** da professora para usar o plano (decidido em 2026-11-26), não a adequação ao ano.
- Logs de aplicação/servidor **não devem** guardar o texto dos prompts fora dessa tabela.
- Exportar para CSV com um comando: `python3 -m plano.logs exportar --db ... --saida logs.csv`.
- Implementado em `plano/pipeline.py` e `plano/logs.py` (`python3 -m plano.gerar`); design em
  `docs/superpowers/specs/2026-12-02-pipeline-geracao-logs-design.md`. **Só as gerações feitas na VPS contam como
  dado da fase 2** (a coluna `host` separa os testes locais). `extracted_params` fica nulo enquanto a extração (§6.1)
  estiver fora. Backup fora da VPS: `scripts/pull-logs.sh`.
- **Front (Roteirize, `web/`):** Next.js chama `python3 -m plano.gerar --stream-json --texto-stdin` como subprocesso e
  `plano.logs avaliar` para a avaliação; o Node nunca abre os SQLite. Design:
  `docs/superpowers/specs/2026-12-02-front-nextjs-design.md`; produto/visual em `PRODUCT.md` e `.impeccable/`.
  Desenvolvimento sem modelo: `scripts/dev-web.sh --fake` (logs em `data/logs-dev.sqlite`, não contam).

## 8. Benchmark inicial (primeira tarefa: decide se o projeto é viável)

- Modelos candidatos com bom português (confirmar versões e GGUFs disponíveis no Hugging Face na hora):
  família **Qwen3.5** (pequenos, ex.: 2B/4B) e **Tucano 2** (0,5B–3,7B, nativo em português).
- Grade: modelo × quantização (Q4_K_M, Q4_0, Q5_K_M, Q8_0) × threads (`-t 1`, `-t 2`).
- Usar `llama-bench` (pp512, tg128, com repetições e aquecimento) → saída em **CSV**.
- Registrar: `lscpu`, versão do SO, commit do llama.cpp, data e hora (VPS compartilhada tem variância entre horários).
- Referência de tempo: um plano tem ~600–900 tokens. A 8 tok/s, isso dá 75–110 s. Concorrentes comerciais anunciam ~30–50 s.
  **Definir a meta de TTFT e de tempo total depois de medir**, sem chutar.
- Não publicar nenhum número de desempenho sem tê-lo medido na própria VPS.

## 9. ⚠️ Manter a VPS Always Free ativa (Oracle recupera instâncias ociosas)

**Problema:** a Oracle pode parar instâncias Always Free consideradas ociosas.
Pela documentação, isso acontece quando, numa janela de 7 dias, ficam abaixo de um limite de utilização,
ao mesmo tempo, a **CPU (percentil 95)**, a **rede** e a **memória** (a memória só conta nas instâncias A1).
Fontes diferentes citam limites de 10%, 15% e 20%.
**Verificar o valor atual na doc oficial:** https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm
Um sistema usado por uma única professora fica ocioso na maior parte do tempo, então **o risco é real**.
Há também relatos de que a cota gratuita foi reduzida ao longo de 2026.

**Opções a avaliar (em ordem de preferência):**
1. **Converter a conta para Pay As You Go**, mantendo só recursos Always Free.
   Relatos indicam que a recuperação de instâncias ociosas vale apenas para contas gratuitas sem pagamento.
   **Confirmar na doc oficial.** Exige cartão: configurar **budget e alertas de custo** em R$ 0,01
   para detectar cobrança acidental.
2. **Carga útil agendada, e não carga artificial:** cron noturno rodando os benchmarks e avaliações
   do próprio projeto (`llama-bench`, reprocessamento dos logs). Isso gera dados para a pesquisa e mantém o uso de CPU.
   Evitar scripts de "queimar CPU" à toa, que vão contra o espírito da política.
3. **Memória:** manter o modelo residente (`llama-server` sempre de pé; avaliar `--mlock`/`--no-mmap`,
   porque memória mapeada por `mmap` pode não contar como uso). **Medir** como a métrica de memória da OCI responde.
4. **Monitoramento:** alarme no OCI Monitoring para CPU/memória baixas + aviso por e-mail.
   Atenção também aos e-mails da Oracle de "idle instance".
5. **Plano de recuperação:** toda a infraestrutura reproduzível (script de setup + instalação do Easypanel +
   configuração do app documentada em docs/OPERACAO.md + `.env.example`).
   Backup periódico do SQLite (logs e avaliações) **fora da VPS**.
   Recriar uma instância A1 pode falhar por "Out of capacity", então o backup dos dados é o que realmente importa.

## 10. Regras para o Claude Code

- **Não inventar** códigos BNCC, nomes de modelos, flags do llama.cpp ou números de desempenho. Verificar na fonte ou na doc
  (`--help`), ou declarar a incerteza.
- Antes de usar uma flag do `llama-server`/`llama-bench`, conferir no `--help` da versão compilada (as flags mudam entre versões).
- Toda imagem Docker deve ser **linux/arm64**.
- Segredos só em `.env` (nunca commitar). Fornecer um `.env.example`.
- Preferir simplicidade: este é um projeto de uma pessoa, para uma usuária, na fase 1.
- Commits pequenos e descritivos. README com instruções de reprodução.

## 11. Pendências (dependem do autor ou da professora)

- [x] Modelo de plano de aula da professora → schema JSON definitivo (1º modelo: Unidade, 2026-11-26; 2º modelo: semanal Penedo, 2026-12-01).
- [x] Definição de `difficulty`: esforço de uso (decidido em 2026-11-26).
- [x] Consentimento da professora para uso anônimo das avaliações em pesquisa futura: obtido por escrito e verbalmente (informado pelo autor em 2026-12-01; o documento fica com o autor, fora do repositório).
- [x] Confirmar `lscpu` (extensões da CPU) e a região da VPS (Neoverse-N1, NEON + dotprod, sem i8mm/SVE; `sa-saopaulo-1`; ver `docs/vps/ambiente.md`).
- [x] Decidir a estratégia anti-recuperação (§9): **carga útil agendada** (`bench-nightly.timer` habilitado em 2026-11-26; PAYG não adotado por ora). Falta medir no console da OCI quanto a utilização sobe (`docs/ops/keepalive.md`).
- [x] Amostra de 20 habilidades da BNCC conferida contra o PDF do MEC pelo autor (2026-12-01; `docs/bncc/conferencia-amostra.md`).
- [x] Verificar a licença do dataset bncc-dados (2026-11-26): os **dados** (`dados/`) são **CC BY 4.0**; o **código** do
      pipeline é MIT (é o que o GitHub mostra no cabeçalho). Uso comercial e adaptação permitidos, **com atribuição**:
      "bncc.dev (mantido pela Profy)" com link para https://github.com/bncc-dev/bncc-dados. Nossa cópia = versão
      `dados-2026.08`, commit `7f70ff1de33c4a1cc2ed18604a45fa5c4678494f`, DOI 10.5281/zenodo.21625233.
- [x] Atribuição do bncc-dados (CC BY 4.0): crédito no rodapé da aplicação e no README (2026-12-02). Falta citar o
      dataset (`CITATION.cff` deles) no artigo da fase 2.
- [ ] Easypanel: confirmar no painel se o HTTPS é automático (Let's Encrypt) e se o subdomínio `*.easypanel.host`
      é gratuito para apps (a doc não confirma; o "Custom Service Domain" coringa é pago). Senão, usar domínio próprio.

## 12. Ordem de execução sugerida

1. Setup da VPS + compilação do llama.cpp + **benchmark (§8)** → decisão de viabilidade e do modelo.
2. Estratégia para manter a VPS ativa (§9) funcionando desde o início.
3. Importação e validação da BNCC (§5).
4. Schema provisório + pipeline (§6) com logs (§7).
5. Front em Next.js com streaming da tabela e formulário de avaliação (usável e dificuldade).
6. Deploy: CI gera imagem arm64 no GHCR → app no Easypanel (domínio + HTTPS; sem Basic Auth, o login é do app); llama-server como
   serviço systemd no host. Liberar 80/443 na Security List da OCI e no iptables do Ubuntu (imagens da Oracle bloqueiam).
7. Uso real por algumas semanas → métricas para o post (tempo médio, % de planos usáveis, custo, N avaliado).
