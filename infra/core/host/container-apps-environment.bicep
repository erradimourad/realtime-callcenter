param name string
param location string = resourceGroup().location
param tags object = {}

param logAnalyticsWorkspaceName string
param applicationInsightsName string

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

resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2024-02-02-preview' = {
  name: name
  location: location
  tags: tags
  properties: {
    appInsightsConfiguration: {
      connectionString: applicationInsights.properties.ConnectionString
    }
    openTelemetryConfiguration: {
      tracesConfiguration: {
        destinations: ['appInsights']
      }
      logsConfiguration: {
        destinations: ['appInsights']
      }
    }
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalyticsWorkspace.properties.customerId
        sharedKey: logAnalyticsWorkspace.listKeys().primarySharedKey
      }
    }
    // Add workload profiles for dedicated mode
    workloadProfiles: enableDedicatedWorkloadProfiles
      ? [
          {
            name: 'dedicated-profile'
            workloadProfileType: workloadProfileType
            minimumCount: workloadProfileMinimumCount
            maximumCount: workloadProfileMaximumCount
          }
        ]
      : null
  }
}

resource logAnalyticsWorkspace 'Microsoft.OperationalInsights/workspaces@2022-10-01' existing = {
  name: logAnalyticsWorkspaceName
}

resource applicationInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: applicationInsightsName
}

output defaultDomain string = containerAppsEnvironment.properties.defaultDomain
output name string = containerAppsEnvironment.name
output workloadProfileName string = enableDedicatedWorkloadProfiles ? 'dedicated-profile' : ''
