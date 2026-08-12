# Recommended Infrastructure Setup

This is the approved setup order for the new isolated private MLOps environment.

The target is the currently selected Azure environment:

```text
Subscription: ME-MngEnvMCAP367665-lferdinand-1
Subscription ID: 0a5095ad-a860-4c57-aa7a-53276e51e748
Tenant ID: a4db6b0c-dab0-4e75-bbf7-0c9386ae058e
Region: eastus2
Resource group: rg-mlops-framework-new
```

The environment does not reuse the existing Databricks workspaces or their VNets. It reuses only the existing Databricks-created Storage account as the Terraform state target:

```text
Storage account: stecolabsecdbxv4
Resource group: rg-ecolab-secure-dbx
State container: tfstate
State key: mlops-new.staging.tfstate
```

The existing Bicep under `infrastructure/bicep` is not used by this setup.

## Approved decisions

- Use the currently logged-in `admin@MngEnvMCAP367665.onmicrosoft.com` identity for the initial resource-group and bootstrap operations.
- Create a new isolated resource group named `rg-mlops-framework-new`.
- Create a new private VNet with the Terraform example address space `10.40.0.0/16`, subject to final overlap validation.
- Create new development and staging Azure Databricks workspaces.
- Use Azure Databricks Premium.
- Use the current CPU-ML bundle recommendation: `15.4.x-cpu-ml-scala2.12` with `Standard_D4ds_v5` workers.
- Use Terraform-owned private DNS zones for the new environment, with customer/MCAPS DNS forwarding or delegation outside this stack.
- Use Azure Bastion for operator access.
- Keep the current firewall FQDN allowlist exposed by Terraform. Do not broaden it during setup.
- Provision the private GitHub Actions runner VM in this environment.
- Register the GitHub runner only after the runner host has been created and is reachable through Bastion.
- Keep Azure Machine Learning out of this deployment. Add it later only if the model project requires it.

## Recommended order

### 1. Confirm the local Azure context

Run this from the operator terminal:

```powershell
az account show --query "{subscriptionId:id,subscriptionName:name,tenantId:tenantId,user:user.name}" -o table
```

Expected target:

```text
Subscription: ME-MngEnvMCAP367665-lferdinand-1
Tenant: a4db6b0c-dab0-4e75-bbf7-0c9386ae058e
User: admin@MngEnvMCAP367665.onmicrosoft.com
```

Do not switch to the subscription Owner account for normal setup. Use the current admin identity and escalate only if a specific operation is denied.

### 2. Create the new resource group

The current admin user has sufficient access to create resource groups. Create the new target group:

```powershell
az group create --name rg-mlops-framework-new --location eastus2 --tags workload=mlops-framework environment=dev-staging managed_by=terraform
```

Verify it:

```powershell
az group show --name rg-mlops-framework-new --query "{name:name,location:location,state:properties.provisioningState}" -o table
```

### 3. Inventory what already exists after the resource group is created

After creating `rg-mlops-framework-new`, inventory the new resource group before creating any network or platform dependencies. This is the fastest way to confirm what already exists and to avoid duplicating resources.

List everything currently in the new platform resource group:

```powershell
az resource list --resource-group rg-mlops-framework-new -o table
```

Check whether a VNet already exists and inspect its subnets:

```powershell
az network vnet list --resource-group rg-mlops-framework-new -o table
az network vnet subnet list --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet -o table
```

Check for private endpoints and related network resources:

```powershell
az network private-endpoint list --resource-group rg-mlops-framework-new -o table
az network private-dns zone list --resource-group rg-mlops-framework-new -o table
az network private-dns link vnet list --resource-group rg-mlops-framework-new --zone-name privatelink.blob.core.windows.net -o table
```

Check for Bastion, jumpbox, or runner VM resources already provisioned:

```powershell
az network bastion list --resource-group rg-mlops-framework-new -o table
az vm list --resource-group rg-mlops-framework-new -o table
```

