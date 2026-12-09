# Sao lưu định kỳ cho bản KHÔNG dùng Docker (Windows, Task Scheduler).
# Mỗi bản: dacsan-YYYYmmdd-HHMMSS.tar.gz gồm db.dump (pg_dump -Fc), media\, private\ (cùng định dạng bản Docker).
#
# Cài lịch (sau khi đã chạy deploy\windows\deploy.ps1, PowerShell "Run as administrator"):
#   powershell -ExecutionPolicy Bypass -File deploy\windows\backup.ps1 install
# Sao lưu ngay:   Start-ScheduledTask -TaskName DacSan-Backup
# Xem log:        <BACKUP_DIR>\backup.log
# Gỡ lịch:        Unregister-ScheduledTask -TaskName DacSan-Backup
#
# Tùy chỉnh trong deploy\windows\.env rồi chạy lại "install":
#   BACKUP_DIR=C:\dacsan\backups   BACKUP_DAY=7 (1 = thứ Hai … 7 = Chủ nhật; 0 = hằng ngày)
#   BACKUP_AT=02:00                BACKUP_KEEP_DAYS=60
#   PG_BIN=C:\Program Files\PostgreSQL\16\bin   (chỉ cần khi script không tự tìm thấy pg_dump)
#
# Bản sao lưu nằm CÙNG máy và chứa toàn bộ dữ liệu: hãy định kỳ chép sang nơi khác, giữ kín.
#
# KHÔI PHỤC (ghi đè dữ liệu đang chạy, làm cẩn thận; PowerShell "Run as administrator"):
#   Stop-ScheduledTask DacSan-Web; Stop-ScheduledTask DacSan-Backend
#   (kiểm tra Task Manager, tắt python.exe / node.exe của website nếu còn)
#   mkdir C:\khoi-phuc; tar -xzf <bản sao lưu> -C C:\khoi-phuc
#   psql -U postgres -c "ALTER DATABASE dacsan RENAME TO dacsan_cu;"
#   psql -U postgres -c "CREATE DATABASE dacsan OWNER dacsan;"
#   pg_restore -U postgres --no-owner --role=dacsan -d dacsan C:\khoi-phuc\db.dump
#   Copy-Item C:\khoi-phuc\media\* C:\dacsan\data\media -Recurse -Force
#   Copy-Item C:\khoi-phuc\private\* C:\dacsan\data\private -Recurse -Force
#   Start-ScheduledTask DacSan-Backend; Start-ScheduledTask DacSan-Web
#   Kiểm tra website ổn rồi mới xóa database dacsan_cu và thư mục C:\khoi-phuc.
param([ValidateSet('install', 'run')][string]$Action)

$ErrorActionPreference = 'Stop'
$ScriptDir = $PSScriptRoot
$TaskName = 'DacSan-Backup'
# bản đã cài đọc backup.env nằm cạnh nó; chạy từ mã nguồn thì đọc deploy\windows\.env
$EnvFile = Join-Path $ScriptDir 'backup.env'
if (-not (Test-Path $EnvFile)) { $EnvFile = Join-Path $ScriptDir '.env' }

function Stop-Backup($m) { throw $m }
function Assert-Admin {
    $p = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        Stop-Backup 'Hãy mở PowerShell bằng "Run as administrator".'
    }
}

if (-not $Action) { Stop-Backup 'Cách dùng: backup.ps1 install | run' }
if (-not (Test-Path $EnvFile)) { Stop-Backup "Không thấy $EnvFile (hãy chạy deploy\windows\deploy.ps1 trước)" }

$cfg = @{}
foreach ($line in Get-Content $EnvFile -Encoding UTF8) {
    if ($line -match '^\s*([A-Z_]+)=(.*)$') { $cfg[$Matches[1]] = $Matches[2] }
}
function Get-Cfg($key, $default = '') { if ($cfg[$key]) { $cfg[$key] } else { $default } }

