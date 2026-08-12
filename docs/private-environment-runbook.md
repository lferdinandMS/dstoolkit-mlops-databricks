# Private MLOps Environment Runbook

This runbook describes the order for setting up the private Azure Databricks MLOps environment through staging.

The execution path is:

```text
MCAPS landing zone
  -> state backend and private DNS
  -> private GitHub Actions runner
  -> Terraform network and platform
  -> jumpbox verification
  -> Databricks Bundle deployment to dev
  -> promotion and deployment to staging
```

The Terraform implementation is under `infrastructure/terraform`. It provisions a new isolated platform and does not reuse the existing Databricks workspaces or their VNets. The existing Bicep under `infrastructure/bicep` is not part of this runbook and must remain unchanged.

## 1. Confirm the target topology

Before provisioning, obtain written approval for:

- Azure subscription and tenant.
- Azure region.
- Resource group ownership model.
- Hub/spoke or vWAN connectivity.
- VNet address space and non-overlapping subnet ranges.
- Approved Azure Databricks SKU and runtime.
- Private DNS ownership model.
- Firewall and outbound FQDN policy.
- Whether Azure Bastion, VPN, or ExpressRoute is the operator access path.
- Whether this stack is permitted to create Azure Bastion and the private GitHub Actions runner VM.
- Whether Azure Machine Learning remains optional or must be added later.

The reference Terraform defaults are examples only. Replace them with MCAPS-approved values before deployment.

## 2. Prepare the customer landing zone

The customer platform team should provide or approve:

- A VNet or spoke VNet.
- Databricks public and private delegated subnets.
- A private endpoint subnet.
- A management subnet for the jumpbox.
- A dedicated `AzureBastionSubnet` of at least `/26`.
- A dedicated private subnet for the GitHub Actions runner.
- Route tables and network security groups.
- Private DNS zones and VNet links.
- Azure Firewall or another approved egress path.
- VPN, ExpressRoute, or Bastion connectivity for operators.

The current Terraform reference stack creates these resources in its own resource group. Do not point it at the existing `ecolab` Databricks workspaces or VNets. If MCAPS requires a customer-provided hub connection, integrate that connection without reusing the existing Databricks workspaces.

## 3. Establish the state backend first

Terraform cannot initialize a backend that it has not reached yet. The state storage account and its private connectivity must therefore exist before the first Terraform initialization.

Use the approved existing Storage account and create a private Blob container:

```powershell
az login --tenant <tenant-id>
az account set --subscription <subscription-id>
az storage container create `
  --name tfstate `
  --account-name <existing-storage-account> `
  --auth-mode login
```

The state account must have:

- Hierarchical namespace or standard Blob support approved by the platform team.
- Public network access disabled or restricted according to policy.
- A Blob private endpoint.
- Private DNS for `privatelink.blob.core.windows.net`.
- A VNet link reachable by the private GitHub Actions runner.
- Soft delete and versioning enabled according to the customer policy.

Do not use storage access keys or SAS tokens.

## 4. Create the GitHub Actions OIDC identity

Create or obtain a Microsoft Entra application or workload identity used by GitHub Actions. Configure a federated credential restricted to the repository and approved branch or environment.

The identity needs:

- `Reader` on the target subscription or approved resource group.
- `Contributor` on the Terraform-managed resource group, or a customer-approved least-privilege equivalent.
- `Storage Blob Data Contributor` on the state storage account.
- Any explicitly approved Databricks workspace deployment permissions.

Configure these protected GitHub environment secrets in `private-staging`:

```text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID
JUMPBOX_SSH_PUBLIC_KEY
```

Do not store a client secret for this workflow.

## 5. Provision the private GitHub Actions runner

This environment provisions a dedicated private GitHub Actions runner VM. Register it in the protected GitHub runner group with these labels:

```text
self-hosted
linux
private
```

The runner needs private network access to:

- The state Storage Blob private endpoint.
- Azure Resource Manager.
- Microsoft Entra ID.
- Key Vault and ADLS private endpoints.
- Development and staging Databricks workspace endpoints.
- Private DNS.
- GitHub Actions service endpoints through approved outbound firewall rules.

The runner has no public IP and is reached through Azure Bastion for maintenance. It uses a system-assigned managed identity and should be patched and monitored by the customer platform team. After Terraform creates it, register it with a short-lived GitHub runner token. Do not store that token in Terraform state, cloud-init, GitHub variables, or source control.

## 6. Configure Terraform variables

Copy the example variables and replace all placeholders:

```powershell
Copy-Item infrastructure/terraform/terraform.tfvars.example infrastructure/terraform/terraform.tfvars
```

At minimum, set:

```hcl
location                     = "<approved-region>"
resource_group_name          = "<terraform-resource-group>"
name_prefix                  = "<globally-unique-prefix>"
storage_account_name         = "<application-data-storage-account>"
key_vault_name               = "<globally-unique-key-vault-name>"
operator_source_cidr         = "<vpn-or-expressroute-cidr>"
jumpbox_ssh_public_key       = "<operator-ssh-public-key>"
runner_ssh_public_key        = "<runner-break-glass-ssh-public-key>"
```

Never use `0.0.0.0/0` for `operator_source_cidr`.

The application data account represented by `azurerm_storage_account.data` is new. The only existing resource intentionally reused is the separately bootstrapped Storage account that hosts Terraform state.

## 7. Configure the remote backend

Copy the backend template:

```powershell
Copy-Item infrastructure/terraform/backend.hcl.example infrastructure/terraform/backend.hcl
```

Set the existing state account, resource group, subscription, tenant, container, and state key in `backend.hcl`.

Initialize from a network location that can resolve the Blob private endpoint. For local operator initialization, this means using the VPN, ExpressRoute, or an approved Bastion-connected host. For CI/CD, use the private GitHub Actions runner.

```powershell
terraform -chdir=infrastructure/terraform init `
  -backend-config=backend.hcl
```

