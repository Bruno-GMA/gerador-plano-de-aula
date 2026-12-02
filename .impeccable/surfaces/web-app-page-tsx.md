---
version: 1
slug: "web-app-page-tsx"
primary_target: "web/app/page.tsx"
related_targets: ["web/components/Cartao.tsx","web/components/Formulario.tsx","web/components/Canhoto.tsx","web/app/globals.css"]
---

# Superfície: tela única do Roteirize (gerar, copiar, avaliar)

Modo: Operate. Usuária: a professora, no computador, com o sistema da rede aberto em outra aba. Tarefa: escrever como pensou a aula, gerar (~45 s), copiar campo a campo, avaliar. Restrições: aviso de nomes de alunos sempre visível; descrições BNCC só do banco; copiar só ativo no plano final; avaliação só em geração ok.

## Direction contract

THESIS: o plano é um cartão de embarque segmentado: cada campo do modelo da rede é um segmento rotulado que se copia sozinho; recusa a pilha de cartões brancos genéricos de gerador de plano.
OWN-WORLD: tinta #0B0D10 na barra e no topo do cartão, painéis #E6E8EB sobre fundo #F1F2F0, superfície branca, uma cor de alerta #FFD400 só para ação e mudança; bordas de 2px em tinta, picote tracejado entre segmentos; Barlow Condensed caixa alta para rótulos, Barlow para texto, JetBrains Mono tabular só para códigos BNCC e relógio.
STORY: ela vê o formulário curto à esquerda e o cartão vazio que já mostra os campos do modelo; gera; vê o segmento sendo escrito acender; copia cada segmento (o contador "copiados X de N" sobe); avalia no canhoto.
FIRST VIEWPORT: barra preta com ROTEIRIZE; coluna esquerda de 26rem com formulário (modelo segmentado, turma, etapa/período, texto, aviso amarelo, botão amarelo GERAR PLANO); à direita o cartão com topo preto (tipo de plano, turma · etapa, chip de status) e segmentos em grade de 2 colunas; habilidades em largura total com códigos em mono 22px.
FORM: challenger vernacular-ephemera-boarding-pass-and-gate-board (escolhido pela usuária no lugar do sorteado, posição 4 da lista: quadro verde), seed:1228b3e728235dc3. Assinatura: o segmento recém-escrito fica aceso em amarelo; no fim, os não copiados ficam com botão amarelo até serem copiados; a avaliação é o canhoto destacado por picote.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
