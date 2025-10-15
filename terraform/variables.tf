# Variables for Azure Realtime Call Center Solution

variable "environment_name" {
  description = "Name of the environment which is used to generate a short unique hash used in all resources"
  type        = string
  default     = "callcenter-env"

  validation {
    condition     = length(var.environment_name) >= 1 && length(var.environment_name) <= 64
    error_message = "Environment name must be between 1 and 64 characters."
  }
}

variable "location" {
  description = "Primary location for all resources"
  type        = string
  default     = "swedencentral"
}

variable "use_existing_resource_group" {
  description = "Whether to use an existing resource group (true) or create a new one (false)"
  type        = bool
  default     = true
}

variable "ai_resource_location" {
  description = "Location for OpenAI resources (if empty uses primary location)"
  type        = string
  default     = ""
}

variable "principal_id" {
  description = "Principal Id of the local user to assign application roles. Leave empty to skip."
  type        = string
  default     = ""
}

variable "resource_group_name" {
  description = "Name of the resource group (auto-generated if empty)"
  type        = string
  default     = ""
}

# Container Apps Configuration
variable "container_apps_environment_name" {
  description = "Name of the Container Apps Environment (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "container_registry_name" {
  description = "Name of the Container Registry (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "enable_dedicated_workload_profiles" {
  description = "Enable dedicated workload profiles for Container Apps Environment"
  type        = bool
  default     = true
}

variable "workload_profile_type" {
  description = "Workload profile type for dedicated mode (D4, D8, D16, D32)"
  type        = string
  default     = "D4"

  validation {
    condition     = contains(["D4", "D8", "D16", "D32"], var.workload_profile_type)
    error_message = "Workload profile type must be one of: D4, D8, D16, D32."
  }
}

variable "workload_profile_minimum_count" {
  description = "Minimum number of dedicated instances"
  type        = number
  default     = 1

  validation {
    condition     = var.workload_profile_minimum_count >= 1 && var.workload_profile_minimum_count <= 100
    error_message = "Minimum count must be between 1 and 100."
  }
}

variable "workload_profile_maximum_count" {
  description = "Maximum number of dedicated instances"
  type        = number
  default     = 3

  validation {
    condition     = var.workload_profile_maximum_count >= 1 && var.workload_profile_maximum_count <= 100
    error_message = "Maximum count must be between 1 and 100."
  }
}

# OpenAI Configuration
variable "openai_name" {
  description = "Name of the Azure OpenAI resource (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "completion_deployment_model_name" {
  description = "Name of the completion deployment model"
  type        = string
  default     = "gpt-4o-realtime-preview"
}

variable "completion_model_name" {
  description = "Name of the completion model"
  type        = string
  default     = "gpt-4o-realtime-preview"
}

variable "completion_model_version" {
  description = "Version of the completion model"
  type        = string
  default     = "2024-12-17"
}

variable "openai_api_version" {
  description = "Azure OpenAI API version"
  type        = string
  default     = "2024-10-01-preview"
}

variable "embed_model" {
  description = "Name of the embedding model"
  type        = string
  default     = "text-embedding-3-large"
}

variable "embedding_deployment_capacity" {
  description = "Capacity for the embedding model deployment"
  type        = number
  default     = 30
}

# Storage Configuration
variable "storage_account_name" {
  description = "Name of the storage account (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "storage_container_name" {
  description = "Name of the storage container for content"
  type        = string
  default     = "content"
}

# Azure AI Search Configuration
variable "search_service_name" {
  description = "Name of the Azure AI Search service (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "search_service_location" {
  description = "Location for the Azure AI Search service (if empty uses primary location)"
  type        = string
  default     = ""
}

