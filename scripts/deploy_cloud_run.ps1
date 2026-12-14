<#
.SYNOPSIS
    Repeatable, parameterized deployment script for "Ask Michael's Lore" on Google Cloud Run.
    Defaults to -DryRun; pass -Apply to provision IAM, secrets, and deploy live.

.EXAMPLE
    .\scripts\deploy_cloud_run.ps1
    .\scripts\deploy_cloud_run.ps1 -Apply
#>

param(
    [switch]$Apply,
    [string]$Region = "us-central1",
    [string]$ServiceName = "lore-explorer",
    [string]$ServiceAccountName = "lore-explorer-sa",
    [string]$EnvFile = ".env"
)

$ErrorActionPreference = "Continue"

# Resolve gcloud even if newly installed before restarting shell PATH
$GcloudExe = "gcloud"
if (-not (Get-Command gcloud -ErrorAction SilentlyContinue)) {
    $candidates = @(
        "$env:LOCALAPPDATA\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
        "C:\Program Files (x86)\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
        "C:\Program Files\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { $GcloudExe = $c; break }
    }
}

function Read-DotEnv {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        throw "Missing $Path file. Create .env locally (gitignored) with GCP_PROJECT_ID, GCS_BUCKET, BQ_DATASET, VERTEX_LOCATION, GEMINI_MODEL."
    }
    $map = @{}
    foreach ($line in Get-Content $Path) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) { continue }
        $idx = $trimmed.IndexOf("=")
        if ($idx -lt 1) { continue }
        $k = $trimmed.Substring(0, $idx).Trim()
        $v = $trimmed.Substring($idx + 1).Trim().Trim('"').Trim("'")
        $map[$k] = $v
    }
    return $map
}

$cfg = Read-DotEnv -Path $EnvFile
$ProjectId = $cfg["GCP_PROJECT_ID"]
$BucketName = $cfg["GCS_BUCKET"]
$BqDataset = if ($cfg.ContainsKey("BQ_DATASET") -and $cfg["BQ_DATASET"]) { $cfg["BQ_DATASET"] } else { "genealogy" }
$VertexLocation = if ($cfg.ContainsKey("VERTEX_LOCATION") -and $cfg["VERTEX_LOCATION"]) { $cfg["VERTEX_LOCATION"] } else { "global" }
$GeminiModel = if ($cfg.ContainsKey("GEMINI_MODEL") -and $cfg["GEMINI_MODEL"]) { $cfg["GEMINI_MODEL"] } else { "gemini-4-hydrogen" }
$GeminiDeepModel = if ($cfg.ContainsKey("GEMINI_DEEP_MODEL") -and $cfg["GEMINI_DEEP_MODEL"]) { $cfg["GEMINI_DEEP_MODEL"] } else { "gemini-4-neon" }

if (-not $ProjectId -or -not $BucketName) {
    throw "GCP_PROJECT_ID and GCS_BUCKET must be set in $EnvFile."
}

$SaEmail = "$ServiceAccountName@$ProjectId.iam.gserviceaccount.com"
$Mode = if ($Apply) { "APPLY" } else { "DRY-RUN" }

Write-Host "=== Ask Michael's Lore Cloud Run Deploy ($Mode) ==="
Write-Host "  Project:        $ProjectId"
Write-Host "  Region:         $Region"
Write-Host "  Service:        $ServiceName"
Write-Host "  Service Acct:   $SaEmail"
Write-Host "  BQ Dataset:     $BqDataset"
Write-Host "  GCS Bucket:     gs://$BucketName"
Write-Host "  Vertex Model:   $GeminiModel ($VertexLocation)"

function Invoke-Step {
    param([string]$Label, [scriptblock]$Action, [string]$DryRunText)
    if (-not $Apply) {
        Write-Host "[DRY-RUN] $Label -> $DryRunText"
        return
    }
    Write-Host "[RUN] $Label"
    & $Action
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed during: $Label (exit code $LASTEXITCODE)"
    }
}

# 1. Enable required Google Cloud APIs
$apis = @(
    "run.googleapis.com",
    "artifactregistry.googleapis.com",
    "cloudbuild.googleapis.com",
    "secretmanager.googleapis.com"
)
Invoke-Step -Label "Enable GCP APIs" `
    -DryRunText "gcloud services enable $($apis -join ' ') --project=$ProjectId" `
    -Action { & $GcloudExe services enable @apis --project=$ProjectId }

