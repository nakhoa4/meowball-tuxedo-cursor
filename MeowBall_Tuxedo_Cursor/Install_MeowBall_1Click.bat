@echo off
setlocal EnableExtensions

title Cai dat MeowBall Tuxedo Cursor (1-Click)

set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\MeowBall_Tuxedo_Cursor"
set "SCHEME_NAME=MeowBall Tuxedo"

echo ==================================================
echo   MEOWBALL TUXEDO CURSOR - CAI DAT 1-CLICK
echo ==================================================
echo.

for %%F in (MeowBall_Normal.ani MeowBall_Link.ani MeowBall_Working.ani MeowBall_Help.ani MeowBall_Text.cur) do (
    if not exist "%SRC%%%F" (
        echo [LOI] Khong tim thay file: %%F
        echo Hay giu file .bat nam chung thu muc voi cac file .ani/.cur!
        pause
        exit /b 1
    )
)

echo [1/3] Sao chep bo con tro vao: "%DEST%"
if not exist "%DEST%" mkdir "%DEST%"
for %%F in (MeowBall_Normal.ani MeowBall_Link.ani MeowBall_Working.ani MeowBall_Help.ani MeowBall_Text.cur) do (
    copy /Y "%SRC%%%F" "%DEST%\%%F" >nul
)

echo [2/3] Dang ky Scheme "%SCHEME_NAME%" trong Registry (HKCU)...
set "MB_DEST=%DEST%"
set "MB_SCHEME=%SCHEME_NAME%"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$dest = $env:MB_DEST; $name = $env:MB_SCHEME;" ^
    "$normal = Join-Path $dest 'MeowBall_Normal.ani';" ^
    "$help = Join-Path $dest 'MeowBall_Help.ani';" ^
    "$working = Join-Path $dest 'MeowBall_Working.ani';" ^
    "$text = Join-Path $dest 'MeowBall_Text.cur';" ^
    "$link = Join-Path $dest 'MeowBall_Link.ani';" ^
    "$schemePath = 'HKCU:\Control Panel\Cursors\Schemes';" ^
    "if (-not (Test-Path $schemePath)) { New-Item -Path $schemePath -Force | Out-Null };" ^
    "$schemeVal = ('{0},{1},{2},{2},,{3},,,,,,,,,{4}' -f $normal, $help, $working, $text, $link);" ^
    "New-ItemProperty -Path $schemePath -Name $name -PropertyType ExpandString -Value $schemeVal -Force | Out-Null;" ^
    "$curPath = 'HKCU:\Control Panel\Cursors';" ^
    "Set-ItemProperty -Path $curPath -Name '(Default)' -Value $name;" ^
    "Set-ItemProperty -Path $curPath -Name 'Scheme Source' -Value 1 -Type DWord;" ^
    "Set-ItemProperty -Path $curPath -Name 'CursorBaseSize' -Value 64 -Type DWord;" ^
    "New-Item -Path 'HKCU:\Software\Microsoft\Accessibility' -Force | Out-Null;" ^
    "New-ItemProperty -Path 'HKCU:\Software\Microsoft\Accessibility' -Name 'CursorSize' -PropertyType DWord -Value 3 -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Arrow' -PropertyType ExpandString -Value $normal -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Help' -PropertyType ExpandString -Value $help -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'AppStarting' -PropertyType ExpandString -Value $working -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Wait' -PropertyType ExpandString -Value $working -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'IBeam' -PropertyType ExpandString -Value $text -Force | Out-Null;" ^
    "New-ItemProperty -Path $curPath -Name 'Hand' -PropertyType ExpandString -Value $link -Force | Out-Null;" ^
    "Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class WinCur { [DllImport(\"user32.dll\", CharSet = CharSet.Unicode)] public static extern bool SystemParametersInfo(uint uiAction, uint uiParam, IntPtr pvParam, uint fWinIni); }';" ^
    "[void][WinCur]::SystemParametersInfo(0x2029, 0, [IntPtr]64, 0x03);" ^
    "$ok = [WinCur]::SystemParametersInfo(0x0057, 0, [IntPtr]::Zero, 0x02);" ^
    "if (-not $ok) { throw 'SystemParametersInfo(SPI_SETCURSORS) returned false.' }"

if errorlevel 1 (
    echo [LOI] Khong the cap nhat Registry hoac lam moi con tro Windows.
    pause
    exit /b 1
)

echo [3/3] Da kich hoat con tro ngay lap tuc!
echo.
echo Hoan tat! Chuc ban vui ve voi MeowBall Tuxedo Cursor!
echo (De go cai dat va ve mac dinh Windows, chay file Uninstall_MeowBall.bat)
echo.
pause
