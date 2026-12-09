# Design: melhorias futuras do Roteirize (login, responsividade, voz, calendário)

Data: 2026-12-02. Status: aprovado pelo autor em 2026-12-02 (não implementar ainda). **Não é para implementar agora**: este documento registra
o que foi decidido para cada melhoria, para virar plano quando o autor quiser. Cada seção é independente e pode ser
implementada sozinha.

Base: a tela atual (spec `2026-12-02-front-nextjs-design.md`), o visual registrado em `DESIGN.md` e `PRODUCT.md`.
Ficou de fora, por decisão do autor: Prisma + Postgres (o SQLite e o Python continuam sendo os únicos a gravar).

## Ordem sugerida (decisão minha)

1. Calendário: é o menor, ela usa toda semana e não depende do deploy.
2. Login e voz: **só depois do deploy com HTTPS** (domínio e certificado; pendência do §11 do CLAUDE.md). O cookie
   `Secure` não é gravado em HTTP puro e o reconhecimento de voz exige contexto seguro. Fora de `localhost`, nenhum
   dos dois funciona sem HTTPS.
3. Responsividade.

Toda tela nova ou mudança visual passa pela skill `impeccable`, seguindo o `DESIGN.md` (cartão de embarque).

---

## 1. Tela de login (decisão do autor: opção A)

**Implementado em 2026-12-07** (plano: `docs/superpowers/plans/2026-12-07-tela-login.md`). Pendente no deploy:
retirar o Basic Auth da aba Security do Easypanel; comparar o IP que o app vê com o IP real do cliente (Traefik em modo ingress no Swarm pode mostrar um IP interno
único: 5 erros de qualquer pessoa trancariam a professora por 15 min) e confirmar que o Traefik não confia em
`X-Forwarded-For` mandado pelo cliente; usar HTTPS (o cookie
`Secure` exige HTTPS fora de `localhost`).

### Intenção
Hoje a senha é pedida por uma janela do próprio navegador (Basic Auth), duas vezes em produção: no Easypanel e no
app. A ideia é uma tela de entrada do próprio Roteirize, mais amigável para a professora, mantendo uma usuária só.

### Abordagens
- **A. Escolhida:** página de login própria com cookie de sessão assinado. Usuário e senha continuam vindo das
  variáveis do ambiente; não há tabela de usuários.
- B. Biblioteca de autenticação (Auth.js): pesada demais para uma usuária e uma credencial.
- C. Manter o Basic Auth: funciona, mas a janela do navegador confunde e aparece duas vezes.

### Como funciona
- **Página `/entrar`:** campos de usuário e senha e o botão "Entrar", no mundo visual do `DESIGN.md`.
  - Senha errada: a mensagem é "Usuário ou senha incorretos", sem dizer qual dos dois.
  - Depois de entrar, ela volta para a página que tinha pedido, pelo parâmetro `volta` (só caminhos internos, para
    não virar redirecionamento aberto).
- **`POST /api/entrar`:**
  - compara usuário e senha com `APP_USUARIO`/`APP_SENHA` em tempo constante (o `verificarBasic` atual já faz isso
    e pode ser reaproveitado);
  - se der certo, grava o cookie `sessao` com `HttpOnly`, `Secure` (fora do modo de desenvolvimento),
    `SameSite=Lax` e `Path=/`. O valor é `expira.assinatura`, com a assinatura em HMAC-SHA256 calculada com
    `APP_SEGREDO_SESSAO`, uma variável nova, com pelo menos 32 bytes aleatórios e documentada no `.env.example`.
- **Duração de 30 dias** (decisão minha): ela usa o mesmo computador e não deveria precisar entrar toda semana.
  Trocar `APP_SEGREDO_SESSAO` derruba todas as sessões.
