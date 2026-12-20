# HomePi

A self-hosted home server stack running on a Raspberry Pi with Docker Swarm and Portainer.

## Prerequisites

Before starting, make sure you have:

- A [deSEC](https://desec.io) account with a registered domain and nameservers pointing to deSEC

## 1. Raspberry Pi OS Lite (Initial Setup)

With a keyboard, mouse, and monitor connected:

1. Set username and password.
2. Join Wi-Fi.
3. Set a static IP.
4. Open Preferences and configure:
   - Hostname
   - SSH (enable)
5. Reboot.

## 2. First-Time SSH Setup

SSH into the Pi and run each block in order.

### Install Git and Docker

```bash
sudo apt update && \
sudo apt install -y \
  git \
  curl \
  network-manager \
  wpasupplicant \
  wireless-tools \
  firmware-linux \
  firmware-misc-nonfree \
  busybox \
  console-setup \
  unattended-upgrades \
  sudo \
  bash-completion \
  argon2 && \
sudo apt upgrade -y && \
curl -fsSL https://get.docker.com | sh && \
sudo usermod -aG docker $USER && \
echo "Docker and Compose installed."
```

### Full System Upgrade

```bash
sudo apt update && \
sudo apt full-upgrade -y && \
echo "Pi updates complete, rebooting." && \
sudo reboot
```

### EEPROM Update

```bash
sudo rpi-eeprom-update -a && \
echo "Pi EEPROM updates complete, rebooting." && \
sudo reboot
```

### Clone the Repos

```bash
sudo mkdir -p /opt/homepi
sudo mkdir -p /opt/homepi/local-data
cd /opt/homepi
sudo git clone https://github.com/squintfox/homepi.git
sudo git clone https://github.com/squintfox/homepi-stacks.git
sudo chown -R homepi:homepi /opt/homepi
echo "Repos cloned."
```

### Optional: Change Password and Set Static IP

```bash
# Change user password
passwd

# Set static IP via NetworkManager TUI
sudo nmtui
sudo systemctl restart NetworkManager
```

### Start HomePi

```bash
./deploy.sh
cp configtool_db.user.slim.yml configtool_db.user.yml

# Make your updates

# You should begin with only critical stacks enabled and all critical stacks added to skip deploy (this allows all env files to be set first)

nano configtool_db.user.yml

# use preferred uid/gid if set in configtool
./local/build_command_local.sh --uid 1000 --gid 1000
./local/run_local_load.sh --initialize
./local/run_local_load.sh 
./local/build_webproxy_local.sh
./local/start_setup_mode.sh
```

### Bootstrap Setup

All critical services should now be running and accessible after cert issuance.  You can set your local PC to use the HomePi IP as its DNS server for configuration, but you still need your home network to forward DNS queries to HomePi.

### Management (Portainer)

(You may need to force a service restart, if it's been more than 5 minutes, portainer has a setup timer)
Log into <https://manage.[YOUR_DOMAIN]> and set an admin password.

- Add Environment -> Docker Swarm
  - Name: `local-swarm`
  - Type: `Agent`
  - URL: `portainer-agent:9001`
- Go to top-right user menu -> My Account
  - Add access token (store this value)

### Secrets (Vaultwarden)

Log into <https://vault.[YOUR_DOMAIN]> and set an admin password.

- Create account using your primary email address
- Choose a strong master password (store this value)

```bash
# Use the access token from Portainer
./update_docker_secret.sh --secret hpi_portainer_token
# Use the master password from Vaultwarden
./update_docker_secret.sh --secret hpi_vault_token
```
---
- Update `configtool_db.user.yml` and remove the skip deploy key.
---
```bash
./local/run_local_load.sh
docker service scale hpi-build_build-command=1
docker service scale hpi-build_build-webproxy=1
```
---
- Let the services complete and let them push to the registry.
---
```bash
docker service scale hpi-build_build-command=0
docker service scale hpi-build_build-webproxy=0
./local/stop_setup_mode.sh
./local/run_local_load.sh --command-deploy-only
```
---
- Stop the setup mode services except hpi-mgmt and redeploy the stacks in portainer.  Then redeploy hpi-mgmt and stop setup mode.

### DNS (Technitium)

Log into <https://dns.[YOUR_DOMAIN]> and change the admin password.

- Default: `admin/admin`
- Apps -> App Store
  - Install `Query Logs (Sqlite)`

## Recommended Stacks

Each stack's README lists its Vaultwarden items. See the
[stack secret prerequisites](../homepi-stacks/README.md#shared-secret-prerequisites)
and the READMEs in [core stacks](./hpi-stacks/) and
[additional stacks](../homepi-stacks/).

### Seed Vaultwarden Secrets

Create these items in Vaultwarden:

- Folder: `homepi`
- Secret: `hpi_beszel_agent`
  - Folder: `homepi`
  - Username: [blank]
  - Password: `12345` (temporary)
---
- Secret: `hpi_speedtest_app_key`
  - Folder: `homepi`
  - Username: [blank]
  - Password: use `echo "$(openssl rand -base64 32)"` on the HomePi CLI to generate
---
- Secret: `hpi_speedtest_db`
  - Folder: `homepi`
  - Username: `speedtest`
  - Password: use the password generator (this is your Postgres password)

---
 - Update `configtool_db.user.yml` and modify hpi_stacks_enabled to your preferred list, or remove the key to accept defaults.
---

### Monitoring (Beszel)

Log into <https://monitoring.[YOUR_DOMAIN]> and set an admin password.

- Create account using your primary email address
- After login, Add System
  - Docker
    - Name: `homepi`
    - Host/IP: `/beszel_socket/beszel.sock`
  - Record the Public Key value
- Update Vaultwarden secret `hpi_beszel_agent` with that Public Key value
- Run hpi-command_load

### Speedtest Tracker

Log into <https://speedtest.[YOUR_DOMAIN]> and set up an admin account.

- Default: `admin@example.com/password`
- Log in -> top-right profile
- Update email and password

### update

Create in Vaultwarden a new secret named `hpi_shepherd_registry`:

- This requires personal Docker Hub credentials. Accounts are free: <https://hub.docker.com>
- Folder: `homepi`
- Username: [Docker Hub username]
- Password: [Docker Hub password]
