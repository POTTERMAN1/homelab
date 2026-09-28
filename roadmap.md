# Project Homelab: Infrastructure & Automation Roadmap

---

## Phase 1: GitOps Foundation & Workspace Optimization

*(Completed — see CHANGELOG)*

---

## Phase 2: Service Migration, Maintenance & Monitoring

### DNS & Proxy

- [x] Migrate DNS from Cloudflare → deSEC (EU jurisdiction, non-profit)
- [x] Vault deSEC API token, update Caddy role
- [x] Redesign `services.yml` schema — `host:`, `proxy_type:` fields, five proxy patterns
- [ ] Rewrite `Caddyfile.j2` as Jinja2 loop over `app_services` dict

### Service Migration

- [x] Migrate Pi-hole, Arr stack, Jellyfin, Jellyseerr, Paperless-ngx, Forgejo to Ansible roles
- [x] Purge legacy manual Docker Compose stacks from `debian-docker`
- [x] Jinja2 templates for all Docker service `.env` files
- [x] Deploy Pterodactyl/Pelican for centralised game server management
- [x] Dockerise Terraria dedicated server
- [ ] Connect remaining services to Authentik SSO (Forgejo, Jellyfin, etc.)
- [ ] Nextcloud — deploy, provision via Authentik OIDC (`user_oidc` app, auto-provision on first login)
- [ ] Authentik public self-enrollment flow — Identification/Prompt → Email verification stage → Password → User Write, based on `example/flows-enrollment-email-verification.yaml`; scope self-enrolled accounts to a restricted `friends`/`family` group via application policy binding; watch for OIDC-context-loss-on-verification bug (`create_users_as_inactive: false` + `activate_user_on_success: true`, or redirect stage with `keep_context: true`)
- [x] Firefly III SSO fix — switch `AUTHENTICATION_GUARD` from `remote_user_guard` → `web`, verify Abacus PAT auth, then migrate to native OIDC
- [ ] Firefly III decommission — remove Ansible role, drop Caddy block, remove `services.yml` entry (replaced by YNAB)
- [x] FoundryVTT v14 upgrade — audit module/plugin compatibility (Levels module especially), drop new zip into role build context, bump `foundry_version` in `services.yml`
- [ ] Homepage expansion — full stack coverage, service groups driven from `app_services` dict
- [ ] Deploy modded Minecraft server via Pelican

### Personal & Self-Hosted Apps

- [ ] Immich — photo/video library, ML tagging, mobile auto-backup, shared albums (pairs with Nextcloud + friend accounts above)
- [ ] Vaultwarden — password manager, OIDC-capable, ties into Authentik enrollment flow for shared/family use
- [ ] Navidrome — Subsonic-API-compatible music streaming server
- [ ] Dawarich — self-hosted location history (Google Timeline alternative), ingests GPX/phone exports
- [ ] AdventureLog — self-hosted trip planning + adventure/waypoint logging, collaborative itineraries (complements Dawarich: past vs. planned travel)

### Shell Standardisation

- [x] Replace `fish` with `zsh` on all hosts via Ansible `zsh` role
- [x] Replicate CachyOS zsh config — zsh-autosuggestions, zsh-syntax-highlighting, fzf, starship
- [x] Handle Arch vs Debian plugin paths via `ansible_os_family` conditionals
- [x] Full keybind set — HOME/END, word navigation, history search
- [x] Deploy starship `forestzing` palette config across all managed hosts

### Host Maintenance

