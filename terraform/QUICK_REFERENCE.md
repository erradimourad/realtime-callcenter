# Terraform Quick Reference Guide

## 🚀 Essential Commands

### Initialize
```powershell
terraform init
```
Downloads providers and initializes working directory. Run this first!

### Validate
```powershell
terraform validate
```
Checks configuration syntax and consistency.

### Plan
```powershell
terraform plan
```
Shows what changes will be made without applying them.

### Apply
```powershell
terraform apply
```
Creates or updates infrastructure. Add `-auto-approve` to skip confirmation.

### Destroy
```powershell
terraform destroy
```
Deletes all managed infrastructure. Use with caution!

### Show State
```powershell
terraform show
```
Displays current state in human-readable format.

### List Resources
```powershell
terraform state list
```
Lists all resources in the state.

### Output Values
```powershell
# Show all outputs
terraform output

# Show specific output
terraform output azure_openai_endpoint

# Show sensitive output
terraform output -raw acs_connection_string

# Output as JSON
terraform output -json
```

## 📝 Common Workflows

### Initial Deployment
```powershell
# 1. Copy and edit variables
copy terraform.tfvars.example terraform.tfvars
notepad terraform.tfvars

# 2. Initialize
terraform init

# 3. Validate
terraform validate

# 4. Preview
terraform plan

# 5. Deploy
terraform apply

# 6. Export configuration
./export-config.ps1
```

### Update Existing Infrastructure
```powershell
# 1. Modify terraform.tfvars or *.tf files

# 2. Preview changes
terraform plan

# 3. Apply changes
terraform apply
```

### View Resource Details
```powershell
# Show specific resource
terraform state show azurerm_cognitive_account.openai

# Show all resource attributes
terraform show -json | jq '.values.root_module.resources[] | select(.name == "openai")'
```

## 🔧 Troubleshooting Commands

### Refresh State
```powershell
terraform refresh
```
Updates state to match real infrastructure.

### Taint Resource (Force Recreation)
```powershell
terraform taint azurerm_container_app_environment.main
terraform apply
```
Marks resource for recreation on next apply.

### Import Existing Resource
```powershell
terraform import azurerm_resource_group.main /subscriptions/SUB_ID/resourceGroups/RG_NAME
```
Brings existing Azure resource under Terraform management.

### Format Code
```powershell
terraform fmt
```
Automatically formats .tf files to canonical style.

### Unlock State (if stuck)
```powershell
terraform force-unlock LOCK_ID
```
Manually unlocks state after failed operation.

## 📊 State Management

### Backup State
```powershell
copy terraform.tfstate terraform.tfstate.backup
```

### View State
```powershell
# List all resources
terraform state list

# Show specific resource
terraform state show azurerm_cognitive_account.openai
```

### Move Resource in State
```powershell
terraform state mv azurerm_resource_group.old azurerm_resource_group.new
```

### Remove Resource from State
```powershell
terraform state rm azurerm_resource_group.main
```
Resource remains in Azure but Terraform no longer manages it.

## 🎯 Targeting Specific Resources

### Plan/Apply for Specific Resource
```powershell
# Only update search service
terraform apply -target=azurerm_search_service.main

# Update multiple resources
terraform apply -target=azurerm_search_service.main -target=azurerm_storage_account.main
```

⚠️ Use sparingly - can cause dependency issues!

## 🔐 Working with Sensitive Values

### Set Variable via Environment
```powershell
$env:TF_VAR_principal_id = "00000000-0000-0000-0000-000000000000"
terraform apply
```

### Use Variable File
```powershell
terraform apply -var-file="production.tfvars"
```

### Set Variable via Command Line
```powershell
terraform apply -var="location=eastus"
```

## 📦 Module Commands (if using modules)

### Get Modules
```powershell
terraform get
```
Downloads modules defined in configuration.

### Update Modules
```powershell
terraform get -update
```
Updates modules to latest version.

## 🔍 Debugging

### Enable Detailed Logging
```powershell
$env:TF_LOG = "DEBUG"
terraform apply
```

### Log to File
```powershell
$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = "terraform.log"
terraform apply
```

### Disable Logging
```powershell
$env:TF_LOG = ""
```

## 💡 Pro Tips

### Use Workspaces for Multiple Environments
```powershell
# Create workspace
terraform workspace new production

# List workspaces
terraform workspace list

# Switch workspace
terraform workspace select development

# Show current workspace
terraform workspace show
```

### Parallel Resource Creation
Terraform automatically creates resources in parallel when possible. To limit:
```powershell
terraform apply -parallelism=5
```

### Save Plan for Later
```powershell
# Save plan
terraform plan -out=tfplan

# Apply saved plan
terraform apply tfplan
```

### Dry Run with Detailed Plan
```powershell
terraform plan -out=tfplan
terraform show -json tfplan | jq
```

## 🆘 Emergency Procedures

### Infrastructure is Broken
```powershell
# 1. Refresh state to see current reality
terraform refresh

# 2. Check for drift
terraform plan

# 3. If needed, re-import resources
terraform import azurerm_resource_group.main /subscriptions/.../resourceGroups/...

# 4. Or taint and recreate
terraform taint azurerm_container_app_environment.main
terraform apply
```

### State is Corrupted
```powershell
# 1. Restore from backup
copy terraform.tfstate.backup terraform.tfstate

# 2. Or pull from remote backend
terraform state pull > terraform.tfstate

# 3. Refresh
terraform refresh
```

## 📚 Useful Aliases (PowerShell Profile)

Add to your PowerShell profile (`$PROFILE`):
```powershell
function tfi { terraform init }
function tfv { terraform validate }
function tfp { terraform plan }
function tfa { terraform apply }
function tfd { terraform destroy }
function tfo { terraform output }
function tfs { terraform show }
function tfsl { terraform state list }
```

Then use:
```powershell
tfi  # Instead of terraform init
tfp  # Instead of terraform plan
```

## 🔗 Quick Links

- [Terraform CLI Documentation](https://developer.hashicorp.com/terraform/cli)
- [Azure Provider Documentation](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)
- [Terraform Language Reference](https://developer.hashicorp.com/terraform/language)
