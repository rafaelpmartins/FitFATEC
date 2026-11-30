# FitFATEC — publicação demonstrativa na Enzonic

Base: commit 05512da (ZIP da entrega de 24/11/2026). A main original do grupo não deve receber estas mudanças. Use apenas o fork pessoal. Este pacote não inclui `.env`, credenciais nem dados reais.

## 1. Antes de enviar o commit
- Se o deploy da versão antiga estiver público, cancele/desative o acesso, se possível. Remova temporariamente a GEMINI_API_KEY desse projeto até validar a nova versão (não a chave da instalação local). Não divulgue o endereço enquanto a versão antiga estiver acessível.
- Na Enzonic, em configurações do projeto, confirme Flask, branch main do fork, raiz `./`, comando de instalação `pip install -r requirements.txt`, sem comando de build e sem diretório de saída. O app WSGI está em `app.py` na raiz; não execute iniciar.ps1 no servidor.
- Em Databases, abra o banco remoto que você criou; selecione o banco lógico mostrado nos parâmetros de conexão (não presuma que se chama fitfatec). No editor SQL, execute `bdd/bd_fitfatec_demo.sql` e confirme as 11 tabelas. O script não cria/apaga bancos e não contém dados reais; não o execute no MySQL local. Se já houver estrutura incompatível, faça backup e pare antes de tentar alterações.

## 2. Variáveis privadas
Mantenha os valores remotos de DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD. SECRET_KEY deve ser aleatória e privada, com pelo menos 32 caracteres. GEMINI_MODEL=gemini-3.5-flash-lite (confirme no seu AI Studio), GEMINI_MAX_ATTEMPTS=1, GEMINI_TIMEOUT_MS=15000 e FLASK_DEBUG=0. O app.py ativa FITFATEC_DEMO=1 por padrão. TLS com validação de certificado e hostname é obrigatório no modo online. Caso a CA padrão não valide o certificado, obtenha a CA oficial do provedor e configure DB_SSL_CA com o caminho do arquivo no servidor; não desative a validação.

Opcional: DEMO_GEMINI_DAILY=20 (total global/dia), DEMO_GEMINI_USER_DAILY=10 (por aluno/dia), DEMO_GEMINI_RPM=3 (total/minuto), janelas UTC. Valor 0 desativa as chamadas. São limites iniciais da aplicação, não a franquia oficial Google. Não habilite faturamento no Google AI Studio nem mude de plano na Enzonic. Utilize projeto Google separado, se possível. A quota conta chamadas de geração e correção, inclusive chamadas falhas, sem retries automáticos no modo demo. Quando o limite acaba, o modo offline existente é utilizado. O Google aplica limites próprios (inclusive tokens) de forma independente.

## 3. Atualizar somente o fork
Clone `https://github.com/rafaelpmartins/FitFATEC.git` em uma pasta nova, ou use uma cópia local cujo `git remote -v` confirme o fork como origin. Extraia o ZIP de alterações sobre a raiz dessa cópia, mantendo os caminhos. Não copie a pasta .git nem `.env`. Confira `git status` e `git diff`. Faça commit dos arquivos de alterações e push para a main do fork. A Enzonic deverá fazer outro deploy automaticamente. Não abra pull request para o repositório do grupo.

## 4. Validação antes de divulgar
1. Logs do build e runtime sem erros; `/health` deve retornar status ok e demo true. Health não testa o banco.
2. Cadastre uma conta fictícia (não use dados pessoais reais), entre e confira perfil, avatar (persistido no MySQL), chat offline, treinos e calendário. Teste logout e bloqueio da recuperação de senha pública.
3. Somente após o deploy corrigido e banco validado, configure a chave Gemini gratuita. Teste conversa, criação e salvamento de treino, e verifique que o modo informado é gemini. Consulte os limites reais do Google. Não compartilhe o endereço se houver falhas relevantes.
4. Ative a voz e teste a mesma Francisca Neural do Edge TTS, incluindo pronúncia, sincronismo das palavras, pausa e resposta longa. O código do motor principal e a sincronização não foram modificados. Se falhar, confira logs, disponibilidade da conexão externa e WebSocket. Não é uma API oficial com SLA. O Kokoro de reserva continua no projeto local mas está desabilitado na primeira publicação online; os pesos e dependências não foram incluídos no build online. Para avaliar depois, será preciso instalar as dependências originais, baixar os pesos durante o build e medir memória e latência antes de ativar DEMO_KOKORO=1. Não altere a voz principal para contornar falhas sem teste.
5. Faça um teste dos limites reduzindo temporariamente DEMO_GEMINI_DAILY para 1 e confirmando o fallback após uma chamada. Retorne ao valor escolhido. O contador está no MySQL e não reinicia com o deploy. A limpeza de contadores antigos pode ser feita posteriormente se o uso crescer.

## 5. Execução local
Nada precisa ser recriado ou migrado no banco local. O comando e requirements originais `ia_academia/requirements.txt`, configurar.ps1 e iniciar.ps1 continuam os mesmos. O arquivo requirements.txt na raiz é exclusivo do ambiente online. Não defina FITFATEC_DEMO=1 no .env local. A recuperação de senha original é apenas demonstrativa e não deve ser publicada.

## Limitações da validação desta entrega
Compilação Python, sintaxe JavaScript e 133 testes unitários (130 existentes de lógica e 3 de cotas com banco simulado) passaram. A instalação de Flask/MySQL/SDK no ambiente de revisão não pôde ser concluída; não foram executados os testes dependentes de Flask, integração real MySQL/TLS, Gemini, áudio ou deploy. Não constitui auditoria completa de segurança. Use somente dados fictícios na demonstração; o provedor de IA e o de voz podem receber conteúdo do chat. A Enzonic pode alterar ou aplicar limites próprios, e o Google pode limitar antes das cotas configuradas no app.
