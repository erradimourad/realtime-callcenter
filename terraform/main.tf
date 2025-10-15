# Terraform configuration for Azure Realtime Call Center Solution
# This template deploys all necessary Azure resources for the voice-enabled AI call center

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.80"
    }
    azapi = {
      source  = "azure/azapi"
      version = "~> 1.10"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.5"
    }
  }
}

provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
    key_vault {
      purge_soft_delete_on_destroy = true
    }
  }
}

provider "azapi" {
}

# Generate unique resource token
resource "random_string" "resource_token" {
  length  = 13
  special = false
  upper   = false
  numeric = true
}

# Local variables
locals {
  resource_token = lower(random_string.resource_token.result)
  tags = {
    "azd-env-name" = var.environment_name
    app            = "audio-agents"
    tracing        = "yes"
  }

  # Resource naming with abbreviations
  resource_group_name             = var.resource_group_name != "" ? var.resource_group_name : "rg-${var.environment_name}"
  container_registry_name         = var.container_registry_name != "" ? var.container_registry_name : "cr${local.resource_token}"
  container_apps_environment_name = var.container_apps_environment_name != "" ? var.container_apps_environment_name : "cae-${local.resource_token}"
  openai_name                     = var.openai_name != "" ? var.openai_name : "oai-${local.resource_token}"
  search_service_name             = var.search_service_name != "" ? var.search_service_name : "srch-${local.resource_token}"
  storage_account_name            = var.storage_account_name != "" ? var.storage_account_name : "st${local.resource_token}"
  log_analytics_name              = var.log_analytics_name != "" ? var.log_analytics_name : "log-${local.resource_token}"
  app_insights_name               = var.application_insights_name != "" ? var.application_insights_name : "appi-${local.resource_token}"
  communication_service_name      = var.acs_service_name != "" ? var.acs_service_name : "acs-${local.resource_token}"
  cosmos_db_account_name          = var.cosmos_db_account_name != "" ? var.cosmos_db_account_name : "cosmos-${local.resource_token}"
  user_assigned_identity_name     = "id-api-agents"
}

# Try to get existing resource group
data "azurerm_resource_group" "existing" {
  count = var.use_existing_resource_group ? 1 : 0
  name  = local.resource_group_name
}

# Create new resource group only if it doesn't exist
resource "azurerm_resource_group" "main" {
  count    = var.use_existing_resource_group ? 0 : 1
  name     = local.resource_group_name
  location = var.location
  tags     = local.tags

  lifecycle {
    ignore_changes = [tags]
  }
}

# Local variable to reference the resource group (existing or new)
locals {
  resource_group             = var.use_existing_resource_group ? data.azurerm_resource_group.existing[0] : azurerm_resource_group.main[0]
  resource_group_name_output = var.use_existing_resource_group ? data.azurerm_resource_group.existing[0].name : azurerm_resource_group.main[0].name
  resource_group_location    = var.use_existing_resource_group ? data.azurerm_resource_group.existing[0].location : azurerm_resource_group.main[0].location
}

# User Assigned Managed Identity
resource "azurerm_user_assigned_identity" "main" {
  name                = local.user_assigned_identity_name
  resource_group_name = local.resource_group_name_output
  location            = local.resource_group_location
  tags                = local.tags
}

# Log Analytics Workspace
resource "azurerm_log_analytics_workspace" "main" {
  name                = local.log_analytics_name
  resource_group_name = local.resource_group_name_output
  location            = local.resource_group_location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  tags                = local.tags
}

# Application Insights
resource "azurerm_application_insights" "main" {
  name                = local.app_insights_name
  resource_group_name = local.resource_group_name_output
  location            = local.resource_group_location
  workspace_id        = azurerm_log_analytics_workspace.main.id
  application_type    = "web"
  tags                = local.tags
}

# Container Registry
resource "azurerm_container_registry" "main" {
  name                = local.container_registry_name
  resource_group_name = local.resource_group_name_output
  location            = local.resource_group_location
  sku                 = "Standard"
  admin_enabled       = false
  tags                = local.tags
}

# Grant ACR Pull permission to the managed identity
resource "azurerm_role_assignment" "acr_pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.main.principal_id
}

