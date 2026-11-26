# Resultados do benchmark — 2026-11-26

Grade completa de `bench/grid.toml` (Qwen3.5 2B e 4B × Q4_0, Q4_K_M, Q5_K_M, Q8_0 × `-t 1`, `-t 2`),
`llama-bench` com pp512, tg128, 5 repetições e aquecimento ligado (padrão). Todos os números abaixo foram
medidos na VPS; CSVs em `results/`. Ambiente completo em `docs/vps/ambiente.md`.

- Run IDs: `20261126T060006Z` (madrugada, 03:00–04:38 BRT) / `20261125T180006Z` (tarde, 15:00–16:36 BRT)
- Commit do llama.cpp: `239242322dc24e8c15a458b1beae5064e3358cf8` (`b12653-17-g239242322`, build 12670),
  `-DGGML_NATIVE=ON`, Release, gcc 15.2.0
- Data e horário (Brasília): 25/11/2026 15:00 e 26/11/2026 03:00
- VPS: OCI `sa-saopaulo-1`, `VM.Standard.A1.Flex`, 2 OCPU, 12 GB, Ubuntu 26.04.1 LTS, kernel 7.0.0-1015-oracle,
  swap desligado
- CPU: Neoverse-N1 (r3p1), `asimd` + `asimddp` (dotprod); **sem** `i8mm` e **sem** `sve`
- Parâmetros do `llama-bench` registrados no CSV: `n_batch` 2048, `n_ubatch` 512, KV `f16`, `flash_attn` -1 (auto),
  `repack` 1, `load_mode` auto
- Resultado: 64 linhas, todas `status=ok` (32 por horário). Nenhum `error_tail`.

## Tabela de resultados (madrugada)

| modelo | quant | t | pp512 (t/s) | tg128 (t/s ± desvio) | RSS de pico (MB) | arquivo (MB) |
|---|---|---|---|---|---|---|
| Qwen3.5-2B | Q4_0 | 1 | 28,3 | 6,46 ± 0,02 | 2455,6 | 1204 |
| Qwen3.5-2B | Q4_0 | 2 | 55,6 | 11,97 ± 0,03 | 2455,6 | 1204 |
| Qwen3.5-2B | Q4_K_M | 1 | 18,5 | 5,23 ± 0,00 | 2605,3 | 1270 |
| Qwen3.5-2B | Q4_K_M | 2 | 36,6 | 9,78 ± 0,03 | 2605,3 | 1270 |
| Qwen3.5-2B | Q5_K_M | 1 | 16,2 | 4,06 ± 0,00 | 2900,7 | 1424 |
| Qwen3.5-2B | Q5_K_M | 2 | 32,3 | 7,59 ± 0,02 | 2900,7 | 1424 |
| Qwen3.5-2B | Q8_0 | 1 | 27,7 | 5,89 ± 0,01 | 3998,8 | 2001 |
| Qwen3.5-2B | Q8_0 | 2 | 54,5 | 10,60 ± 0,04 | 3998,8 | 2001 |
| Qwen3.5-4B | Q4_0 | 1 | 10,9 | 3,20 ± 0,01 | 4622,2 | 2572 |
| Qwen3.5-4B | Q4_0 | 2 | 21,2 | 5,88 ± 0,07 | 4622,2 | 2572 |
| Qwen3.5-4B | Q4_K_M | 1 | 7,2 | 2,54 ± 0,01 | 5454,8 | 2730 |
| Qwen3.5-4B | Q4_K_M | 2 | 14,2 | 4,72 ± 0,04 | 5454,8 | 2730 |
| Qwen3.5-4B | Q5_K_M | 1 | 6,2 | 1,85 ± 0,00 | 6226,6 | 3133 |
| Qwen3.5-4B | Q5_K_M | 2 | 12,4 | 3,48 ± 0,04 | 6226,6 | 3133 |
| Qwen3.5-4B | Q8_0 | 1 | 10,3 | 2,62 ± 0,00 | 8775,5 | 4471 |
| Qwen3.5-4B | Q8_0 | 2 | 21,0 | 4,77 ± 0,03 | 8775,5 | 4471 |


