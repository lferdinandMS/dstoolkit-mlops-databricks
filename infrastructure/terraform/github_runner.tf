resource "azurerm_linux_virtual_machine" "github_runner" {
  name                            = "${var.name_prefix}-github-runner"
  resource_group_name             = azurerm_resource_group.platform.name
  location                        = azurerm_resource_group.platform.location
  size                            = var.runner_vm_size
  admin_username                  = var.runner_admin_username
  disable_password_authentication = true
  network_interface_ids           = [azurerm_network_interface.github_runner.id]

  admin_ssh_key {
    username   = var.runner_admin_username
    public_key = var.runner_ssh_public_key
  }

  identity {
    type = "SystemAssigned"
  }

  os_disk {
    caching              = "ReadWrite"
    storage_account_type = "Standard_LRS"
  }

  source_image_reference {
    publisher = "Canonical"
    offer     = "0001-com-ubuntu-server-jammy"
    sku       = "22_04-lts-gen2"
    version   = "latest"
  }

  custom_data = base64encode(<<-CLOUD_INIT
    #cloud-config
    package_update: true
    packages:
      - ca-certificates
      - curl
      - docker.io
      - git
      - jq
      - unzip
    runcmd:
      - usermod -aG docker ${var.runner_admin_username}
      - curl -sL https://aka.ms/InstallAzureCLIDeb | bash
      - curl -fsSL https://apt.releases.hashicorp.com/gpg | gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
      - echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com jammy main" | tee /etc/apt/sources.list.d/hashicorp.list
      - apt-get update
      - apt-get install -y terraform
  CLOUD_INIT
  )

  boot_diagnostics {
    storage_account_uri = null
  }

  tags = merge(var.tags, { role = "private-github-actions-runner" })
}

resource "azurerm_network_interface" "github_runner" {
  name                = "${var.name_prefix}-github-runner-nic"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name

  ip_configuration {
    name                          = "internal"
    subnet_id                     = azurerm_subnet.runner.id
    private_ip_address_allocation = "Dynamic"
  }

  tags = var.tags
}

resource "azurerm_role_assignment" "github_runner_storage" {
  scope                = azurerm_storage_account.data.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_linux_virtual_machine.github_runner.identity[0].principal_id
}

resource "azurerm_role_assignment" "github_runner_key_vault" {
  scope                = azurerm_key_vault.platform.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_linux_virtual_machine.github_runner.identity[0].principal_id
}

resource "azurerm_role_assignment" "github_runner_resource_reader" {
  scope                = azurerm_resource_group.platform.id
  role_definition_name = "Reader"
  principal_id         = azurerm_linux_virtual_machine.github_runner.identity[0].principal_id
}