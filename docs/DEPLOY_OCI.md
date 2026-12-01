# Como colocar o sistema online na OCI (passo a passo)

Para quem nunca usou um servidor. Reserve de 1 a 2 horas. Os nomes dos botões podem variar um pouco, porque a Oracle muda o painel e ele pode estar em português.

```text
celular lê o QR code → https://seu-nome.duckdns.org → Caddy (HTTPS) → sistema → banco de dados
                                                └──── máquina ARM64 na OCI ────┘
```

| Termo | O que é |
|---|---|
| **OCI** | A nuvem da Oracle, onde você usa um computador remoto |
| **Instância** | Esse computador remoto |
| **ARM64 / Ampere A1** | O tipo de processador. A cota gratuita dá até 2 OCPUs e 12 GB |
| **SSH** | A forma segura de digitar comandos na máquina remota |
| **Chave privada** | O arquivo que abre essa máquina. **Não envie a ninguém e não ponha no GitHub** |
| **IP** | O endereço numérico da máquina |
| **Caddy** | O programa que cuida do HTTPS sozinho |

**Antes de começar:** o código desta versão precisa estar na branch `main` do GitHub, porque o servidor baixa de lá.

## Etapa 1. Conta na Oracle

Pergunte primeiro ao professor se já existe uma conta que vocês possam usar. Se não:

1. Acesse <https://www.oracle.com/cloud/free/> e escolha começar gratuitamente.
2. Preencha seus dados. O cadastro costuma pedir cartão para verificar a identidade.
3. **Home Region (região): escolha com calma, pois a máquina gratuita só existe nela.** Para Sergipe, *Brazil East (São Paulo)* ou *Brazil Southeast (Vinhedo)*.
4. Ative a verificação em duas etapas quando for oferecida.

Não clique em "Upgrade" nem "Pay As You Go" sem combinar com o professor: numa conta paga, passar da cota gratuita gera cobrança.

## Etapa 2. Rede

1. Menu ☰ → **Networking** → **Virtual cloud networks**.
2. **Start VCN Wizard** → **Create VCN with Internet Connectivity**.
3. Nome: `rede-ifs`. Mantenha o resto e vá em **Next** → **Create**.

### Liberar as portas do site

1. Abra `rede-ifs` → **Subnets** → a subnet **pública** → a **Default Security List** (pode estar na aba *Security*).
2. **Add Ingress Rules** e crie:

| Source CIDR | IP Protocol | Source Port Range | Destination Port Range |
|---|---|---|---|
| `0.0.0.0/0` | TCP | (vazio) | `80,443` |

Deixe *Stateless* desmarcado. A porta 22 (SSH) já vem liberada. **Não libere a 8000.**

## Etapa 3. Criar a máquina

1. Menu ☰ → **Compute** → **Instances** → **Create instance**.
2. **Name:** `guia-ifs`.
3. **Image:** *Change image* → **Ubuntu** → **Canonical Ubuntu 24.04** (não use a *Minimal*).
4. **Shape:** *Change shape* → *Virtual machine* → **Ampere** → **VM.Standard.A1.Flex** → **2 OCPUs** e **4 GB**.
5. **Networking:** VCN `rede-ifs`, **subnet pública**, e marque **Automatically assign public IPv4 address**.
6. **SSH keys:** *Generate a key pair for me* → **Download private key**. É a única chance de baixar.
7. Confira se aparece **Always Free-eligible** e clique em **Create**.
8. Espere ficar **Running**.

> **Por que 4 GB e não 12?** O sistema usa cerca de 1 GB, então 4 GB bastam. A Oracle pode recuperar uma máquina gratuita quando CPU, rede **e** memória ficam todas abaixo de 20% por 7 dias. Com 4 GB, a memória tende a passar de 20%, o que reduz esse risco. Dá para aumentar depois.

**Erro "Out of capacity":** é falta de vaga, não erro seu. Tente outro *Availability domain*, se houver, ou 1 OCPU, ou repita mais tarde. Não crie uma E2.1.Micro: 1 GB não basta.

## Etapa 4. IP fixo

1. Abra a instância → aba **Networking** → **Attached VNICs** → clique na VNIC → **IP administration**.
2. No IP privado principal: **⋯ → Edit** → **No public IP** → **Update** (remove o IP temporário).
3. De novo **⋯ → Edit** → **Reserved public IP** → **Create new** → nome `ip-ifs` → **Update**.
4. Anote o IP público que aparece. É ele que vale daqui em diante.

## Etapa 5. Endereço (domínio gratuito)

1. Acesse <https://www.duckdns.org> e entre com uma das contas oferecidas, como Google ou GitHub.
2. Em *sub domain*, digite um nome, por exemplo `guia-carreira-ifs`, e clique em **add domain**.
3. Em **current ip**, cole o IP da etapa 4 e clique em **update ip**.