`t` = threads. RSS de pico = `/usr/bin/time -v` sobre o processo do `llama-bench` (pp e tg no mesmo processo,
por isso o mesmo valor nas duas linhas de threads).

## Variância entre os dois horários

| modelo | quant | t | tg128 madrugada | tg128 tarde | diferença (%) | pp512 madrugada | pp512 tarde |
|---|---|---|---|---|---|---|---|
| Qwen3.5-2B | Q4_0 | 1 | 6,46 | 6,45 | +0,3 | 28,3 | 28,3 |
| Qwen3.5-2B | Q4_0 | 2 | 11,97 | 11,97 | -0,0 | 55,6 | 55,7 |
| Qwen3.5-2B | Q4_K_M | 1 | 5,23 | 5,26 | -0,5 | 18,5 | 18,5 |
| Qwen3.5-2B | Q4_K_M | 2 | 9,78 | 9,77 | +0,1 | 36,6 | 36,6 |
| Qwen3.5-2B | Q5_K_M | 1 | 4,06 | 4,04 | +0,4 | 16,2 | 16,2 |
| Qwen3.5-2B | Q5_K_M | 2 | 7,59 | 7,60 | -0,2 | 32,3 | 32,3 |
| Qwen3.5-2B | Q8_0 | 1 | 5,89 | 5,88 | +0,2 | 27,7 | 27,5 |
| Qwen3.5-2B | Q8_0 | 2 | 10,60 | 10,62 | -0,1 | 54,5 | 54,4 |
| Qwen3.5-4B | Q4_0 | 1 | 3,20 | 3,20 | -0,1 | 10,9 | 10,9 |
| Qwen3.5-4B | Q4_0 | 2 | 5,88 | 5,78 | +1,8 | 21,2 | 21,3 |
| Qwen3.5-4B | Q4_K_M | 1 | 2,54 | 2,53 | +0,4 | 7,2 | 7,1 |
| Qwen3.5-4B | Q4_K_M | 2 | 4,72 | 4,74 | -0,6 | 14,2 | 14,2 |
| Qwen3.5-4B | Q5_K_M | 1 | 1,85 | 1,84 | +0,2 | 6,2 | 6,2 |
| Qwen3.5-4B | Q5_K_M | 2 | 3,48 | 3,47 | +0,1 | 12,4 | 12,4 |
| Qwen3.5-4B | Q8_0 | 1 | 2,62 | 2,61 | +0,3 | 10,3 | 10,2 |
| Qwen3.5-4B | Q8_0 | 2 | 4,77 | 4,74 | +0,6 | 21,0 | 21,0 |


Maior diferença em tg128: +1,8% (4B Q4_0, `-t 2`); todas as outras ficaram abaixo de 1%. pp512 praticamente
idêntico. Nesses dois horários, o ruído da VPS compartilhada foi desprezível.

Observações:
- `loadavg_1m` ≈ 2 no início da maioria dos modelos vem do próprio benchmark (modelo anterior), não de carga externa;
  o primeiro modelo de cada rodada começou com 0,05 (tarde) e 0,18 (madrugada).
- Na rodada da tarde os modelos foram baixados durante a execução (download antes de medir cada modelo, fora da
  janela de medição); na madrugada, `--skip-download`. Os números das duas rodadas batem.

## Estimativa de tempo por plano

`tempo ≈ prompt_tokens / pp + gen_tokens / tg`, com `-t 2` e os valores da madrugada.

`prompt_tokens` = **791**, medido no teste de fumaça do modelo de plano Unidade (`plano/smoke.py`, 7 habilidades
candidatas com descrição oficial + instruções + texto livre). O plano gerado nesse teste teve **245 tokens**;
600 e 900 são as faixas de referência do CLAUDE.md §8.

