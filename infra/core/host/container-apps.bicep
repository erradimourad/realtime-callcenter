param name string
param location string = resourceGroup().location
param tags object = {}
@description('User assigned identity name')
param identityName string = ''
param containerAppsEnvironmentName string
param containerRegistryName string
param logAnalyticsWorkspaceName string
param applicationInsightsName string

// Add dedicated workload profile parameters
@description('Enable dedicated workload profiles for Container Apps Environment')
param enableDedicatedWorkloadProfiles bool = true

@description('Workload profile type for dedicated mode')
@allowed([
  'D4' // 4 vCPU, 16 GiB memory
  'D8' // 8 vCPU, 32 GiB memory  
  'D16' // 16 vCPU, 64 GiB memory
  'D32' // 32 vCPU, 128 GiB memory
])
param workloadProfileType string = 'D4'

@description('Minimum number of dedicated instances')
@minValue(1)
@maxValue(100)
param workloadProfileMinimumCount int = 1

@description('Maximum number of dedicated instances')
@minValue(1)
@maxValue(100)
param workloadProfileMaximumCount int = 3

module containerAppsEnvironment 'container-apps-environment.bicep' = {
  name: '${name}-container-apps-environment'
  params: {
    name: containerAppsEnvironmentName
    location: location
    tags: tags
    logAnalyticsWorkspaceName: logAnalyticsWorkspaceName
    applicationInsightsName: applicationInsightsName
    enableDedicatedWorkloadProfiles: enableDedicatedWorkloadProfiles
    workloadProfileType: workloadProfileType
    workloadProfileMinimumCount: workloadProfileMinimumCount
    workloadProfileMaximumCount: workloadProfileMaximumCount
  }
}

module containerRegistry 'container-registry.bicep' = {
  name: '${name}-container-registry'
  params: {
    name: containerRegistryName
    location: location
    tags: tags
  }
}

resource userIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
}

output defaultDomain string = containerAppsEnvironment.outputs.defaultDomain
output environmentName string = containerAppsEnvironment.outputs.name
output registryLoginServer string = containerRegistry.outputs.loginServer
output registryName string = containerRegistry.outputs.name
output identityPrincipalId string = userIdentity.properties.principalId
output identityResourceId string = userIdentity.id
output workloadProfileName string = containerAppsEnvironment.outputs.workloadProfileName
