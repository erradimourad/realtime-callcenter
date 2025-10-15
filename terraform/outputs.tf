# Outputs for Azure Realtime Call Center Solution

# Azure Communication Services Outputs
output "acs_connection_string" {
  description = "Connection string for Azure Communication Services"
  value       = jsondecode(data.azapi_resource_action.acs_connection_string.output).primaryConnectionString
  sensitive   = true
}

output "acs_endpoint" {
  description = "Endpoint for Azure Communication Services"
  value       = "https://${local.communication_service_name}.communication.azure.com"
}

output "acs_service_name" {
  description = "Name of the Azure Communication Services resource"
  value       = local.communication_service_name
}

# Azure Location Outputs
output "azure_location" {
  description = "Primary Azure location"
  value       = var.location
}

output "azure_ai_service_location" {
  description = "Azure AI service location"
  value       = azurerm_cognitive_account.openai.location
}

output "azure_tenant_id" {
  description = "Azure Tenant ID"
  value       = data.azurerm_client_config.current.tenant_id
}

output "azure_resource_group" {
  description = "Resource group name"
  value       = local.resource_group_name_output
}

output "azure_subscription_id" {
  description = "Azure Subscription ID"
  value       = data.azurerm_client_config.current.subscription_id
}

# OpenAI Outputs
output "openai_api_type" {
  description = "OpenAI API type"
  value       = "azure"
}

output "azure_openai_version" {
  description = "Azure OpenAI API version"
  value       = var.openai_api_version
}

output "azure_openai_api_key" {
  description = "Azure OpenAI API key"
  value       = azurerm_cognitive_account.openai.primary_access_key
  sensitive   = true
}

output "azure_openai_endpoint" {
  description = "Azure OpenAI endpoint"
  value       = azurerm_cognitive_account.openai.endpoint
}

output "azure_openai_completion_model" {
  description = "Azure OpenAI completion model name"
  value       = var.completion_model_name
}

output "azure_openai_completion_deployment_name" {
  description = "Azure OpenAI completion deployment name"
  value       = var.completion_deployment_model_name
}

output "azure_openai_embedding_deployment" {
  description = "Azure OpenAI embedding deployment name"
  value       = var.embed_model
}

output "azure_openai_embedding_model" {
  description = "Azure OpenAI embedding model name"
  value       = var.embed_model
}

# Application Insights Outputs
output "applicationinsights_connection_string" {
  description = "Application Insights connection string"
  value       = azurerm_application_insights.main.connection_string
  sensitive   = true
}

output "applicationinsights_name" {
  description = "Application Insights name"
  value       = azurerm_application_insights.main.name
}

# Storage Outputs
output "azure_storage_endpoint" {
  description = "Azure Storage endpoint"
  value       = azurerm_storage_account.main.primary_blob_endpoint
}

output "azure_storage_account" {
  description = "Azure Storage account name"
  value       = azurerm_storage_account.main.name
}

output "azure_storage_container" {
  description = "Azure Storage container name"
  value       = var.storage_container_name
}

output "azure_storage_connection_string" {
  description = "Azure Storage connection string"
  value       = azurerm_storage_account.main.primary_connection_string
  sensitive   = true
}

# Azure AI Search Outputs
output "azure_search_endpoint" {
  description = "Azure AI Search endpoint"
  value       = "https://${azurerm_search_service.main.name}.search.windows.net"
}

output "azure_search_index" {
  description = "Azure AI Search index name"
  value       = var.search_index_name
}

output "azure_search_semantic_configuration" {
  description = "Azure AI Search semantic configuration"
  value       = var.search_semantic_configuration
}

output "azure_search_identifier_field" {
  description = "Azure AI Search identifier field"
  value       = var.search_identifier_field
}

output "azure_search_content_field" {
  description = "Azure AI Search content field"
  value       = var.search_content_field
}

output "azure_search_title_field" {
  description = "Azure AI Search title field"
  value       = var.search_title_field
}

output "azure_search_embedding_field" {
  description = "Azure AI Search embedding field"
  value       = var.search_embedding_field
}

output "azure_search_use_vector_query" {
  description = "Whether to use vector queries in Azure AI Search"
  value       = var.search_use_vector_query
}

# Container Apps Outputs
output "azure_container_environment_name" {
  description = "Container Apps Environment name"
  value       = azurerm_container_app_environment.main.name
}

output "azure_container_registry_endpoint" {
  description = "Container Registry endpoint"
  value       = azurerm_container_registry.main.login_server
}

output "azure_container_registry_name" {
  description = "Container Registry name"
  value       = azurerm_container_registry.main.name
}

output "azure_workload_profile_name" {
  description = "Workload profile name"
  value       = var.enable_dedicated_workload_profiles ? "Dedicated" : "Consumption"
}

# Managed Identity Outputs
output "azure_client_id" {
  description = "Client ID of the user-assigned managed identity"
  value       = azurerm_user_assigned_identity.main.client_id
}

output "principal_id" {
  description = "Principal ID used for role assignments"
  value       = var.principal_id
}

# Additional Configuration
output "use_azure_search" {
  description = "Whether Azure Search is used"
  value       = "true"
}

# Cosmos DB Outputs
output "cosmos_db_account_name" {
  description = "Name of the Cosmos DB account"
  value       = azurerm_cosmosdb_account.main.name
}

output "cosmos_db_endpoint" {
  description = "Endpoint URL for the Cosmos DB account"
  value       = azurerm_cosmosdb_account.main.endpoint
}

output "cosmos_db_primary_key" {
  description = "Primary key for the Cosmos DB account"
  value       = azurerm_cosmosdb_account.main.primary_key
  sensitive   = true
}

output "cosmos_db_database_name" {
  description = "Name of the Cosmos DB SQL database"
  value       = azurerm_cosmosdb_sql_database.main.name
}

output "cosmos_db_container_name" {
  description = "Name of the Cosmos DB SQL container"
  value       = azurerm_cosmosdb_sql_container.main.name
}

# Container App Outputs
output "container_app_name" {
  description = "Name of the Container App"
  value       = azurerm_container_app.main.name
}

output "container_app_url" {
  description = "URL of the Container App"
  value       = "https://${azurerm_container_app.main.ingress[0].fqdn}"
}

output "container_app_fqdn" {
  description = "Fully qualified domain name of the Container App"
  value       = azurerm_container_app.main.ingress[0].fqdn
}
