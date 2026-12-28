# Windows build and installer

The supported release artifact is a per-user Windows x64 installer.

## Local build (Windows)

1. Install Python 3.12 and Inno Setup 6.
2. From the repository root, run:

```powershell
python -m pip install ".[build]"
pyinstaller --noconfirm --clean VeragBusiness.spec
& "$env:ProgramFiles(x86)\Inno Setup 6\ISCC.exe" "installer/verag-business.iss"
```

3. The installer is written to `dist/installer/VeragBusiness-Setup-0.1.0.exe`.

The GitHub Actions workflow `Stage 3 Windows desktop package` builds the same artifact on a Windows runner and uploads it as a workflow artifact. A successful CI build verifies packaging and expected files; it does not replace installation and first-run testing on a physical Windows machine.


## Runtime prerequisite

The desktop shell uses pywebview on Windows. The target PC must have the Microsoft Edge WebView2 Evergreen Runtime available for the Edge Chromium backend. The installer currently packages the application and pywebview loader libraries, but does not embed or bootstrap the Evergreen Runtime; verify this prerequisite on the final customer installation image.
