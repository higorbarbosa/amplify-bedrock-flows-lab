# Hands-on | Criando uma interface web acessível com AWS Amplify e Amazon Bedrock Flows

Quando a gente pensa em criar uma aplicação com IA generativa, é bem comum imaginar uma tela de chat. Mas pense nos formulários que você já preenche no trabalho. Em qual deles seria útil escrever o que aconteceu com suas próprias palavras e receber os campos já preenchidos para revisar?

Neste hands-on, vamos construir uma interface assim com **AWS Amplify** e **Amazon Bedrock Flows**. Você vai usar o teclado para gerar e corrigir um rascunho e, depois, testar uma nova regra de atendimento com a mesma página aberta.

**O caso de uso: manutenção em uma rede de supermercados**

Imagine que você trabalha em uma das lojas e precisa abrir um chamado. No fim do turno, você escreve o seguinte relato:

> O freezer 3 voltou a apitar. O visor marca −8 °C desde as 14h. Ontem aconteceu a mesma coisa, mas o alarme parou sozinho.

Para quem está na loja, basta dizer “freezer 3”. Agora imagine que você está do outro lado, na central de manutenção, e recebe pedidos de dezenas de lojas. Para qual delas você enviaria a equipe? E o alarme de hoje, já parou?

Vamos usar essas duas perguntas para avaliar a ficha gerada pela IA. Primeiro, vamos mudar o prompt e observar o que o modelo faz. Depois, vamos escrever uma regra em Python e repetir o teste. No fim, o funcionário pode editar e copiar a ficha antes de encaminhá-la. O lab termina na cópia do rascunho.

**Tempo** 40 a 60 minutos com a limpeza · **Região** us-east-1 · **Custo estimado** de US$ 0 a US$ 1 para uma execução curta com dados fictícios e remoção imediata