If this is a migration from local state, inspect the migration prompt carefully and approve it only after confirming the destination storage account and state key.

## 8. Validate and plan without applying

Run the checks from the private runner or a private operator session:

```powershell
terraform -chdir=infrastructure/terraform fmt -check -recursive
terraform -chdir=infrastructure/terraform validate
terraform -chdir=infrastructure/terraform plan -out=tfplan
```

Review the plan for:

- Correct subscription and resource group.
- Correct address ranges.
- No unexpected public IP resources.
- Public network access disabled for Storage, Key Vault, and Databricks.
- Private endpoints and DNS links present.
- Only the expected two Databricks workspaces: development and staging.
- Jumpbox identity permissions limited to the approved roles.
- No replacement of existing customer-managed resources.

Obtain the required approval before applying.

## 9. Apply the private platform

Apply the reviewed plan from the protected GitHub Actions workflow or the approved private runner:

```powershell
terraform -chdir=infrastructure/terraform apply tfplan
```

The stack creates:

- Private VNet and subnets.
- Development and staging Databricks workspaces.
- Private ADLS Gen2 storage and feature-data filesystem.
- Private Key Vault.
- Private endpoints and private DNS links.
- Log Analytics and Application Insights.
- Private jumpbox.
- Managed identity role assignments.

The Terraform state backend is not created by this apply. It was bootstrapped in step 3.

## 10. Verify private connectivity through Azure Bastion

Retrieve the jumpbox private address:

```powershell
terraform -chdir=infrastructure/terraform output jumpbox_private_ip
```

Use Azure Bastion to connect to the jumpbox private IP through the new VNet's `AzureBastionSubnet`:

```powershell
ssh <jumpbox-admin>@<jumpbox-private-ip>
```

From the jumpbox, verify identity and private DNS:

```bash
az login --identity
az account show
nslookup <storage-account>.dfs.core.windows.net
nslookup <storage-account>.blob.core.windows.net
nslookup <key-vault>.vault.azure.net
```

Verify Storage data-plane access:

```bash
az storage fs list \
  --account-name <storage-account> \
  --auth-mode login
```

Verify that the resolved addresses are private addresses and that public endpoint access is not being used.

Use the same Bastion path to connect to the private GitHub runner for one-time registration and maintenance. The runner must be registered with the `self-hosted`, `linux`, and `private` labels before the private GitHub workflow can execute.

## 11. Verify the Databricks workspaces

From the private runner, confirm that the workspace hostnames resolve and are reachable through the approved private path.

Set the development workspace host:

```bash
export DATABRICKS_HOST="<development-workspace-url>"
databricks current-user me
```

Set the staging workspace host:

```bash
export DATABRICKS_HOST="<staging-workspace-url>"
databricks current-user me
```

If the Databricks CLI requires a specific Entra or workload identity configuration, use the customer-approved authentication method. Do not create a personal access token as a workaround unless explicitly approved.

## 12. Deploy the Automation Bundle to development

Run the bundle from the private GitHub Actions runner:

```bash
export DATABRICKS_HOST="<development-workspace-url>"
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run -t dev framework_lifecycle
```

Verify the lifecycle order:

```text
feature_refresh -> train -> register -> deploy -> monitor
```

Confirm that the framework can access private Storage and Key Vault from the Databricks runtime.

## 13. Promote to staging

After development validation and approval, deploy the same bundle to staging:

```bash
export DATABRICKS_HOST="<staging-workspace-url>"
databricks bundle validate -t staging
databricks bundle deploy -t staging
databricks bundle run -t staging framework_lifecycle
```

Use the protected `private-staging` GitHub environment for the approval gate. Confirm that staging is using its own workspace and environment configuration while consuming the approved shared platform services.

## 14. Operational handoff

Record the following in the customer operations repository:

- Subscription, resource group, and region.
- VNet, subnet, route table, and NSG IDs.
- Private endpoint and private DNS zone IDs.
- State storage account, container, and state key.
- GitHub OIDC application and federated credential details.
- Private runner group, labels, patching owner, and firewall dependencies.
- Jumpbox private IP and access procedure.
- Databricks workspace URLs and authentication method.
- Terraform and provider versions.
- Bundle deployment and rollback procedure.
- Monitoring, alerting, and incident contacts.

## Recovery and rollback

For infrastructure changes, use the previously approved Terraform plan or restore the prior Git commit and run a new plan. Do not delete the state container or state blob during recovery.

For bundle changes, redeploy the last approved bundle commit to the affected target. Databricks job and model rollback procedures remain customer-model-specific and must be documented by the model project.

If the private runner cannot reach the state backend, do not temporarily enable public Storage access. Restore the private DNS, route, firewall, or runner connectivity instead.

## Completion criteria

The environment is ready for handoff when:

- Terraform state is stored in the existing private Storage account.
- GitHub Actions uses OIDC and a private runner.
- No required resource has an unintended public endpoint.
- Operators can reach the jumpbox through the approved private path.
- Private DNS resolves Storage, Key Vault, and Databricks endpoints.
- Development bundle validation, deployment, and lifecycle execution succeed.
- Staging bundle deployment succeeds after approval.
- The customer operations team has the access, identity, and recovery documentation.