$AppDir = Get-Cfg 'APP_DIR' 'C:\dacsan\app'
$DataDir = Get-Cfg 'DATA_DIR' 'C:\dacsan\data'
$BackupDir = (Get-Cfg 'BACKUP_DIR' 'C:\dacsan\backups').TrimEnd('\')
$Day = Get-Cfg 'BACKUP_DAY' '7'
$At = Get-Cfg 'BACKUP_AT' '02:00'
$KeepDays = Get-Cfg 'BACKUP_KEEP_DAYS' '60'
if ($BackupDir -notmatch '^[A-Za-z]:\\[^\\]+') { Stop-Backup "BACKUP_DIR phải là một thư mục con, ví dụ C:\dacsan\backups" }
if ("$BackupDir\".StartsWith("$($DataDir.TrimEnd('\'))\", [StringComparison]::OrdinalIgnoreCase)) {
    Stop-Backup 'BACKUP_DIR không được nằm trong DATA_DIR'
}
if ($Day -notmatch '^[0-7]$') { Stop-Backup 'BACKUP_DAY phải từ 0 đến 7' }
if ($At -notmatch '^([01]\d|2[0-3]):[0-5]\d$') { Stop-Backup 'BACKUP_AT phải có dạng HH:MM' }
if ($KeepDays -notmatch '^[1-9]\d*$') { Stop-Backup 'BACKUP_KEEP_DAYS phải là số nguyên dương' }

function Find-PgDump {
    $bin = Get-Cfg 'PG_BIN'
    if (-not $bin) {
        $bin = Get-ChildItem "$env:ProgramFiles\PostgreSQL\*\bin" -Directory -ErrorAction SilentlyContinue |
            Sort-Object { [int]($_.Parent.Name -replace '\D.*$') } -Descending |
            Select-Object -First 1 -ExpandProperty FullName
    }
    $cmd = if ($bin) { Get-Command (Join-Path $bin 'pg_dump') -ErrorAction SilentlyContinue }
    else { Get-Command pg_dump -ErrorAction SilentlyContinue }
    if (-not $cmd) { Stop-Backup 'Không tìm thấy pg_dump. Đặt PG_BIN trong deploy\windows\.env.' }
    $cmd.Source
}

# Thư mục mới tạo chỉ Administrators và SYSTEM đọc được; thư mục có sẵn thì giữ nguyên quyền
function New-PrivateDir($path) {
    if (Test-Path $path) { return }
    New-Item -ItemType Directory -Force $path | Out-Null
    & icacls $path /inheritance:r /grant:r '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' /Q | Out-Null
}

function Install-Schedule {
    Assert-Admin
    $null = Find-PgDump
    if (-not (Test-Path $AppDir)) { Stop-Backup "Chưa thấy $AppDir. Hãy chạy deploy\windows\deploy.ps1 trước." }
    New-PrivateDir $BackupDir
    # chép sang APP_DIR (chỉ quản trị viên ghi được): lịch chạy bằng SYSTEM không được trỏ vào mã nguồn
    $dest = Join-Path $AppDir 'backup'
    New-Item -ItemType Directory -Force $dest | Out-Null
    Copy-Item $PSCommandPath (Join-Path $dest 'backup.ps1') -Force
    Copy-Item $EnvFile (Join-Path $dest 'backup.env') -Force

    $time = [datetime]::ParseExact($At, 'HH:mm', $null)
    $trigger = if ($Day -eq '0') { New-ScheduledTaskTrigger -Daily -At $time }
    else {
        $dayName = [DayOfWeek]([int]$Day % 7)   # 7 -> Sunday
        New-ScheduledTaskTrigger -Weekly -DaysOfWeek $dayName -At $time
    }
    $task = @{
        TaskName  = $TaskName
        Action    = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
            -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$dest\backup.ps1`" run"
        Trigger   = $trigger
        Principal = New-ScheduledTaskPrincipal -UserId 'NT AUTHORITY\SYSTEM' -LogonType ServiceAccount
        # StartWhenAvailable: máy tắt đúng giờ hẹn thì chạy bù khi bật lại
        Settings  = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
            -RestartCount 3 -RestartInterval (New-TimeSpan -Hours 1)
    }
    Register-ScheduledTask @task -Force | Out-Null

    Write-Host "Đã cài lịch sao lưu, lưu vào $BackupDir. Chạy thử ngay..."
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$dest\backup.ps1" run
    if ($LASTEXITCODE -ne 0) { Stop-Backup "Sao lưu thử thất bại. Xem $BackupDir\backup.log" }
}

function Invoke-Backup {
    New-PrivateDir $BackupDir
    $log = Join-Path $BackupDir 'backup.log'
    function Write-Log($m) {
        $text = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $m"
        Add-Content -Path $log -Value $text -Encoding UTF8
        Write-Host $text
    }
    $ts = Get-Date -Format 'yyyyMMdd-HHmmss'
    $name = "dacsan-$ts.tar.gz"
    $work = Join-Path $BackupDir ".work-$ts"
    $partial = Join-Path $BackupDir ".$name"
    try {
        $pgDump = Find-PgDump
        $tar = Join-Path $env:SystemRoot 'System32\tar.exe'
        foreach ($d in 'media', 'private') {
            if (-not (Test-Path (Join-Path $DataDir $d))) { Stop-Backup "Không thấy $DataDir\$d" }
        }
        New-Item -ItemType Directory $work | Out-Null

        # database trước, tệp sau: tệp mới tải lên trong lúc sao lưu chỉ bị thừa, không bị thiếu
        $env:PGPASSWORD = Get-Cfg 'POSTGRES_PASSWORD'
        & $pgDump -h (Get-Cfg 'POSTGRES_HOST' '127.0.0.1') -p (Get-Cfg 'POSTGRES_PORT' '5432') `
            -U (Get-Cfg 'POSTGRES_USER' 'dacsan') -d (Get-Cfg 'POSTGRES_DB' 'dacsan') -Fc -f (Join-Path $work 'db.dump')
        if ($LASTEXITCODE -ne 0) { Stop-Backup "pg_dump thất bại (mã $LASTEXITCODE)" }

        & $tar -czf $partial -C $work db.dump -C $DataDir media private
        if ($LASTEXITCODE -ne 0) { Stop-Backup "Nén tệp thất bại (mã $LASTEXITCODE)" }
        & $tar -tzf $partial | Out-Null
        if ($LASTEXITCODE -ne 0) { Stop-Backup 'Tệp nén bị hỏng' }
        Move-Item $partial (Join-Path $BackupDir $name)   # tên cuối chỉ xuất hiện khi tệp đã hoàn chỉnh
        Write-Log "Sao lưu thành công: $name ($((Get-Item (Join-Path $BackupDir $name)).Length) byte)"

        # chỉ dọn bản cũ sau khi đã có bản mới: sao lưu lỗi kéo dài cũng không làm mất bản cũ
        $cutoff = (Get-Date).AddDays(-[int]$KeepDays)
        Get-ChildItem $BackupDir -File |
            Where-Object { $_.Name -match '^dacsan-\d{8}-\d{6}\.tar\.gz$' -and $_.LastWriteTime -lt $cutoff } |
            ForEach-Object { Remove-Item $_.FullName -Force; Write-Log "Xóa bản quá $KeepDays ngày: $($_.Name)" }
    } catch {
        Write-Log "LỖI: $($_.Exception.Message)"
        exit 1
    } finally {
        $env:PGPASSWORD = $null
        foreach ($p in $work, $partial) { if (Test-Path $p) { Remove-Item $p -Recurse -Force } }
    }
}

if ($Action -eq 'install') { Install-Schedule } else { Invoke-Backup }