[Infraestrutura](code/stack.py) · [Cliente do lab](desk.py) · [Resultados](#5-compare-os-três-resultados) · [Limpeza](#7-remova-os-recursos-do-lab)

## Arquitetura

![Diagrama AWS com sete etapas, da abertura do formulário à revisão do rascunho](images/architecture.png)

[Diagrama vetorial editável](images/architecture.svg) · [English guide](README.md)

Comece pelo navegador. Qualquer pessoa com a URL pode ver a página de login. Para gerar um rascunho, o funcionário precisa de uma conta criada pelo administrador do lab.

1. **Carregamento da tela.** O Amplify Hosting entrega o build do React e o arquivo público de configuração. O funcionário vê a tela de login.
2. **Autenticação.** A biblioteca Amplify Auth faz o login no Amazon Cognito. O cadastro público fica desativado.
3. **Validação da requisição.** A biblioteca REST envia o token de ID e o relato para o API Gateway. O autorizador confere o token e o validador compara o corpo com o [contrato OpenAPI](code/api.json).
4. **Validação do texto.** A função Lambda remove os espaços das pontas. Um texto com três espaços pode passar pela verificação de tamanho e continuar vazio. A função interrompe esse pedido antes da inferência.
5. **Escolha da versão.** A Lambda invoca o alias `live` do fluxo no Amazon Bedrock. O alias aponta para uma versão numerada que você pode consultar.
6. **Geração da ficha.** O nó de prompt usa o Amazon Nova Micro. A Lambda verifica se a execução terminou, interpreta o JSON e valida os quatro campos. Na última etapa do experimento, ela também aplica uma [regra de revisão](code/review.py).
7. **Revisão pelo funcionário.** O rascunho volta pelo mesmo caminho. A pessoa compara as informações, corrige os campos e copia a ficha. O lab dispensa banco de dados e integração com um sistema de chamados.

| Operação | Quem atende | O que chega ao modelo |
| --- | --- | --- |
| OPTIONS /tickets | Integração simulada no Gateway | Nada |
| POST /tickets com login e relato válido | Gateway → Lambda → Bedrock Flows | Texto fictício |
| Copy draft | Área de transferência do navegador | Nada |

## Laboratório prático

### 1. Confira o acesso e abra o CloudShell

#### Conhecendo a estrutura do projeto

📂 **amplify-bedrock-flows-lab/**<br>
├─ 📄 [`inspect.sh`](inspect.sh) — confere região e recursos<br>
├─ 📄 [`code/stack.py`](code/stack.py) — gera o template<br>
└─ 📄 [`lab.sh`](lab.sh) — implanta por etapas

☁️ **O que será criado** · `lab.sh` — O Amplify hospeda o formulário e o Cognito cuida do login. API Gateway e Lambda enviam o relato ao Bedrock Flow para gerar um rascunho.

Use uma conta de testes da AWS com alerta de orçamento. Entre no console, selecione **US East (N. Virginia)** e abra o **CloudShell** pela barra superior. Escolha um ambiente padrão com diretório pessoal. Mantenha a aba aberta até o fim para preservar a variável STACK.

- [ ] Confira as permissões de CloudShell, CloudFormation e dos serviços no [template](code/stack.py). A função de implantação precisa criar e passar funções IAM para Lambda e Bedrock, gerenciar a API REST, publicar no Amplify, administrar o pool de usuários e remover os recursos ao terminar.
- [ ] Verifique a disponibilidade do [Nova Micro na região](https://docs.aws.amazon.com/bedrock/latest/userguide/models-regions.html) e o [acesso à inferência](https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html). Confira as cotas para um app Amplify, uma API, uma função Lambda, um pool e um fluxo com duas versões.
- [ ] Use apenas dados fictícios. O site de login fica público. Guarde a senha do lab e limite o teste à sua conta de laboratório.

A estimativa considera menos de 30 chamadas curtas, uma publicação pequena, um usuário e a remoção em até uma hora na Virgínia (dezembro de 2026). Outras requisições e impostos podem mudar o custo. Confira as tarifas de [Bedrock](https://aws.amazon.com/bedrock/pricing/), [Amplify](https://aws.amazon.com/amplify/pricing/) e [API Gateway](https://aws.amazon.com/api-gateway/pricing/). O código não impõe teto de gastos.

Crie um nome exclusivo. Se trocar de terminal, recupere o mesmo valor em CloudFormation antes de continuar.

```bash
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
export STACK="desk-flow-$(date +%s)"
echo "$STACK"
git clone https://github.com/higorbarbosa/amplify-bedrock-flows-lab.git "$STACK"
cd "$STACK"
ls -1
```

Confira se a listagem inclui `inspect.sh`. Se faltar, confira a pasta com `pwd` antes de continuar.

```bash
bash inspect.sh region
```

[![Região, versões locais e identificador do modelo Nova Micro no CloudShell](images/region.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/region.png)

Procure `amazon.nova-micro-v1:0`. A listagem confirma que o modelo está no catálogo. A primeira invocação verifica o acesso de fato. Use Python 3.10 ou superior, boto3 recente, AWS CLI v2, Git, Node.js 22.12+ e npm. Na captura usamos Node 24 e Python 3.13. Confira as [ferramentas do CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/vm-specs.html) se houver diferenças.

### 2. Crie a infraestrutura e publique a tela

O primeiro comando gera o arquivo JSON localmente. Se quiser inspecioná-lo antes do deploy, use `less "$STACK.json"` e pressione **q** para sair. O [script do lab](lab.sh) valida o template, declara CAPABILITY_IAM para permitir as funções de execução e aguarda a conclusão da stack.

```bash
python3 code/stack.py 1 > "$STACK.json"
bash lab.sh 1
```

Em **CloudFormation → Stacks**, abra a stack com o nome que você acabou de gerar. Quando aparecer **CREATE_COMPLETE**, entre em **Outputs**. Guarde **Website** para abrir a tela. Clique nos prints para abrir os PNGs originais com 3.456 pixels de largura. Volte para retomar o passo.

[![Saídas da stack com os endereços do site e da API e o identificador da versão inicial](images/outputs.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/outputs.png)

Na primeira implantação, procure o pool, a API, a função e o alias. A captura do inventário foi feita ao fim dos testes, por isso você vê duas versões publicadas. A primeira implantação cria apenas uma.

```bash
bash inspect.sh resources
```

[![Inventário do CloudFormation com as duas funções IAM, site, autenticação, API e versões do fluxo](images/inventory.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/inventory.png)

Crie o usuário no pool exclusivo do lab. Digite uma senha inédita com 12 caracteres ou mais, maiúscula, minúscula, número e símbolo. O terminal oculta a digitação. O usuário é **operator**. O estado **CONFIRMED** significa que ele já pode entrar com a senha escolhida.

```bash
python3 desk.py user
bash inspect.sh user
```

[![O Cognito confirma um usuário habilitado e o cadastro público desativado](images/operator.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/operator.png)

Vamos publicar a tela uma única vez. O comando abaixo baixa as dependências travadas no lockfile, compila o React com o Vite e envia o pacote para o Amplify Hosting. O config.json contém os identificadores públicos que o navegador usa. A senha fica fora do pacote.

```bash
python3 desk.py host
bash inspect.sh host
```

[![Job de hospedagem com SUCCEED e URLs temporárias da stack](images/hosting.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/hosting.png)

Abra o endereço **Website** em uma nova aba. Se o domínio ainda estiver propagando, consulte o job da branch **main** e tente de novo. Entre com o usuário que você acabou de criar. Deixe a página aberta durante o restante do teste.

[![Tela de login com rótulos visíveis para usuário e senha](images/signin.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/signin.png)

### 3. Confira o contrato e teste o fluxo no console

O que aconteceria se alguém enviasse uma chamada direto para o endpoint? No CloudShell, rode estas duas consultas.

```bash
bash inspect.sh api
bash inspect.sh cors
```

[![Método POST protegido por Cognito e associado ao validador de corpo e ao modelo da API](images/gateway.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/gateway.png)

Compare o ID do validador com o da linha **body**. Você também pode abrir **API Gateway → APIs → sua stack → Resources → /tickets → POST → Method request**. O método POST exige um relato. O OPTIONS permite que o navegador confira a origem e os cabeçalhos que pode enviar antes de incluir o token.

[![O preflight autoriza a origem do site Amplify, os métodos e os cabeçalhos da aplicação](images/cors.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/cors.png)

Em **Amazon Bedrock → Flows**, selecione o fluxo com o nome da stack. Confira se o status é **Prepared**. Abra **Edit in flow builder**. Observe o que entra e o que sai de cada nó.

[![Detalhes do fluxo preparado e botão para abrir o editor visual](images/flow.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/flow.png)

Na área **Test flow**, cole o exemplo abaixo. Leia a última frase com cuidado. O alarme parou sozinho ontem. O funcionário ainda não disse o que aconteceu hoje.

```text
Freezer 3 started beeping again. The display has read −8 °C since 2 pm. It happened yesterday too, then stopped on its own.
```

[![Entrada de texto, nó de prompt e saída conectados no editor do Bedrock](images/builder.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/builder.png)

Escolha **Run**. Na nossa execução, o modelo reconheceu o freezer e manteve a referência ao dia anterior. Os campos de loja e de pergunta ficaram vazios. O JSON estava correto, mas o técnico ainda precisava saber para onde ir.

[![Resultado real do teste no Bedrock com loja e pergunta em branco](images/preview.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/preview.png)

Volte sem salvar edições. Em **Versions**, localize o número 1. Depois confira o alias **live** em **Aliases**. O painel de teste trabalha com o rascunho. A aplicação chama a versão publicada para a qual o alias aponta.

[![Primeira versão preparada pelo CloudFormation](images/version-one.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/version-one.png)

[![Alias live associado à versão 1 antes da troca de regra](images/alias.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/alias.png)

### 4. Gere a ficha e revise os campos usando o teclado

Volte ao site. À esquerda fica o relato. À direita, a ficha que você vai revisar. Se a geração falhar, **Fill in manually** permite começar com os campos vazios.

[![Formulário sem relato e painel para conferência do rascunho](images/form.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/form.png)

Use **Tab** para ir até **Generate draft** e pressione **Enter** com o texto vazio. O foco volta para **What happened?** e a mensagem explica o que fazer.

[![Campo do relato em foco e mensagem de erro logo abaixo das ações](images/error.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/error.png)

Acione **Use example**. A temperatura é negativa. Compare o sinal, a unidade, o horário e a ocorrência anterior com o resumo que vai chegar.

[![Exemplo fictício de uma falha recorrente no freezer 3](images/report.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/report.png)

No campo do relato, use **Tab** e **Enter**. A borda laranja mostra onde está o foco. O texto de progresso fica em uma região de status que tecnologias assistivas podem acompanhar.

[![Durante a chamada, o botão indica geração em andamento e a região de status avisa que é preciso aguardar](images/loading.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/loading.png)

Na primeira execução, o modelo preencheu o equipamento e o resumo. A loja e a pergunta ficaram em branco. Repare que a aplicação já considerava o rascunho pronto mesmo com uma informação importante faltando.

[![Rascunho com o freezer identificado e sem pergunta sobre a loja](images/first-draft.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/first-draft.png)

Antes de digitar correções, experimente **Fill in manually**. Ele limpa os campos da ficha, preserva o relato original e coloca o foco em **Store**. Cada nova geração substitui a ficha, então copie as edições que quiser guardar.

[![Entrada manual com foco no primeiro campo editável da ficha](images/manual.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/manual.png)

### 5. Compare os três resultados

A equipe de manutenção agora quer saber se o alarme continua ativo. Vamos alterar primeiro o prompt e depois o código de revisão. Mantenha a mesma aba da aplicação e os quatro campos do contrato.

```bash
bash lab.sh 2
bash inspect.sh versions
```

O [novo prompt](code/flow.py) pede o estado do alarme e a identificação da loja. Aguarde **UPDATE_COMPLETE**. O alias **live** deve apontar para a versão 2. Verifique as duas versões em **Prepared**. [Veja como o Bedrock publica versões e aliases](https://docs.aws.amazon.com/bedrock/latest/userguide/flows-deploy.html).

[![Duas versões preparadas e o alias live apontando para a segunda](images/versions.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/versions.png)

Escolha **Use example** e acrescente ` Store 12.` no fim do relato. Gere a ficha. Nesta execução, o campo de loja veio preenchido com o número e a aplicação perguntou se o alarme continuava ativo.

[![A loja foi informada e o modelo perguntou apenas sobre o alarme](images/known-store.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/known-store.png)

Retire a loja e gere a ficha novamente. Recebemos a mesma pergunta sobre o alarme. Faltou perguntar a loja. Agora temos um caso de teste concreto para o próximo ajuste.

[![A loja está em branco e o modelo só perguntou sobre o alarme](images/alarm-only.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/alarm-only.png)

Preencha **Store** com `Store 12` à mão. Vá ao campo **Follow-up question** e pressione **Tab**. Confira o contorno do foco em **Copy draft**.

[![Loja preenchida pelo funcionário e foco visível no botão de copiar](images/edit.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/edit.png)

Pressione **Enter**. A confirmação avisa que você copiou o texto. O envio do chamado continua sob seu controle.

[![A mensagem confirma a cópia e esclarece que nenhum chamado foi enviado](images/copy.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/copy.png)

Agora aplique a terceira experiência. O CloudFormation mantém a segunda versão do fluxo e inclui uma [regra em Python](code/review.py) na Lambda. A loja e as perguntas passam a seguir expressões identificáveis no relato. O modelo continua responsável pelo resumo e pelo equipamento.

```bash
bash lab.sh 3
bash inspect.sh release
python3 desk.py compare
```

[![O alias continua na versão 2 e o histórico de publicação da tela mostra um único job](images/single-build.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/single-build.png)

Digite a senha do lab. **Repare na segunda linha.** Quando informamos a loja, uma das duas perguntas desaparece. Na última linha, o estado atual do alarme também está explícito.

| Texto acrescentado ao exemplo | Loja | Perguntas na execução |
| --- | --- | --- |
| Nenhum | Em branco | Qual é a loja? O alarme ainda está ativo? |
| Store 12. | Store 12 | O alarme ainda está ativo? |
| Store 12. The alarm is still active. | Store 12 | Em branco |

[![Três requisições autenticadas com HTTP 200 e duas, uma e zero perguntas, respectivamente](images/cases.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/cases.png)

Repita os três casos na página. Use as frases em inglês exatamente como estão na tabela. A regra do lab cobre um conjunto pequeno de frases em inglês, com o termo “beeping” como sinal de alarme. Negações, informações contraditórias ou outro idioma podem produzir resultados incorretos. Confira as [regras testadas](tests/test_desk.py). A ficha precisa passar por revisão humana.

Percorra o [formulário](web/src/main.jsx) com **Tab**, **Shift+Tab** e **Enter**. Conferimos o foco em sete controles consecutivos e a cópia do conteúdo editado. Com o VoiceOver ou o NVDA, teste também a leitura dos avisos de erro, processamento e conclusão. A fala do leitor de tela ainda exige verificação manual. Consulte [navegação pelo teclado](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html) e [mensagens de status](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

A última experiência testa a API fora do formulário. O script obtém o token em memória e imprime apenas as respostas.

```bash
python3 desk.py check
```

[![Uma chamada sem token, duas inválidas e uma válida retornaram 401, 400, 400 e 200](images/api-checks.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/api-checks.png)

O autorizador devolveu 401 para o cliente sem login. Ao enviar `{}` com autenticação, o [validador do Gateway](https://docs.aws.amazon.com/apigateway/latest/developerguide/api-gateway-method-request-validation.html) devolveu 400. Com espaços em branco, a [Lambda](code/handler.py) devolveu outro 400 antes da inferência. O relato válido retornou 200. A redação do modelo pode variar entre execuções.

### 6. Resolva os problemas mais comuns

| Sintoma | Onde conferir |
| --- | --- |
| Falha no npm ci | Veja a versão do Node, o espaço em disco e o lockfile do diretório web. |
| Rollback da stack | Abra Events e procure a primeira falha. Confira região, permissões IAM e acesso ao modelo. Apague a tentativa com falha antes de começar outra. |
| Login recusado | Confirme o nome do usuário, o pool da stack e o estado CONFIRMED. |
| Falha de CORS | Compare a origem com o domínio completo da branch main, incluindo https. |
| HTTP 502 | Abra o log da função e procure a classe da exceção. Confira as permissões e o alias. Use o preenchimento manual se a resposta for inválida. |
| Mesma pergunta após a atualização | Aguarde UPDATE_COMPLETE, verifique o alias e gere um novo rascunho. |
| Resumo com informação incorreta | Compare o texto com o relato e corrija o rascunho. Um JSON válido ainda pode conter erros de interpretação. |

Execute os testes locais. O teste de contrato entrega respostas inválidas de propósito. É por isso que você vê mensagens ValueError antes do **OK**.

```bash
python3 -m unittest discover -s tests -v
```

[![Os quatro grupos de testes passaram, incluindo regras, contrato e rejeição antes da inferência](images/unit-tests.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/unit-tests.png)

### 7. Remova os recursos do lab

Saia pelo botão **Sign out**, feche o site e substitua o conteúdo copiado por texto inofensivo. Se perdeu o valor de STACK, recupere o nome na página do CloudFormation. Confira o nome antes de digitá-lo no prompt de confirmação.

```bash
echo "$STACK"
python3 desk.py show
bash lab.sh delete
bash inspect.sh cleanup
```

Aguarde **DELETE_COMPLETE**. As duas consultas seguintes devem retornar zero para os grupos de logs da função e os aplicativos Amplify. A captura mostra duas stacks apagadas porque houve uma tentativa anterior com rollback. Para uma execução normal, espere uma linha. Se aparecer DELETE_FAILED, abra **Events**, resolva a dependência e repita a exclusão na mesma stack.

[![Histórico de exclusão e duas consultas com resultado zero após a limpeza](images/cleanup.png)](https://raw.githubusercontent.com/higorbarbosa/amplify-bedrock-flows-lab/main/images/cleanup.png)

O CloudFormation remove o pool, o aplicativo, a API, a função, o grupo de logs, as funções IAM, o fluxo, as versões e o alias. O histórico do CloudTrail, métricas e logs adicionais configurados na conta seguem suas próprias políticas de retenção. Remova a cópia do repositório do CloudShell somente se ela for descartável.

```bash
test "$(pwd)" = "$HOME/$STACK" && test -d .git && cd "$HOME" && rm -rf -- "./$STACK"
unset STACK
```
