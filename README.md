# Gerador de Planos de Aula (BNCC) com SLM em CPU ARM

Fase 1: benchmark de SLMs quantizados (llama.cpp / `llama-bench`) em uma VPS ARM
(Oracle Always Free, 2 OCPU, 12 GB) para decidir a viabilidade do projeto.
Veja `CLAUDE.md` para o contexto completo.

## Testes

Requer Python >= 3.11 (somente biblioteca padrão).

```
python3 -m unittest discover -s tests -v
```
