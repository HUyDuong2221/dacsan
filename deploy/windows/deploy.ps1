# Triển khai Đặc san KH&PT lên máy Windows KHÔNG dùng Docker (Task Scheduler, tự chạy khi máy khởi động).
#
# Cần cài sẵn:
#   - Python 3.10–3.13  (khi cài chọn "Install for all users" và "Add to PATH")
#   - Node.js 20.9+     (bản cài .msi)
#   - PostgreSQL 13 trở lên (bản cài EDB)
#
# Tạo database một lần trong "SQL Shell (psql)" (mật khẩu phải trùng POSTGRES_PASSWORD trong deploy\windows\.env):
#   CREATE USER dacsan WITH PASSWORD 'mat-khau-db';
#   CREATE DATABASE dacsan OWNER dacsan;
#
# Chạy trong PowerShell mở bằng "Run as administrator" (lần đầu tạo deploy\windows\.env rồi dừng để bạn sửa):
#   powershell -ExecutionPolicy Bypass -File deploy\windows\deploy.ps1
# Cập nhật:  git pull  rồi chạy lại lệnh trên
# Xem log:   <APP_DIR>\logs
#
# Chưa có khi không dùng Docker: sao lưu/khôi phục trong trang quản trị (tự tắt). Cài sao lưu định kỳ bằng:
#   powershell -ExecutionPolicy Bypass -File deploy\windows\backup.ps1 install
# Quét mã độc chỉ bật khi tự cài clamd và đặt CLAMAV_HOST=127.0.0.1.

$ErrorActionPreference = 'Stop'
$ScriptDir = $PSScriptRoot
$Root = Split-Path (Split-Path $ScriptDir -Parent) -Parent
$EnvFile = Join-Path $ScriptDir '.env'
$ServiceSid = '*S-1-5-19'   # tài khoản LOCAL SERVICE (quyền thấp)
$Tasks = 'DacSan-Backend', 'DacSan-Web'

function Write-Step($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function Stop-Deploy($m) { Write-Host "LỖI: $m" -ForegroundColor Red; exit 1 }
function Assert-LastExit($what) { if ($LASTEXITCODE -ne 0) { Stop-Deploy "$what thất bại (mã $LASTEXITCODE)" } }
function Save-Utf8($path, $text) { [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding($true))) }

$admin = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $admin.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Stop-Deploy 'Hãy mở PowerShell bằng "Run as administrator".'
}

# ---------- cấu hình ----------
if (-not (Test-Path $EnvFile)) {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $secret = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    Save-Utf8 $EnvFile @"
# Cấu hình triển khai không dùng Docker. Sửa các giá trị "doi-..." rồi chạy lại script.
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
POSTGRES_USER=dacsan
POSTGRES_PASSWORD=doi-mat-khau-db
POSTGRES_DB=dacsan

JWT_SECRET=$secret
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=doi-mat-khau-admin
SEED_DEMO=false
ALLOW_REGISTER=false
# Phiên đăng nhập quản trị hết hạn sau chừng này phút không thao tác (mặc định 60)
SESSION_IDLE_MINUTES=60
# Số lần tải tệp lên tối đa của mỗi tài khoản trong 15 phút (mặc định 30). Mỗi ảnh chèn vào bài, kể cả ảnh trong tệp
# Word nhập vào, tính là một lần: tăng lên nếu biên tập viên hay đưa bài nhiều ảnh.
UPLOAD_LIMIT=30
# Tài khoản có quyền nhạy cảm (quản lý người dùng, vai trò, sao lưu, email) phải bật xác thực hai lớp mới dùng được
# trang quản trị. false = không bắt buộc (không khuyến nghị).
REQUIRE_2FA=true

WEB_PORT=3000
BACKEND_PORT=8000
# Địa chỉ website công khai, dùng tạo link trong email
# Để trống = http://localhost:<WEB_PORT>. Có tên miền thì bỏ dấu # và điền, vd. https://dacsan.example.vn
# SITE_URL=
# 1 nếu có reverse proxy (IIS/nginx/Caddy) phía trước ghi X-Forwarded-For; 0 nếu người dùng vào thẳng cổng web
FORWARDED_HOPS=0

# Email. Để trống SMTP_HOST thì thư chỉ lưu ở admin › Hộp thư đi, không gửi.
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_SECURITY=starttls
BACKUP_ALERT_EMAILS=
ASSISTANT_ENABLED=false
SEO_INDEXING=false
SEARCH_RATE_LIMIT=60
CHAT_RATE_LIMIT=30
SUBMISSION_NOTIFY_EMAILS=

CLAMAV_HOST=
CLAMAV_FAIL_OPEN=false

# Sao lưu định kỳ (backup script): ngày 1 = thứ Hai … 7 = Chủ nhật, 0 = hằng ngày
BACKUP_DIR=C:\dacsan\backups
BACKUP_DAY=7
BACKUP_AT=02:00
BACKUP_KEEP_DAYS=60

# Nơi cài chương trình và nơi lưu ảnh, PDF, bản thảo
APP_DIR=C:\dacsan\app
DATA_DIR=C:\dacsan\data
"@
    Write-Host "Đã tạo $EnvFile. Hãy sửa file này rồi chạy lại script."
    exit 0
}