Check whether storage, Key Vault, or Databricks resources already exist in the target group:

```powershell
az storage account list --resource-group rg-mlops-framework-new -o table
az keyvault list --resource-group rg-mlops-framework-new -o table
az databricks workspace list --resource-group rg-mlops-framework-new -o table
```

Check the current private state storage account and its private-link configuration for context:

```powershell
az storage account show --name stecolabsecdbxv4 --resource-group rg-ecolab-secure-dbx --query "{name:name,location:location,publicNetworkAccess:publicNetworkAccess,primaryEndpoints:primaryEndpoints}" -o json
az network private-endpoint list --resource-group rg-mlops-framework-new --query "[?contains(privateLinkServiceConnections[0].privateLinkServiceId, 'storageAccounts/stecolabsecdbxv4')].{name:name,resourceGroup:resourceGroup,privateIp:privateIPConfigurations[0].privateIPAddress}" -o table
```

If any of these resources already exist, do not recreate them unless the configuration is intentionally being replaced.

### 4. Validate names, address ranges, and provider readiness

Required resource providers are already registered, but repeat the check before deployment:

```powershell
az provider list --query "[?namespace=='Microsoft.Network' || namespace=='Microsoft.Compute' || namespace=='Microsoft.Storage' || namespace=='Microsoft.KeyVault' || namespace=='Microsoft.Databricks' || namespace=='Microsoft.Insights' || namespace=='Microsoft.OperationalInsights'].{namespace:namespace,state:registrationState}" -o table
```

Confirm that `10.40.0.0/16` does not overlap any connected customer network. The subscription already contains networks using `10.0.0.0/16`, `10.1.0.0/16`, `10.139.0.0/16`, and `10.224.0.0/12`; the new range must also be checked against hub, on-premises, VPN, and ExpressRoute routes that may not be visible in this subscription.

Check global name availability before applying:

```powershell
az storage account check-name --name mlopsnew01data
az keyvault check-name --name mlopsnew01kv
```

### 5. Pre-provisioning sequence for the private state backend

The correct order is deliberately: private networking first, then state backend, then GitHub OIDC, then Terraform init.

#### 5.1 Create the VNet and private network footprint

Create the network and the subnet that will host the private endpoint:

```powershell
az network vnet create --resource-group rg-mlops-framework-new --name mlopsnew01-vnet --address-prefixes 10.40.0.0/16 --location eastus2
az network vnet subnet create --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --name private-endpoints --address-prefixes 10.40.10.0/24
```

Create the supporting network resources needed for private operator access:

```powershell
az network vnet subnet create --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --name AzureBastionSubnet --address-prefixes 10.40.20.0/26
az network vnet subnet create --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --name runner --address-prefixes 10.40.30.0/24
```

#### 5.2 Create Bastion and the private runner VM

Create the Azure Bastion and the private runner host only after the VNet exists:

```powershell
az network public-ip create --resource-group rg-mlops-framework-new --name bastion-pip --sku Standard --location eastus2
az network bastion create --name mlopsnew01-bastion --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --public-ip-address bastion-pip --location eastus2
```

Create the jumpbox or private runner VM from the approved image and attach it to the `runner` subnet. Use an available East US 2 SKU and do not assign a public IP because the VM is intended to be private and reachable through Azure Bastion only:

```powershell
az vm create --resource-group rg-mlops-framework-new --name mlopsnew01-runner --image Ubuntu2204 --size Standard_D2s_v6 --admin-username azureuser --generate-ssh-keys --vnet-name mlopsnew01-vnet --subnet runner
```

If `Standard_D2s_v6` is unavailable in the subscription or quota context, fall back to `Standard_D2s_v7`:

```powershell
az vm create --resource-group rg-mlops-framework-new --name mlopsnew01-runner --image Ubuntu2204 --size Standard_D2s_v7 --admin-username azureuser --generate-ssh-keys --vnet-name mlopsnew01-vnet --subnet runner
```

