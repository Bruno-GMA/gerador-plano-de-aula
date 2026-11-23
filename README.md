# Gerador de Planos de Aula (BNCC) com SLM em CPU ARM

Fase 1: benchmark de SLMs quantizados (llama.cpp / `llama-bench`) em uma VPS ARM
(Oracle Always Free, 2 OCPU, 12 GB) para decidir a viabilidade do projeto.
Veja `CLAUDE.md` para o contexto completo.

## Testes

Requer Python >= 3.11 (somente biblioteca padrão).

```
python3 -m unittest discover -s tests -v
```

## Setup da VPS

Ubuntu (aarch64) na Oracle Always Free. O commit do llama.cpp fica em `scripts/versions.env`.
Substitua `$VPS_USER` e `$VPS_HOST`.

```
# 1. no seu computador: enviar os scripts
scp -r scripts $VPS_USER@$VPS_HOST:~/

# 2. na VPS: preparar (pacotes, swap desativado, diretórios) e compilar o llama.cpp
ssh $VPS_USER@$VPS_HOST 'sudo bash scripts/setup-vps.sh && bash scripts/build-llamacpp.sh'

# 3. no seu computador: trazer os --help reais para o repositório
SHA=$(sed -n 's/^LLAMACPP_REF=//p' scripts/versions.env)
mkdir -p docs/llamacpp-help/$SHA
scp $VPS_USER@$VPS_HOST:/opt/llama.cpp/$SHA/help/'*.txt' docs/llamacpp-help/$SHA/

# 4. preencher docs/vps/ambiente.md com a saída real (lscpu, os-release, região,
#    extensões da CPU) e conferir os --help contra a seção "Verificação de flags"
```

Resultado: binários em `/opt/llama.cpp/<commit>/bin/`, symlink `/opt/llama.cpp/current`
e `build-info.json` ao lado, lido por `bench/envinfo.py`. `swapon --show` deve ficar vazio.