$cfg = @{}
foreach ($line in Get-Content $EnvFile -Encoding UTF8) {
    if ($line -match '^\s*([A-Z_]+)=(.*)$') { $cfg[$Matches[1]] = $Matches[2] }
}
function Get-Cfg($key, $default = '') { if ($cfg[$key]) { $cfg[$key] } else { $default } }

foreach ($k in 'POSTGRES_PASSWORD', 'JWT_SECRET', 'ADMIN_EMAIL', 'ADMIN_PASSWORD') {
    if (-not $cfg[$k]) { Stop-Deploy "Thiếu $k trong $EnvFile" }
    if ($cfg[$k] -like 'doi-*') { Stop-Deploy "Hãy đổi giá trị $k trong $EnvFile" }
}

$AppDir = Get-Cfg 'APP_DIR' 'C:\dacsan\app'
$DataDir = Get-Cfg 'DATA_DIR' 'C:\dacsan\data'
$WebPort = Get-Cfg 'WEB_PORT' '3000'
$BackendPort = Get-Cfg 'BACKEND_PORT' '8000'
$ApiUrl = "http://127.0.0.1:$BackendPort"
foreach ($d in $AppDir, $DataDir) {
    if ($d -notmatch '^[A-Za-z]:\\[^\\]+') { Stop-Deploy "Đường dẫn không hợp lệ: '$d' (ví dụ đúng: C:\dacsan\app)" }
}

# ---------- kiểm tra phần mềm ----------
Write-Step 'Kiểm tra phần mềm'
foreach ($c in 'python', 'node', 'npm') {
    if (-not (Get-Command $c -ErrorAction SilentlyContinue)) { Stop-Deploy "Chưa cài $c (hoặc chưa có trong PATH)" }
}
$PyBase = (& python -c "import sys; print(sys.base_prefix)"); Assert-LastExit 'python'
& python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,13) else 1)"
if ($LASTEXITCODE -ne 0) { Stop-Deploy 'Cần Python 3.10–3.13' }
$NodeExe = (Get-Command node).Source
foreach ($p in $PyBase, $NodeExe) {
    if ($p -like "$env:SystemDrive\Users\*") {
        Stop-Deploy "'$p' nằm trong thư mục người dùng, tài khoản dịch vụ không đọc được. Hãy cài cho mọi người dùng (all users)."
    }
}
if ([version](& node -p "process.versions.node") -lt [version]'20.9.0') { Stop-Deploy 'Cần Node.js 20.9 trở lên (khuyên dùng 22)' }

# ---------- build frontend (bản đang chạy không bị ảnh hưởng) ----------
Write-Step 'Build frontend'
Push-Location (Join-Path $Root 'frontend')
try {
    & npm ci; Assert-LastExit 'npm ci'
    if (Test-Path .next) { Remove-Item .next -Recurse -Force }
    $env:API_INTERNAL_URL = $ApiUrl   # địa chỉ backend được ghi cứng lúc build
    $env:NEXT_TELEMETRY_DISABLED = '1'
    & npm run build; Assert-LastExit 'npm run build'
} finally { Pop-Location }

# ---------- cài đặt ----------
Write-Step 'Dừng dịch vụ cũ (nếu có)'
foreach ($t in $Tasks) {
    if (Get-ScheduledTask -TaskName $t -ErrorAction SilentlyContinue) { Stop-ScheduledTask -TaskName $t }
}
# tiến trình con có thể còn sống sau khi dừng task
Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='node.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine.Contains("$AppDir\") } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Seconds 2

