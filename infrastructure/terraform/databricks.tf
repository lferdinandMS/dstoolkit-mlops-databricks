resource "azurerm_databricks_workspace" "environment" {
  for_each = {
    dev     = "Development"
    staging = "Staging"
  }

  name                = "${var.name_prefix}-dbw-${each.key}"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  sku                 = var.databricks_sku

  managed_resource_group_name           = "${var.name_prefix}-dbw-managed-${each.key}"
  public_network_access_enabled         = false
  network_security_group_rules_required = "NoAzureDatabricksRules"

  custom_parameters {
    virtual_network_id                                   = azurerm_virtual_network.mlops.id
    public_subnet_name                                   = azurerm_subnet.databricks_public.name
    private_subnet_name                                  = azurerm_subnet.databricks_private.name
    public_subnet_network_security_group_association_id  = azurerm_subnet_network_security_group_association.databricks_public.id
    private_subnet_network_security_group_association_id = azurerm_subnet_network_security_group_association.databricks_private.id
    no_public_ip                                         = true
  }

  tags = merge(var.tags, { environment = each.value })
}