---
name: Roteirize
description: Do jeito que a professora pensou a aula ao plano no modelo da rede, emitido como um cartão de embarque segmentado.
colors:
  tinta: "#0b0d10"
  ardosia: "#1c2127"
  aco: "#5f656c"
  aco-claro: "#9aa0a6"
  painel: "#e6e8eb"
  fundo: "#f1f2f0"
  superficie: "#ffffff"
  fio: "#c9ccd0"
  alerta: "#ffd400"
  alerta-fundo: "#fff6c2"
  alerta-tinta: "#4a3d00"
  erro: "#b3261e"
typography:
  display:
    fontFamily: "Barlow Condensed, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "0.01em"
  headline:
    fontFamily: "Barlow Condensed, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.03em"
  title:
    fontFamily: "Barlow Condensed, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.04em"
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  body-plano:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Barlow Condensed, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 600
    lineHeight: 1.6
    letterSpacing: "0.06em"
  button:
    fontFamily: "Barlow Condensed, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.08em"
  codigo:
    fontFamily: "JetBrains Mono, monospace"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.02em"
    fontFeature: "tnum"
  contagem:
    fontFamily: "JetBrains Mono, monospace"
    fontSize: "0.8125rem"
    fontWeight: 500
    lineHeight: 1.6
    fontFeature: "tnum"
rounded:
  xs: "3px"
  sm: "4px"
  md: "6px"
  furo: "50%"
spacing:
  xs: "6px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.alerta}"
    textColor: "{colors.tinta}"
    typography: "{typography.button}"
    rounded: "{rounded.md}"
    padding: "14px 16px"
  button-primary-disabled:
    backgroundColor: "{colors.painel}"
    textColor: "{colors.aco}"
    rounded: "{rounded.md}"
  button-secondary:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.md}"
    padding: "8px 16px"
  button-secondary-hover:
    backgroundColor: "{colors.painel}"
  button-copiar:
    backgroundColor: "{colors.alerta}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.sm}"
    padding: "5px 12px"
  button-copiar-copiado:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.sm}"
  button-falar:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.sm}"
    padding: "4px 12px"
  button-falar-gravando:
    backgroundColor: "{colors.alerta}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.sm}"
  input:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.tinta}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
  opcao-segmentada-marcada:
    backgroundColor: "{colors.tinta}"
    textColor: "{colors.superficie}"
    padding: "10px 14px"
  cartao-topo:
    backgroundColor: "{colors.tinta}"
    textColor: "{colors.superficie}"
    padding: "20px 24px 22px"
  segmento:
    backgroundColor: "{colors.superficie}"
    textColor: "{colors.tinta}"
    padding: "18px 24px 20px"
  segmento-ativo:
    backgroundColor: "{colors.alerta-fundo}"
  status-pronto:
    backgroundColor: "{colors.alerta}"
    textColor: "{colors.tinta}"
    rounded: "{rounded.sm}"
    padding: "4px 10px"
  aviso:
    backgroundColor: "{colors.alerta-fundo}"
    textColor: "{colors.alerta-tinta}"
    rounded: "{rounded.md}"
    padding: "8px 12px"
  canhoto:
    backgroundColor: "{colors.ardosia}"
    textColor: "{colors.superficie}"
    padding: "24px"
---

# Design System: Roteirize

## Overview

**Creative North Star: "O Cartão de Embarque"**

O plano de aula é emitido como um cartão de embarque: um topo preto com o tipo de plano e as células de dados (turma, etapa ou período) em condensada grande, e abaixo os campos do modelo da rede como segmentos rotulados, separados por picote tracejado, cada um com seu próprio botão de copiar. A avaliação vem no fim como o canhoto destacável: um bloco ardósia preso ao cartão por uma linha de picote com dois furos semicirculares nas bordas. O vocabulário é o da efêmera de transporte e do painel de portões: tinta quase preta, cinzas de aço, branco de papel e um único amarelo de sinalização.

A densidade é de ferramenta de trabalho, não de vitrine. Um formulário curto fica fixo à esquerda (coluna de 22 a 26rem) e o cartão ocupa o resto da mesa. Tudo é emoldurado por bordas de 2px em tinta, cantos levemente arredondados (6px) e nenhuma decoração que não seja parte do bilhete. O amarelo aparece só onde há ação ou mudança: o botão de gerar, o segmento que está sendo escrito agora, os segmentos que ainda faltam copiar, o chip de status pronto e o aviso sobre nomes de alunos.

O movimento é funcional e curto: o segmento ativo acende em amarelo-claro com um cursor de bloco piscando no fim do texto; botões trocam de fundo em 160 a 180ms numa curva de saída suave; o botão principal afunda 1px ao ser pressionado. Com movimento reduzido, nada anima.

