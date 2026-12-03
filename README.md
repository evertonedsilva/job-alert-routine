# Job Watcher

Monitor de vagas em Python. Busca oportunidades a partir de palavras-chave definidas por você e envia um **e-mail** sempre que aparecem vagas novas.

## Funcionalidades

- Busca por múltiplas palavras-chave
- Busca sempre nas duas fontes, via API oficial: **Remotive** (vagas remotas) e **Adzuna** (vagas no Brasil, com filtro por cidade)
- Detecção de vagas novas com banco local SQLite (sem duplicidade)
- Um único e-mail por execução, reunindo todas as vagas novas
- Tolerante a falhas: se uma fonte cair, as demais continuam
- Fácil de estender com novas fontes

## Início rápido

1. **Instale o Python 3.9 ou mais novo** em [python.org](https://www.python.org). Para conferir, digite `python --version` no terminal.

2. **Baixe o projeto** e abra o terminal dentro da pasta dele.
   - Windows: abra a pasta, clique na barra de endereço, digite `cmd` e pressione Enter.

3. **Instale a dependência** (só na primeira vez). O arquivo `requirements.txt` lista o que o programa precisa; hoje é só a biblioteca `requests`, usada para acessar a internet.

   ```bash
   pip install -r requirements.txt
   ```

4. **Edite o `config.json`** com suas palavras-chave e sua cidade (veja [Configuração](#configuração)).

5. **Configure o e-mail** (veja [Configurando o e-mail](#configurando-o-e-mail)).

6. **Rode o programa:**

   ```bash
   python job_watcher.py
   ```

**O que esperar:**

- Na **primeira execução**, o programa só salva as vagas encontradas e não envia nada. Isso evita receber um e-mail enorme de uma vez. Para testar logo, mude `notify_on_first_run` para `true` no `config.json`.
- Nas **próximas execuções**, ele envia um e-mail apenas com as vagas novas.
- Sem e-mail configurado, as vagas novas aparecem no próprio terminal.
- Sem as chaves da Adzuna, apenas a Remotive é consultada.
- Para rodar automaticamente (por exemplo, a cada hora), veja [Agendamento](#agendamento).

## Configuração

### 1. Palavras-chave (`config.json`)

```json
{
  "keywords": ["python", "analista de dados"],
  "location": "São Paulo",
  "notify_on_first_run": false
}
```

| Campo | Descrição |
|---|---|
| `keywords` | Lista de termos de busca |
| `location` | Cidade usada para filtrar vagas na Adzuna |
| `notify_on_first_run` | Se `false`, a primeira execução apenas salva o histórico, sem enviar e-mail |

### 2. Variáveis de ambiente

As credenciais **nunca** ficam no código.

| Variável | Obrigatória | Descrição |
|---|---|---|
| `EMAIL_USER` | Para e-mail | Seu endereço de e-mail (remetente) |
| `EMAIL_PASSWORD` | Para e-mail | Senha de app (veja abaixo), não a senha normal |
| `EMAIL_TO` | Não | Destinatário. Se omitido, usa o próprio `EMAIL_USER` |
| `EMAIL_SMTP_HOST` | Não | Servidor SMTP. Padrão: `smtp.gmail.com` |
| `EMAIL_SMTP_PORT` | Não | Porta SMTP (STARTTLS). Padrão: `587` |
| `ADZUNA_APP_ID` | Só para Adzuna | Obtido em [developer.adzuna.com](https://developer.adzuna.com) |
| `ADZUNA_APP_KEY` | Só para Adzuna | Obtido em [developer.adzuna.com](https://developer.adzuna.com) |

Exemplo (Linux/macOS):

```bash
export EMAIL_USER="seuemail@gmail.com"
export EMAIL_PASSWORD="senha_de_app_de_16_caracteres"
export ADZUNA_APP_ID="seu_app_id"
export ADZUNA_APP_KEY="sua_app_key"
```

No Windows (PowerShell): `$env:EMAIL_USER="seuemail@gmail.com"`

### Configurando o e-mail

Com **Gmail**:

1. Ative a **verificação em duas etapas** na sua conta Google.
2. Acesse [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords) e crie uma **senha de app**. O Google mostra um código de 16 caracteres.
3. Use esse código em `EMAIL_PASSWORD`. A senha normal da conta não funciona aqui.

Se a opção "Senhas de app" não aparecer, a verificação em duas etapas provavelmente não está ativada.

Com outro provedor (Outlook, por exemplo), defina `EMAIL_SMTP_HOST` com o servidor SMTP dele e consulte a documentação do provedor para as credenciais. O programa usa a porta 587 com STARTTLS.

## O que acontece a cada execução

1. Consulta as fontes para cada palavra-chave
2. Compara os resultados com o histórico em `jobs.db` (arquivo criado automaticamente na primeira execução)
3. Envia um e-mail com as vagas novas e as registra como vistas. Se o envio falhar, elas não são registradas e entram no próximo e-mail.

## Agendamento

O script executa uma vez e termina. Para monitorar continuamente, agende a execução.

**Linux/macOS (cron), a cada hora:**

```cron
0 * * * * cd /caminho/job_watcher && /usr/bin/python3 job_watcher.py
```

O cron não herda suas variáveis de ambiente. Defina-as no próprio crontab ou em um arquivo carregado antes do comando.

**Windows:** use o Agendador de Tarefas.

**GitHub Actions:** é possível agendar com `schedule` no workflow, guardando as credenciais em *Secrets*. Como o `jobs.db` precisa persistir entre execuções, use cache ou artifacts do Actions.

## Adicionando uma nova fonte

1. Crie uma função que receba `(keyword, cfg)` e retorne uma lista de `Job`:

```python
def fetch_minha_fonte(keyword: str, cfg: dict) -> list[Job]:
    ...
```

2. Registre-a no dicionário `SOURCES` (todas as fontes registradas são usadas automaticamente):

```python
SOURCES = {"remotive": fetch_remotive, "adzuna": fetch_adzuna, "minha_fonte": fetch_minha_fonte}
```

## Estrutura

```
job_watcher/
├── job_watcher.py     # código principal
├── config.json        # palavras-chave e opções
├── requirements.txt   # dependências
├── .gitignore
└── README.md
```

## Observações

- O projeto usa apenas APIs oficiais. Não faz scraping de sites como LinkedIn ou Indeed, pois isso costuma violar os termos de uso e é frágil.
- O arquivo `jobs.db` é gerado automaticamente e não deve ser versionado.
- Nunca coloque `EMAIL_PASSWORD` ou outras credenciais no código nem no repositório.
- Respeite os limites de uso de cada API.