- [x] Configure `unattended-upgrades` for security patches across all Debian nodes
- [x] NFS permanent ownership fix — `all_squash,anonuid=1000,anongid=1000` in `/etc/exports` on PVE
- [x] `ncdu` added to `common` role baseline utilities
- [x] Check `debian-docker` disk usage (flagged red at 89.3%) — `docker system df` / prune audit before it becomes an outage
- [ ] `debian-docker` memory management — per-container `mem_limit` / `deploy.resources.limits.memory` in compose Jinja2 templates (currently unconstrained); `systemd-oomd` or `earlyoom` as host-level stopgap before limits exist; pairs with cAdvisor once `observability-agent` role deploys and a `HighMemoryUsage` alert rule (see Monitoring)
- [x] Migrate docker role's `apt_repository` → `deb822_repository` (deprecated, removed in ansible-core 2.25)
- [x] Fix `ansible-main` excluded from `common` play — re-ran hardening play scoped via `--limit ansible-main`; joined to ZeroTier (was never added — oversight, not a deliberate boundary) and fixed the LXC's missing `/dev/net/tun` device passthrough (host-level `tun` kernel module + Proxmox `dev0:` passthrough — done as a manual `/etc/pve/lxc/105.conf` edit since Proxmox's RBAC layer rejects `device_passthrough` from any API-token-authenticated caller, even root's own token, so Terraform couldn't apply it directly; tracked as debt below)
- [x] Remove Docker node-exporter container from monitoring compose (conflicts with native binary)
- [ ] Audit all hosts for manually installed packages not in Ansible baseline
- [ ] Ansible `maintenance` role — Docker prune, journal vacuum, apt autoremove
- [ ] Monthly full update cycle — notification, approval gate, PBS snapshot before applying
- [x] Validate `common` role hardening hasn't drifted on long-running hosts
- [ ] Add `iperf3` to `common` role baseline package list
- [ ] CachyOS debloating script
- [ ] `cachy-cleanup.sh` — complete `health_report` function (`systemctl --failed`, kernel reboot detection, pending updates, `.pacnew` files, foreign packages via `pacman -Qm`)
- [ ] ASRock B450 Steel Legend BIOS update — flash P10.60 for stability improvements
- [ ] Zero-downtime upgrade strategy

### LLM Stack (CachyOS Workstation)

- [ ] llama-server native install — system service, version-pinned binary, checksum verified
- [ ] Open WebUI native venv at `/opt/open-webui`
- [ ] Models: `gemma4:e4b` (general), `qwen2.5-coder:14b` (IaC/code), `nomic-embed-text` (embeddings)
- [ ] llm-sync role — rsync from `ansible-main`, systemd oneshot, dedicated SSH keypair
- [ ] llm-backup role — rsync to NAS, systemd oneshot
- [ ] Migrate SearXNG from CachyOS local Docker → `debian-docker`, expose at `search.potterman.party`

---

## Phase 3: Observability, Security & GitOps

### Monitoring Stack

- [x] Prometheus + Grafana + Alertmanager + Blackbox Exporter deployed via Ansible `monitoring` role on `debian-docker`
- [x] node_exporter native binary deployed to all non-workstation hosts via `common` role
- [x] Dynamic Prometheus scrape config from Ansible inventory hostvars
- [x] Alert rules — `AppDown` (2min), `HighErrorRate` (5min >5%)
- [ ] `HighMemoryUsage` alert rule — pairs with cAdvisor via `observability-agent` role, feeds into `debian-docker` memory management work
- [x] Grafana dashboard — Node Exporter Full (ID 1860), App Monitoring folder (RPS, error rate, p95 latency)
- [ ] Remove Docker node-exporter from monitoring compose (conflicts with native binary on `debian-docker`)
- [ ] node_exporter on CachyOS workstation (manual or workstation play)
- [ ] Wire Alertmanager → ntfy once ntfy role is deployed

### Monitoring Stack (K3s — Production Target)

- [ ] K3s Ansible role — install, kubeconfig, Helm, version pin, add to `site.yml`
- [ ] Deploy NFS StorageClass via `nfs-subdir-external-provisioner` for Loki
- [ ] kube-prometheus-stack — Prometheus Operator, Grafana, Alertmanager, node_exporter DaemonSet
- [ ] Grafana with Authentik native OIDC
- [ ] Loki — NFS-backed PVC, 90-day retention
- [ ] OpenTelemetry + Grafana Tempo — distributed tracing
- [ ] DORA metrics dashboard in Grafana
- [ ] SLOs/error budgets per service

