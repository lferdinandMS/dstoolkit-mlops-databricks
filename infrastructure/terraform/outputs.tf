output "vnet_id" {
  description = "Private MLOps VNet ID."
  value       = azurerm_virtual_network.mlops.id
}

output "storage_account_id" {
  description = "Private ADLS Gen2 account used by development and staging."
  value       = azurerm_storage_account.data.id
}

output "key_vault_id" {
  description = "Private Key Vault used by the platform."
  value       = azurerm_key_vault.platform.id
}

output "jumpbox_private_ip" {
  description = "Private IP used to reach the jumpbox over VPN, ExpressRoute, or approved Bastion access."
  value       = azurerm_network_interface.jumpbox.private_ip_address
}

output "github_runner_private_ip" {
  description = "Private IP of the GitHub Actions runner VM. Register it through Bastion using a short-lived runner token."
  value       = azurerm_network_interface.github_runner.private_ip_address
}

output "firewall_fqdn_allowlist" {
  description = "FQDNs the customer firewall must allow for the private runner and platform."
  value       = var.firewall_fqdn_allowlist
}

output "databricks_workspace_urls" {
  description = "Workspace URLs for bundle target configuration."
  value = {
    for environment, workspace in azurerm_databricks_workspace.environment : environment => workspace.workspace_url
  }
}