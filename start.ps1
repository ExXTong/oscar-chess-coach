$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$Url = "http://localhost:8765"

Write-Host "正在启动 Oscar Chess Coach（首次唤醒 Hexagon NPU 约需 4 秒，请稍候）..." -ForegroundColor Cyan

# 在后台等待端口真正就绪后再自动打开 Edge，避免“网页先开、服务还没编译完 NPU”导致连接被拒
$waitJob = Start-Job -ScriptBlock {
    param($TargetUrl)
    for ($i = 0; $i -lt 40; $i++) {
        try {
            $tcp = New-Object System.Net.Sockets.TcpClient
            $tcp.Connect("127.0.0.1", 8765)
            $tcp.Close()
            Start-Process $TargetUrl
            break
        } catch {
            Start-Sleep -Milliseconds 300
        }
    }
} -ArgumentList $Url

Write-Host "服务地址: $Url （使用 localhost 自动绕过系统代理）" -ForegroundColor Green
& $PythonExe -m uvicorn backend.server:app --app-dir $ProjectRoot --host 127.0.0.1 --port 8765
