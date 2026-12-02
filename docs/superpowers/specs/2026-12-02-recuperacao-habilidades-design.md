# Design: recuperação das habilidades candidatas

Data: 2026-12-02. Status: aprovado pelo autor em 2026-12-02. Implementa o passo 2 do pipeline (CLAUDE.md §6.2).

## Intenção

Do texto livre da professora e da turma (6º ou 7º ano), escolher **~5 a 8 habilidades candidatas** entre as 120 do
recorte, para o `enum` da geração restrita. Quem escolhe os 1 a 3 códigos finais é o modelo; a recuperação só reduz o
universo (e o prompt, que em CPU custa ~1 s por candidata). O sistema não é um gerador "mais um": a pertinência das
candidatas é parte do diferencial do projeto (CLAUDE.md §2), então ela precisa ser **medível**.

## Decisões

- **Entrada: o texto livre bruto.** A extração por SLM (§6.1) fica **de fora por enquanto** (decisão do autor): ela
  custaria uma chamada ao modelo a mais (pelo menos ~10 s). Só entra se a recuperação ficar fraca.
- **Ranqueamento: BM25 próprio, só biblioteca padrão.** Sem embeddings nem banco vetorial (§6.2). Texto de busca de cada
  habilidade = descrição oficial + prática de linguagem + campo de atuação + objetos de conhecimento (nomes legíveis).
  Consulta e documentos: minúsculas, sem acentos, sem stopwords, plural simplificado.
- **Filtro por ano antes do ranking:** "6º ano" só vê habilidades cujo `ano` contém 6; "7º ano", as que contêm 7.
  As EF69LP (6º ao 9º) valem para as duas turmas.
- **Quantidade:** `k` = 8 por padrão, ajustável; devolve menos de `k` se menos habilidades casarem (sem preencher
  com pontuação zero). A decisão final de `k` depende de medida (recall × tempo de prompt).
- **Sem nenhum casamento → erro claro** (`SemCandidatas`), que a interface transforma em "descreva um pouco mais".
  Não devolvemos candidatas arbitrárias.
- **Saída:** `Candidata(codigo, descricao_oficial, score)`. A descrição vem do banco, nunca é reescrita; `score` e os
  códigos vão para o log (`candidate_codes`, §7).
- **Avaliação medível:** script que lê exemplos rotulados (texto livre, turma, códigos que a professora escolheria) e
  calcula **recall@k** e **acerto_algum@k**. **Depende de 15 a 20 textos reais da professora** (sem nome de aluno);
  sem eles não se afirma pertinência.
- **Correção de um defeito do importador:** `campo_de_atuacao`, `pratica_de_linguagem` e `objeto_de_conhecimento`
  guardavam ids ("ef-comp-lp-catu-…"); devem guardar os nomes de `contextos_organizacao` (caindo no id se faltar).

## Fora do escopo

Extração por SLM; embeddings; API HTTP; integração com o `smoke` além de um arquivo `{codigo: descricao}` compatível;
escolher entre variantes de tokenização (palavra inteira × prefixo): isso se decide com o gabarito.

## Minhas decisões (para o autor conferir)

- Plural simplificado em vez de stemmer completo; lista pequena de stopwords e de palavras de "meta" (turma, aula,
  bimestre, semana...).
- BM25 com k1 = 1,5 e b = 0,75 (valores usuais).
- Empate de pontuação → ordem alfabética do código (resultado determinístico).