# 2. Ensure least-privilege Service Account exists
if (-not $Apply) {
    Write-Host "[DRY-RUN] Ensure service account $SaEmail exists"
} else {
    & $GcloudExe iam service-accounts describe $SaEmail --project=$ProjectId 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[RUN] Create service account $SaEmail"
        & $GcloudExe iam service-accounts create $ServiceAccountName `
            --display-name="Ask Michael's Lore Cloud Run SA" `
            --project=$ProjectId
        if ($LASTEXITCODE -ne 0) { throw "Failed to create service account." }
        # Brief pause for IAM propagation
        Start-Sleep -Seconds 5
    } else {
        Write-Host "[OK] Service account $SaEmail already exists."
    }
}

# 3. Bind minimal project-level IAM roles (read-only BigQuery + Vertex AI)
$projectRoles = @(
    "roles/bigquery.dataViewer",
    "roles/bigquery.jobUser",
    "roles/aiplatform.user"
)
foreach ($role in $projectRoles) {
    Invoke-Step -Label "Bind $role to $SaEmail" `
        -DryRunText "gcloud projects add-iam-policy-binding $ProjectId --member=serviceAccount:$SaEmail --role=$role" `
        -Action {
            & $GcloudExe projects add-iam-policy-binding $ProjectId `
                --member="serviceAccount:$SaEmail" `
                --role=$role `
                --quiet
        }
}

# 4. Bind bucket-scoped read-only GCS role
Invoke-Step -Label "Bind roles/storage.objectViewer on gs://$BucketName" `
    -DryRunText "gcloud storage buckets add-iam-policy-binding gs://$BucketName --member=serviceAccount:$SaEmail --role=roles/storage.objectViewer" `
    -Action {
        & $GcloudExe storage buckets add-iam-policy-binding "gs://$BucketName" `
            --member="serviceAccount:$SaEmail" `
            --role="roles/storage.objectViewer" `
            --quiet
    }

# 5. Ensure Secret Manager secrets exist and bind secretAccessor only to those 2 secrets
$secretsList = @("lore-family-passcode", "lore-session-secret")
foreach ($sec in $secretsList) {
    if (-not $Apply) {
        Write-Host "[DRY-RUN] Verify Secret Manager secret '$sec' and grant secretAccessor to $SaEmail"
    } else {
        & $GcloudExe secrets describe $sec --project=$ProjectId 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "Secret '$sec' does not exist in Secret Manager. Create it first with: gcloud secrets create $sec --project=$ProjectId"
        }
        & $GcloudExe secrets add-iam-policy-binding $sec `
            --project=$ProjectId `
            --member="serviceAccount:$SaEmail" `
            --role="roles/secretmanager.secretAccessor" `
            --quiet
        if ($LASTEXITCODE -ne 0) { throw "Failed to grant secretAccessor on $sec." }
    }
}

# 6. Deploy container to Cloud Run (us-central1 Always Free tier, max-instances=2)
$envVars = "GCP_PROJECT_ID=$ProjectId,BQ_DATASET=$BqDataset,GCS_BUCKET=$BucketName,VERTEX_LOCATION=$VertexLocation,GEMINI_MODEL=$GeminiModel,GEMINI_DEEP_MODEL=$GeminiDeepModel,COOKIE_SECURE=true"
$secretBindings = "FAMILY_PASSCODE=lore-family-passcode:latest,SESSION_SECRET=lore-session-secret:latest"

Invoke-Step -Label "Deploy $ServiceName to Cloud Run ($Region)" `
    -DryRunText "gcloud run deploy $ServiceName --source=apps/lore-explorer --region=$Region --project=$ProjectId --service-account=$SaEmail --min-instances=0 --max-instances=2 --memory=1Gi --cpu=1 --timeout=120 --allow-unauthenticated --set-env-vars=... --set-secrets=$secretBindings" `
    -Action {
        & $GcloudExe run deploy $ServiceName `
            --source="apps/lore-explorer" `
            --region=$Region `
            --project=$ProjectId `
            --service-account=$SaEmail `
            --min-instances=0 `
            --max-instances=2 `
            --memory=1Gi `
            --cpu=1 `
            --timeout=120 `
            --allow-unauthenticated `
            --set-env-vars=$envVars `
            --set-secrets=$secretBindings `
            --quiet
    }

Write-Host "=== Deploy Script Complete ($Mode) ==="
