; Cursor Shuffle NSIS Installer Script
; Builds a modern Windows installer with per-user installation

!include "LogicLib.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!include "WinMessages.nsh"

;--------------------------------------------------------------------
; Configuration
;--------------------------------------------------------------------
!define APP_NAME "Cursor Shuffle"
!define APP_ID "io.github.tx207.cursor-shuffle"
!define PUBLISHER "tx207"
!define WEBSITE "https://github.com/tx207/cursor-shuffle"
!define VERSION "1.1.0"
!define ARCH "x64"

;--------------------------------------------------------------------
; Basic Installer Settings
;--------------------------------------------------------------------
Name "${APP_NAME}"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\${APP_NAME}"
InstallDirRegKey HKCU "Software\${APP_ID}" "InstallDir"
RequestExecutionLevel user
InstallerIcon "data\icons\hicolor\scalable\apps\${APP_ID}.ico"
UninstallIcon "data\icons\hicolor\scalable\apps\${APP_ID}.ico"

; Modern UI
!define MUI_ICON "data\icons\hicolor\scalable\apps\${APP_ID}.ico"
!define MUI_UNICON "data\icons\hicolor\scalable\apps\${APP_ID}.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "data\icons\hicolor\scalable\apps\${APP_ID}.bmp" ; Optional
!define MUI_FINISHPAGE_RUN "$\"$INSTDIR\cursor-shuffle.exe$\""
!define MUI_FINISHPAGE_RUN_NOTCHECKED

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "English"
; Add more languages if needed: !insertmacro MUI_LANGUAGE "Vietnamese"

;--------------------------------------------------------------------
; Version & Metadata
;--------------------------------------------------------------------
VIProductVersion "${VERSION}"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "LegalCopyright" "GPL-3.0-only"
VIAddVersionKey "FileDescription" "Manage and rotate Windows cursor themes"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "OriginalFilename" "Cursor_Shuffle_Setup_${VERSION}_${ARCH}.exe"

;--------------------------------------------------------------------
; Compression
;--------------------------------------------------------------------
SetCompressor zstd
SetCompressorDictSize 32

;--------------------------------------------------------------------
; Variables
;--------------------------------------------------------------------
Var StartMenuFolder
Var CreateDesktopShortcut
Var AutoStart

;--------------------------------------------------------------------
; Installer Sections
;--------------------------------------------------------------------
Section "Main" SecMain
    SectionIn RO

    ; Create install directory
    CreateDirectory "$INSTDIR"

    ; Copy application files
    SetOutPath "$INSTDIR"
    File /r "${SOURCEDIR}\*"

    ; Save install path to registry
    WriteRegStr HKCU "Software\${APP_ID}" "InstallDir" "$INSTDIR"
    WriteRegStr HKCU "Software\${APP_ID}" "Version" "${VERSION}"

    ; Register as installed application (for Settings > Apps)
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "DisplayVersion" "${VERSION}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "Publisher" "${PUBLISHER}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "URLInfoAbout" "${WEBSITE}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "UninstallString" "$\"$INSTDIR\uninstall.exe$\""
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "QuietUninstallString" "$\"$INSTDIR\uninstall.exe$\" /S"
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "NoModify" 1
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "NoRepair" 1
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" \
        "DisplayIcon" "$INSTDIR\cursor-shuffle.exe"

    ; Create uninstaller
    WriteUninstaller "$INSTDIR\uninstall.exe"
SectionEnd

Section "Start Menu Shortcut" SecStartMenu
    ; Create Start Menu folder
    ${GetFolderPath} $StartMenuFolder "CSIDL_PROGRAMS"
    CreateDirectory "$StartMenuFolder\${APP_NAME}"

    ; Create shortcut
    CreateShortcut "$StartMenuFolder\${APP_NAME}\${APP_NAME}.lnk" \
        "$INSTDIR\cursor-shuffle.exe" "" "$INSTDIR\cursor-shuffle.exe" 0
    CreateShortcut "$StartMenuFolder\${APP_NAME}\Uninstall.lnk" \
        "$INSTDIR\uninstall.exe" "" "$INSTDIR\uninstall.exe" 0

    WriteRegStr HKCU "Software\${APP_ID}" "StartMenuFolder" "$StartMenuFolder\${APP_NAME}"
SectionEnd

Section "Desktop Shortcut" SecDesktop
    ${GetFolderPath} $0 "CSIDL_DESKTOP"
    CreateShortcut "$0\${APP_NAME}.lnk" \
        "$INSTDIR\cursor-shuffle.exe" "" "$INSTDIR\cursor-shuffle.exe" 0
