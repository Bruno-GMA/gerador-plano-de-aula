# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Uma professora de Língua Portuguesa do 6º e do 7º ano (fase 1: uma usuária só). Ela monta os planos **no computador**,
num sistema da rede municipal em que preenche campo por campo, com esse sistema aberto em outra aba.

## Product Purpose
**Roteirize**: a professora escreve em texto livre como pensou a aula (ou o bimestre, ou a semana) e recebe o plano
estruturado no modelo da rede, com as habilidades da BNCC certas para o ano. Ela copia cada campo com um clique, cola
no sistema da rede e, ao terminar, avalia se deu para usar e quanto esforço custou. Sucesso = plano usável com pouco
esforço; cada avaliação é dado de pesquisa (fase 2, SBIE/CBIE).

## Positioning
Roda um modelo de linguagem pequeno, local, numa VPS ARM gratuita (sem GPU, sem API paga), e os códigos BNCC são
válidos por construção (decodificação restrita): o modelo só escolhe entre códigos reais, e a descrição vem do banco
oficial.

## Operating Context
- Fluxo: gerar → copiar um campo → trocar de aba → colar no sistema da rede → voltar → repetir → avaliar.
- Uma geração leva ~45 s (CPU de 2 núcleos); o plano aparece campo a campo enquanto é gerado.
- Modelos de plano: Unidade (bimestre, rede de Neópolis/SE) e semanal (rede de Penedo/AL); os campos vêm dos schemas.

## Capabilities and Constraints
- Nunca digitar nomes de alunos (a tela avisa). Nada de dados sensíveis.
- O modelo nunca escreve a descrição de uma habilidade: só o código; a descrição é a oficial do banco.
- Sem histórico de planos; a avaliação é feita logo depois de colar.
- Acesso protegido por login (página `/entrar`, cookie de sessão); uma geração por vez.

## Brand Commitments
- Nome: **Roteirize** (escolhido pelo autor em 2026-12-02).
- Crédito obrigatório (CC BY 4.0): "Habilidades da BNCC: bncc.dev (mantido pela Profy)", com link para
  https://github.com/bncc-dev/bncc-dados.
- Interface em português do Brasil.

## Evidence on Hand
Nenhum depoimento, número de uso ou métrica publicada ainda. Não inventar números de desempenho (CLAUDE.md §8, §10).

## Product Principles
1. Encaixar na rotina dela, não criar outra: o produto termina na cópia para o sistema da rede.
2. Confiança antes de velocidade: códigos válidos e descrição oficial; o que for copiado já é o texto final.
3. Mínimo a preencher: ela escreve como pensou; o formulário pede só turma e etapa/período.
4. Toda geração é medida e registrada; a avaliação é curta para não pesar.