variable "search_service_sku_name" {
  description = "SKU name for the Azure AI Search service"
  type        = string
  default     = "standard"

  validation {
    condition     = contains(["free", "basic", "standard", "standard2", "standard3", "storage_optimized_l1", "storage_optimized_l2"], var.search_service_sku_name)
    error_message = "Search service SKU must be one of: free, basic, standard, standard2, standard3, storage_optimized_l1, storage_optimized_l2."
  }
}

variable "search_index_name" {
  description = "Name of the AI search index to be created or updated (must be lowercase)"
  type        = string
  default     = "voicerag-intvect"
}

variable "search_semantic_configuration" {
  description = "Name of the semantic configuration for the search index"
  type        = string
  default     = "default"
}

variable "search_identifier_field" {
  description = "Name of the identifier field in the search index"
  type        = string
  default     = "chunk_id"
}

variable "search_content_field" {
  description = "Name of the content field in the search index"
  type        = string
  default     = "chunk"
}

variable "search_title_field" {
  description = "Name of the title field in the search index"
  type        = string
  default     = "title"
}

variable "search_embedding_field" {
  description = "Name of the embedding field in the search index"
  type        = string
  default     = "text_vector"
}

variable "search_use_vector_query" {
  description = "Whether to use vector queries in the search index"
  type        = bool
  default     = true
}

# Monitoring Configuration
variable "log_analytics_name" {
  description = "Name of the Log Analytics workspace (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "application_insights_name" {
  description = "Name of the Application Insights resource (auto-generated if empty)"
  type        = string
  default     = ""
}

# Azure Communication Services Configuration
variable "acs_service_name" {
  description = "Name of the Azure Communication Service (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "communication_services_data_location" {
  description = "The data location for Azure Communication Services"
  type        = string
  default     = "UnitedStates"

  validation {
    condition     = contains(["UnitedStates", "Europe", "Asia Pacific"], var.communication_services_data_location)
    error_message = "Data location must be one of: UnitedStates, Europe, Asia Pacific."
  }
}

# Additional Storage Configuration
variable "storage_container_data" {
  description = "Name of the data storage container"
  type        = string
  default     = "content"
}

variable "storage_container_config" {
  description = "Name of the config storage container"
  type        = string
  default     = "config"
}

# Additional OpenAI Configuration
variable "completion_deployment_capacity" {
  description = "Capacity for the completion model deployment"
  type        = number
  default     = 100
}

variable "embedding_deployment_name" {
  description = "Name of the embedding deployment"
  type        = string
  default     = "text-embedding-3-large"
}

# Container App Configuration
variable "container_app_target_port" {
  description = "Target port for the container app"
  type        = number
  default     = 8080
}

variable "container_app_min_replicas" {
  description = "Minimum number of container app replicas"
  type        = number
  default     = 1
}

variable "container_app_max_replicas" {
  description = "Maximum number of container app replicas"
  type        = number
  default     = 10
}

# Search Configuration
variable "search_semantic_ranker_level" {
  description = "Semantic ranker level for Azure AI Search"
  type        = string
  default     = "free"

  validation {
    condition     = contains(["free", "standard"], var.search_semantic_ranker_level)
    error_message = "Semantic ranker level must be either 'free' or 'standard'."
  }
}

# Tags Configuration
variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default     = {}
}

# Cosmos DB Configuration
variable "cosmos_db_account_name" {
  description = "Name of the Cosmos DB account"
  type        = string
  default     = ""
}

variable "cosmos_db_database_name" {
  description = "Name of the Cosmos DB SQL database"
  type        = string
  default     = "callcenter"
}

variable "cosmos_db_container_name" {
  description = "Name of the Cosmos DB SQL container"
  type        = string
  default     = "sessions"
}

variable "cosmos_db_throughput" {
  description = "Provisioned throughput for Cosmos DB database (RU/s)"
  type        = number
  default     = 400

  validation {
    condition     = var.cosmos_db_throughput >= 400 && var.cosmos_db_throughput <= 1000000
    error_message = "Cosmos DB throughput must be between 400 and 1000000 RU/s."
  }
}