### Observability Agents (All Non-K3s Hosts)

- [ ] `observability-agent` Ansible role — node_exporter, cAdvisor, Alloy
- [ ] Alloy River config (`alloy-config.river.j2`) — ship logs to Loki
- [ ] Docker socket integration on `debian-docker` and `ionos_vps` for container metrics
- [ ] OOM-killer event scrape/alert via journald once Alloy ships logs — ties to memory management work

### ntfy — Alerting & Notifications

- [ ] Deploy ntfy on `debian-docker` and `ionos_vps` (independent instances, redundant delivery)
- [ ] Expose via Caddy at `ntfy.potterman.party`
- [ ] Wire Alertmanager → ntfy webhook
- [ ] NVD API CVE script → ntfy (systemd timer, filters by homelab stack)
- [ ] Subscribe phone to both instances on same topic

### Security Scanning & Intelligence

- [x] Add Trivy to `potter-ci-lint` CI image (supply chain compromise in 0.69.4–0.69.6 cleared, safe to add) — installed at 0.74.0, well clear of the compromised range; binary present in the image but **not yet invoked anywhere** — no scan step exists in `_ci_lint.yml`/`_ci_security.yml` yet
- [ ] Wire Trivy into a scan step — decide scope (`trivy fs`/`trivy config` against repo vs. `trivy image` against deployed images — likely want both eventually) and fail policy (advisory vs. blocking) before gating anything on it
- [ ] Trivy scheduled scans via Ansible systemd timer — `trivy fs /` per host, JSON → Loki via Alloy
- [ ] CrowdSec — pair with or replace Fail2Ban on Netcup VPS; shared/crowdsourced threat intel vs. purely local log-pattern matching, given the recent SSH-lockout/firewall recovery there
- [ ] NVD API script — query by CPE strings for stack-relevant CVEs, push to ntfy + FreshRSS
- [ ] GitHub release atom feeds for all key dependencies in FreshRSS
- [ ] Cosign image signing — after Trivy is stable
- [ ] Infracost / Checkov — cost estimation and Terraform security misconfiguration scanning

### Security & IT Dashboard

- [ ] Deploy Glance on `debian-docker` at `glance.potterman.party`
- [ ] GitHub Security Advisory RSS feeds per tracked service
- [ ] CVE feeds via NVD API or OSV.dev
- [ ] IT security news, game industry news & financial news
- [ ] Deploy FreshRSS for feed aggregation

### CI/CD Pipeline Hardening

