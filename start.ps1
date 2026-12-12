param(
    [ValidateSet('Docker', 'Local')][string]$Mode = 'Docker',
    [int]$Port = 8000,
    [switch]$Install
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if ($Mode -eq 'Docker') {
        docker info --format '{{.ServerVersion}}' | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw ('Start Docker Desktop (Linux containers), then rerun this script. ' +
                'For SQLite use: .\start.ps1 -Mode Local -Install')
        }
        docker compose up --build -d
        if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed. See docker compose logs.' }
        Write-Host 'Office: http://localhost:8080  |  Logs: docker compose logs -f'
    } else {
        if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
            python -m venv .venv
            if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
            $Install = $true
        }
        if ($Install) {
            & '.venv\Scripts\python.exe' -m pip install -r requirements.lock -e '.[rl]'
            if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
        }
        Write-Host "Office: http://localhost:$Port  |  Ctrl+C stops the server."
        $serverArgs = @(
            '-m', 'uvicorn', 'robot_intern.web.server:create_app', '--factory',
            '--host', '127.0.0.1', '--port', $Port, '--workers', '1'
        )
        & '.venv\Scripts\python.exe' @serverArgs
    }
} finally { Pop-Location }