# Container Apps Environment
resource "azurerm_container_app_environment" "main" {
  name                       = local.container_apps_environment_name
  resource_group_name        = local.resource_group_name_output
  location                   = local.resource_group_location
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  tags                       = local.tags

  dynamic "workload_profile" {
    for_each = var.enable_dedicated_workload_profiles ? [1] : []
    content {
      name                  = "Dedicated"
      workload_profile_type = var.workload_profile_type
      minimum_count         = var.workload_profile_minimum_count
      maximum_count         = var.workload_profile_maximum_count
    }
  }
}

# Container App
resource "azurerm_container_app" "main" {
  name                         = "ca-${local.resource_token}"
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = local.resource_group_name_output
  revision_mode                = "Single"
  tags                         = local.tags

  # Use workload profile if enabled
  workload_profile_name = var.enable_dedicated_workload_profiles ? "Dedicated" : "Consumption"

  # Identity configuration
  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.main.id]
  }

  # Registry configuration
  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.main.id
  }

  # Ingress configuration
  ingress {
    external_enabled = true
    target_port      = var.container_app_target_port
    transport        = "auto"

    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  template {
    min_replicas = var.container_app_min_replicas
    max_replicas = var.container_app_max_replicas

    container {
      name = "callcenter-app"
      # Using a placeholder image since the actual app image needs to be built and pushed first
      # After building your app, update this to: "${azurerm_container_registry.main.login_server}/callcenter-app:latest"
      image  = "mcr.microsoft.com/k8se/quickstart:latest"
      cpu    = 1.0
      memory = "2Gi"

      env {
        name  = "APPLICATIONINSIGHTS_CONNECTION_STRING"
        value = azurerm_application_insights.main.connection_string
      }

      env {
        name        = "ACS_CONNECTION_STRING"
        secret_name = "acs-connection-string"
      }

      env {
        name        = "AZURE_OPENAI_API_KEY"
        secret_name = "openai-api-key"
      }

      env {
        name  = "AZURE_OPENAI_ENDPOINT"
        value = azurerm_cognitive_account.openai.endpoint
      }

      env {
        name  = "AZURE_OPENAI_DEPLOYMENT"
        value = var.completion_deployment_model_name
      }

      env {
        name  = "AZURE_OPENAI_REALTIME_DEPLOYMENT"
        value = var.completion_deployment_model_name
      }

      env {
        name  = "AZURE_OPENAI_EMBEDDING_DEPLOYMENT"
        value = var.embedding_deployment_name
      }

      env {
        name  = "AZURE_OPENAI_API_VERSION"
        value = "2024-10-01-preview"
      }

      env {
        name  = "AZURE_SEARCH_ENDPOINT"
        value = "https://${azurerm_search_service.main.name}.search.windows.net"
      }

      env {
        name  = "AZURE_SEARCH_INDEX"
        value = var.search_index_name
      }

      env {
        name  = "AZURE_STORAGE_ACCOUNT"
        value = azurerm_storage_account.main.name
      }

      env {
        name  = "AZURE_STORAGE_CONTAINER"
        value = azurerm_storage_container.content.name
      }

      env {
        name        = "AZURE_STORAGE_CONNECTION_STRING"
        secret_name = "storage-connection-string"
      }

      env {
        name  = "COSMOS_DB_ENDPOINT"
        value = azurerm_cosmosdb_account.main.endpoint
      }

      env {
        name        = "COSMOS_DB_KEY"
        secret_name = "cosmos-db-key"
      }

      env {
        name  = "COSMOS_DB_DATABASE_NAME"
        value = var.cosmos_db_database_name
      }

      env {
        name  = "COSMOS_DB_CONTAINER_NAME"
        value = var.cosmos_db_container_name
      }

      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.main.client_id
      }
    }
  }

  secret {
    name  = "acs-connection-string"
    value = jsondecode(data.azapi_resource_action.acs_connection_string.output).primaryConnectionString
  }

  secret {
    name  = "openai-api-key"
    value = azurerm_cognitive_account.openai.primary_access_key
  }

  secret {
    name  = "storage-connection-string"
    value = azurerm_storage_account.main.primary_connection_string
  }

  secret {
    name  = "cosmos-db-key"
    value = azurerm_cosmosdb_account.main.primary_key
  }

  depends_on = [
    azurerm_role_assignment.acr_pull,
    azurerm_cognitive_deployment.gpt4o_realtime,
    azurerm_cognitive_deployment.text_embedding,
    azurerm_cosmosdb_sql_container.main
  ]
}

