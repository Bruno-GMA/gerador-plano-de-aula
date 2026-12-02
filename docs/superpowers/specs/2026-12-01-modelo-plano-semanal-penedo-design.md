# Design: modelo de plano semanal "Penedo"

Data: 2026-12-01. Status: aprovado pelo autor em 2026-12-01; limites revisados em 2026-12-02 (ver "Revisão dos limites"). Segundo modelo de plano do projeto; o primeiro é
`plano-unidade-neopolis` (`2026-11-26-modelo-plano-unidade-design.md`, que **continua como está**).

## Intenção

A professora também planeja por **semana** (modelo da rede de Penedo). Ela escreve em texto livre como pensou a
semana e o modelo gera o plano, como no plano de Unidade (mesmo princípio de UX: ela não preenche campo por campo).
O plano é uma **previsão feita antes da semana**; nada é registrado depois.

## Campos do modelo (como a professora descreveu)

| Campo | Quem preenche | Formato |
|---|---|---|
| Período | professora (formulário) | semana, ex.: 30/11 a 04/12; o mês é derivado das datas |
| Turma | professora (formulário) | 6º ou 7º ano |
| Habilidades | modelo escolhe os **códigos**; a descrição vem do banco | 1 a 3 códigos BNCC |
| Desdobramentos didático-pedagógicos (DesDP) | modelo | texto, **no máximo 60 caracteres**: as atividades feitas em sala (ex.: leitura de texto, produção de texto) |
| Resultado da avaliação | modelo | texto, **no máximo 90 caracteres**: como a avaliação aparece ao fim da semana |

**Resultado da avaliação não tem campo de status.** "Introduzida", "Em andamento" e "Concluída" são só os títulos da
coluna no papel; a professora escreve texto e o status fica implícito: atividade nova = introduzindo; mesma
atividade da semana anterior = em andamento; algo como "Apresentação de trabalho encerrando projeto literário" =
concluída. Formas de avaliação citadas: apresentação em sala, revisão, entrega de trabalhos, entre outras.

## Objetivos e não objetivos

- Objetivo: gerar a semana em **uma chamada**, com códigos BNCC válidos por construção (enum), como no plano de Unidade.
- Não objetivo: buscar o plano da semana anterior (**a professora descreve tudo de novo** no texto livre); ligar o
  plano semanal ao plano de Unidade; gerar um status por campo ou por habilidade; Inglês.
- Antiobjetivo: o modelo escrever a descrição de uma habilidade; qualquer dado de aluno no plano ou no prompt.

## Abordagem

Uma chamada só, mesma arquitetura do plano de Unidade (um arquivo JSON Schema por modelo, só o corpo vai ao modelo,
turma e período vêm do formulário). Descartado: buscar a semana anterior e anexá-la ao prompt, porque aumenta o
prompt (o processamento do prompt é o gargalo medido) e a professora preferiu descrever de novo.

## Decisões

- **Arquivo:** `schemas/plano-semanal-penedo.schema.json`, `template_id` = `plano-semanal-penedo/v1`.
- **Ordem de geração:** `habilidades`, `desdobramentos`, `resultado_avaliacao`.
- **Habilidades:** como no plano de Unidade: `enum` = códigos candidatos, `minItems` 1, `maxItems` 3; repetidos
  removidos no código (`uniqueItems` não é suportado pela gramática).
- **Limites de texto:** `desdobramentos` `maxLength` 60 e `resultado_avaliacao` `maxLength` 90, `minLength` 1.
  Aqui o limite da professora **é o teto da gramática** (diferente do plano de Unidade, que usa alvo 230 no prompt e
  teto 300): nos campos tão curtos, o limite é do papel dela. Texto cortado no meio da palavra é possível, e o log
  mede isso: tamanho igual ao máximo indica corte (`field_lengths`).
- **Metadados em `x-template`:** o mesmo conjunto do plano de Unidade, com `tipo` "Semanal", entradas do formulário
  `turma` e `periodo` (sem `etapa`) e rótulos: "Habilidades", "Desdobramentos didático-pedagógicos (DesDP)",
  "Resultado da avaliação".
- **Prompt explica cada campo** (nos dois modelos): nova chave `descricoes` em `x-template`, uma frase por campo
  (ex.: DesDP = atividades feitas em sala; Resultado = como a avaliação aparece ao fim da semana, e a redação mostra
  se a atividade é nova, continua ou encerra). Corrige o "registro de adaptação" que saiu fora do propósito no teste
  de fumaça do plano de Unidade.
- **Log (§7):** `template_id` distingue os modelos; `etapa` fica vazia no semanal; entra `periodo` (data inicial e
  final da semana) vazio no plano de Unidade.

## Revisão dos limites (2026-12-02)

O primeiro teste real (2B Q4_0) cortou o `desdobramentos` em 60 caracteres, no meio da frase: o modelo não respeita
o pedido e, com o teto da gramática igual ao limite, a gramática trunca. Decisão do autor: **teto da gramática maior,
com corte feito no código.**

- Limite da professora (`x-template.limite_rigido`): `desdobramentos` 60, `resultado_avaliacao` 90. O prompt continua
  pedindo até 60 e 90 (`alvo_caracteres`).
- Teto da gramática (`maxLength` do schema) = 1,5 x o limite: **90** e **135** (escolha do implementador; o modelo pode
  terminar a frase antes de a gramática fechar o texto).
- `plano.template.aparar_campos` corta o que passou do limite, preferindo a última frase inteira (se ela passar da
  metade do limite) e senão a última palavra inteira, sem conectivo pendurado ("para", "de", "e"...).
- O log guarda o texto bruto e o final; `aparados` lista os campos cortados e `no_teto` os campos que ainda bateram no
  teto da gramática (corte do modelo). As duas taxas são métricas do semanal.
- O plano de Unidade não muda (alvo 230, teto 300, sem corte no código).

## Minhas decisões (para o autor conferir)

- Até 3 habilidades por semana; `componente` Língua Portuguesa e turmas 6º/7º ano (o recorte do projeto).
- (Substituída pela revisão dos limites acima.) Limite da gramática = máximo da professora (60 e 90).
- Nome das chaves do schema (`desdobramentos`, `resultado_avaliacao`).
- A UF de Penedo não consta nas informações recebidas, então o nome do modelo não a menciona.

## Deixado para quem implementar

- Generalizar `plano/smoke.py::build_messages`: hoje o texto do prompt fixa "plano de Unidade (um bimestre inteiro)"
  e as entradas `turma`/`etapa`; deve vir dos metadados do modelo (`tipo`, `entradas`, `descricoes`).
- Teste de fumaça do plano semanal na VPS com candidatas reais e texto livre sem nomes de alunos.
- Front-end (formulário com seletor de semana e tabela): skill `impeccable`, etapa 5 do §12.
