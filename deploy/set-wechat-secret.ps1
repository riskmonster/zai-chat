param(
  [string]$SshHost = '8.133.255.47',
  [string]$SshUser = 'root',
  [string]$IdentityFile = 'C:\Users\User\.ssh\zai_chat_deploy_ed25519',
  [string]$RemoteEnvFile = '/opt/zai-chat/deploy/backend.env.production'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) {
  throw "SSH identity file not found: $IdentityFile"
}

$secureSecret = Read-Host -AsSecureString 'Enter WX_APP_SECRET (input is hidden)'
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureSecret)

try {
  $plainSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer)
  if ([string]::IsNullOrWhiteSpace($plainSecret)) {
    throw 'WX_APP_SECRET cannot be empty.'
  }

  $pythonLines = @(
    'import pathlib'
    'import sys'
    ''
    "path = pathlib.Path(r'$RemoteEnvFile')"
    'secret = sys.stdin.read().strip()'
    'if not secret:'
    "    raise SystemExit('empty secret')"
    'lines = path.read_text().splitlines()'
    "lines = [line for line in lines if not line.startswith('WX_APP_SECRET=')]"
    "lines.append(f'WX_APP_SECRET={secret}')"
    "path.write_text('\n'.join(lines) + '\n')"
    'path.chmod(0o600)'
    "print('WX_APP_SECRET_UPDATED')"
  )
  $pythonCode = $pythonLines -join "`n"
  $pythonBase64 = [Convert]::ToBase64String(
    [Text.Encoding]::UTF8.GetBytes($pythonCode)
  )
  $remotePython = "import base64; exec(base64.b64decode('$pythonBase64').decode('utf-8'))"

  $plainSecret | & ssh.exe `
    -i $IdentityFile `
    -o BatchMode=yes `
    -o StrictHostKeyChecking=yes `
    "$SshUser@$SshHost" `
    $remotePython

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
