$vsversion = "2022" # Change this to the version of Visual Studio you have installed
$vcbuild = Get-ChildItem -Path "C:\Program Files (x86)\Microsoft Visual Studio\$vsversion\BuildTools\VC\Tools\MSVC" -ErrorAction SilentlyContinue
$msbuild = Get-ChildItem -Path "C:\Program Files (x86)\Microsoft Visual Studio\$vsversion\BuildTools\MSBuild\Current\Bin" -ErrorAction SilentlyContinue
$msbuildPath = "C:\Program Files (x86)\Microsoft Visual Studio\$vsversion\BuildTools\MSBuild\Current\Bin\MSBuild.exe"

Write-Host "Checking for required tools..."
Write-Host "-------------------------------------------"


Start-Sleep -s 0.5
Write-Host -NoNewLine "MSBuildTools"
[Console]::SetCursorPosition(30, [Console]::CursorTop)
if ($msbuild -eq $null -or $vcbuild -eq $null) {
    Write-Host -ForegroundColor Blue "Installing..."
    Invoke-WebRequest -Uri "https://aka.ms/vs/17/release/vs_buildtools.exe" -OutFile "vs_buildtools.exe"
    .\vs_buildtools.exe --norestart --passive --includeRecommended --add Microsoft.VisualStudio.Workload.VCTools --add Microsoft.VisualStudio.Workload.MSBuildTools
    Write-Host "-------------------------------------------"
    Write-Host "Installation is in progress."
    Write-Host "Please use this command again after the installation is complete."
    exit 0
} else {
    $msbuild_version = Invoke-Expression -Command "& `"$msbuildPath`" /version" | Out-String
    $msbuild_version = [regex]::Match($msbuild_version, '\d+\.\d+\.\d+\.\d+').Value
    $msbuild_version = $msbuild_version.Trim()
    Write-Host -ForegroundColor Green "$msbuild_version"
}


Start-Sleep -s 0.5
Write-Host -NoNewLine "Python"
[Console]::SetCursorPosition(30, [Console]::CursorTop)
$python = Get-Command -Name "python" -ErrorAction SilentlyContinue
if ($python -eq $null -or $python.Path.EndsWith("WindowsApps\python.exe")) {
    Write-Host -ForegroundColor Blue "Installing..."
    Invoke-WebRequest -Uri "https://www.python.org/ftp/python/3.12.0/python-3.12.0-amd64.exe" -OutFile "python-3.12.0-amd64.exe"
    .\python-3.12.0-amd64.exe /quiet PrependPath=1 Include_test=0
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Failed to install Python... Exiting."
        exit $LASTEXITCODE
    } else {
        Write-Host "-------------------------------------------"
        Write-Host "Python has been installed."
        Write-Host "Please restart your terminal to apply changes."
        exit 0
    }
} else {
    $python_version = python --version
    $python_version = $python_version.Split(" ")[1]
    Write-Host -ForegroundColor Green "$python_version"
}


Start-Sleep -s 0.5
Write-Host -NoNewLine "pip"
[Console]::SetCursorPosition(30, [Console]::CursorTop)
$pip = Get-Command -Name "pip" -ErrorAction SilentlyContinue
if ($pip -eq $null) {
    Write-Host -NoNewLine -ForegroundColor Blue "Installing..."
    Invoke-WebRequest -Uri "https://bootstrap.pypa.io/get-pip.py" -OutFile "get-pip.py"
    python get-pip.py
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host -ForegroundColor Red "Failed to install pip... Exiting."
        exit $LASTEXITCODE
    }
}


$pip_latest_version = Invoke-WebRequest -Uri "https://pypi.org/pypi/pip/json" | ConvertFrom-Json
$pip_latest_version = $pip_latest_version.info.version
$pip_current_version = pip --version
$pip_current_version = $pip_current_version.Split(" ")[1]

if ($pip_latest_version -ne $pip_current_version) {
    Write-Host -NoNewLine -ForegroundColor Blue "Upgrading..."
    python -m pip install --upgrade pip > $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host ""
        Write-Host -ForegroundColor Red "Failed to install pip... Exiting."
        exit $LASTEXITCODE
    }
}

[Console]::SetCursorPosition(30, [Console]::CursorTop)
Write-Host -NoNewLine "                  "
[Console]::SetCursorPosition(30, [Console]::CursorTop)
Write-Host -ForegroundColor Green $pip_latest_version


Remove-Item -Path "vs_buildtools.exe" -ErrorAction SilentlyContinue
Remove-Item -Path "python-3.12.0-amd64.exe" -ErrorAction SilentlyContinue
Remove-Item -Path "get-pip.py" -ErrorAction SilentlyContinue


Start-Sleep -s 0.5
Write-Host ""
Write-Host "Installing requirements..."
Write-Host "-------------------------------------------"


$installed = pip freeze
$requirements = Get-Content -Path "requirements.txt"
foreach ($module in $requirements) {
    $version = $module.Split("==")[1]
    $module_name = $module.Split("==")[0]

    Write-Host -NoNewLine $module_name
    [Console]::SetCursorPosition(30, [Console]::CursorTop)

    if ($installed -notcontains $module) {
        pip install $module > $null 
        if ($LASTEXITCODE -ne 0) {
            Write-Host ""
            Write-Host -ForegroundColor Red "Install failed... Exiting."
            Write-Host $output
            exit $LASTEXITCODE
        }
    }
    $module = $module.Split("==")[0]
    Write-Host -ForegroundColor Green "$version"
}


if (-not (Test-Path -Path "credentials.json")) {
    Write-Host ""
    Write-Host -ForegroundColor Red "credentials.json not found... Exiting."
    exit 1
}


Start-Sleep -s 0.5
Write-Host ""
Write-Host "Starting bot..."
Write-Host "-------------------------------------------"

$restart = $false
do {
    if ($restart) {
        Write-Host ""
        Write-Host "Restarting bot..."
        Write-Host "-------------------------------------------"
    }
    python bot.py
    $restart = $true
} while ($LASTEXITCODE -eq 17)
