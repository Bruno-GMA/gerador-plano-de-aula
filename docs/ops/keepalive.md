# Manter a VPS Always Free ativa

A Oracle pode recuperar instâncias Always Free ociosas (CPU p95, rede e, nas A1, memória abaixo de
um limite numa janela de 7 dias). As fontes divergem sobre o limite (10%, 15% ou 20%): **verificar**
na documentação oficial, sem assumir valor:
https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm

## Mitigação implementada: carga útil agendada

`deploy/systemd/bench-nightly.timer` dispara `bench-nightly.service` às 03:00 e 22:00
(America/Sao_Paulo), rodando a grade completa do próprio benchmark (`bench.run`, com
`--skip-download`). Gera dados de variância entre horários (§8) e uso real de CPU e memória.
Não há script de "queimar CPU". O `setup-vps.sh` instala as unidades (usuário = `$SUDO_USER`) mas **não habilita** o timer: habilite
com `sudo systemctl enable --now bench-nightly.timer` só depois do `build-llamacpp.sh` e da primeira
execução manual completa. O service tem `ConditionPathExists`/`ConditionDirectoryNotEmpty` como
proteção: sem llama-bench ou modelos, o disparo é ignorado sem rodar.

Na análise, filtrar linhas com `status=error` dos CSVs.

O service usa o lock `/tmp/gerador-bench.lock`, o mesmo padrão do runner: uma execução manual
concorrente sai com código 3 (lock ocupado), que a unidade trata como sucesso (`SuccessExitStatus=3`).
Código 1 (algum modelo falhou) ou 2 (swap ativo) aparece como `failed` em `systemctl status`.

## Checklist do autor

- [ ] Ler a doc oficial acima e anotar aqui o limite atual e a data da leitura: ______
- [x] Decidir: Pay As You Go (com budget e alerta em R$ 0,01) **ou** só a carga agendada.
      **Decidido em 2026-11-26: carga agendada** (timer habilitado; PAYG não adotado por ora).
      Esta decisão é do autor; confirmar na doc oficial se PAYG evita a recuperação.
- [x] Criar alarme no OCI Monitoring (CPU e memória baixas) com aviso por e-mail (criado pelo autor, informado em 2026-12-01); ficar atento
      aos e-mails da Oracle sobre instância ociosa.
- [ ] Medir no console da OCI quanto a utilização sobe nas execuções do timer (anotar aqui): ______
- [ ] Backup: rodar `scripts/pull-results.sh` semanalmente (ou cron local).
- [ ] `llama-server` residente com `--mlock`/`--no-mmap`: fica para o Plano 3 (conferir as flags
      em `docs/llamacpp-help/`).

## Verificação na VPS

Depois do setup de docs/OPERACAO.md (bootstrap com `setup-vps.sh`, `scripts/sync-code.sh` e build do llama.cpp):
(para reinstalar as unidades: `sudo bash /srv/gerador/app/scripts/setup-vps.sh`)


- [x] Após build e primeira execução manual completa: `sudo systemctl enable --now bench-nightly.timer`.
      Feito em 2026-11-26, depois das grades completas de 25/11 15:00 e 26/11 03:00. As unidades instaladas
      conferem com `deploy/systemd/` (diff vazio).
- [x] `systemctl list-timers bench-nightly.timer` mostra a próxima execução (03:00 ou 15:00 de Brasília).
      Primeira: 2026-11-26 18:00 UTC (15:00 BRT).
- [ ] `sudo systemctl start bench-nightly.service` (bloqueia até terminar; use `--no-block` se preferir).
- [x] Durante a execução, rodar `python3 -m bench.run ...` manualmente (sem `--lock-file`):
      esperado exit 3 (`echo $?`). Verificado com o lock segurado por `flock /tmp/gerador-bench.lock`
      (em vez de uma execução do service): saiu com 3 e "outra execução em andamento", sem criar arquivos.
- [ ] Ao final, um novo `bench-*.csv` aparece em `/srv/gerador/results`;
      `systemctl status bench-nightly.service` não está `failed`.
- [ ] `journalctl -u bench-nightly.service` para ver a saída.