**Key Characteristics:**
- Cartão segmentado com topo em tinta, segmentos em grade de 2 colunas e picote tracejado entre eles.
- Bordas de 2px em tinta como estrutura principal; sombra só no cartão.
- Um único acento, amarelo de sinalização, reservado para ação e mudança de estado.
- Rótulos em Barlow Condensed caixa alta e espaçada; texto em Barlow; códigos BNCC em JetBrains Mono tabular.
- Canhoto de avaliação em ardósia, destacado por picote com furos.

## Colors

Uma paleta de painel de aeroporto: neutros frios de tinta a papel, mais um amarelo de sinalização que nunca é decoração.

### Primary
- **Amarelo Sinal** (alerta): o único acento. Botão GERAR PLANO e ENVIAR AVALIAÇÃO, botão Copiar de segmento ainda não copiado, chip de status quando o plano está pronto, botão Falar enquanto grava, opção marcada no canhoto, seleção de texto e o anel de foco.
- **Amarelo Aceso** (alerta-fundo): fundo do segmento que está sendo escrito agora e da faixa de aviso "Não escreva nomes de alunos."
- **Tinta de Aviso** (alerta-tinta): texto sobre o amarelo-claro, no aviso e no rótulo do segmento ativo.

### Neutral
- **Tinta** (tinta): barra superior, topo do cartão, opção de modelo marcada, todas as bordas de 2px e o texto principal.
- **Ardósia** (ardosia): fundo do canhoto de avaliação, um passo acima da tinta.
- **Aço** (aco): rótulos de campo, legendas, contagem de caracteres, texto de segmento já copiado, borda do chip de status em espera.
- **Aço Claro** (aco-claro): rótulos sobre fundo escuro (células do topo, canhoto), picote tracejado entre segmentos e no canhoto, botões desabilitados.
- **Painel** (painel): hover de opções e botões secundários, campos desabilitados, fio entre habilidades.
- **Fundo** (fundo): a mesa atrás de tudo; também preenche os furos do picote, para que pareçam vazados.
- **Superfície** (superficie): o papel do cartão, do formulário e dos campos.
- **Fio** (fio): borda de botões desabilitados.
- **Erro** (erro): ícone e cor da falha de geração; o texto da falha volta para tinta.

### Named Rules
**A Regra do Sinal Único.** O amarelo marca só ação ou mudança: o que fazer agora, o que está sendo escrito, o que falta copiar. Quando um segmento é copiado, o botão dele sai do amarelo para branco. Nenhum elemento estático ou decorativo usa amarelo.

**A Regra da Tinta Estrutural.** A estrutura vem de bordas de 2px em tinta, não de cinzas difusos. Cinza (painel) é estado (hover, desabilitado), não moldura.

## Typography

**Display Font:** Barlow Condensed (com sans-serif)
**Body Font:** Barlow (com system-ui, sans-serif)
**Label/Mono Font:** JetBrains Mono (com monospace)

**Character:** A condensada em caixa alta faz o papel da tipografia de bilhete e painel de portões: rótulos curtos, espaçados, legíveis de relance. A Barlow regular carrega o texto do plano com calma, e a mono tabular dá aos códigos BNCC a cara de número de voo.

### Hierarchy
- **Display** (600, 2.25rem, 1.1): valores das células do topo do cartão (turma, etapa, período). Cai para 1.5rem abaixo de 640px.
- **Headline** (700, 1.75rem, 1.1, caixa alta): título do cartão ("Plano semanal") e a marca ROTEIRIZE na barra (mesmo tamanho, entrelinha 1, espaçamento 0.08em).
- **Title** (600, 1.125rem, caixa alta): nome do modelo na opção segmentada, título do canhoto, opções de nota no canhoto.
- **Body** (400, 1rem, 1.5): formulário e interface geral. **Body do plano** (400, 1.0625rem, 1.55, máx. 68ch): o texto de cada segmento; descrições oficiais das habilidades em 0.9375rem, máx. 72ch.
- **Label** (600, 0.8125rem, 0.06em, caixa alta): rótulos de campo, legendas, rótulos de segmento (0.875rem), rótulos das células, chip de status (0.9375rem), botão Copiar (0.9375rem).
- **Button** (700, 1.25rem, 0.08em, caixa alta): botão principal; 1.125rem na variante secundária, 1rem no canhoto.
- **Código** (JetBrains Mono 700, 1.375rem, tabular): códigos BNCC. **Contagem** (JetBrains Mono 500, 0.8125rem, tabular): contagem de caracteres "52/60 caracteres".

### Named Rules
**A Regra do Rótulo de Bilhete.** Todo rótulo (de campo, de segmento, de célula, de status, de botão) é Barlow Condensed caixa alta, peso 600 ou 700, espaçamento de 0.04em a 0.08em. Texto corrido nunca é caixa alta.

