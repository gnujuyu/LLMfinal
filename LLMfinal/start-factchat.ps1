param([switch]$CheckModels, [switch]$CheckImages)
$ErrorActionPreference = 'Stop'
$env:CAPTURE_API_BASE = 'https://factchat-cloud.mindlogic.ai/v1/gateway'
if (-not $env:CAPTURE_VLM_MODEL) { $env:CAPTURE_VLM_MODEL = 'gemini-3.5-flash-lite' }
$env:CAPTURE_PORT = '8504'
$previousKey = $env:CAPTURE_API_KEY
try {
    $env:CAPTURE_API_KEY = ([string]$env:CAPTURE_API_KEY).Trim()
    while ($env:CAPTURE_API_KEY -notmatch '^[!-~]{2,1024}$') {
        $secret = Read-Host 'Enter your school FactChat API key' -AsSecureString
        $keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
        try {
            $env:CAPTURE_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer).Trim()
        } finally {
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer)
            $secret.Dispose()
        }
        if ($env:CAPTURE_API_KEY -notmatch '^[!-~]{2,1024}$') {
            Write-Warning 'Paste only the API key on one line using the terminal Paste menu.'
        }
    }
    if ($CheckModels) {
        $headers = @{ Authorization = "Bearer $($env:CAPTURE_API_KEY)"; 'User-Agent' = 'SAVY/1.0' }
        try {
            $result = Invoke-RestMethod -Uri "$($env:CAPTURE_API_BASE)/models/?type=llm" -Headers $headers -TimeoutSec 15
        } catch {
            throw "FactChat model list request failed. $($_.Exception.Message)"
        }
        Write-Host "Configured model: $env:CAPTURE_VLM_MODEL"
        Write-Host "Listed for this key: $($env:CAPTURE_VLM_MODEL -in $result.data.id)"
        $result.data | Select-Object -ExpandProperty id
        return
    }
    if ($CheckImages) {
        python -B (Join-Path $PSScriptRoot 'check_factchat.py')
        exit $LASTEXITCODE
    }
    if (Get-NetTCPConnection -LocalPort 8504 -State Listen -ErrorAction SilentlyContinue) {
        throw 'The FactChat-enabled SAVY server may already be running at http://127.0.0.1:8504/.'
    }
    python -B (Join-Path $PSScriptRoot 'app.py')
} finally {
    $env:CAPTURE_API_KEY = $previousKey
}
