# Guia do kit

## Instalar
1. Copie os arquivos para a raiz do repositório. Não sobrescreva um `pyproject.toml` existente: junte as seções.
2. Preencha os `<>` em `AGENTS.md` e `docs/padroes/codigo.md`, e apague os temas que não se aplicam.
3. Acrescente ao `.gitignore`: `revisao.md` e `.env`.
4. Rode:

```bash
pip install -r requirements-dev.txt
pre-commit install
pre-commit autoupdate
git add .
pre-commit run --all-files
mypy .
pytest --cov
```

Em projeto existente, faça a primeira limpeza numa PR separada.
Se o mypy apontar erros demais, comece desligando `disallow_untyped_defs`.

## A cada alteração
1. Desenvolva numa branch.
2. Rode `pre-commit run --all-files`, `mypy .` e `pytest`.
3. Rode `python scripts/preparar_revisao.py` (use `--base develop` se for o caso).
4. Abra `revisao.md`, confira que não há segredo nem dado de cliente e anexe numa conversa nova no Claude.
5. Resolva os apontamentos e abra a PR.

O script omite arquivos como `.env` e chaves pelo **nome**. Segredo escrito dentro do código não é detectado por ele.
Código do trabalho só deve ir ao Claude se a empresa permitir.

## No GitHub
Na proteção da branch principal, exija o status `qualidade` antes do merge.

## Manter o padrão vivo
Erro que se repete vira regra. Se uma ferramenta puder verificar, configure a ferramenta em vez de escrever a regra.
