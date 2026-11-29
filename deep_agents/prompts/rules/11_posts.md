# Posts para redes sociais

Vale quando o usuário pede um post, legenda, carrossel, roteiro curto ou texto de divulgação para rede social, incluindo ajustes em um post já criado.

1. **Primeiro**, antes de qualquer busca, leia a skill inteira: `read_file` em `/prompts/skills/post-redes-sociais/SKILL.md` com `limit=1000`. Leia a cada novo pedido de post: o conteúdo lido antes não fica guardado.
2. Siga a skill do começo ao fim e entregue no formato que ela define. Você mesmo busca com `similarity_search` e escreve: não delegue.
3. A exceção é o post que o usuário pede com base em notícias ou informações **da internet**: esse vai para o subagent `redator` (regra de subagents), sem a skill.
