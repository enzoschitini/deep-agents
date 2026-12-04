# Dados e integrações

## Banco de dados
- **BD-1** Operações que precisam acontecer juntas ficam na mesma transação.
- **BD-2** Mudança de schema é feita por migração versionada, com caminho de volta.
- **BD-3** Migração funciona com a versão anterior do código ainda em execução.
- **BD-4** Sem consulta dentro de laço (N+1); busque em lote.
- **BD-5** Listagens têm paginação ou limite.
- **BD-6** Colunas usadas em filtro frequente têm índice.

## HTTP e serviços externos
- **INT-1** Toda chamada de rede tem timeout.
- **INT-2** Repetição tem limite e espera crescente, só em operações seguras de repetir.
- **INT-3** Respostas externas são validadas antes do uso, inclusive o status.
- **INT-4** Operações que podem chegar duas vezes (webhook, fila, cron) são idempotentes.
- **INT-5** O serviço externo fica atrás de um módulo próprio, que os testes substituem.

## API própria
- **API-1** Mudança incompatível exige nova versão ou aviso na PR.
- **API-2** Códigos de status e formato de erro são consistentes entre as rotas.

## Async e concorrência
- **ASY-1** Código `async` não chama funções bloqueantes.
- **ASY-2** Toda tarefa criada é aguardada ou guardada, com o erro tratado.
- **ASY-3** Estado compartilhado é protegido ou evitado.

## Configuração e recursos
- **CFG-1** Configuração é lida em um só lugar e validada na inicialização.
- **CFG-2** Arquivos, conexões e sessões são abertos com `with`.
- **CFG-3** Datas têm fuso; armazene em UTC.
- **CFG-4** Dinheiro usa `Decimal` ou inteiros em centavos.