Write-Step 'Tạo thư mục'
foreach ($d in "$AppDir\backend", "$AppDir\logs", "$DataDir\media", "$DataDir\private") {
    New-Item -ItemType Directory -Force $d | Out-Null
}

Write-Step 'Cài backend'
if (Test-Path "$AppDir\backend\app") { Remove-Item "$AppDir\backend\app" -Recurse -Force }
Copy-Item "$Root\backend\app" "$AppDir\backend\app" -Recurse
Copy-Item "$Root\backend\alembic.ini", "$Root\backend\requirements.txt" "$AppDir\backend"
Get-ChildItem "$AppDir\backend" -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force
$VenvPy = "$AppDir\venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) { & python -m venv "$AppDir\venv"; Assert-LastExit 'Tạo venv' }
& $VenvPy -m pip install --quiet --upgrade pip; Assert-LastExit 'Nâng cấp pip'
& $VenvPy -m pip install --quiet -r "$AppDir\backend\requirements.txt"; Assert-LastExit 'pip install'

Write-Step 'Cài frontend'
if (Test-Path "$AppDir\web") { Remove-Item "$AppDir\web" -Recurse -Force }
Copy-Item "$Root\frontend\.next\standalone" "$AppDir\web" -Recurse
New-Item -ItemType Directory -Force "$AppDir\web\.next" | Out-Null
Copy-Item "$Root\frontend\.next\static" "$AppDir\web\.next\static" -Recurse
Copy-Item "$Root\frontend\public" "$AppDir\web\public" -Recurse
New-Item -ItemType Directory -Force "$AppDir\web\.next\cache" | Out-Null

# ---------- biến môi trường và tệp chạy ----------
Write-Step 'Ghi cấu hình dịch vụ'
$user = [Uri]::EscapeDataString((Get-Cfg 'POSTGRES_USER' 'dacsan'))
$pass = [Uri]::EscapeDataString($cfg['POSTGRES_PASSWORD'])
$dbUrl = "postgresql+psycopg://${user}:${pass}@$(Get-Cfg 'POSTGRES_HOST' '127.0.0.1'):$(Get-Cfg 'POSTGRES_PORT' '5432')/$(Get-Cfg 'POSTGRES_DB' 'dacsan')"

$backendEnv = [ordered]@{
    DATABASE_URL     = $dbUrl
    JWT_SECRET       = $cfg['JWT_SECRET']
    ADMIN_EMAIL      = $cfg['ADMIN_EMAIL']
    ADMIN_PASSWORD   = $cfg['ADMIN_PASSWORD']
    SEED_DEMO        = Get-Cfg 'SEED_DEMO' 'false'
    ALLOW_REGISTER   = Get-Cfg 'ALLOW_REGISTER' 'false'
    SESSION_IDLE_MINUTES = Get-Cfg 'SESSION_IDLE_MINUTES' '60'
    UPLOAD_LIMIT     = Get-Cfg 'UPLOAD_LIMIT' '30'
    REQUIRE_2FA      = Get-Cfg 'REQUIRE_2FA' 'true'
    FORWARDED_HOPS   = Get-Cfg 'FORWARDED_HOPS' '0'
    SMTP_HOST        = Get-Cfg 'SMTP_HOST'
    SMTP_PORT        = Get-Cfg 'SMTP_PORT' '587'
    SMTP_USER        = Get-Cfg 'SMTP_USER'
    SMTP_PASSWORD    = Get-Cfg 'SMTP_PASSWORD'
    SMTP_FROM        = Get-Cfg 'SMTP_FROM'
    SMTP_SECURITY    = Get-Cfg 'SMTP_SECURITY' 'starttls'
    BACKUP_ALERT_EMAILS = Get-Cfg 'BACKUP_ALERT_EMAILS'
    ASSISTANT_ENABLED = Get-Cfg 'ASSISTANT_ENABLED' 'false'
    SEARCH_RATE_LIMIT = Get-Cfg 'SEARCH_RATE_LIMIT' '60'
    CHAT_RATE_LIMIT = Get-Cfg 'CHAT_RATE_LIMIT' '30'
    SEO_INDEXING = Get-Cfg 'SEO_INDEXING' 'false'
    SUBMISSION_NOTIFY_EMAILS = Get-Cfg 'SUBMISSION_NOTIFY_EMAILS'
    SITE_URL         = Get-Cfg 'SITE_URL' "http://localhost:$WebPort"
    CLAMAV_HOST      = Get-Cfg 'CLAMAV_HOST'
    CLAMAV_FAIL_OPEN = Get-Cfg 'CLAMAV_FAIL_OPEN' 'false'
    MEDIA_DIR        = "$DataDir\media"
    PRIVATE_DIR      = "$DataDir\private"
    # thư mục này cố ý không tạo: trang quản trị sẽ ẩn chức năng sao lưu (vốn cần container Docker)
    BACKUP_DIR       = "$DataDir\backups-khong-dung"
    PYTHONUNBUFFERED = '1'
    PYTHONUTF8       = '1'
}
$webEnv = [ordered]@{
    NODE_ENV                = 'production'
    NEXT_TELEMETRY_DISABLED = '1'
    HOSTNAME                = '0.0.0.0'
    PORT                    = $WebPort
    API_INTERNAL_URL        = $ApiUrl
}

