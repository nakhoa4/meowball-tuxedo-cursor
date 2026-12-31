@echo off
setlocal EnableExtensions

title Go cai dat MeowBall Tuxedo Cursor

set "DEST=%LOCALAPPDATA%\MeowBall_Tuxedo_Cursor"
set "SCHEME_NAME=MeowBall Tuxedo"

echo ==================================================
echo   MEOWBALL TUXEDO CURSOR - KHOI PHUC MAC DINH
echo ==================================================
echo.

echo [1/2] Khoi phuc bo con tro Windows Default (Aero)...
set "MB_SCHEME=%SCHEME_NAME%"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$name = $env:MB_SCHEME;" ^
    "$schemePath = 'HKCU:\Control Panel\Cursors\Schemes';" ^
    "if (Test-Path $schemePath) { Remove-ItemProperty -Path $schemePath -Name $name -ErrorAction SilentlyContinue };" ^
    "$w = Join-Path $env:SystemRoot 'cursors';" ^
    "$curPath = 'HKCU:\Control Panel\Cursors';" ^
    "Set-ItemProperty -Path $curPath -Name '(Default)' -Value 'Windows Default';" ^
    "Set-ItemProperty -Path $curPath -Name 'Scheme Source' -Value 2 -Type DWord;" ^
    "Set-ItemProperty -Path $curPath -Name 'CursorBaseSize' -Value 32 -Type DWord;" ^
    "if (Test-Path 'HKCU:\Software\Microsoft\Accessibility') { Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Accessibility' -Name 'CursorSize' -Value 1 -Type DWord -ErrorAction SilentlyContinue };" ^
    "New-ItemProperty -Path $curPath -Name 'Arrow' -PropertyType ExpandString -Value (Join-Path $w 'aero_arrow.cur') -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Help' -PropertyType ExpandString -Value (Join-Path $w 'aero_helpsel.cur') -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'AppStarting' -PropertyType ExpandString -Value (Join-Path $w 'aero_working.ani') -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Wait' -PropertyType ExpandString -Value (Join-Path $w 'aero_busy.ani') -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'IBeam' -PropertyType String -Value '' -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Hand' -PropertyType ExpandString -Value (Join-Path $w 'aero_link.cur') -Force | Out-Null;" ^
    "Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class WinCur { [DllImport(\"user32.dll\", CharSet = CharSet.Unicode)] public static extern bool SystemParametersInfo(uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni); }';" ^
    "[void][WinCur]::SystemParametersInfo(0x2029, 0, [IntPtr]32, 0x03);" ^
    "[void][WinCur]::SystemParametersInfo(0x0057, 0, [IntPtr]::Zero, 0x02);"

echo [2/2] Xoa thu muc du lieu "%DEST%"...
if exist "%DEST%" rmdir /S /Q "%DEST%"

echo.
echo Hoan tat! Con tro chuot da tro ve Windows Default.
echo.
pause
