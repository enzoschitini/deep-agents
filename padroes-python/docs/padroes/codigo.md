# Código

Aspas, espaçamento, imports e quebras de linha são do formatador. Aqui fica o que exige julgamento.

## Nomes
- **NOM-1** Nomes dizem a intenção do negócio: `pedidos_pendentes`, em vez de `data` ou `lista2`.
- **NOM-2** Funções começam com verbo; booleanos com `esta_`, `tem_` ou `pode_`.
- **NOM-3** Um conceito tem um único nome no projeto inteiro.
- **NOM-4** Um só idioma para nomes: <português ou inglês>.

## Funções e módulos
- **FUN-1** Uma função faz uma coisa. Se o nome pede um "e", divida.
- **FUN-2** Com mais de 4 parâmetros, agrupe em um objeto ou use argumentos nomeados.
- **FUN-3** Trate os casos inválidos primeiro e retorne cedo.
- **FUN-4** Valores com significado de negócio viram constantes nomeadas ou `Enum`.
- **FUN-5** Importar um módulo não executa trabalho: sem conexão, rede ou leitura de arquivo.
- **FUN-6** Regra repetida em três lugares vira uma função.

## Tipos e contratos
- **TIP-1** Funções têm type hints nos parâmetros e no retorno.
- **TIP-2** Dados estruturados usam `dataclass`, `TypedDict` ou modelo validado, em vez de `dict` solto.
- **TIP-3** `Any` e `# type: ignore` vêm com o motivo no comentário.
- **TIP-4** Retorno opcional é declarado (`Pedido | None`) e tratado por quem chama.

## Comentários e limpeza
- **COM-1** Comentários explicam o motivo; o código mostra o que é feito.
- **COM-2** Módulos e funções públicas com comportamento não óbvio têm docstring.
- **COM-3** Código morto e comentado é removido; o Git guarda o histórico.
- **COM-4** `TODO` cita a tarefa ou issue correspondente.
- **COM-5** `# noqa` indica a regra específica e o motivo.
