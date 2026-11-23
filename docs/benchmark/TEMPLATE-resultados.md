# Resultados do benchmark (TEMPLATE)

> Copie este arquivo para `docs/benchmark/AAAA-MM-DD-resultados.md` depois da rodada real
> e substitua cada `PENDENTE` por números medidos (CSVs em `results/`). Não publique nada não medido.

- Run IDs: PENDENTE (madrugada) / PENDENTE (tarde)
- Commit do llama.cpp: PENDENTE
- Data e horário (Brasília): PENDENTE
- `lscpu` / extensões da CPU: PENDENTE

## Tabela de resultados

| modelo | quant | t | pp512 (t/s) | tg128 (t/s ± desvio) | RSS de pico (MB) |
|---|---|---|---|---|---|
| PENDENTE | PENDENTE | 1 | PENDENTE | PENDENTE | PENDENTE |
| PENDENTE | PENDENTE | 2 | PENDENTE | PENDENTE | PENDENTE |

## Variância entre os dois horários

| modelo | quant | t | tg128 madrugada | tg128 tarde | diferença (%) |
|---|---|---|---|---|---|
| PENDENTE | PENDENTE | PENDENTE | PENDENTE | PENDENTE | PENDENTE |

Observações (falhas, `error_tail`, ruído da VPS compartilhada): PENDENTE

## Estimativa de tempo por plano

`tempo ≈ prompt_tokens / pp + gen_tokens / tg`, com `gen_tokens` entre 600 e 900.
`prompt_tokens` assumido: PENDENTE.

| modelo | quant | t | tempo com 600 tokens (s) | tempo com 900 tokens (s) |
|---|---|---|---|---|
| PENDENTE | PENDENTE | PENDENTE | PENDENTE | PENDENTE |

## Conclusão e decisão

- Viável? PENDENTE
- Modelo + quantização + threads escolhidos: PENDENTE
- Meta de TTFT: PENDENTE
- Meta de tempo total por plano: PENDENTE
- Justificativa: PENDENTE