# Azure OpenAI Service
resource "azurerm_cognitive_account" "openai" {
  name                  = local.openai_name
  resource_group_name   = local.resource_group_name_output
  location              = var.ai_resource_location != "" ? var.ai_resource_location : var.location
  kind                  = "OpenAI"
  sku_name              = "S0"
  custom_subdomain_name = local.openai_name
  tags                  = local.tags

  identity {
    type = "SystemAssigned"
  }
}

# OpenAI Model Deployments
resource "azurerm_cognitive_deployment" "gpt4o_realtime" {
  name                 = var.completion_deployment_model_name
  cognitive_account_id = azurerm_cognitive_account.openai.id

  model {
    format  = "OpenAI"
    name    = var.completion_model_name
    version = var.completion_model_version
  }

  scale {
    type     = "GlobalStandard"
    capacity = var.completion_deployment_capacity
  }

  rai_policy_name = null
}

resource "azurerm_cognitive_deployment" "text_embedding" {
  name                 = var.embed_model
  cognitive_account_id = azurerm_cognitive_account.openai.id

  model {
    format  = "OpenAI"
    name    = var.embed_model
    version = "1"
  }

  scale {
    type = "Standard"
  }

  rai_policy_name = null
}

# Grant OpenAI Cognitive Services OpenAI User role to managed identity
resource "azurerm_role_assignment" "openai_user" {
  scope                = azurerm_cognitive_account.openai.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = azurerm_user_assigned_identity.main.principal_id
}

# Grant OpenAI access to principal user
resource "azurerm_role_assignment" "openai_user_principal" {
  count                = var.principal_id != "" ? 1 : 0
  scope                = azurerm_cognitive_account.openai.id
  role_definition_name = "Cognitive Services OpenAI User"
  principal_id         = var.principal_id
}

# Storage Account
resource "azurerm_storage_account" "main" {
  name                      = local.storage_account_name
  resource_group_name       = local.resource_group_name_output
  location                  = local.resource_group_location
  account_tier              = "Standard"
  account_replication_type  = "LRS"
  account_kind              = "StorageV2"
  min_tls_version           = "TLS1_2"
  shared_access_key_enabled = true # Enable shared key access with SecurityControl tag

  blob_properties {
    delete_retention_policy {
      days = 2
    }
  }

  tags = merge(local.tags, {
    SecurityControl = "Ignore"
  })
}

