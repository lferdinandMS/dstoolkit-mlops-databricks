# Private Databricks MLOps Terraform

This directory is an independent Terraform implementation of a **new isolated** MLOps architecture through **staging**. It does not reuse the existing Databricks workspaces or their VNets, and it does not modify or replace the existing Bicep under `infrastructure/bicep`.

## Scope

The stack provisions:

- A private VNet with dedicated Databricks and private endpoint subnets.
- Development and staging Azure Databricks workspaces with no public IPs.
- Private ADLS Gen2 storage for data, features, and metrics.
- Private Key Vault for platform secrets.
- Private DNS zones and endpoints for Blob, DFS, Key Vault, and Databricks UI/API.
- A private Linux jumpbox with managed identity and Azure CLI for operator access.
- Azure Bastion for browser-based access to private VMs.
- A dedicated private GitHub Actions runner VM in the new VNet.
- Log Analytics and Application Insights for the shared platform.

The repository's Databricks Automation Bundle remains the application deployment layer. Use the `dev` and `staging` bundle targets to deploy the lifecycle stages:

```text
feature_refresh -> train -> register -> deploy -> monitor
```

The production workspace and production promotion are intentionally outside this implementation. The staging workspace is the final environment represented here. The only existing Azure resource intentionally reused is the separately bootstrapped Storage account that hosts Terraform state.

Terraform state uses the existing Azure Storage account through the AzureRM backend with Azure AD and GitHub Actions OIDC. The backend configuration is intentionally partial in [backend.tf](backend.tf); customer-specific names are supplied during `terraform init`.

GitHub Actions is the CI/CD system. The private workflow at `.github/workflows/private-terraform.yml` must run on a customer-hosted runner registered with the labels `self-hosted`, `linux`, and `private`. A public GitHub-hosted runner cannot reach the private endpoints or private Databricks workspaces.

## Customer landing-zone assumptions

This is a deployable reference stack, not a substitute for MCAPS landing-zone approval. Before applying it, confirm:

- The VNet address space does not overlap the hub or connected networks.
- The new VNet address space does not overlap the existing `10.0.0.0/16`, `10.1.0.0/16`, or `10.139.0.0/16` networks in the subscription.
- The customer permits Terraform to create the VNet and delegated Databricks subnets.
- The approved Databricks SKU supports the required private networking mode.
- The approved Databricks SKU supports the `databricks_ui_api` Private Link subresource.
- Private DNS zones are either managed here or replaced with customer-owned zone IDs.
- A private CI/CD runner has network access to Azure Resource Manager, Key Vault, Storage, and both Databricks workspace URLs.
- The private GitHub Actions runner has outbound access to the approved GitHub Actions endpoints, Azure Resource Manager, Microsoft Entra ID, Terraform provider/package sources, and Databricks control-plane endpoints through the customer firewall or proxy.
- Terraform owns the private DNS zones for this new VNet; the landing-zone team owns parent DNS resolution and any cross-VNet DNS delegation.
- The operator has VPN, ExpressRoute, or approved Bastion access to the management subnet; the jumpbox has no public IP.
- The customer firewall permits the required Databricks control-plane and Microsoft Entra traffic.
- The customer firewall allows the FQDN contract exposed by the `firewall_fqdn_allowlist` output. The recommended enforcement point is an MCAPS-managed Azure Firewall or approved egress proxy; this stack does not create a competing firewall.
- Azure Policy allows the selected API versions, SKUs, private endpoints, and managed resource groups.
- The existing state storage account has a private `tfstate` blob container, and the GitHub Actions federated identity has `Storage Blob Data Contributor` on that account.

The jumpbox is an operational access path, not a replacement for CI/CD. Use it for private DNS checks, Azure CLI data-plane troubleshooting, and controlled Databricks CLI administration. Run Terraform and bundle deployments from a private CI/CD runner with workload identity. The `operator_source_cidr` must be the customer VPN/ExpressRoute range and must never be `0.0.0.0/0`.