function Save-Runner($name, $envMap, $exe, $arguments, $workDir) {
    $q = { param($s) "'" + ([string]$s).Replace("'", "''") + "'" }
    $lines = @('# Tệp do deploy.ps1 tạo, đừng sửa tay.')
    foreach ($k in $envMap.Keys) { $lines += "`$env:$k = $(& $q $envMap[$k])" }
    $lines += @"
`$log = $(& $q "$AppDir\logs\$name")
while (`$true) {
    foreach (`$f in "`$log.log", "`$log.err.log") { if (Test-Path `$f) { Move-Item `$f "`$f.cu" -Force } }
    Start-Process -FilePath $(& $q $exe) -ArgumentList $(& $q $arguments) -WorkingDirectory $(& $q $workDir) ``
        -NoNewWindow -Wait -RedirectStandardOutput "`$log.log" -RedirectStandardError "`$log.err.log"
    Start-Sleep -Seconds 5   # tiến trình thoát thì chạy lại
}
"@
    Save-Utf8 "$AppDir\run-$name.ps1" ($lines -join "`r`n")
}

# chỉ 1 tiến trình backend (bộ đếm giới hạn nằm trong bộ nhớ), chỉ nghe trên localhost
Save-Runner 'backend' $backendEnv $VenvPy "-m uvicorn app.main:app --host 127.0.0.1 --port $BackendPort" "$AppDir\backend"
Save-Runner 'web' $webEnv $NodeExe "`"$AppDir\web\server.js`"" "$AppDir\web"

# quyền: tệp chạy chứa mật khẩu nên chỉ Administrators, SYSTEM và LOCAL SERVICE đọc được
& icacls $AppDir /inheritance:r /grant:r '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' "${ServiceSid}:(OI)(CI)RX" /Q | Out-Null
Assert-LastExit 'icacls APP_DIR'
& icacls $DataDir /inheritance:r /grant:r '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' "${ServiceSid}:(OI)(CI)M" /Q | Out-Null
Assert-LastExit 'icacls DATA_DIR'
foreach ($d in "$AppDir\logs", "$AppDir\web\.next") {
    & icacls $d /grant "${ServiceSid}:(OI)(CI)M" /Q | Out-Null
    Assert-LastExit "icacls $d"
}

# ---------- đăng ký tác vụ ----------
Write-Step 'Đăng ký và khởi động dịch vụ'
$principal = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\LOCALSERVICE' -LogonType ServiceAccount
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
foreach ($t in $Tasks) {
    $name = $t.Split('-')[1].ToLower()
    $action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
        -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$AppDir\run-$name.ps1`""
    Register-ScheduledTask -TaskName $t -Action $action -Trigger (New-ScheduledTaskTrigger -AtStartup) `
        -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $t
}

function Wait-Url($url) {
    foreach ($i in 1..60) {
        try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 10 | Out-Null; return $true } catch { Start-Sleep -Seconds 2 }
    }
    return $false
}
if (-not (Wait-Url "$ApiUrl/api/health")) { Stop-Deploy "Backend không khởi động được. Xem $AppDir\logs\backend.err.log" }
if (-not (Wait-Url "http://127.0.0.1:$WebPort/")) { Stop-Deploy "Web không khởi động được. Xem $AppDir\logs\web.err.log" }

Write-Host "`nXong. Website: http://localhost:$WebPort   Quản trị: /admin" -ForegroundColor Green
Write-Host "Cho máy khác truy cập, mở cổng tường lửa:"
Write-Host "  New-NetFirewallRule -DisplayName 'DacSan Web' -Direction Inbound -Protocol TCP -LocalPort $WebPort -Action Allow"
