# Erros e logs

## Exceções
- **ERR-1** Capture a exceção específica, no ponto em que dá para agir sobre ela.
- **ERR-2** Ao relançar, preserve a causa: `raise ErroDePagamento(...) from erro`.
- **ERR-3** Falha nunca é silenciosa: trate, registre ou propague.
- **ERR-4** Erros de negócio têm exceções próprias.
- **ERR-5** Valide com `if` e exceção; `assert` fica nos testes.
- **ERR-6** A resposta ao usuário não expõe stack trace, SQL ou caminhos internos.

## Logs
- **LOG-1** Use `logging` com um logger por módulo.
- **LOG-2** Níveis: `info` para eventos do negócio, `warning` para o que se recupera, `error` para o que falhou.
- **LOG-3** Inclua identificadores para rastrear (id do pedido, id da requisição).
- **LOG-4** Logs não contêm senhas, tokens, documentos nem dados pessoais.
- **LOG-5** Cada erro é registrado uma vez, com `logger.exception` dentro do `except`.
