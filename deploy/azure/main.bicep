// Suva BGer review UI on Azure Container Apps (Switzerland North).  Deployed by deploy.sh, which first
// creates the registry, Key Vault (LLM_API_KEY) and the file share holding the results/ snapshot.
//
// One replica: the SQLite DB lives on the replica's local EmptyDir disk (SQLite must not run on SMB),
// is rebuilt at start from the data baked into the image + the results/ share (~30 s), and the
// lawyers' edits are written back to the share every few minutes and on shutdown (suva run --export-every).
//
// UNTESTED against a live subscription (see README.md).

@description('Region. Switzerland North (Zurich) keeps the data and the app in Switzerland.')
param location string = 'switzerlandnorth'
param name string = 'suva-bger'
@description('Image built with `--target bundle`, e.g. myregistry.azurecr.io/suva-bger:bundle')
param image string
param acrName string
param keyVaultName string
@description('Key Vault secret holding LLM_API_KEY')
param llmKeySecretName string = 'llm-api-key'
param storageAccountName string
param resultsShareName string = 'results'
param llmName string = 'apertus-v1-5-70b'
@description('OpenAI-compatible Apertus v1.5 endpoint: the CSCS/Keera gateway or a private vLLM (http://10.x.x.x:8000/v1)')
param llmBaseUrl string = 'https://gateway.keera.ch/api/v1'
@description('false = reachable only inside the Container Apps environment / its VNet')
param externalIngress bool = true
@description('Minutes between results/ snapshots of the review state')
param exportEveryMinutes int = 5

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource sa 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageAccountName
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${name}-id'
  location: location
}

// AcrPull
resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, identity.id, 'acrpull')
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Key Vault Secrets User (the vault uses Azure RBAC)
resource kvSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(kv.id, identity.id, 'kvsecretsuser')
  scope: kv
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${name}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource env 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${name}-env'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource resultsStorage 'Microsoft.App/managedEnvironments/storages@2024-03-01' = {
  parent: env
  name: 'results'
  properties: {
    azureFile: {
      accountName: sa.name
      accountKey: sa.listKeys().keys[0].value
      shareName: resultsShareName
      accessMode: 'ReadWrite'
    }
  }
}

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: name
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identity.id}': {} }
  }
  dependsOn: [acrPull, kvSecretsUser, resultsStorage]
  properties: {
    managedEnvironmentId: env.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: externalIngress
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
      }
      registries: [
        { server: acr.properties.loginServer, identity: identity.id }
      ]
      secrets: [
        {
          name: 'llm-api-key'
          keyVaultUrl: '${kv.properties.vaultUri}secrets/${llmKeySecretName}'
          identity: identity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'app'
          image: image
          command: [
            'suva', 'run', '--offline', '--serve', '--host', '0.0.0.0', '--port', '8000'
            '--export-every', string(exportEveryMinutes)
          ]
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
          env: [
            { name: 'LLM_NAME', value: llmName }
            { name: 'LLM_BASE_URL', value: llmBaseUrl }
            { name: 'LLM_API_KEY', secretRef: 'llm-api-key' }
          ]
          volumeMounts: [
            { volumeName: 'var', mountPath: '/app/var' }
            { volumeName: 'results', mountPath: '/app/results' }
          ]
          probes: [
            {
              type: 'Startup'
              httpGet: { path: '/api/meta', port: 8000 }
              periodSeconds: 10
              failureThreshold: 30
            }
            {
              type: 'Liveness'
              httpGet: { path: '/api/meta', port: 8000 }
              periodSeconds: 30
              timeoutSeconds: 10
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 1   // single writer: SQLite on the replica's disk
      }
      volumes: [
        { name: 'var', storageType: 'EmptyDir' }
        { name: 'results', storageType: 'AzureFile', storageName: 'results' }
      ]
    }
  }
}

output url string = 'https://${app.properties.configuration.ingress.fqdn}'