- **Sair:** um link "Sair" na barra superior chama `POST /api/sair`, que apaga o cookie e volta para `/entrar`.
- **`proxy.ts`:** sem cookie válido, as páginas vão para `/entrar?volta=…` e a API responde 401 em JSON. As rotas de
  API continuam conferindo de novo, como hoje com o `recusa()`. Ficam liberadas `/entrar`, `/api/entrar` e os
  arquivos estáticos.
- **Força bruta** (decisão minha): sem o Basic Auth do Easypanel, a tela fica exposta na internet. Depois de 5
  tentativas erradas por IP em 15 minutos, a resposta é 429 com "Muitas tentativas. Espere alguns minutos." O
  controle fica em memória (um processo, uma usuária). O IP é a **última** entrada do `X-Forwarded-For`, a que o Traefik
  acrescenta; as entradas à esquerda podem ser forjadas pelo cliente. Sob `next start` o cabeçalho sempre existe (o Next o preenche com o IP do socket);
  se mesmo assim faltar, não há bloqueio por IP e cada tentativa errada espera 1 s (fallback). A porta 3000 não pode
  ficar exposta: o cliente mandaria o próprio `X-Forwarded-For`, trocando a última entrada a cada tentativa. **Conferir
  no deploy** o IP que o app vê (ver §1, pendências).
- **CSRF:** `SameSite=Lax`, mais rotas que só aceitam `POST` com `Content-Type: application/json`.
- **Easypanel:** retirar o Basic Auth na aba Security do app, senão ela digita a senha duas vezes. Isso vale para o
  passo 6 do deploy; o README e a spec do front precisam ser atualizados.
- **Sem `APP_SENHA` ou `APP_SEGREDO_SESSAO` em produção:** tudo responde 500, como hoje.
- **Substitui o Basic Auth por completo** (decisão minha): nenhum script do projeto chama o app com `curl`.
  - O `recusa()`, os testes de `auth.ts`, o README e a spec do front passam a falar de sessão por cookie.
  - O `verificarBasic` vira só a comparação de usuário e senha, em tempo constante.

### Antiobjetivos
- Guardar a senha ou o valor do cookie em qualquer log.
- Uma tabela de usuários, cadastro ou recuperação de senha. Isso é fase 2, se um dia houver mais professoras.

### Testes esperados
- Assinatura do cookie: válido, expirado, adulterado e assinado com outro segredo.
- `volta` externo é recusado.
- Contador de tentativas: a 6ª tentativa dá 429, e depois de 15 minutos volta a aceitar.
- `proxy`: uma página sem sessão redireciona e a API sem sessão dá 401.
- Ponta a ponta: entrar, gerar, sair e voltar para `/entrar`.

---

## 2. Responsividade (proposta mantida pelo autor)

### Estado atual
O celular já funciona: abaixo de 960px, formulário, cartão e canhoto ficam empilhados, e abaixo de 640px os
segmentos viram uma coluna só (conferido em 390px). O computador continua sendo o uso principal (`PRODUCT.md`).

### Melhorias
- **Tablet (768–1024px):** hoje a tela já empilha abaixo de 960px, o que desperdiça um tablet deitado.
  - Entre 768 e 1024px: formulário mais estreito (cerca de 20rem) ao lado do cartão.
  - Os segmentos do cartão em uma coluna.
  - As células do topo do cartão continuam lado a lado.
- **Área de toque:** botões de copiar, escolhas do canhoto e rádios do modelo com pelo menos 44×44px em telas de
  toque (`@media (pointer: coarse)`), sem mudar o tamanho no computador.
- **Celular depois de gerar:**
  - O formulário se recolhe num resumo de uma linha ("Semanal · 6º ano · 30/11 a 04/12 · Editar"), e o cartão sobe
    para o topo.
  - Durante a geração, o chip de status ("Escrevendo · 0:38") fica fixo no topo da tela, para ela ver o progresso
    enquanto rola.

### Testes esperados
- Capturas em 390, 768, 1024 e 1440px nos estados ocioso, escrevendo, pronto e avaliado, sem rolagem horizontal.
- Medir a área de toque com `pointer: coarse` emulado.

---