Register the runner only after the VM is reachable through Bastion and the private path is validated.

#### 5.3 Create the storage private endpoint and DNS link

Create a private endpoint in the new VNet that targets the existing storage account:

```powershell
$storageId = az storage account show --name stecolabsecdbxv4 --resource-group rg-ecolab-secure-dbx --query id -o tsv
az network private-endpoint create --name mlopsnew01-pe-state-blob --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --subnet private-endpoints --private-connection-resource-id $storageId --group-ids blob --connection-name mlopsnew01-state-blob-conn
```

Link the required private DNS zone to the new VNet so the storage account resolves privately. If the zone or VNet link already exists from a previous bootstrap, skip the create step and reuse the existing objects instead of failing with `PreconditionFailed`:

```powershell
$dnsZoneName = "privatelink.blob.core.windows.net"
$dnsLinkName = "mlopsnew01-blob-dns-link"

$zoneExists = az network private-dns zone show --resource-group rg-mlops-framework-new --name $dnsZoneName --query "name" -o tsv 2>$null
if (-not $zoneExists) {
    az network private-dns zone create --resource-group rg-mlops-framework-new --name $dnsZoneName
}

$linkExists = az network private-dns link vnet show --resource-group rg-mlops-framework-new --zone-name $dnsZoneName --name $dnsLinkName --query "name" -o tsv 2>$null
if (-not $linkExists) {
    az network private-dns link vnet create --resource-group rg-mlops-framework-new --zone-name $dnsZoneName --name $dnsLinkName --virtual-network mlopsnew01-vnet --registration-enabled false
} else {
    Write-Host "Private DNS zone and VNet link already exist; reusing the existing resources."
}
```

#### 5.4 Validate the private path before the Terraform backend exists

From the Bastion-connected jumpbox or runner VM, open an SSH shell and validate that the current shared Terraform state storage account resolves and is reachable over the private path:

```bash
storage_account="dstkmlopstfstate20260811"
storage_fqdn="${storage_account}.blob.core.windows.net"

nslookup "$storage_fqdn"
az storage container list --account-name "$storage_account" --auth-mode login --query "[].name" -o table
```

If the private network cannot reach the storage endpoint, do not use a local ad hoc workaround. The private path must be validated from the private network path instead.

#### 5.5 Create the `tfstate` container

Once the private path is working, create the remote container that will host the Terraform state:

```bash
az storage container create --name tfstate --account-name "$storage_account" --auth-mode login
```

This must use Azure AD / Entra authentication. Do not use storage keys or SAS tokens.

#### 5.6 Create the GitHub Entra app, add the federated credential, and grant storage access

From the private runner or an operator shell that can access Azure, create the GitHub Entra application registration and the OIDC federated credential that GitHub Actions will use:

```bash
app_name="github-actions-mlops-tfstate"
repo_subject="repo:<OWNER>/<REPO>:ref:refs/heads/main"

app_id=$(az ad app create --display-name "$app_name" --query appId -o tsv)
app_object_id=$(az ad app show --id "$app_id" --query id -o tsv)

az ad app federated-credential create \
  --id "$app_object_id" \
  --parameters '{
    "name": "github-main",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "'"$repo_subject"'",
    "description": "GitHub Actions OIDC for Terraform backend bootstrap",
    "audiences": ["api://AzureADTokenExchange"]
  }'
```

Replace `<OWNER>/<REPO>` with the actual GitHub repository path that will use this workload identity, and ensure the branch matches the branch used by the workflow.

After the app registration and federation are created, grant the service principal the role it needs to read and write the Terraform state container:

```bash
principal_id=$(az ad sp show --id "$app_id" --query id -o tsv)
az role assignment create \
  --assignee-object-id "$principal_id" \
  --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" \
  --scope "/subscriptions/0a5095ad-a860-4c57-aa7a-53276e51e748/resourceGroups/rg-tfstate/providers/Microsoft.Storage/storageAccounts/dstkmlopstfstate20260811"
```