**A Regra da Mono para Números de Voo.** JetBrains Mono só aparece em dados que se leem caractere a caractere: códigos BNCC e contagem de caracteres. Valores que mudam com o tempo (relógio do status, células) usam algarismos tabulares, não a mono.

## Layout

A página é uma barra superior em tinta, uma "mesa" e um rodapé. A mesa é uma grade de duas colunas (formulário de 22 a 26rem | cartão flexível), com 2rem de espaço e de margem interna, largura máxima de 96rem centralizada, alinhada ao topo. O formulário fica fixo (sticky, 1.5rem do topo) enquanto o cartão cresce.

Dentro do cartão, o bloco de habilidades ocupa a largura toda; os demais segmentos formam uma grade de 2 colunas. Quando sobra um segmento sozinho na segunda posição, ele ocupa a linha inteira. Cada habilidade é uma linha de três colunas: código (9.5rem), descrição oficial, botão Copiar.

O ritmo de espaçamento observado é 6 / 12 / 16 / 24 / 32px: 6px entre rótulo e campo, 12px entre campos lado a lado, 18px entre blocos do formulário, 24px de margem interna em cartão, formulário e canhoto, 32px entre colunas.

Responsivo: abaixo de 1100px o canhoto empilha em uma coluna; abaixo de 960px a mesa vira coluna única com 16px de margem, o formulário deixa de ser fixo e a barra quebra linha; abaixo de 640px os segmentos ficam em uma coluna, o topo do cartão empilha título, status e células, a descrição da habilidade desce para baixo do código, e turma/etapa do formulário empilham.

## Elevation & Depth

O sistema é plano, com uma exceção: o cartão do plano flutua sobre a mesa com uma sombra dupla suave (uma linha de contato de 1px e uma sombra ambiente de 32px deslocada para baixo). Formulário, campos, botões e canhoto não têm sombra; a profundidade vem do contraste de blocos em tinta e ardósia sobre papel branco e do fundo da mesa.

### Shadow Vocabulary
- **Sombra do cartão** (`box-shadow: 0 1px 2px rgb(11 13 16 / 0.06), 0 12px 32px -12px rgb(11 13 16 / 0.18)`): só no cartão do plano, para que ele seja o bilhete sobre a mesa.

### Named Rules
**A Regra do Bilhete Único.** Só o cartão do plano tem sombra. Tudo o mais é emoldurado por borda, não elevado.

## Shapes

Cantos levemente arredondados (6px) em cartão, formulário, campos, aviso e botões principais; 4px em peças pequenas (botão Copiar, chip de status, extremidades da escala de notas); 3px na etiqueta "Cortado no limite". Bordas de 2px em tinta em quase tudo; 1.5px na etiqueta de corte; fio de 1px em painel entre habilidades.

O picote é a forma-assinatura: tracejado de 2px em aço claro entre segmentos e tracejado de 3px no topo do canhoto, com dois meios-círculos de 1.5rem nas bordas, preenchidos com a cor da mesa e contornados em tinta, que imitam os furos de destaque. Grupos segmentados (modelo de plano, Sim/Não, escala 1 a 5) colam as opções lado a lado, arredondando só as pontas externas.

## Components

### Buttons
- **Forma:** cantos de 6px, borda de 2px em tinta, rótulo em condensada caixa alta.
- **Primário (GERAR PLANO, ENVIAR AVALIAÇÃO):** fundo amarelo sinal, texto em tinta, largura total no formulário, 14px por 16px. Hover clareia para #ffe14d; pressionado desce 1px; desabilitado vai para painel com texto aço e borda fio.
- **Secundário:** fundo branco com borda em tinta; hover em painel. Depois de um plano pronto, o botão principal vira "GERAR OUTRO PLANO" nesta variante, para o amarelo ficar com os botões de copiar.
- **Copiar:** compacto (5px por 12px, cantos de 4px), ícone de copiar a 18px e rótulo em caixa alta. Amarelo enquanto o segmento não foi copiado; troca o ícone por um visto e o texto por "Copiado" por 2 s; depois fica branco ("Copiar de novo"). Desabilitado durante a geração: transparente, borda fio, texto aço claro.
- **Falar (voz):** mesmo formato do Copiar, ao lado do rótulo do texto livre, com o ícone de microfone a 16px. Parado é branco com borda em tinta (hover em painel); gravando vira "PARAR" em amarelo, com o ícone de microfone cortado e um ponto em tinta pulsando (parado com `prefers-reduced-motion`). Só existe quando o navegador tem reconhecimento de voz em contexto seguro; abaixo dele, em aço 13px, fica o aviso de quem transcreve o áudio, e o texto ainda não confirmado aparece em aço logo abaixo da caixa.

