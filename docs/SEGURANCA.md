# Segurança

Conferência dos 33 pontos em 22/12/2026. ✅ protegido, 🔧 corrigido nesta conferência, ⚠️ atenção, ➖ não se aplica.

| # | Ponto | Status | Como está |
|---|---|---|---|
| 1 | Rota /admin | ➖ | O admin do Django não está instalado |
| 2 | Troca de ID na URL | ✅ | O código da foto é sorteado com 128 bits e vale uma hora; o painel não abre registro por número |
| 3 | Segredos no navegador | ✅ | Nenhuma chave existe na página |
| 4 | Alteração de preço | ➖ | Não há preço |
| 5 | Pedido falso | ✅ | Quem está no próprio computador pode gravar uma caixa pela API. O servidor refaz o veredito a partir da contagem |
| 6 | Pagamento falso | ➖ | Não há pagamento |
| 7 | Reutilização de cupom | ➖ | Não há cupom |
| 8 | Elevação a admin | ➖ | Não há usuários |
| 9 | OTP | ➖ | Não há login |
| 10 | Prompt injection | ➖ | O modelo só recebe imagem e devolve caixas |
| 11 | XSS | ✅ | Tudo passa pelo escape do Django; teste com `<script>` gravado no histórico |
| 12 | Upload que não é imagem | ✅ | Só abre o que o Pillow reconhece como JPEG, PNG ou WebP; teste com SVG |
| 13 | Segredos no Git | ✅ | O arquivo do banco está no `.gitignore`; a senha do banco só vem de `DATABASE_URL` |
| 14 | Banco | ✅ | Um só dono, sem separação por usuário |
| 15 | Ambiente exposto | ✅ | Com `SECRET_KEY`, `DEBUG` desliga sozinho |
| 16 | Validação no navegador | ✅ | Tipos e limites nos campos |
| 17 | Validação no servidor | ✅ | Número, texto e JSON ruins viram 400; filtro desconhecido vira o padrão |
| 18 | SQL injection | ✅ | Só o ORM, sem SQL escrito à mão |
| 19 | Autenticação fraca | ⚠️ | Não há login. Fora do próprio computador, o histórico fica desligado até alguém ligar com `HISTORICO=1` |
| 20 | Exposição de dados de outros | ✅ | O histórico não guarda foto, nome nem endereço |
| 21 | Senhas no banco | ➖ | Não há senhas |
| 22 | Força bruta | ➖ | Não há login |
| 23 | Envio repetido | ✅ | Conferir a mesma foto de novo atualiza o registro dela |
| 24 | CSRF | 🔧 | Sem cookie. Agora que há gravação, um POST com `Origin` de outro site é recusado |
| 25 | Upload sem validação | ✅ | Até 12 MB e 50 milhões de pixels; a foto não vai para o disco |
| 26 | Erros com detalhe interno | ✅ | Falha do banco vai para o log; a resposta traz só um aviso |
| 27 | Dependências | ⚠️ | `pip-audit` acusa só a CVE-2026-137940 do Pillow, ainda sem versão corrigida |
| 28 | Tokens | ➖ | Não há token |
| 29 | Limite de pedidos | ⚠️ | A análise de fotos tem fila de 4. A gravação de caixas não tem limite: coloque um no servidor web antes de abrir para a internet |
| 30 | Arquivos expostos | ✅ | O banco fica fora da pasta pública |
| 31 | SSRF | ✅ | O servidor não busca endereço enviado por ninguém |
| 32 | Cookies e HTTPS | ⚠️ | Nenhum cookie é criado. HTTPS e HSTS ficam por conta do servidor web na hora de publicar |
| 33 | CORS | ✅ | Nenhuma liberação para outros sites |
