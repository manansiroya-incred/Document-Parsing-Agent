$ErrorActionPreference = "Stop"

if (-not (Test-Path ".venv")) {
  Write-Host "Missing .venv. Create it first: python -m venv .venv"
  exit 1
}

& .\.venv\Scripts\Activate.ps1
python -m uvicorn kyc_agent.api.main:app --reload --host 127.0.0.1 --port 8000