This is when the GitHub OIDC identity becomes relevant to the bootstrap flow. It does not precede the private VNet/storage connectivity check.

#### 5.7 Confirm the backend configuration and initialize Terraform

The backend settings for this environment should be:

```hcl
resource_group_name  = "rg-tfstate"
storage_account_name = "dstkmlopstfstate20260811"
container_name       = "tfstate"
key                  = "mlops-new.staging.tfstate"
subscription_id      = "0a5095ad-a860-4c57-aa7a-53276e51e748"
tenant_id            = "a4db6b0c-dab0-4e75-bbf7-0c9386ae058e"

use_azuread_auth = true
use_oidc         = true
```

Initialize Terraform only after the storage account is reachable and authorized:

```powershell
terraform -chdir=infrastructure/terraform init -backend-config=backend.hcl
```

### 6. Bootstrap the existing Terraform state account

The existing account `stecolabsecdbxv4` is private and has public network access disabled. It already has a Blob private endpoint in the existing Databricks VNet. The new VNet must receive its own private path to the same account before the Terraform backend can initialize.

Because Terraform cannot initialize a backend it cannot reach, perform this as a one-time bootstrap outside the main Terraform stack.

#### 4.1 Create the new VNet and private-endpoint subnet

Use the approved network range and a private operator host, the Bastion-connected jumpbox, or the private GitHub runner to create the new platform VNet and the subnet that will host the private endpoint:

```powershell
az network vnet create --resource-group rg-mlops-framework-new --name mlopsnew01-vnet --address-prefixes 10.40.0.0/16 --location eastus2
az network vnet subnet create --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --name private-endpoints --address-prefixes 10.40.10.0/24
```

This is only the bootstrap VNet footprint. The full platform resources are created later by Terraform.

#### 4.2 Create a second Blob private endpoint for the state account

Create a private endpoint in the new VNet that points at the existing storage account. Use the same storage account resource ID and the `blob` subresource:

```powershell
$storageId = az storage account show --name stecolabsecdbxv4 --resource-group rg-ecolab-secure-dbx --query id -o tsv
az network private-endpoint create --name mlopsnew01-pe-state-blob --resource-group rg-mlops-framework-new --vnet-name mlopsnew01-vnet --subnet private-endpoints --private-connection-resource-id $storageId --group-ids blob --connection-name mlopsnew01-state-blob-conn
```

This creates a second path to the same storage account without modifying the existing Databricks environment.

#### 4.3 Link the storage private DNS zone to the new VNet

The private resolvers must be reachable from the new platform network:

```powershell
az network private-dns zone create --resource-group rg-mlops-framework-new --name privatelink.blob.core.windows.net
az network private-dns link vnet create --resource-group rg-mlops-framework-new --zone-name privatelink.blob.core.windows.net --name mlopsnew01-blob-dns-link --virtual-network mlopsnew01-vnet --registration-enabled false
```

If the customer team already owns the required DNS zone and private link, use that approved zone instead of creating a new one. The key requirement is that the new VNet resolves the state account through the same private endpoint path.

#### 4.4 Validate private networking and name resolution

From the Bastion-connected jumpbox or the private runner, open an SSH shell and validate that the state account resolves and is reachable through the private endpoint:

```bash
storage_account="dstkmlopstfstate20260811"
storage_fqdn="${storage_account}.blob.core.windows.net"

nslookup "$storage_fqdn"
az storage container list --account-name "$storage_account" --auth-mode login --query "[].name" -o table
```

If the laptop cannot reach the storage network rules, do not use local ad hoc access. Run the validation from a private network path such as Bastion, the jumpbox, or the GitHub runner VM.

#### 4.5 Create the remote `tfstate` container

Once the private path is live, create the container that will hold the Terraform state:

```bash
az storage container create --name tfstate --account-name "$storage_account" --auth-mode login
```

