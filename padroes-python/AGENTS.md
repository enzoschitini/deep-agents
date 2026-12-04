# AGENTS.md

<!-- Preencha o que está entre <> e apague o que não se aplica ao projeto. -->

<O que o projeto faz, para quem, e quais são os pontos de entrada.>

## Antes de concluir uma alteração

```bash
pre-commit run --all-files
mypy .
pytest
```

Formatação, lint, tipos e cobertura são definidos em `pyproject.toml`.

## Sempre

- Altere apenas o que a tarefa pede.
- Segredos vêm de variáveis de ambiente.
- Comportamento novo ou corrigido vem com teste.
- Mudança em contrato público, banco ou variável de ambiente é avisada na PR.

## Leia conforme a alteração

| Se mexer em | Leia |
|---|---|
| qualquer código Python | `docs/padroes/codigo.md` |
| exceções, logs ou monitoramento | `docs/padroes/erros-e-logs.md` |
| entrada de usuário, autenticação, segredos, arquivos ou dependências | `docs/padroes/seguranca.md` |
| banco, HTTP, filas, cron, async ou configuração | `docs/padroes/dados-e-integracoes.md` |
| testes ou comportamento | `docs/padroes/testes.md` |
| commits e PRs | `docs/padroes/git-e-pr.md` |

Para revisar uma alteração, siga `docs/revisao.md`.
