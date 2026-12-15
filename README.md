# Roteirize: planos de aula alinhados à BNCC com IA local, sem GPU

A professora escreve (ou fala) como pensou a aula. Em cerca de 35 segundos recebe o plano pronto, no modelo da rede dela e com as habilidades da BNCC certas para a turma. Tudo roda em um modelo de linguagem pequeno, numa VPS ARM gratuita, sem GPU e sem API paga.

Escopo atual: Língua Portuguesa, 6º e 7º ano (Ensino Fundamental II).

<!-- Demonstração: substitua esta linha pelo GIF, por exemplo ![Roteirize em uso](docs/img/roteirize.gif) -->

## O problema

Professores do Fundamental II precisam entregar planos de aula no formato exigido pela rede de ensino, citando os códigos das habilidades da BNCC (por exemplo, `EF67LP09`). Fazer isso à mão é trabalho repetitivo, toda semana e todo bimestre.

Ferramentas de IA genéricas aceleram a escrita, mas têm dois problemas:

- **Custo:** dependem de API paga ou de assinatura.
- **Confiabilidade:** um modelo de linguagem livre pode escrever um código de habilidade que não existe, ou que é de outro ano. O professor só descobre se conferir um por um.

## Para quem foi feito

O projeto nasceu para resolver o problema real de uma professora de Língua Portuguesa do 6º e do 7º ano, que trabalha com os modelos de plano das redes de **Neópolis (SE)** e **Penedo (AL)**. A ferramenta foi construída em cima dos planos que ela de fato entrega, e cada plano gerado pode ser avaliado por ela. Essas avaliações são os dados que guiam as próximas versões.

## Como funciona

```mermaid
flowchart LR
    A["Texto ou fala<br/>da professora"] --> B["Busca BM25 na BNCC<br/>5 a 8 habilidades candidatas"]
    B --> C["llama.cpp + Qwen3.5-2B<br/>JSON Schema: códigos só da lista"]
    C --> D["Plano campo a campo<br/>descrições oficiais da BNCC"]
    D --> E["Avaliação da professora<br/>+ log da geração"]
```

1. **Entrada livre.** A professora descreve a aula, o bimestre ou a semana em texto ou por voz. A tela pede que ela não digite nomes de alunos.
2. **Recuperação.** Uma busca BM25 sobre as 120 habilidades de Língua Portuguesa do 6º/7º ano seleciona de 5 a 8 candidatas para aquele texto e aquela turma.
3. **Geração restrita.** O modelo recebe um JSON Schema em que o campo de códigos é um `enum` com apenas essas candidatas. Ele não consegue escrever um código fora da lista: **os códigos BNCC são válidos por construção**, não por sorte.
4. **Resultado.** O plano aparece campo a campo na tela, enquanto é gerado. As descrições das habilidades vêm do banco oficial, e não do texto do modelo. Cada campo tem um botão de copiar.
5. **Avaliação e log.** A professora marca se o plano é usável, quanto esforço levou para ajustar (1 a 5) e deixa um comentário. Cada geração grava tempo, memória e avaliação em um log.

## Resultados medidos

Benchmark feito na VPS de produção: Oracle Cloud Always Free, ARM (aarch64), 2 OCPU, 12 GB de RAM, sem GPU.

| Métrica | Qwen3.5-2B, quantização Q4_0, 2 threads |
|---|---|
| Geração de texto | 11,97 tokens/s |
| Leitura do prompt | 55,6 tokens/s |
| Memória de pico | ~2,5 GB |
| Tempo por plano de Unidade | ~35 s (36,2 s no teste de ponta a ponta) |
| Custo de infraestrutura | R$ 0 |

Foram comparados os modelos de 2B e 4B em quatro quantizações (Q4_0, Q4_K_M, Q5_K_M e Q8_0), com 1 e 2 threads. O 4B levaria cerca de 80 s por plano. Relatório completo: [docs/benchmark/2026-11-26-resultados.md](docs/benchmark/2026-11-26-resultados.md).

**O que ainda não foi medido:** a qualidade pedagógica dos planos. A velocidade e o custo estão comprovados; a comparação de qualidade entre os finalistas (2B Q4_0, 2B Q8_0 e 4B Q4_0), com a avaliação da professora, é a próxima etapa.

## Tecnologias e por que foram escolhidas

