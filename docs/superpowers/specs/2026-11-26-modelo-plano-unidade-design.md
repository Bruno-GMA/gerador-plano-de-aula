# Design: modelo de plano "Unidade" (Neópolis/SE)

Data: 2026-11-26. Status: aprovado pelo autor em 2026-11-26.

## Intenção

Substituir o "schema provisório" do CLAUDE.md §6 pelo primeiro modelo real de plano: o plano de **Unidade** que a
professora usa na rede municipal de Neópolis/SE. Um plano de Unidade cobre **um bimestre inteiro**. Outro modelo
será apresentado depois, então cada modelo fica num arquivo próprio e isolado.

**Princípio de UX (do autor):** a professora escreve **de forma livre**, do jeito que pensou o bimestre, e o modelo
transforma isso neste plano. Ela não preenche campo por campo: a interface existe para aliviar a rotina dela.
Fora o texto livre, o formulário pede só o mínimo (turma e bimestre).

## Campos do modelo (como a professora descreveu)

| Campo | Quem preenche | Formato |
|---|---|---|
| Tipo de plano | fixo: "Unidade" (é o único que ela usa) | constante |
| Turma | professora (formulário) | 6º ou 7º ano |
| Etapa | professora (formulário) | 1º a 4º bimestre |
| Componente | fixo: Língua Portuguesa | constante |
| Habilidades | modelo escolhe os **códigos**; a descrição vem do banco | 1 a 3 códigos BNCC |
| Especificações | modelo | texto, ~230 caracteres: os pequenos passos para atingir a(s) habilidade(s), que são o objetivo geral |
| Metodologia | modelo | texto, ~230 caracteres |
| Atividades/Avaliações | modelo | texto, ~230 caracteres: descrição das atividades e avaliações com os alunos |
| Recursos didáticos | modelo | texto, ~230 caracteres |
| Referências | modelo | texto, ~230 caracteres |
| Registro de adaptação | modelo | texto, ~230 caracteres: adaptação genérica de texto, atividade e jogo ao nível de cada aluno, **sem identificar alunos** |

As habilidades são escolhidas a partir das atividades que a professora descreve no texto livre.

## Objetivos e não objetivos

- Objetivo: gerar o corpo do plano em uma chamada, com códigos BNCC válidos por construção (CLAUDE.md §6.3).
- Não objetivo: Inglês. O modelo da rede tem "Inglês/Português", mas o Inglês fica fora por enquanto (decisão do
  autor). Plano do tipo "Conjunto": a professora não usa.
- Antiobjetivo: o modelo escrever a descrição de uma habilidade (regra inviolável, §5); qualquer dado de aluno
  no plano ou no prompt.

## Abordagens consideradas

1. **(Escolhida) Uma chamada só, com os campos em ordem fixa**: habilidades → especificações → demais campos.
   As descrições oficiais das candidatas já estão no prompt (necessárias para escolher), então o modelo escreve as
   especificações sabendo quais habilidades escolheu. Processa o prompt uma vez, o que é o gargalo em CPU (§3).
2. Duas chamadas (escolher habilidades e depois escrever os textos só com as 3 escolhidas): especificações
   possivelmente mais focadas, mas processa o prompt duas vezes. Descartada por custo.

Limite de tamanho dos textos:

1. **(Escolhida) Pedir ≤230 caracteres no prompt + teto rígido folgado na gramática (`maxLength` 300) só como
   segurança, e registrar o tamanho real de cada campo no log.** Permite medir se o modelo respeita o limite.
2. `maxLength` 230 na gramática: o modelo não conta caracteres, então cortaria texto no meio da palavra. Descartada.

## Decisões

- **Arquivo do modelo:** `schemas/plano-unidade-neopolis.schema.json` (JSON Schema, lido tanto pelo Next.js quanto
  por scripts Python da fase 2). Um arquivo por modelo; o segundo modelo será outro arquivo ao lado.
- **Só o corpo vai para o modelo.** Turma e etapa vêm do formulário; tipo e componente são constantes. O schema
  enviado ao `llama-server` contém apenas os 7 campos gerados, na ordem da tabela acima.
- **Habilidades:** `array` de `string` com `enum` = códigos candidatos (preenchido em tempo de execução),
  `minItems` 1, `maxItems` 3. `uniqueItems` **não** é suportado pelo conversor do llama.cpp (commit `239242322`,
  `grammars/README.md`): códigos repetidos são removidos no código antes de exibir e gravar.
- **Textos:** `type: string`, `minLength` 1, `maxLength` 300. O alvo de ~230 caracteres vai no prompt.
- **Ordem das propriedades no schema = ordem de geração** (o streaming mostra as habilidades primeiro).
- **Log (§7):** além dos campos já previstos, gravar `template_id` (ex.: `plano-unidade-neopolis/v1`), `turma`,
  `etapa` e o tamanho em caracteres de cada campo de texto (para medir o respeito ao limite de 230).
- **Rótulos de exibição** ("Atividades/Avaliações" etc.) ficam no mesmo arquivo, numa chave de metadados que não é
  enviada ao modelo.

## Minhas decisões (para o autor conferir)

- Turma e etapa no formulário, em vez de extraídas do texto livre: mais confiável e mais barato (prompt menor). A
  turma também é o filtro SQL das habilidades (§6.2). A etapa entra no prompt só como contexto.
- O teto de 300 caracteres e o nome do arquivo.
- Recuperação: as ~5–8 candidatas do §6.2 continuam valendo (o plano escolhe no máximo 3).

## Deixado para quem implementar

- Texto exato do prompt; validação do schema com o conversor Python do llama.cpp (que mostra avisos de recursos
  ignorados) antes do uso.
- Front-end (tabela com streaming, formulário de avaliação): será feito com a skill `impeccable`, no passo 5 do §12.