# Storage Containers
resource "azurerm_storage_container" "content" {
  name                  = var.storage_container_name
  storage_account_name  = azurerm_storage_account.main.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "prompt" {
  name                  = "prompt"
  storage_account_name  = azurerm_storage_account.main.name
  container_access_type = "private"
}

# Cosmos DB Account
resource "azurerm_cosmosdb_account" "main" {
  name                = local.cosmos_db_account_name
  resource_group_name = local.resource_group_name_output
  location            = local.resource_group_location
  offer_type          = "Standard"
  kind                = "GlobalDocumentDB"

  consistency_policy {
    consistency_level       = "Session"
    max_interval_in_seconds = 5
    max_staleness_prefix    = 100
  }

  geo_location {
    location          = local.resource_group_location
    failover_priority = 0
    zone_redundant    = false
  }

  tags = local.tags
}

# Cosmos DB SQL Database
resource "azurerm_cosmosdb_sql_database" "main" {
  name                = var.cosmos_db_database_name
  resource_group_name = local.resource_group_name_output
  account_name        = azurerm_cosmosdb_account.main.name
  throughput          = var.cosmos_db_throughput
}

# Cosmos DB SQL Container
resource "azurerm_cosmosdb_sql_container" "main" {
  name                  = var.cosmos_db_container_name
  resource_group_name   = local.resource_group_name_output
  account_name          = azurerm_cosmosdb_account.main.name
  database_name         = azurerm_cosmosdb_sql_database.main.name
  partition_key_paths   = ["/id"]
  partition_key_version = 1

  indexing_policy {
    indexing_mode = "consistent"

    included_path {
      path = "/*"
    }

    excluded_path {
      path = "/\"_etag\"/?"
    }
  }
}

# Grant Cosmos DB Data Contributor to managed identity
resource "azurerm_role_assignment" "cosmos_contributor" {
  scope                = azurerm_cosmosdb_account.main.id
  role_definition_name = "Cosmos DB Account Reader Role"
  principal_id         = azurerm_user_assigned_identity.main.principal_id
}

# Grant Cosmos DB Data Contributor to principal user
resource "azurerm_role_assignment" "cosmos_contributor_principal" {
  count                = var.principal_id != "" ? 1 : 0
  scope                = azurerm_cosmosdb_account.main.id
  role_definition_name = "Cosmos DB Account Reader Role"
  principal_id         = var.principal_id
}

# Grant Storage Blob Data Reader to managed identity
resource "azurerm_role_assignment" "storage_blob_reader" {
  scope                = azurerm_storage_account.main.id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = azurerm_user_assigned_identity.main.principal_id
}

# Grant Storage Blob Data Contributor to principal user
resource "azurerm_role_assignment" "storage_blob_contributor_principal" {
  count                = var.principal_id != "" ? 1 : 0
  scope                = azurerm_storage_account.main.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = var.principal_id
}

# Azure AI Search Service
resource "azurerm_search_service" "main" {
  name                = local.search_service_name
  resource_group_name = local.resource_group_name_output
  location            = var.search_service_location != "" ? var.search_service_location : var.location
  sku                 = var.search_service_sku_name
  replica_count       = 1
  partition_count     = 1
  tags                = local.tags

  identity {
    type = "SystemAssigned"
  }

  local_authentication_enabled = false
}

# Grant Search Service Contributor to managed identity
resource "azurerm_role_assignment" "search_contributor" {
  scope                = azurerm_search_service.main.id
  role_definition_name = "Search Service Contributor"
  principal_id         = azurerm_user_assigned_identity.main.principal_id
}

# Grant Search Index Data Contributor to managed identity
resource "azurerm_role_assignment" "search_index_contributor" {
  scope                = azurerm_search_service.main.id
  role_definition_name = "Search Index Data Contributor"
  principal_id         = azurerm_user_assigned_identity.main.principal_id
}

# Grant Search permissions to principal user
resource "azurerm_role_assignment" "search_contributor_principal" {
  count                = var.principal_id != "" ? 1 : 0
  scope                = azurerm_search_service.main.id
  role_definition_name = "Search Service Contributor"
  principal_id         = var.principal_id
}

resource "azurerm_role_assignment" "search_index_reader_principal" {
  count                = var.principal_id != "" ? 1 : 0
  scope                = azurerm_search_service.main.id
  role_definition_name = "Search Index Data Reader"
  principal_id         = var.principal_id
}

resource "azurerm_role_assignment" "search_index_contributor_principal" {
  count                = var.principal_id != "" ? 1 : 0
  scope                = azurerm_search_service.main.id
  role_definition_name = "Search Index Data Contributor"
  principal_id         = var.principal_id
}

# Grant Storage Blob Data Reader to Search Service for vectorization
resource "azurerm_role_assignment" "search_storage_reader" {
  scope                = azurerm_storage_account.main.id
  role_definition_name = "Storage Blob Data Reader"
  principal_id         = azurerm_search_service.main.identity[0].principal_id
}

# Azure Communication Services
resource "azapi_resource" "communication_service" {
  type      = "Microsoft.Communication/communicationServices@2023-04-01"
  name      = local.communication_service_name
  parent_id = local.resource_group.id
  location  = "global"
  tags      = local.tags

  body = jsonencode({
    properties = {
      dataLocation = "UnitedStates"
    }
  })
}

# Get Communication Service connection string
data "azapi_resource_action" "acs_connection_string" {
  type        = "Microsoft.Communication/communicationServices@2023-04-01"
  resource_id = azapi_resource.communication_service.id
  action      = "listKeys"
  method      = "POST"

  response_export_values = ["primaryConnectionString"]
}