## 3. Entrada por voz no texto livre (decisão do autor: opção A)

**Implementado em 2026-12-09** (branch `feat/entrada-voz`; lógica em `web/lib/voz.ts`, tela em
`web/components/useDitado.ts` e `Formulario.tsx`). Detalhes que ficaram com a implementação:
- O Chrome atual expõe `SpeechRecognition` sem prefixo; o código usa esse construtor e, na falta dele, o `webkit…`.
- O aviso de quem transcreve fica numa linha logo abaixo do rótulo e do botão (a coluna de 26rem não comporta os três
  lado a lado).
- Dois erros a mais: `audio-capture` ("Nenhum microfone encontrado. Confira se ele está ligado.") e qualquer outro
  código ("Não foi possível reconhecer a voz. Digite ou tente de novo."). `aborted` não mostra mensagem.
- Enquanto grava e nada foi reconhecido ainda, a linha do parcial mostra "Ouvindo…".
- Falta testar com microfone de verdade, em HTTPS, no Chrome e no Edge.

### Intenção
Em vez de digitar "Como pensei a semana/o bimestre", ela fala, e o texto aparece na caixa.

### Abordagens
- **A. Escolhida:** reconhecimento de voz do navegador (Web Speech API, `SpeechRecognition` /
  `webkitSpeechRecognition`), em `pt-BR`.
  - No Chrome, o áudio é transcrito pelos servidores do Google; no Edge, pelos da Microsoft.
  - Custo zero e nada roda na VPS.
- B. Descartada: transcrição na VPS com um Whisper pequeno. Disputaria os 2 núcleos com o `llama-server` e
  contaminaria as medidas de tempo.
- C. Registrada como dica: o ditado do sistema (Win+H no Windows) já funciona em qualquer campo, sem código. Pode
  aparecer como dica nos navegadores sem a opção A.

### Como funciona
- **Botão de microfone:** ícone `Mic` do lucide, ao lado do rótulo da caixa de texto, com o texto "Falar".
  - Só aparece quando o navegador tem a API **e** a página está em contexto seguro (HTTPS ou localhost).
  - Nos outros navegadores, como o Firefox, o botão não aparece.
- **Gravando:**
  - o botão vira "Parar", com o ícone `MicOff`, e ganha o amarelo de alerta, que é o sinal único de "algo
    acontecendo" do `DESIGN.md`;
  - um ponto pulsante marca a gravação, parado com `prefers-reduced-motion`;
  - `continuous: true` e `interimResults: true`.
- **Texto:**
  - o texto **final** de cada frase é acrescentado ao fim da caixa, com espaço;
  - o texto **parcial** aparece numa linha cinza logo abaixo da caixa, até virar final;
  - o limite de 4000 caracteres continua valendo, e a gravação para sozinha ao atingi-lo.
- **Silêncio:** o Chrome encerra a sessão depois de alguns segundos de silêncio. Enquanto ela não tiver clicado em
  "Parar", a gravação reinicia sozinha no `onend`.
- **Erros:**
  - `not-allowed`: "Permita o uso do microfone no navegador para falar."
  - `no-speech`: segue gravando.
  - `network`: "Sem conexão para reconhecer a voz. Digite ou tente de novo."
- **Aviso de privacidade** (decisão minha):
  - sempre visível ao lado do botão, enquanto ele existir;
  - o serviço é nomeado conforme o navegador: "O áudio é transcrito pela Microsoft." no Edge (`Edg/` no user agent) e
    "O áudio é transcrito pelo Google." nos demais navegadores que expõem a API;
  - o aviso "Não escreva nomes de alunos" passa a dizer "Não escreva nem fale nomes de alunos".
- **Bloqueios:**
  - o botão fica desabilitado durante a geração;
  - ao clicar em "Gerar plano" com a gravação ligada, a gravação para antes de enviar.

