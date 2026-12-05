param(
  [string]$SshHost = '8.133.255.47',
  [string]$SshUser = 'root',
  [string]$IdentityFile = 'C:\Users\User\.ssh\zai_chat_deploy_ed25519',
  [string]$RemoteEnvFile = '/opt/zai-chat/deploy/backend.env.production',
  [string]$RemoteHelperFile = '/opt/zai-chat/deploy/update-wechat-secret.py'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) {
  throw "SSH identity file not found: $IdentityFile"
}

$helperPath = Join-Path $PSScriptRoot 'update-wechat-secret.py'
if (-not (Test-Path -LiteralPath $helperPath -PathType Leaf)) {
  throw "Secret helper not found: $helperPath"
}

& scp.exe `
  -i $IdentityFile `
  -o BatchMode=yes `
  -o StrictHostKeyChecking=yes `
  $helperPath `
  "$SshUser@$SshHost`:$RemoteHelperFile"

if ($LASTEXITCODE -ne 0) {
  throw 'Failed to upload the secret helper.'
}

$secureSecret = Read-Host -AsSecureString 'Enter WX_APP_SECRET (input is hidden)'
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureSecret)

try {
  $plainSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer)
  if ([string]::IsNullOrWhiteSpace($plainSecret)) {
    throw 'WX_APP_SECRET cannot be empty.'
  }

  $plainSecret | & ssh.exe `
    -i $IdentityFile `
    -o BatchMode=yes `
    -o StrictHostKeyChecking=yes `
    "$SshUser@$SshHost" `
    "python3 $RemoteHelperFile $RemoteEnvFile"

  if ($LASTEXITCODE -ne 0) {
    throw 'Failed to update WX_APP_SECRET.'
  }

  & ssh.exe `
    -i $IdentityFile `
    -o BatchMode=yes `
    -o StrictHostKeyChecking=yes `
    "$SshUser@$SshHost" `
    "cd /opt/zai-chat && docker compose --env-file deploy/backend.env.production -f deploy/docker-compose.production.yml up -d --force-recreate api && curl -fsS https://flumenflow.net/api/v1/health"

  if ($LASTEXITCODE -ne 0) {
    throw 'Backend restart or health check failed.'
  }
} finally {
  if ($null -ne $secretPointer) {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
  }
  Remove-Variable plainSecret -ErrorAction SilentlyContinue
}