Azure CLI from a laptop can manage Azure control-plane resources over the public Azure APIs, but it cannot reach private Storage, Key Vault, or Databricks data-plane endpoints without private network connectivity. Use the laptop only to connect to the jumpbox over the approved private access path, then run commands there:

```bash
az login --identity
az account show
nslookup <storage-account>.dfs.core.windows.net
az storage fs list --account-name <storage-account> --auth-mode login
```

For interactive access, use Azure Bastion to connect to the jumpbox or runner private IP. The Bastion public IP is the only operator-facing public endpoint; neither VM has a public IP.

### Register the private GitHub runner

After Terraform creates the runner VM, connect through Bastion and register it in the protected GitHub runner group using a short-lived runner registration token. Use these labels:

```text
self-hosted, linux, private
```

Do not put the registration token, a PAT, or a GitHub App private key in Terraform variables, cloud-init, or source control.

## Usage

```powershell
cd infrastructure/terraform
Copy-Item terraform.tfvars.example terraform.tfvars
terraform init
terraform fmt -check
terraform validate
terraform plan -out tfplan
```

For local initialization, copy [backend.hcl.example](backend.hcl.example) to a local file, replace the placeholders, authenticate with Azure, and initialize with:

```powershell
terraform init -backend-config=backend.hcl
```

The private GitHub Actions workflow supplies the equivalent backend settings through protected environment variables: `TF_STATE_RESOURCE_GROUP_NAME`, `TF_STATE_STORAGE_ACCOUNT_NAME`, `TF_STATE_CONTAINER_NAME`, and `TF_STATE_KEY`.

## Backend bootstrap

The state container must exist before the first backend initialization. Because Terraform cannot create resources before it initializes its backend, bootstrap the container and RBAC outside this stack using an approved platform process:

```powershell
az storage container create `
	--name tfstate `
	--account-name <existing-storage-account> `
	--auth-mode login

az role assignment create `
	--assignee <github-actions-federated-principal-id> `
	--role "Storage Blob Data Contributor" `
	--scope /subscriptions/<subscription-id>/resourceGroups/<resource-group>/providers/Microsoft.Storage/storageAccounts/<existing-storage-account>
```

The state account must be reachable from the private runner through its Blob private endpoint and private DNS. Do not use access keys or SAS tokens. After bootstrap, initialize this directory against the existing account and use the same backend key for all subsequent plans and applies.

Apply only after the private DNS, egress, and policy review is complete:

```powershell
terraform apply tfplan
```

After the workspaces exist, configure `DATABRICKS_HOST` for the relevant workspace and deploy the bundle from the private CI/CD runner:

```powershell
$env:DATABRICKS_HOST = "<development-workspace-url>"
databricks bundle validate -t dev
databricks bundle deploy -t dev

$env:DATABRICKS_HOST = "<staging-workspace-url>"
databricks bundle validate -t staging
databricks bundle deploy -t staging
```

The GitHub Actions workflow uses OIDC federation through `azure/login`; it does not require an Azure client secret. Configure these GitHub environment values and secrets in the protected `private-staging` environment:

- Variables: `AZURE_LOCATION`, `TF_RESOURCE_GROUP_NAME`, `TF_NAME_PREFIX`, `TF_STORAGE_ACCOUNT_NAME`, `TF_KEY_VAULT_NAME`, `OPERATOR_SOURCE_CIDR`, and `STAGING_DATABRICKS_HOST`.
- Secrets: `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `JUMPBOX_SSH_PUBLIC_KEY`, and `RUNNER_SSH_PUBLIC_KEY`.

The workflow validates Terraform on pull requests. A protected manual dispatch is required to apply Terraform and optionally deploy the staging bundle. Terraform state should use an approved remote Azure Storage backend before the first apply; the private runner must be able to resolve and reach that backend through private connectivity.

This Terraform stack does not create production resources, run `terraform apply -auto-approve`, or configure public hosted runners. Those decisions belong to the customer landing zone and release governance.