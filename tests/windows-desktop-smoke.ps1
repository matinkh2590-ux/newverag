param(
    [Parameter(Mandatory = $true)]
    [string]$ExecutablePath
)

$ErrorActionPreference = "Stop"

if (!(Test-Path $ExecutablePath)) {
    throw "Desktop executable not found: $ExecutablePath"
}

Add-Type @"
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class VeragDesktopSmokeNative {
    [StructLayout(LayoutKind.Sequential)]
    public struct RECT {
        public int Left;
        public int Top;
        public int Right;
        public int Bottom;
    }

    [DllImport("user32.dll")]
    public static extern bool GetWindowRect(IntPtr hWnd, out RECT rect);

    [DllImport("user32.dll")]
    public static extern bool SetForegroundWindow(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool SetCursorPos(int x, int y);

    [DllImport("user32.dll")]
    public static extern void mouse_event(uint flags, uint dx, uint dy, uint data, UIntPtr extraInfo);

    [DllImport("user32.dll", SetLastError = true)]
    public static extern IntPtr SendMessageTimeout(
        IntPtr hWnd, uint message, UIntPtr wParam, IntPtr lParam,
        uint flags, uint timeout, out UIntPtr result
    );

    [DllImport("user32.dll")]
    public static extern bool IsHungAppWindow(IntPtr hWnd);

    [DllImport("user32.dll")]
    public static extern bool IsWindow(IntPtr hWnd);

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int maxCount);

    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    public static extern int GetClassName(IntPtr hWnd, StringBuilder className, int maxCount);

    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);
}
"@

$process = Start-Process -FilePath $ExecutablePath -PassThru
try {
    $deadline = (Get-Date).AddSeconds(30)
    do {
        Start-Sleep -Seconds 1
        $process.Refresh()
        if ($process.HasExited) {
            throw "Desktop application exited during startup (code: $($process.ExitCode))"
        }
        $handle = $process.MainWindowHandle
    } while (($handle -eq [IntPtr]::Zero) -and (Get-Date) -lt $deadline)

    if ($handle -eq [IntPtr]::Zero) {
        throw "Desktop window was not created within 30 seconds"
    }

    $rect = [VeragDesktopSmokeNative+RECT]::new()
    if (![VeragDesktopSmokeNative]::GetWindowRect($handle, [ref]$rect)) {
        throw "Could not read the desktop window bounds"
    }

    $windowTitle = [System.Text.StringBuilder]::new(512)
    $windowClass = [System.Text.StringBuilder]::new(256)
    [void][VeragDesktopSmokeNative]::GetWindowText($handle, $windowTitle, $windowTitle.Capacity)
    [void][VeragDesktopSmokeNative]::GetClassName($handle, $windowClass, $windowClass.Capacity)
    [uint32]$windowProcessId = 0
    [void][VeragDesktopSmokeNative]::GetWindowThreadProcessId($handle, [ref]$windowProcessId)
    Write-Host "Desktop PID=$($process.Id) HWND=$handle HWND-valid=$([VeragDesktopSmokeNative]::IsWindow($handle)) HWND-PID=$windowProcessId title='$windowTitle' class='$windowClass'"

    # Wait for the actual native message pump to become responsive. This is
    # readiness polling, not a fixed delay that can hide a permanently hung UI.
    $responsive = $false
    $lastWin32Error = 0
    $readyDeadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $readyDeadline) {
        $process.Refresh()
        if ($process.HasExited) {
            throw "Desktop application exited before its native window became responsive (code: $($process.ExitCode))"
        }
        $nativeResult = [UIntPtr]::Zero
        $response = [VeragDesktopSmokeNative]::SendMessageTimeout(
            $handle, 0x0000, [UIntPtr]::Zero, [IntPtr]::Zero, 0x0002, 1500, [ref]$nativeResult
        )
        if ($response -ne [IntPtr]::Zero) {
            $responsive = $true
            break
        }
        $lastWin32Error = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        Start-Sleep -Milliseconds 500
    }

    if (!$responsive) {
        $children = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
            Where-Object { $_.ParentProcessId -eq $process.Id } |
            Select-Object ProcessId, Name, CommandLine)
        $runtime = Get-ItemProperty "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\*" -ErrorAction SilentlyContinue |
            Where-Object { $_.name -match "WebView2 Runtime" } |
            Select-Object -First 1 name, pv
        throw "Desktop native window did not become responsive before any click. IsHung=$([VeragDesktopSmokeNative]::IsHungAppWindow($handle)); LastWin32Error=$lastWin32Error; Children=$($children | ConvertTo-Json -Compress); WebView2Runtime=$($runtime | ConvertTo-Json -Compress)"
    }

    $foreground = [VeragDesktopSmokeNative]::SetForegroundWindow($handle)
    Write-Host "Desktop native window is responsive; foreground=$foreground"
    $clickX = [Math]::Max($rect.Left + 20, $rect.Right - 24)
    $clickY = [Math]::Max($rect.Top + 60, $rect.Bottom - 24)
    Write-Host "Sending blank-area click at ($clickX,$clickY) within window bounds ($($rect.Left),$($rect.Top),$($rect.Right),$($rect.Bottom))"
    [void][VeragDesktopSmokeNative]::SetCursorPos($clickX, $clickY)
    [VeragDesktopSmokeNative]::mouse_event(0x0002, 0, 0, 0, [UIntPtr]::Zero)
    [VeragDesktopSmokeNative]::mouse_event(0x0004, 0, 0, 0, [UIntPtr]::Zero)

    Start-Sleep -Seconds 3
    $process.Refresh()
    if ($process.HasExited) {
        throw "Desktop application exited after a blank-area click (code: $($process.ExitCode))"
    }

    $nativeResult = [UIntPtr]::Zero
    $response = [VeragDesktopSmokeNative]::SendMessageTimeout(
        $handle, 0x0000, [UIntPtr]::Zero, [IntPtr]::Zero, 0x0002, 5000, [ref]$nativeResult
    )
    if ($response -eq [IntPtr]::Zero) {
        $lastWin32Error = [Runtime.InteropServices.Marshal]::GetLastWin32Error()
        throw "Desktop window stopped processing WM_NULL after the blank-area click. LastWin32Error=$lastWin32Error; IsHung=$([VeragDesktopSmokeNative]::IsHungAppWindow($handle))"
    }

    Write-Host "Desktop startup and blank-area click smoke test passed."
}
finally {
    $process.Refresh()
    if (!$process.HasExited) {
        Stop-Process -Id $process.Id -Force
    }
}