This must use Azure AD / Entra authentication. Do not use storage keys or SAS tokens.

#### 4.6 Grant the GitHub Actions workload identity access

Assign the GitHub Actions OIDC identity the minimum storage role it needs to read and write state:

```powershell
$principalId = az ad app show --id <azure-client-id> --query id -o tsv
az role assignment create --assignee-object-id $principalId --assignee-principal-type ServicePrincipal --role "Storage Blob Data Contributor" --scope "/subscriptions/0a5095ad-a860-4c57-aa7a-53276e51e748/resourceGroups/rg-ecolab-secure-dbx/providers/Microsoft.Storage/storageAccounts/stecolabsecdbxv4"
```

If the OIDC identity is already created in Entra ID, use the service principal object ID for that app registration instead of the app ID.

#### 4.7 Confirm the backend configuration

The backend settings for this environment should be:

```hcl
resource_group_name  = "rg-ecolab-secure-dbx"
storage_account_name = "stecolabsecdbxv4"
container_name       = "tfstate"
key                  = "mlops-new.staging.tfstate"
subscription_id      = "0a5095ad-a860-4c57-aa7a-53276e51e748"
tenant_id            = "a4db6b0c-dab0-4e75-bbf7-0c9386ae058e"

use_azuread_auth = true
use_oidc         = true
```

Do not use storage keys or SAS tokens. After the `tfstate` container exists and the OIDC identity has `Storage Blob Data Contributor`, the Terraform backend can initialize from a private network location and use the same state key for all subsequent plans and applies.

### 5. Configure GitHub Actions OIDC

Create or confirm the GitHub Actions Entra application and federated credential. Restrict the credential to this repository and the protected deployment environment or approved branch.

Required protected environment values in `private-staging`:

```text
Secrets:
- AZURE_CLIENT_ID
- AZURE_TENANT_ID
- AZURE_SUBSCRIPTION_ID
- JUMPBOX_SSH_PUBLIC_KEY
- RUNNER_SSH_PUBLIC_KEY

Variables:
- AZURE_LOCATION=eastus2
- TF_RESOURCE_GROUP_NAME=rg-mlops-framework-new
- TF_NAME_PREFIX=mlopsnew01
- TF_STORAGE_ACCOUNT_NAME=mlopsnew01data
- TF_KEY_VAULT_NAME=mlopsnew01kv
- OPERATOR_SOURCE_CIDR=<approved-private-operator-cidr>
- STAGING_DATABRICKS_HOST=<created-after-apply>
- TF_STATE_RESOURCE_GROUP_NAME=rg-ecolab-secure-dbx
- TF_STATE_STORAGE_ACCOUNT_NAME=stecolabsecdbxv4
- TF_STATE_CONTAINER_NAME=tfstate
- TF_STATE_KEY=mlops-new.staging.tfstate
```

Grant the OIDC identity:

- `Contributor` on `rg-mlops-framework-new`, or an approved equivalent.
- `Storage Blob Data Contributor` on `stecolabsecdbxv4`.
- Any approved permissions required for Databricks workspace deployment.
- Any approved permissions required for managed-identity role assignments.

The workflow uses OIDC and does not require an Azure client secret.

### 6. Apply the new Terraform platform

Prepare the variables:

```powershell
Copy-Item infrastructure/terraform/terraform.tfvars.example infrastructure/terraform/terraform.tfvars
```

Replace the example SSH keys, names, and operator CIDR. Never use `0.0.0.0/0` for `operator_source_cidr`.

Initialize Terraform against the private state account from the private runner or a private operator host:

```powershell
terraform -chdir=infrastructure/terraform init -backend-config=backend.hcl
```

Validate and review the plan:

```powershell
terraform -chdir=infrastructure/terraform fmt -check -recursive
terraform -chdir=infrastructure/terraform validate
terraform -chdir=infrastructure/terraform plan -out=tfplan
```

Apply only the reviewed plan:

