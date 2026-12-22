# can't easily use Alpine with Bitwarden cli, so use Debian-based instead
FROM astral/uv:python3.15-trixie-slim

ARG HPI_APP_UID=1000
ARG HPI_APP_GID=1000
# TODO: updatable
# https://github.com/opentofu/opentofu/releases
ARG OPENTOFU_VERSION=1.13.12
# TODO: updatable
# https://github.com/gruntwork-io/terragrunt/releases
ARG TERRAGRUNT_VERSION=1.2.4
# TODO: updatable
# https://github.com/bitwarden/clients/releases (specifically CLI)
ARG BW_VERSION=2026.11.2
# TODO: updatable, didn't wind up using
# https://github.com/portainer/portainerctl/releases
# ARG PORTAINERCTL_VERSION=1.0.0

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        curl \
        ca-certificates \
        git \
        nano \
        postgresql-client \
        unzip \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /home/app/.cache/uv \
    && chown -R ${HPI_APP_UID}:${HPI_APP_GID} /home/app

# install OpenTofu
RUN ARCH=$(uname -m | sed 's/x86_64/amd64/;s/aarch64/arm64/') \
    && curl -fsSL "https://github.com/opentofu/opentofu/releases/download/v${OPENTOFU_VERSION}/tofu_${OPENTOFU_VERSION}_linux_${ARCH}.tar.gz" \
        | tar -xz -C /usr/local/bin tofu

# install Terragrunt
RUN case "$(uname -m)" in \
        x86_64) ARCH=amd64 ;; \
        aarch64) ARCH=arm64 ;; \
        *) echo "Unsupported Terragrunt architecture" >&2; exit 1 ;; \
    esac \
    && cd /tmp \
    && curl -fsSL "https://github.com/gruntwork-io/terragrunt/releases/download/v${TERRAGRUNT_VERSION}/terragrunt_linux_${ARCH}" \
        -o "terragrunt_linux_${ARCH}" \
    && curl -fsSL "https://github.com/gruntwork-io/terragrunt/releases/download/v${TERRAGRUNT_VERSION}/SHA256SUMS" \
        -o terragrunt-SHA256SUMS \
    && grep "  terragrunt_linux_${ARCH}$" terragrunt-SHA256SUMS > terragrunt-checksum \
    && sha256sum -c terragrunt-checksum \
    && install -m 0755 "terragrunt_linux_${ARCH}" /usr/local/bin/terragrunt \
    && rm "terragrunt_linux_${ARCH}" terragrunt-SHA256SUMS terragrunt-checksum

# install bitwarden cli
RUN if [ "$(uname -m)" = "aarch64" ]; then \
        BW_FILE="bw-bit-linux-arm64-${BW_VERSION}.zip"; \
    else \
        BW_FILE="bw-bit-linux-${BW_VERSION}.zip"; \
    fi \
    && curl -fsSL --retry 5 --retry-delay 5 "https://github.com/bitwarden/clients/releases/download/cli-v${BW_VERSION}/${BW_FILE}" \
        -o /tmp/bw.zip \
    && unzip /tmp/bw.zip -d /usr/local/bin \
    && chmod +x /usr/local/bin/bw \
    && rm /tmp/bw.zip

ENV HOME=/home/app
ENV UV_CACHE_DIR=/home/app/.cache/uv
ENV VIRTUAL_ENV=/home/app/.venv
ENV UV_PROJECT_ENVIRONMENT=/home/app/.venv

USER ${HPI_APP_UID}:${HPI_APP_GID}

RUN uv venv "${UV_PROJECT_ENVIRONMENT}"

WORKDIR /homepi

# stay running
CMD ["tail", "-f", "/dev/null"]
