# Job Watcher

Monitor de vagas em Python. Busca oportunidades a partir de palavras-chave definidas por você e envia uma notificação no **WhatsApp** (via Twilio) ou no **Telegram** sempre que aparece uma vaga nova.

## Funcionalidades

- Busca por múltiplas palavras-chave
- Fontes via API oficial: **Remotive** (vagas remotas) e **Adzuna** (vagas no Brasil, com filtro por cidade)
- Detecção de vagas novas com banco local SQLite (sem duplicidade)
- Notificação por WhatsApp (Twilio) ou Telegram, com fallback para log no terminal
- Tolerante a falhas: se uma fonte cair, as demais continuam
- Fácil de estender com novas fontes

## Requisitos

- Python 3.9+
- Biblioteca `requests`

```bash
pip install -r requirements.txt
```

## Configuração

### 1. Palavras-chave (`config.json`)

```json
{
  "keywords": ["python", "analista de dados"],
  "location": "Campinas",
  "sources": ["remotive", "adzuna"],
  "notify_on_first_run": false,
  "max_notifications_per_run": 10
}
```

| Campo | Descrição |
|---|---|
| `keywords` | Lista de termos de busca |
| `location` | Cidade usada para filtrar vagas na Adzuna |
| `sources` | Fontes ativas: `remotive`, `adzuna` |
| `notify_on_first_run` | Se `false`, a primeira execução apenas salva o histórico, sem notificar |
| `max_notifications_per_run` | Limite de notificações por execução |

### 2. Variáveis de ambiente

As credenciais **nunca** ficam no código.

| Variável | Obrigatória | Descrição |
|---|---|---|
| `TWILIO_ACCOUNT_SID` | Para WhatsApp | Account SID do console da [Twilio](https://console.twilio.com) |
| `TWILIO_AUTH_TOKEN` | Para WhatsApp | Auth Token do console da Twilio |
| `TWILIO_WHATSAPP_FROM` | Para WhatsApp | Número remetente da Twilio, ex.: `+14155238886` (sandbox) |
| `WHATSAPP_TO` | Para WhatsApp | Seu número com DDI e DDD, ex.: `+5519999999999` |
| `TELEGRAM_BOT_TOKEN` | Para Telegram | Token do bot, criado com o [@BotFather](https://t.me/BotFather) |
| `TELEGRAM_CHAT_ID` | Para Telegram | ID do chat que receberá as mensagens |
| `ADZUNA_APP_ID` | Só para Adzuna | Obtido em [developer.adzuna.com](https://developer.adzuna.com) |
| `ADZUNA_APP_KEY` | Só para Adzuna | Obtido em [developer.adzuna.com](https://developer.adzuna.com) |

**Canal de notificação:** o programa usa o primeiro canal configurado, nesta ordem: WhatsApp, Telegram. Se nenhum estiver configurado, as vagas novas são apenas exibidas no terminal.

Exemplo (Linux/macOS):

```bash
export TWILIO_ACCOUNT_SID="seu_sid"
export TWILIO_AUTH_TOKEN="seu_token"
export TWILIO_WHATSAPP_FROM="+14155238886"
export WHATSAPP_TO="+5519999999999"
export ADZUNA_APP_ID="seu_app_id"
export ADZUNA_APP_KEY="sua_app_key"
```

No Windows (PowerShell): `$env:TWILIO_ACCOUNT_SID="seu_sid"`

### Configurando o WhatsApp (Twilio)

1. Crie uma conta em [twilio.com](https://www.twilio.com) e copie o **Account SID** e o **Auth Token** do console.
2. No console, abra **Messaging > Try it out > Send a WhatsApp message** (sandbox).
3. No seu WhatsApp, envie para o número do sandbox a mensagem `join <código>` indicada na tela.
4. Defina as variáveis acima com o número do sandbox em `TWILIO_WHATSAPP_FROM` e o seu número em `WHATSAPP_TO`.

> **Limitações do sandbox:** é um ambiente de testes. A conexão expira após alguns dias sem uso, e mensagens livres só chegam se você tiver escrito para o número do sandbox nas últimas 24 horas. Para uso contínuo, é preciso cadastrar um número próprio e ter modelos de mensagem aprovados na Twilio, o que é cobrado por mensagem. Consulte a documentação atual da Twilio. Se quiser algo gratuito e sem essas restrições, use o Telegram.

### Configurando o Telegram (alternativa)

#### Como obter o `chat_id`

1. Crie um bot com o @BotFather e copie o token.
2. Envie qualquer mensagem para o seu bot.
3. Acesse `https://api.telegram.org/bot<SEU_TOKEN>/getUpdates` e copie o valor de `chat.id`.

## Uso

```bash
python job_watcher.py
```

A cada execução o script:

1. Consulta as fontes para cada palavra-chave
2. Compara os resultados com o histórico em `jobs.db`
3. Notifica as vagas novas e as registra como vistas

## Agendamento

O script executa uma vez e termina. Para monitorar continuamente, agende a execução.

**Linux/macOS (cron), a cada hora:**

```cron
0 * * * * cd /caminho/job_watcher && /usr/bin/python3 job_watcher.py
```

Lembre-se de que o cron não herda suas variáveis de ambiente. Defina-as no próprio crontab ou em um arquivo carregado antes do comando.

**Windows:** use o Agendador de Tarefas.

**GitHub Actions:** é possível agendar com `schedule` no workflow, guardando as credenciais em *Secrets*. Como o `jobs.db` precisa persistir entre execuções, use cache ou artifacts do Actions.

## Adicionando uma nova fonte

1. Crie uma função que receba `(keyword, cfg)` e retorne uma lista de `Job`:

```python
def fetch_minha_fonte(keyword: str, cfg: dict) -> list[Job]:
    ...
```

2. Registre-a no dicionário `SOURCES`:

```python
SOURCES = {"remotive": fetch_remotive, "adzuna": fetch_adzuna, "minha_fonte": fetch_minha_fonte}
```

3. Adicione `"minha_fonte"` em `sources` no `config.json`.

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
- Respeite os limites de uso de cada API.
