param(
  [string]$SshHost = '8.133.255.47',
  [string]$SshUser = 'root',
  [string]$WeChatAppId = 'wx0b7d4bcc943343c6',
  [string]$IdentityFile = 'C:\Users\User\.ssh\zai_chat_deploy_ed25519',
  [string]$RemoteEnvFile = '/opt/zai-chat/deploy/backend.env.production',
  [string]$RemoteHelperFile = '/opt/zai-chat/deploy/update-wechat-secret.py'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Wait-BackendHealth {
  for ($attempt = 0; $attempt -lt 12; $attempt++) {
    & curl.exe -fsS --max-time 5 'https://flumenflow.net/api/v1/health' *> $null
    if ($LASTEXITCODE -eq 0) {
      return
    }
    Start-Sleep -Seconds 3
  }
  throw 'Backend health check did not recover after restart.'
}

function Assert-WeChatCredentials {
  $probeBody = '{"code":"configuration-probe","privacyVersion":"2026-11"}'
  $probe = & curl.exe `
    -sS `
    --max-time 10 `
    -X POST `
    -H 'Content-Type: application/json' `
    --data $probeBody `
    'https://flumenflow.net/api/v1/auth/wx-login'
  if ($LASTEXITCODE -ne 0) {
    throw 'WeChat credential verification request failed.'
  }
  if ($probe -notmatch '"code":"WX_CODE_INVALID"') {
    throw 'WeChat credentials were not accepted by the backend.'
  }
}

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
  $plainSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer).Trim()
  if ([string]::IsNullOrWhiteSpace($plainSecret)) {
    throw 'WX_APP_SECRET cannot be empty.'
  }
  if ($plainSecret -eq $WeChatAppId) {
    throw 'WX_APP_SECRET cannot equal WX_APP_ID.'
  }
  if ($plainSecret -notmatch '^[0-9A-Za-z]{32}$') {
    throw 'WX_APP_SECRET must be the 32-character WeChat AppSecret.'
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
    "cd /opt/zai-chat && docker compose --env-file deploy/backend.env.production -f deploy/docker-compose.production.yml up -d --force-recreate api"

  if ($LASTEXITCODE -ne 0) {
    throw 'Backend restart failed.'
  }

  Wait-BackendHealth
  Assert-WeChatCredentials
} finally {
  if ($null -ne $secretPointer) {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
  }
  Remove-Variable plainSecret -ErrorAction SilentlyContinue
}