### Chips
- **Status do cartão:** chip de 4px com borda de 2px no topo preto. Aguardando: borda aço, texto branco. Procurando/Escrevendo (com relógio): borda e texto amarelos. Pronto (com "copiados X de N"): fundo amarelo, texto tinta. Falhou: vermelho-claro.
- **Cortado no limite:** etiqueta de 3px, borda de 1.5px em tinta, rótulo de 0.75rem, ao lado da contagem.

### Cards / Containers
- **Cartão do plano:** papel branco, borda de 2px em tinta, cantos de 6px (só em cima quando o canhoto está preso embaixo), sombra do cartão, conteúdo cortado nas bordas.
- **Topo do cartão:** faixa em tinta com título à esquerda, chip de status à direita e células de dados abaixo, separadas por fios verticais de 2px.
- **Formulário:** painel branco com borda de 2px em tinta, 24px de margem interna, sem sombra.

### Inputs / Fields
- **Estilo:** borda de 2px em tinta, cantos de 6px, fundo branco, 10px por 12px, texto de 1rem. Select com seta desenhada à direita; textarea redimensionável na vertical.
- **Hover:** fundo quase branco. **Foco:** contorno amarelo de 3px com afastamento de 2px e um halo em tinta (vale para todo elemento focável).
- **Desabilitado:** fundo painel, texto aço, cursor proibido.
- **Data (período do semanal):** dois campos nativos lado a lado (Início e Fim) sob a legenda Período, mesmo estilo dos outros campos e ícone de calendário do navegador; um embaixo do outro abaixo de 400px. Fim antes do início: borda e mensagem curta em erro; intervalo longo: nota em aço, sem bloquear.
- **Opção segmentada (modelo de plano):** duas metades coladas com borda de 2px; marcada fica em tinta com texto branco; cada opção mostra o nome em condensada e a rede em texto menor.

### Segmento do plano (assinatura)
Cada campo do modelo da rede é um segmento: rótulo em condensada aço no alto, botão Copiar alinhado à direita, texto do plano, contagem de caracteres em mono. Estados: vazio (texto de espera em aço), ativo (fundo amarelo aceso, rótulo em tinta de aviso, cursor de bloco piscando), pronto (botão Copiar amarelo), copiado (texto em aço, botão branco).

### Canhoto de avaliação (assinatura)
Bloco ardósia preso ao pé do cartão pelo picote com furos. Rótulos em aço claro; escolhas Sim/Não e esforço 1 a 5 em grupos segmentados com borda aço claro, marcadas em amarelo; comentário em textarea escuro; ENVIAR AVALIAÇÃO menor (1rem). Depois de enviado, colapsa para uma linha de confirmação.

### Navigation
Não há navegação: a barra superior em tinta traz a marca ROTEIRIZE em condensada caixa alta, o recorte (componente, anos) em aço claro e o botão Sair.
- **Sair:** botão à direita da barra (`margin-left: auto`), transparente, texto branco em condensada caixa alta de 0.9375rem, borda de 2px em aço, cantos de 4px e ícone; hover em ardósia com borda em aço claro; desabilitado em aço. Alturas compensadas para não aumentar a barra.

### Tela de entrada
Um cartão único (máx. 24rem), alinhado ao topo e centrado na mesa, com papel de superfície, borda de 2px em tinta, cantos de 6px, sem sombra e 24px de margem interna. Campos Usuário e Senha no estilo dos outros inputs; botão primário ENTRAR em amarelo sinal (o mesmo do GERAR PLANO). Erro ("Usuário ou senha incorretos", "Muitas tentativas…") em texto de 0.875rem, peso 600, na cor de erro, com `role="alert"`, e os campos ganham borda em erro (`aria-invalid`). O cartão fica no topo fixo para a mensagem não fazê-lo pular.

## Do's and Don'ts

### Do:
- **Do** usar o amarelo sinal só para ação e mudança de estado, e tirá-lo do botão assim que o segmento for copiado.
- **Do** emoldurar painéis e campos com borda de 2px em tinta e cantos de 6px.
- **Do** separar segmentos do plano com picote tracejado de 2px em aço claro, e destacar a avaliação como canhoto com furos.
- **Do** escrever rótulos em Barlow Condensed caixa alta espaçada, e códigos BNCC em JetBrains Mono 700 tabular.
- **Do** manter o texto do plano em Barlow 1.0625rem com no máximo 68ch.
- **Do** usar o contorno amarelo de 3px com halo em tinta como foco visível em todo elemento interativo.

### Don't:
- **Don't** empilhar cartões brancos genéricos; o plano é um único cartão segmentado.
- **Don't** usar amarelo como decoração, fundo de seção ou destaque estático.
- **Don't** dar sombra a nada além do cartão do plano.
- **Don't** usar JetBrains Mono em texto corrido ou rótulos.
- **Don't** escrever texto corrido em caixa alta.