- [x] Split lint/security into reusable workflows (`_ci_lint.yml`, `_ci_security.yml`) — naming convention: `_`-prefix = reusable, `trigger_`-prefix = entry point
- [x] `fetch-depth` corrected per job — `1` for lint (no history needed), `0` for security (gitleaks needs commit history)
- [x] Direct push to `main` disabled — forces all changes through PR
- [x] Branch protection — required status checks must reference exact per-job check names (`CI / Linting & Security / lint (pull_request)`, not the parent workflow name)
- [x] Concurrency guard on `trigger_lint_security.yml` — stops the `push`+`pull_request` double-trigger on merge from running the same checks twice to completion
- [x] `potter-ci-lint` image build/push pipeline — SHA-pinned via a self-updating `CI_LINT_IMAGE_SHA` repo variable (POST-then-PUT, no manual seeding); BuildKit cache mounts on the apt/pip/npm layers + buildx plugin added to the runner image, so a top-layer edit no longer forces a full cascade rebuild of the wget-fetched security tools below it
- [x] Real ansible-lint/hadolint/yamllint findings fixed along the way (invalid `deb822_repository` params, missing `SHELL pipefail` before a `wget | tar` chain, line-length/EOF issues)
- [x] Forgejo → GitHub mirror workflow (`trigger_mirror.yml`) — GitHub App auth (Contents + Commit statuses, `homelab`-only, no webhook/OAuth), daily self-healing schedule (`--force` removed), commit status reporting; verified end-to-end this session (fixed a 401 from Forgejo's `github.api_url` context leaking into the token-mint call, and a 422 from unreliable local `git rev-parse HEAD` on the runner's reused workspace — now derives the SHA via `git ls-remote` post-push)
- [x] Weekly staging → main promotion reminder (`trigger_pr_reminder.yaml`) — commit-count diff + existing-open-PR guard, no auto-merge (opens a PR for manual review only, branch protection still applies); verified end-to-end this session (missing `jq`/`curl`/`buildx` in the runner image, a wrong image reference, a stale `CI_LINT_IMAGE_SHA`)
- [x] `git-cliff` changelog automation — `main..staging` diff rendered into `changelog.md` on every reminder run; plain commit-range mode (no tag/semver anchoring, since this is a promotion-review diff, not release notes); `filter_unconventional = false` with an `Other` catch-all so non-conventional commits surface for review instead of vanishing; bot-owned section bounded by `<!-- git-cliff:auto:start/end -->` markers so hand-written edits outside them survive regeneration; merge commits kept deliberately (no `skip: true`) for audit trail
- [ ] Node/markdownlint-cli version mismatch in `Dockerfile.ci-lint` — apt `nodejs` resolves to v20, `markdownlint-cli`'s pinned version needs Node ≥22; currently only an `EBADENGINE` warning, not yet a hard failure; fix not applied (pin via NodeSource apt repo, or multi-stage `COPY --from=node:22-slim`)
- [ ] Runner scheduling anomaly — `lint`/`security` jobs on `trigger_lint_security.yml` occasionally stick permanently "pending"; an auto-created `-1` successor always runs and succeeds, so not currently blocking; ruled out webhook duplication, mirrors, git-sync, duplicate workflows, multiple runners — suspected transient runner state, revisit if it recurs on a clean day

### Renovate & Container Lifecycle

