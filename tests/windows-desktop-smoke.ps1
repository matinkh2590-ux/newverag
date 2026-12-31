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

    # Allow the WebView to finish rendering the dashboard before the first click.
    Start-Sleep -Seconds 8
    $process.Refresh()
    if ($process.HasExited) {
        throw "Desktop application exited while the dashboard was loading (code: $($process.ExitCode))"
    }

    $preResult = [UIntPtr]::Zero
    $preResponse = [VeragDesktopSmokeNative]::SendMessageTimeout(
        $handle, 0x0000, [UIntPtr]::Zero, [IntPtr]::Zero, 0x0002, 3000, [ref]$preResult
    )
    if ($preResponse -eq [IntPtr]::Zero) {
        throw "Desktop window was not responsive before the first click"
    }

    $foreground = [VeragDesktopSmokeNative]::SetForegroundWindow($handle)
    Write-Host "Desktop HWND=$handle foreground=$foreground"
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
    # IsHungAppWindow is a heuristic and can report false positives on
    # hosted CI desktops. Verify the actual message pump with a bounded
    # synchronous WM_NULL round trip instead.
    $nativeResult = [UIntPtr]::Zero
    $response = [VeragDesktopSmokeNative]::SendMessageTimeout(
        $handle, 0x0000, [UIntPtr]::Zero, [IntPtr]::Zero, 0x0002, 5000, [ref]$nativeResult
    )
    if ($response -eq [IntPtr]::Zero) {
        throw "Desktop window did not process WM_NULL after the blank-area click"
    }

    Write-Host "Desktop startup and blank-area click smoke test passed."
}
finally {
    $process.Refresh()
    if (!$process.HasExited) {
        Stop-Process -Id $process.Id -Force
    }
}