### Fora do escopo (decisão do autor: não gravar)
O log **não** registra se o texto veio por voz. A voz é só da tela, e nada muda no Python nem no banco. Fica
registrado o que foi considerado: uma coluna `entrada_voz` (booleano). Seria útil para a fase 2, porque o
texto falado tende a ser mais longo e menos estruturado e pode mudar a extração e a pertinência. Exige uma coluna
nova na tabela `geracao` e uma flag nova no `plano.gerar`. O `plano/logs.py` só faz `CREATE TABLE IF NOT EXISTS`,
então o `logs.sqlite` que já existe na VPS precisaria de um `ALTER TABLE geracao ADD COLUMN entrada_voz INTEGER`
(conferido em 2026-12-02). Antes disso, fazer backup com `scripts/pull-logs.sh`.

### Testes esperados
- O componente com um `SpeechRecognition` falso:
  - resultados parciais e finais na ordem certa;
  - o reinício no `onend`;
  - parar ao gerar;
  - o limite de caracteres;
  - cada erro com a sua mensagem.
- Sem a API, o botão não aparece.

---

## 4. Calendário do período no plano semanal (decisão do autor: opção A)

**Implementado em 2026-12-07** (plano `docs/superpowers/plans/2026-12-07-calendario-periodo.md`; regras em
`web/lib/periodo.ts`). Abaixo de 400px, Início e Fim ficam um embaixo do outro.

### Intenção
Hoje o período é digitado ("30/11 a 04/12"). Com o calendário, ela escolhe a data de início e a de fim.

### Abordagens
- **A. Escolhida:** dois campos `<input type="date">` nativos, "Início" e "Fim", com o seletor do próprio navegador.
  Fica bom no celular e não traz dependência.
- B. `<input type="week">`: o suporte é ruim no Safari e no Firefox.
- C. Biblioteca de calendário com seleção de intervalo: mais uma dependência, e o estilo teria de ser refeito no
  mundo do `DESIGN.md`.

### Como funciona
- **Fim preenchido sozinho:** ao escolher o início, o fim vira a sexta-feira da mesma semana.
  - Se o início cair num sábado ou domingo, o fim vira a sexta seguinte.
  - Ela pode mudar o fim depois. Se mudar o início de novo, o fim só é recalculado se ela ainda não o tiver alterado
    à mão.
- **Validação na tela:** o fim não pode ser antes do início, com a mensagem "O fim é antes do início". Além disso,
  `min` do fim = início.
- **Intervalo longo** (decisão minha): mais de 14 dias mostra um aviso, sem bloquear: "O plano semanal costuma cobrir
  uma semana."
- **O que vai para o servidor:** o mesmo texto de hoje, `dd/mm a dd/mm` (por exemplo, "30/11 a 04/12", e "28/12 a
  02/01" na virada do ano). O pipeline, o log (`periodo`) e a validação do Node (até 60 caracteres, sem caracteres de
  controle) não mudam.
- **Valor inicial** (decisão minha): os dois campos vazios. Preencher sozinho com a semana atual parece prático, mas
  ela costuma planejar a semana seguinte, e um valor pré-preenchido errado passa despercebido.
- **Visual:** os campos de data seguem os inputs atuais (borda de 2px em tinta). O ícone do calendário nativo fica
  como está; se destoar, pode ser trocado por `CalendarDays` do lucide.
- **Plano de Unidade:** não muda. A etapa continua num select de bimestres.

### Testes esperados
- A função `sextaDaSemana(data)` em cada dia da semana, incluindo sábado e domingo.
- `formatarPeriodo(inicio, fim)`, inclusive na virada do ano.
- O fim manual não é sobrescrito.
- Fim antes do início dá erro.
- Ponta a ponta: escolher o início e gerar; no log, `periodo` aparece no formato `dd/mm a dd/mm`.

---

## O que fica com quem implementar
- A organização dos componentes e os nomes internos.
- Os detalhes visuais, dentro do `DESIGN.md` e pela skill `impeccable`.
- A forma de testar o reconhecimento de voz no navegador, com uma API falsa injetável.
