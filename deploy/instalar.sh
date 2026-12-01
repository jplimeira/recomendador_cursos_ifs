#!/usr/bin/env bash
# Instala ou atualiza o sistema no servidor Ubuntu (OCI Ampere A1). Pode ser executado de novo sem perder dados.
set -euo pipefail
cd "$(dirname "$0")/.."
PASTA=$PWD
passo() { printf '\n==> %s\n' "$*"; }
erro() { printf '\nERRO: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || erro "Execute sem sudo: bash deploy/instalar.sh"
command -v apt-get >/dev/null || erro "Este instalador foi feito para Ubuntu."

if [ ! -f .env ]; then
  passo "Configuração (só na primeira vez)"
  read -rp "Endereço do site, sem https:// (ex.: guia-ifs.duckdns.org): " DOMINIO
  DOMINIO=$(printf '%s' "$DOMINIO" | tr '[:upper:]' '[:lower:]' | sed -E 's#^https?://##; s#/.*$##; s/[[:space:]]//g')
  [[ $DOMINIO =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ ]] || erro "Endereço inválido: $DOMINIO"
  read -rp "Email de contato, que ficará público no aviso de privacidade: " CONTATO
  [[ $CONTATO =~ ^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]+$ ]] || erro "Email inválido: $CONTATO"
  SENHA=$(od -An -N12 -tx1 /dev/urandom | tr -d ' \n')
  (
    umask 077
    printf '%s\n' "GESTAO_USER=gestao" "GESTAO_PASSWORD=$SENHA" "DOMINIO=$DOMINIO" "PRIVACY_CONTACT=$CONTATO" \
      "COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml" > .env
  )
fi
DOMINIO=$(sed -n 's/^DOMINIO=//p' .env)
grep -q '^COMPOSE_FILE=.*prod' .env || erro "O arquivo .env não é de servidor. Renomeie-o e execute de novo."

passo "Memória de reserva (swap de 2 GB)"
if [ -z "$(swapon --show --noheadings)" ] && [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

passo "Liberando as portas 80 e 443 no firewall da máquina"
# As imagens Ubuntu da OCI bloqueiam tudo, menos SSH. Edita o arquivo em vez de salvar as
# regras em uso, para não gravar junto as regras temporárias do Docker.
for porta in 80 443; do
  regra=(INPUT -p tcp -m state --state NEW -m tcp --dport "$porta" -j ACCEPT)
  sudo iptables -C "${regra[@]}" 2>/dev/null || sudo iptables -I "${regra[@]}"
  if sudo test -f /etc/iptables/rules.v4 && ! sudo grep -qF -- "-A ${regra[*]}" /etc/iptables/rules.v4; then
    sudo sed -i "0,/^-A INPUT .*REJECT/s//-A ${regra[*]}\n&/" /etc/iptables/rules.v4
  fi
done

passo "Instalando o Docker"
if ! docker compose version >/dev/null 2>&1; then
  sudo apt-get update -q
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -yq docker.io docker-compose-v2 docker-buildx cron curl
fi
sudo systemctl enable --now docker cron

passo "Construindo e iniciando (a primeira vez pode levar de 5 a 15 minutos)"
mkdir -p backups
sudo chmod 700 backups
sudo docker compose up -d --build --remove-orphans

passo "Agendando o backup diário (03:00 UTC)"
echo "0 3 * * * root docker exec recomendador-cursos-ifs python -m scripts.backup >> /var/log/backup-ifs.log 2>&1" \
  | sudo tee /etc/cron.d/backup-ifs >/dev/null

passo "Aguardando o sistema carregar o modelo"
pronto=
for _ in $(seq 120); do
  if sudo docker exec recomendador-cursos-ifs python -c "import urllib.request as u; u.urlopen('http://localhost:8000/health', timeout=5)" >/dev/null 2>&1; then
    pronto=1
    break
  fi
  sleep 5
done
if [ -z "$pronto" ]; then
  sudo docker compose logs --tail 30 recomendador-cursos
  erro "O sistema não iniciou. Copie as linhas acima para pedir ajuda."
fi
sudo docker compose restart caddy >/dev/null
sudo docker exec recomendador-cursos-ifs python -m scripts.backup

passo "Testando https://$DOMINIO"
for _ in $(seq 24); do
  if curl -fsS --max-time 10 "https://$DOMINIO/health" >/dev/null 2>&1; then
    printf '\nTUDO PRONTO!\n  Site:            https://%s\n  Usuário gestão:  gestao\n  Ver a senha:     grep GESTAO_PASSWORD %s/.env\n' "$DOMINIO" "$PASTA"
    exit 0
  fi
  sleep 5
done
printf '\nO sistema está ligado, mas https://%s ainda não abriu. Confira:\n' "$DOMINIO"
printf '  1. Portas 80 e 443 liberadas na Security List da OCI\n'
printf '  2. Domínio apontando para o IP público desta máquina\n'
printf '  3. Detalhes: sudo docker compose logs --tail 30 caddy\n'
exit 1