| Tecnologia | Papel | Por quê |
|---|---|---|
| **llama.cpp** (`llama-server`) | Inferência | Roda modelos quantizados em CPU ARM, sem GPU. Aceita JSON Schema na requisição, o que permite restringir a saída do modelo. |
| **Qwen3.5-2B, Q4_0** | Modelo de linguagem | O mais rápido do benchmark, com ~2,5 GB de memória. Q4_K_M e Q5_K_M ficaram mais lentos sem vantagem que justificasse. |
| **Decodificação restrita** (JSON Schema com `enum`) | Garantia dos códigos BNCC | Em vez de pedir ao modelo para "não inventar", a gramática impede fisicamente que ele escreva um código fora das candidatas. Também limita o tamanho de cada campo. |
| **BM25 em Python puro** | Recuperação das habilidades | O universo é pequeno (120 habilidades): busca lexical resolve sem precisar de modelo de embeddings nem de banco vetorial. |
| **Python 3.11, só biblioteca padrão** | Pipeline, benchmark e logs | Nada para instalar ou atualizar na VPS além do próprio Python. |
| **SQLite** | Banco da BNCC e logs | Arquivo único, sem servidor de banco; backup é copiar o arquivo. |
| **Next.js 16, React 19 e TypeScript** | Interface (Roteirize) | Mostra o plano campo a campo durante a geração (streaming). O Next.js chama o pipeline Python como subprocesso, passa o texto pelo stdin (nunca pela linha de comando) e não acessa os bancos diretamente. |
| **Web Speech API (pt-BR)** | Entrada por voz | Ditado sem custo e sem servidor de transcrição próprio. Funciona no Chrome e no Edge; a tela avisa que o áudio é transcrito pelo Google (Chrome) ou pela Microsoft (Edge). |
| **Oracle Cloud Always Free** | Hospedagem | Custo zero. A restrição de hardware (2 núcleos ARM) é justamente o que o projeto quer provar que é suficiente. |
| **Docker, Easypanel e Traefik** | Deploy | Aplicação em contêiner, com HTTPS e proxy reverso. |
| **Login próprio** | Acesso | Cookie de sessão assinado (HMAC-SHA256, HttpOnly) e bloqueio por IP após 5 tentativas erradas em 15 minutos. |
| **unittest e Vitest** | Testes | Testes do pipeline em Python e da interface em TypeScript. |

## Funcionalidades

- **Dois modelos de plano:** plano de Unidade (bimestre, rede de Neópolis/SE) e plano semanal (rede de Penedo/AL), cada um definido por um JSON Schema.
- **Entrada por texto ou voz** (ditado em português, no Chrome e no Edge).
- **Plano exibido campo a campo**, com botão de copiar em cada campo.
- **Limites de tamanho respeitados:** no plano semanal, cada campo cabe no limite de caracteres que a professora usa.
- **Avaliação de cada plano:** usável ou não, esforço de 1 a 5 e comentário.
- **Login** e uma geração por vez, para não disputar a CPU da VPS.

## Privacidade

- Nenhum dado de aluno é pedido ou guardado, e a interface pede que a professora não digite nomes.
- O modelo roda na própria VPS: o texto da professora não é enviado para nenhuma API de IA de terceiros.
- Exceção declarada: na entrada por voz, o áudio é transcrito pelo serviço do navegador (Google ou Microsoft), e a tela avisa isso.

## Estado atual e próximos passos

**Fase 1 (atual):** em validação com a professora. Velocidade e custo medidos. Próximos passos:

- medir a qualidade dos planos com os três modelos finalistas;
- definir as metas de tempo até a primeira linha e de tempo total por plano.

**Fase 2 (planejada):** mais professoras, avaliação às cegas e comparação com um LLM na nuvem, para um artigo científico na área de Informática na Educação (SBC). A fase 1 já registra os dados que essa comparação vai precisar.

## Rodar localmente (sem modelo)

Requisitos: Python 3.11 ou superior e Node.js 22 ou superior. O modo `--fake` usa um servidor de modelo falso, então não é preciso baixar nenhum modelo.

```bash
git clone https://github.com/Bruno-GMA/gerador-plano-de-aula.git
cd gerador-plano-de-aula

# 1. Importar a BNCC (arquivo do commit fixado do bncc-dados)
mkdir -p /tmp/bncc && curl -sL -o /tmp/bncc/ef.json \
  https://raw.githubusercontent.com/bncc-dev/bncc-dados/7f70ff1de33c4a1cc2ed18604a45fa5c4678494f/dados/bncc-2018/ensino-fundamental.json
python3 -m plano.bncc --json /tmp/bncc/ef.json --db data/bncc.sqlite

# 2. Instalar a interface e subir em http://localhost:3000
(cd web && npm ci)
scripts/dev-web.sh --fake
```

Testes:

```bash
python3 -m unittest discover -s tests -v
cd web && npm test
```

Setup da VPS, compilação do llama.cpp, benchmark, pipeline com logs e deploy: [docs/OPERACAO.md](docs/OPERACAO.md).

## Documentação

- [docs/OPERACAO.md](docs/OPERACAO.md): manual técnico (VPS, benchmark, pipeline, deploy).
- [docs/benchmark/2026-11-26-resultados.md](docs/benchmark/2026-11-26-resultados.md): resultados e decisão do benchmark.
- [PRODUCT.md](PRODUCT.md) e [DESIGN.md](DESIGN.md): produto e identidade visual do Roteirize.
- [CLAUDE.md](CLAUDE.md): contexto completo do projeto e decisões técnicas.

## Créditos e licença

- Habilidades da BNCC: [bncc.dev](https://github.com/bncc-dev/bncc-dados) (mantido pela Profy), dados sob CC BY 4.0, versão dados-2026.08 (commit `7f70ff1`). Uma amostra de 20 habilidades foi conferida contra o documento oficial do MEC ([docs/bncc/conferencia-amostra.md](docs/bncc/conferencia-amostra.md)).
- Código sob a [licença MIT](LICENSE).