- [x] Deploy Renovate on Forgejo — `.renovaterc.json`, custom `fileMatch` for `services.yml`
- [x] Forgejo Action on schedule
- [ ] Automated pipeline: Renovate PR → lint → merge → Ansible redeploy
- [x] Move hardcoded PostgreSQL and Redis versions in `authentik_compose.yaml.j2` to `services.yml`
- [x] Pin all tool versions in `potter-ci-lint` Dockerfile
- [x] `customManager` for `# renovate:` ARG-pin comments in `Dockerfile.ci-lint` (native `dockerfile` manager doesn't support that convention) — `markdownlint-cli` and `git-cliff` both grouped into `CI Lint Tools` so toolchain bumps land in one PR
- [ ] PyPI-datasource `customManager` for Discord bot deps (pycord, aiosqlite, aiohttp) — currently untracked despite a comment claiming otherwise; different regex shape than existing Docker-image managers

### ArgoCD

- [ ] Deploy ArgoCD on K8s via Ansible bootstrap (one-time)
- [ ] Authentik OIDC integration
- [ ] Migrate K3s workloads from Ansible-pushed to Git-pulled reconciliation

---

## Phase 4: Backups, Disaster Recovery & Resilience

### Backups

- [ ] Restic on all hosts via Ansible — encrypted, deduplicated
- [ ] Offsite target: GitLab or VPS
- [ ] pg_dump for Authentik and Firefly — daily, Ansible managed
- [ ] Seafile data backup from `ionos_vps` — currently most exposed
- [ ] Seafile → Garage S3 backend for NAS overflow
- [ ] Hybrid backup: VPS Seafile mirrors to local OMV NAS
- [ ] Rclone for offsite backup staging

### Disaster Recovery

- [ ] Ansible backup of critical PVE/PBS `/etc/` configs to NAS
- [ ] Automate PBS verification
- [ ] Terraform blueprints — finalize to recreate VM shells on fresh hardware
- [ ] Disaster recovery runbook in MkDocs — total-melt scenario
- [ ] Architecture diagram — full request flow, SPOFs, component dependencies (Mermaid)

### Host Rebuilds (Planned Migration Windows)

- [ ] `debian-docker` rebuild from cloud-init template
- [ ] `OMV-NAS` — evaluate replacement (TrueNAS Scale on bare metal preferred) during rebuild window

---

## Phase 5: Terraform & Infrastructure Expansion

### Terraform

- [x] `ansible-main` LXC 105 — module-managed
- [x] `k3s-node1` VM 201 — module-managed
- [x] `pve-wings-vm-01` VM 202 — module-managed
- [ ] `debian-docker` VM 100 — post rebuild
- [ ] `OMV-NAS` VM 101 — post rebuild/replacement
- [ ] Fix `ipv4_address` interpolation bug in both VM and LXC modules
- [ ] Molecule — test Ansible roles in ephemeral Docker containers

### Netcup VPS

- [x] Contract renews 04/07/2026 — evaluate and roll over
- [ ] Stalwart Mail deployment — SPF/DKIM/DMARC, PTR record, replace Cloudflare Email Routing

### Multi-Cloud (Learning)

- [ ] Azure — Free Tier account, Terraform VM, VNet, NSG, ZeroTier mesh join
- [ ] AWS — Free Tier account, Terraform EC2, VPC, S3 remote state with DynamoDB locking
- [ ] Practice secret rotation workflows
- [ ] Evaluate HashiCorp Vault or Mozilla SOPS for dynamic secret injection

---

## Phase 6: Advanced Kubernetes & Platform Engineering

- [ ] Cluster topology decision — CNI choice, node layout
- [ ] kubeadm K8s cluster — parked, scoping only, no design decisions made yet
- [ ] Helm - convert Garage manifests to Helm chart as learning exercise
- [ ] Migrate stateless services to K3s after observability proves cluster stability
- [ ] K8s NetworkPolicies for pod-level isolation
- [ ] Second K3s node for HA and scheduling practice
- [ ] Database replication patterns (PostgreSQL, MariaDB)
- [ ] Review-app / ephemeral PR-preview environment — Jellyfin as pilot service, ZFS-clone + Caddy-admin-API architecture drafted, ~20–27hr estimate, nothing built yet

### CKAD Certification Prep

- [ ] CKAD curriculum pass - Application Design & Build, Application Deployment, Application Observability & Maintenance, Application Environment/Config/Security, Services & Networking
- [ ] Killer.sh practice sessions (2x included w/ exam voucher) - schedule deliberately, not as first exposure to timed format
- [ ] Timed kubectl imperative-command drills - no YAML-editor crutch, matches actual exam environment
- [ ] Use own K3s cluster as practice substrate once Phase 3 lands, rather than kind/minikube

---

## Phase 7: Documentation

- [ ] Onboarding documentation — infrastructure description, Git methodology, network topology
- [ ] Runbooks — proactive troubleshooting decision trees per critical service
- [ ] Capacity planning — resource usage trends and growth projections
- [ ] Evaluate Zensical once stable — migrate from MkDocs if warranted

---

## Backlog — No Timeline

### Enterprise Windows & Hybrid Identity

- [ ] Terraform Windows Server 2022/2025 VM on Proxmox
- [ ] Active Directory Domain Services (`corp.potterman.party`)
- [ ] Azure AD Connect for hybrid identity sync
- [ ] PowerShell endpoint bootstrapping via Winget
- [ ] Microsoft 365 automation via Graph API

### Network Segmentation

- [ ] OPNsense deployment for VLAN segmentation
- [ ] Separate trust zones for DNS, media, application workloads

### High Availability

- [ ] Second `debian-docker` VM for Docker-level HA with Caddy load balancing
- [ ] Database replication patterns

### Enterprise Identity Federation

- [ ] Federate Authentik with Microsoft Entra ID via SAML/OIDC

### Shelved — Revisit Later

- [ ] Caddyfile Jinja2 loop automation — `services.yml` schema groundwork done, automation deferred
- [ ] Zero-downtime upgrade strategy — coordinate with PBS snapshot cycle