```powershell
terraform -chdir=infrastructure/terraform apply tfplan
```

The apply creates:

- New VNet and private subnets.
- Databricks delegated public/private subnets.
- Private endpoint subnet.
- Management subnet.
- `AzureBastionSubnet`.
- Private GitHub runner subnet.
- Azure Bastion.
- Private jumpbox.
- Private GitHub Actions runner VM.
- New ADLS Gen2 application storage.
- New Key Vault.
- New development and staging Databricks workspaces.
- Private endpoints and private DNS zones.
- Managed identity role assignments.
- Log Analytics and Application Insights.

### 7. Configure the approved firewall egress

Keep the current Terraform allowlist. Do not expand it during this setup.

Retrieve it after apply:

```powershell
terraform -chdir=infrastructure/terraform output firewall_fqdn_allowlist
```

The customer firewall or approved egress proxy must allow the listed GitHub Actions, Azure, Databricks, Terraform, and package endpoints. The Terraform stack does not create a firewall.

### 8. Connect through Azure Bastion

Retrieve private addresses:

```powershell
terraform -chdir=infrastructure/terraform output jumpbox_private_ip
terraform -chdir=infrastructure/terraform output github_runner_private_ip
```

Use Azure Bastion to connect to the jumpbox and runner. Neither VM has a public IP. Bastion's Standard public IP is the only operator-facing public endpoint in this design.

From the jumpbox, verify private DNS and Azure identity:

```bash
az login --identity
az account show
nslookup <new-storage-account>.dfs.core.windows.net
nslookup <new-key-vault>.vault.azure.net
nslookup <new-databricks-workspace>.azuredatabricks.net
```

### 9. Register the GitHub Actions runner

Do this only after the runner VM exists and is reachable through Bastion.

1. Open the repository's GitHub Actions runner settings.
2. Generate a short-lived runner registration token.
3. Connect to the runner VM through Bastion.
4. Install the GitHub Actions runner software.
5. Register the runner in the protected runner group.
6. Apply these labels:

```text
self-hosted, linux, private
```

7. Configure the runner service.
8. Confirm that the runner reports `Idle` and `Online` in GitHub.

Do not store the registration token in Terraform, cloud-init, GitHub variables, or source control.

### 10. Deploy the Databricks Bundle to development

Set the new development workspace host on the private runner:

```bash
export DATABRICKS_HOST="<new-development-workspace-url>"
databricks bundle validate -t dev
databricks bundle deploy -t dev
databricks bundle run -t dev framework_lifecycle
```

Verify the lifecycle order:

```text
feature_refresh -> train -> register -> deploy -> monitor
```

### 11. Promote to staging

After development approval:

```bash
export DATABRICKS_HOST="<new-staging-workspace-url>"
databricks bundle validate -t staging
databricks bundle deploy -t staging
databricks bundle run -t staging framework_lifecycle
```

Use the protected `private-staging` GitHub environment for the promotion gate.

### 12. Add AML only if required later

Do not provision Azure Machine Learning as part of this setup. If a future model project requires AML, add it as a separate design and Terraform workstream with its own:

- Workspace and managed identity.
- Private endpoints.
- Private DNS zones.
- Storage and Key Vault access.
- Network and egress review.
- RBAC matrix.

## Completion criteria

The environment is ready for handoff when:

- `rg-mlops-framework-new` exists in `eastus2`.
- Terraform state is stored in `stecolabsecdbxv4/tfstate` using Azure AD/OIDC.
- The new VNet has a private path to the state account.
- Bastion access to the jumpbox and runner works.
- The private runner is online with `self-hosted`, `linux`, and `private` labels.
- Private DNS resolves the new Storage, Key Vault, and Databricks endpoints.
- The current firewall allowlist is enforced.
- Development bundle validation, deployment, and lifecycle execution succeed.
- Staging bundle deployment succeeds after approval.
- No existing Databricks workspace or existing Databricks VNet was modified or reused.