Confira no PowerShell (troque pelo seu nome). Deve mostrar o seu IP:

```powershell
Resolve-DnsName guia-carreira-ifs.duckdns.org -Type A
```

## Etapa 6. Entrar na máquina

No PowerShell do seu Windows. Guarde a chave fora do OneDrive e proteja o arquivo, um comando por vez:

```powershell
New-Item -ItemType Directory -Force "$HOME\.ssh"
```

```powershell
Move-Item "$HOME\Downloads\ssh-key-*.key" "$HOME\.ssh\oci-ifs.key"
```

```powershell
icacls "$HOME\.ssh\oci-ifs.key" /inheritance:r /grant:r "${env:USERNAME}:R"
```

Entre, trocando `SEU_IP`:

```powershell
ssh -i "$HOME\.ssh\oci-ifs.key" ubuntu@SEU_IP
```

Na primeira vez, responda `yes`. Quando aparecer `ubuntu@guia-ifs:~$`, você está dentro da máquina.

## Etapa 7. Instalar

**Dentro da máquina**, um comando por vez:

```bash
sudo apt-get update && sudo apt-get install -y git
```

```bash
git clone https://github.com/jplimeira/recomendador_cursos_ifs.git
```

```bash
cd recomendador_cursos_ifs
```

```bash
bash deploy/instalar.sh
```

Ele pergunta o endereço (o da etapa 5, sem `https://`) e um email de contato, que **ficará público** no aviso de privacidade. Depois faz o resto: firewall, Docker, senha forte, HTTPS e backup diário. Ao terminar, aparece **TUDO PRONTO!**

Veja a senha da gestão e guarde em lugar seguro:

```bash
grep GESTAO_PASSWORD .env
```

Se der erro, pode executar `bash deploy/instalar.sh` de novo: nada se perde.

## Etapa 8. Testar e gerar o QR code

Abra o endereço no celular **com o Wi-Fi desligado** e confira: cadeado, criar conta, responder o inventário, buscar, entrar como gestor. Teste também na rede do IFS, que pode bloquear alguns sites.

Só depois gere o QR code, **no seu computador**, na pasta do projeto:

```powershell
python -m pip install segno
```

```powershell
python -m scripts.gerar_qrcode https://guia-carreira-ifs.duckdns.org
```

Use o `.png` em slides e o `.svg` para impressão. Leia com um celular antes de imprimir.

## Dia a dia

Dentro da máquina, entre na pasta com `cd ~/recomendador_cursos_ifs`:

| Preciso... | Comando |
|---|---|
| Ver se está ligado | `sudo docker compose ps` |
| Ver erros | `sudo docker compose logs --tail 50` |
| Reiniciar | `sudo docker compose restart` |
| Atualizar com o código novo do GitHub | `bash deploy/atualizar.sh` |
| Fazer backup agora | `sudo docker exec recomendador-cursos-ifs python -m scripts.backup` |
| Trocar a senha da gestão | `nano .env` e depois `sudo docker compose up -d` |

**Nunca use `docker compose down -v`: apaga o banco.** O sistema volta sozinho se a máquina reiniciar.

### Restaurar um backup

Os backups ficam em `backups/` (7 últimos). Liste com `sudo ls backups` e troque `ARQUIVO` pelo nome desejado:

```bash
sudo docker compose stop recomendador-cursos
```

```bash
sudo docker compose run --rm --no-deps recomendador-cursos sh -c 'cp /app/backups/ARQUIVO.sqlite3 /app/runtime/management.sqlite3 && rm -f /app/runtime/management.sqlite3-journal'
```

```bash
sudo docker compose start recomendador-cursos
```

As cópias estão na mesma máquina: se ela for apagada, vão junto. Copie de vez em quando para um lugar seguro. Elas contêm dados pessoais.

### Encerrar os testes

O aviso de privacidade promete apagar os dados. Exporte o que precisar sem identificação, apague tudo com `sudo docker compose down -v` e `sudo rm -rf backups` e, na OCI, encerre a instância (*Terminate*, apagando o boot volume) e o IP reservado. Apague também as cópias que tiver feito fora da máquina.

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| `ssh` diz "Connection timed out" | IP errado ou máquina fora da subnet pública |
| `ssh` diz "Permission denied (publickey)" | Chave errada, ou usuário diferente de `ubuntu` |
| `ssh` diz "UNPROTECTED PRIVATE KEY FILE" | Refaça o `icacls` da etapa 6 |
| O site não abre | Portas 80/443 na Security List (etapa 2) ou DuckDNS com IP errado |
| Sem cadeado | `sudo docker compose logs --tail 30 caddy` |
| Erro 502 logo após ligar | O modelo está carregando: aguarde 1 minuto |
| Site caiu depois de semanas | Veja na OCI se a instância foi parada por inatividade e clique em *Start* |
