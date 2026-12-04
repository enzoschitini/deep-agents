# Segurança

## Segredos
- **SEG-1** Segredos vêm do ambiente ou de um cofre, nunca do código, dos testes ou do histórico.
- **SEG-2** Variável nova entra no `.env.example`, sem o valor real.

## Entrada de dados
- **SEG-3** Todo dado externo é validado na entrada: tipo, tamanho, formato e valores aceitos.
- **SEG-4** SQL e consultas NoSQL são parametrizados.
- **SEG-5** Comandos do sistema recebem lista de argumentos, sem `shell=True`.
- **SEG-6** Caminhos vindos de fora são resolvidos e conferidos contra a pasta permitida.
- **SEG-7** Dados não confiáveis não passam por `eval`, `exec`, `pickle` ou `yaml.load`.
- **SEG-8** URL fornecida pelo usuário é conferida contra uma lista permitida antes da requisição.

## Acesso
- **SEG-9** Toda rota protegida verifica autenticação **e** se o usuário pode acessar aquele registro.
- **SEG-10** Senhas são guardadas com hash próprio para senha (argon2 ou bcrypt).
- **SEG-11** Tokens aleatórios usam `secrets`.

## Dependências
- **SEG-12** Dependência nova tem justificativa na PR e é mantida ativamente.
- **SEG-13** Versões são travadas em arquivo de lock ou `requirements.txt` fixado.