SectionEnd

Section "Auto-start" SecAutostart
    ; Add to user's Run key
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP_ID}" \
        "$\"$INSTDIR\cursor-shuffle.exe$\" --background"
SectionEnd

;--------------------------------------------------------------------
; Installer Logic
;--------------------------------------------------------------------
Function .onInit
    ; Check for existing installation
    ReadRegStr $0 HKCU "Software\${APP_ID}" "Version"
    StrCmp $0 "" 0 ExistingInstall
    Goto DoneCheck

    ExistingInstall:
    MessageBox MB_YESNO|MB_ICONQUESTION \
        "$\n${APP_NAME} ${VERSION} is already installed (version $0).$\n$\nDo you want to upgrade?" \
        IDYES Upgrade
    Abort

    Upgrade:
    ; Continue with upgrade
    DoneCheck:
FunctionEnd

Function .onInstSuccess
    ; Refresh shell to show new shortcuts
    System::Call 'shell32::SHChangeNotify(i 0x8000000, i 0, i 0, i 0)'
FunctionEnd

;--------------------------------------------------------------------
; Uninstaller
;--------------------------------------------------------------------
Section "Uninstall"
    ; Remove autostart
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP_ID}"

    ; Remove Start Menu shortcuts
    ReadRegStr $0 HKCU "Software\${APP_ID}" "StartMenuFolder"
    RMDir /r "$0"

    ; Remove Desktop shortcut
    ${GetFolderPath} $0 "CSIDL_DESKTOP"
    Delete "$0\${APP_NAME}.lnk"

    ; Remove application files
    RMDir /r "$INSTDIR"

    ; Remove registry keys
    DeleteRegKey HKCU "Software\${APP_ID}"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}"

    ; Refresh shell
    System::Call 'shell32::SHChangeNotify(i 0x8000000, i 0, i 0, i 0)'
SectionEnd

;--------------------------------------------------------------------
; Custom Pages (Optional)
;--------------------------------------------------------------------
; Function to show custom options page
; !insertmacro MUI_PAGE_CUSTOM CustomPageCreate CustomPageLeave

; Function CustomPageCreate
;     !insertmacro MUI_HEADER_TEXT "Additional Options" "Choose additional options for the installation."
;     nsDialogs::Create 1018
;     Pop $0

;     ; Desktop shortcut checkbox
;     ${NSD_CreateCheckbox} 20 20 100% 20 "Create desktop shortcut"
;     Pop $CreateDesktopShortcut
;     ${NSD_Check} $CreateDesktopShortcut

;     ; Auto-start checkbox
;     ${NSD_CreateCheckbox} 20 50 100% 20 "Start automatically on login"
;     Pop $AutoStart
;     ${NSD_Check} $AutoStart

;     nsDialogs::Show
; FunctionEnd

; Function CustomPageLeave
;     ${NSD_GetState} $CreateDesktopShortcut $0
;     StrCmp $0 ${BST_CHECKED} 0 NoDesktop
;         SectionSetFlags ${SecDesktop} 0
;     NoDesktop:
;         SectionSetFlags ${SecDesktop} ${SF_RO}

;     ${NSD_GetState} $AutoStart $0
;     StrCmp $0 ${BST_CHECKED} 0 NoAutostart
;         SectionSetFlags ${SecAutostart} 0
;     NoAutostart:
;         SectionSetFlags ${SecAutostart} ${SF_RO}
; FunctionEnd

;--------------------------------------------------------------------
; Silent Install Support
;--------------------------------------------------------------------
; Usage: installer.exe /S [/D=path] [/NOSTARTMENU] [/NODESKTOP] [/NOAUTOSTART]

Function .onInit
    ; Handle silent install flags
    ${GetParameters} $R0
    ${GetOptions} $R0 "/NOSTARTMENU" /NOSTARTMENU \
                    "/NODESKTOP" /NODESKTOP \
                    "/NOAUTOSTART" /NOAUTOSTART

    ${If} ${NOSTARTMENU}
        SectionSetFlags ${SecStartMenu} ${SF_RO}
    ${EndIf}

    ${If} ${NODESKTOP}
        SectionSetFlags ${SecDesktop} ${SF_RO}
    ${EndIf}

    ${If} ${NOAUTOSTART}
        SectionSetFlags ${SecAutostart} ${SF_RO}
    ${EndIf}

    ; ... existing version check code ...
FunctionEnd