| modelo | quant | t | TTFT ≈ 791/pp (s) | plano medido: 245 tokens (s) | 600 tokens (s) | 900 tokens (s) |
|---|---|---|---|---|---|---|
| Qwen3.5-2B | Q4_0 | 2 | 14 | 35 | 64 | 89 |
| Qwen3.5-2B | Q4_K_M | 2 | 22 | 47 | 83 | 114 |
| Qwen3.5-2B | Q5_K_M | 2 | 25 | 57 | 104 | 143 |
| Qwen3.5-2B | Q8_0 | 2 | 15 | 38 | 71 | 99 |
| Qwen3.5-4B | Q4_0 | 2 | 37 | 79 | 139 | 190 |
| Qwen3.5-4B | Q4_K_M | 2 | 56 | 108 | 183 | 247 |
| Qwen3.5-4B | Q5_K_M | 2 | 64 | 134 | 237 | 323 |
| Qwen3.5-4B | Q8_0 | 2 | 38 | 89 | 163 | 226 |


A fórmula foi conferida contra uma medição real: no teste de fumaça (2B Q4_0, `-t 2`, servidor `llama-server`),
o `llama-server` reportou prompt a 54,1 t/s e geração a 11,3 t/s, e o tempo total medido foi **36,2 s**, contra 35 s
estimados. O TTFT real é o tempo de processar o prompt mais o primeiro token (≈ 14 s para o 2B Q4_0).

## Leitura dos resultados

1. **2 threads sempre:** com `-t 2`, pp quase dobra (×1,95–2,04) e tg sobe ×1,80–1,88 em todos os modelos.
2. **Q4_0 é a quantização mais rápida** em pp e tg nos dois tamanhos, e **Q8_0 vem logo atrás**, à frente de
   Q4_K_M e Q5_K_M, apesar de ser o maior arquivo. Hipótese (não verificada): o llama.cpp reempacota Q4_0/Q8_0 para
   kernels NEON/dotprod otimizados nesta CPU (`repack` = 1); as variantes K não ganham o mesmo caminho.
3. **RSS de pico ≈ 2× o tamanho do arquivo** (ex.: 2B Q4_0: arquivo 1.204 MB, RSS 2.457 MB). Hipótese (não verificada):
   páginas do `mmap` mais a cópia reempacotada dos pesos. Relevante para o §9 (uso de memória) e para caber o app
   junto: 4B Q8_0 chega a ~8,7 GB dos 12 GB.
4. **2B vs 4B:** o 4B é ~2,6× mais lento no prompt e ~2× mais lento na geração. Com o plano real (245 tokens), o
   2B Q4_0 leva ~35 s e o 4B Q4_0 ~79 s.

## Conclusão e decisão

- **Viável? Sim, em tempo.** O 2B Q4_0 com `-t 2` gera o plano de Unidade em ~35 s (36,2 s medido no teste de
  fumaça), na faixa de 30–50 s que concorrentes comerciais anunciam (CLAUDE.md §8), com custo de infraestrutura zero.
  O 4B só cabe se a qualidade compensar ~80 s por plano.
- **Modelo + quantização + threads:** a velocidade sozinha não decide, porque a **qualidade ainda não foi medida**.
  Finalistas: **2B Q4_0** (mais rápido), **2B Q8_0** (~11% mais lento na geração, quantização mais fiel) e **4B Q4_0**
  (provável ganho de qualidade, ~2× o tempo). Todos com `-t 2`. Padrão provisório até a comparação de qualidade:
  **2B Q4_0**. Q4_K_M e Q5_K_M ficam fora: mais lentos que Q8_0 sem vantagem que justifique.
- **Meta de TTFT (proposta, a confirmar pelo autor):** ≤ 15 s até a primeira linha da tabela aparecer (2B Q4_0 mede
  ~14 s só de prompt).
- **Meta de tempo total (proposta, a confirmar pelo autor):** ≤ 45 s por plano com o 2B.
- **Justificativa:** o gargalo do TTFT é o processamento do prompt (791 tokens a ~56 t/s); reduzir o prompt
  (menos candidatas, descrições mais curtas) ou reaproveitar a parte fixa do prompt em cache pode baixar o TTFT,
  mas isso precisa ser medido antes de entrar como meta.

## Próximos passos de medição

- Comparar a qualidade dos três finalistas com planos reais de entrada (pertinência das habilidades e utilidade
  dos textos), de preferência às cegas pela professora.
- Medir o efeito do modo de raciocínio (CLAUDE.md §6.5): o teste de fumaça usou `--reasoning-budget 0`.
- Medir o TTFT com cache da parte fixa do prompt no `llama-server`.
