variable "location" {
  description = "Azure region for the new isolated MLOps platform."
  type        = string
  default     = "eastus2"
}

variable "resource_group_name" {
  description = "Resource group containing the Terraform-managed platform resources."
  type        = string
}

variable "name_prefix" {
  description = "Lowercase, globally unique prefix used for resource names."
  type        = string
}

variable "vnet_address_space" {
  description = "Address space for the private MLOps VNet."
  type        = list(string)
  default     = ["10.40.0.0/16"]
}

variable "public_subnet_prefix" {
  description = "Databricks public subnet address range. The subnet is private from the internet but is named public for the Databricks API contract."
  type        = string
  default     = "10.40.1.0/24"
}

variable "private_subnet_prefix" {
  description = "Databricks private subnet address range."
  type        = string
  default     = "10.40.2.0/24"
}

variable "private_endpoint_subnet_prefix" {
  description = "Private endpoint subnet address range."
  type        = string
  default     = "10.40.3.0/24"
}

variable "management_subnet_prefix" {
  description = "Private management subnet address range for the jumpbox."
  type        = string
  default     = "10.40.4.0/24"
}

variable "bastion_subnet_prefix" {
  description = "Azure Bastion subnet. Use at least a /26 and keep it dedicated to Bastion."
  type        = string
  default     = "10.40.5.0/26"
}

variable "runner_subnet_prefix" {
  description = "Private subnet for the GitHub Actions runner VM."
  type        = string
  default     = "10.40.6.0/24"
}

variable "operator_source_cidr" {
  description = "Approved VPN or ExpressRoute client CIDR allowed to SSH to the jumpbox. This must not be an internet-wide CIDR."
  type        = string
}

variable "jumpbox_admin_username" {
  description = "Local administrator name for the private Linux jumpbox."
  type        = string
  default     = "mlopsadmin"
}

variable "jumpbox_ssh_public_key" {
  description = "SSH public key installed on the jumpbox."
  type        = string
  sensitive   = true
}

variable "jumpbox_vm_size" {
  description = "Size of the private management VM."
  type        = string
  default     = "Standard_B2s"
}

variable "runner_admin_username" {
  description = "Local administrator name for the private GitHub Actions runner VM."
  type        = string
  default     = "ghrunner"
}

variable "runner_ssh_public_key" {
  description = "SSH public key for break-glass access to the private runner."
  type        = string
  sensitive   = true
}

variable "runner_vm_size" {
  description = "Size of the private GitHub Actions runner VM."
  type        = string
  default     = "Standard_D2s_v5"
}

variable "firewall_fqdn_allowlist" {
  description = "Customer-firewall FQDN allowlist required by the private runner and platform. This is an output contract; firewall enforcement remains with the landing zone."
  type        = list(string)
  default = [
    "github.com",
    "api.github.com",
    "*.actions.githubusercontent.com",
    "raw.githubusercontent.com",
    "management.azure.com",
    "login.microsoftonline.com",
    "registry.terraform.io",
    "releases.hashicorp.com",
    "*.azuredatabricks.net",
    "pypi.org",
    "files.pythonhosted.org"
  ]
}

variable "storage_account_name" {
  description = "Globally unique ADLS Gen2 account name."
  type        = string
}

variable "key_vault_name" {
  description = "Globally unique Key Vault name."
  type        = string
}

variable "databricks_sku" {
  description = "Azure Databricks SKU approved by the customer landing zone."
  type        = string
  default     = "premium"
}

variable "tags" {
  description = "Tags applied to all resources."
  type        = map(string)
  default = {
    workload    = "mlops-framework"
    environment = "dev-staging"
    managed_by  = "terraform"
  }
}