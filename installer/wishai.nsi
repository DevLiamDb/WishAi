; Installateur de WishAI. Compilé par installer/build_installer.py, qui fournit VERSION, APP, UV, LISTES et SORTIE.
;
; Installation pour l'utilisateur seul, sans droits administrateur : WishAI écrit ses IA et ses textes
; dans son propre dossier. Options : /S (silencieux), /LANGUE=fr|en, /D=dossier (en dernier).
Unicode true
ManifestDPIAware true
SetCompressor /SOLID lzma
RequestExecutionLevel user

!include MUI2.nsh
!include FileFunc.nsh
!include LogicLib.nsh
!include WinVer.nsh
!include x64.nsh
!include StrFunc.nsh
${Using:StrFunc} UnStrLoc

!define CLE "Software\Microsoft\Windows\CurrentVersion\Uninstall\WishAI"
!define CLE_APP "Software\WishAI"
!define MARQUE "installer\wishai.txt"
; Jusqu'à la 1.6.0 : la marque et le désinstallateur avaient d'autres noms
!define OLD_MARK "installateur\wishai.txt"
!define OLD_UNINSTALLER "desinstaller.exe"
!define WEBVIEW "SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
!define WEBVIEW_USER "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"

Name "WishAI"
BrandingText "WishAI ${VERSION}"
OutFile "${SORTIE}"
InstallDir "$LOCALAPPDATA\Programs\WishAI"
InstallDirRegKey HKCU "${CLE_APP}" "Dossier"
ShowInstDetails show
ShowUninstDetails hide

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "WishAI"
VIAddVersionKey "FileDescription" "WishAI Setup"
VIAddVersionKey "CompanyName" "DevLiamDb"
VIAddVersionKey "LegalCopyright" "Copyright 2026 DevLiamDb, Apache-2.0"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"

!define MUI_ICON "..\app\icons\icon.ico"
!define MUI_UNICON "..\app\icons\icon.ico"
!define MUI_WELCOMEFINISHPAGE_BITMAP "images\welcome.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "images\welcome.bmp"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "images\header.bmp"
!define MUI_ABORTWARNING

; Toujours demander la langue, en proposant celle de Windows ou la précédente
!define MUI_LANGDLL_ALWAYSSHOW
!define MUI_LANGDLL_REGISTRY_ROOT HKCU
!define MUI_LANGDLL_REGISTRY_KEY "${CLE_APP}"
!define MUI_LANGDLL_REGISTRY_VALUENAME "Langue"
!define MUI_LANGDLL_WINDOWTITLE "WishAI"
!define MUI_LANGDLL_INFO "Choisis ta langue / Choose your language"

Var Accueil
Var Bravo
Var Deja          ; 1 quand WishAI est déjà dans le dossier choisi
Var Bureau        ; 1 quand l'icône du bureau existait avant la mise à jour

!define MUI_WELCOMEPAGE_TEXT "$Accueil"
!define MUI_PAGE_CUSTOMFUNCTION_PRE PreparerAccueil
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE VerifierDossier
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "$(T_BRAVO_TITRE)"
!define MUI_FINISHPAGE_TEXT "$Bravo"
!define MUI_FINISHPAGE_BUTTON "$(T_TERMINER)"
!define MUI_FINISHPAGE_RUN "$INSTDIR\wishai.exe"
!define MUI_FINISHPAGE_RUN_TEXT "$(T_OUVRIR)"
!define MUI_PAGE_CUSTOMFUNCTION_PRE PreparerFin
!define MUI_PAGE_CUSTOMFUNCTION_SHOW ChoixBureau
!define MUI_FINISHPAGE_SHOWREADME ""
!define MUI_FINISHPAGE_SHOWREADME_TEXT "$(T_BUREAU)"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION RaccourciBureau
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "French"
!insertmacro MUI_RESERVEFILE_LANGDLL

LangString T_BIENVENUE ${LANG_FRENCH} "Crée et entraîne ta propre IA, sur ton PC.$\r$\n$\r$\nCet assistant installe WishAI et tout ce qu'il lui faut, Python compris. Une connexion Internet est nécessaire : environ 2,5 Go à télécharger avec une carte graphique NVIDIA, beaucoup moins sinon.$\r$\n$\r$\nClique sur Suivant pour continuer."
LangString T_BIENVENUE ${LANG_ENGLISH} "Create and train your own AI, on your PC.$\r$\n$\r$\nThis wizard installs WishAI and everything it needs, Python included. An Internet connection is required: about 2.5 GB to download with an NVIDIA graphics card, much less without one.$\r$\n$\r$\nClick Next to continue."
LangString T_DEJA ${LANG_FRENCH} "WishAI est déjà installé sur ce PC.$\r$\n$\r$\nCet assistant va vérifier ses fichiers, réparer ceux qui manquent ou qui sont abîmés, et le mettre à jour si besoin. Seul ce qui manque est téléchargé.$\r$\n$\r$\nTes IA et tes textes sont gardés.$\r$\n$\r$\nClique sur Suivant pour continuer."
LangString T_DEJA ${LANG_ENGLISH} "WishAI is already installed on this PC.$\r$\n$\r$\nThis wizard will check its files, repair missing or damaged ones, and update it if needed. Only what is missing gets downloaded.$\r$\n$\r$\nYour AIs and texts are kept.$\r$\n$\r$\nClick Next to continue."
LangString T_BRAVO_TITRE ${LANG_FRENCH} "Bravo, WishAI est prêt !"
LangString T_BRAVO_TITRE ${LANG_ENGLISH} "Well done, WishAI is ready!"
LangString T_BRAVO ${LANG_FRENCH} "L'installation est terminée. Tu peux créer ta première IA dès maintenant.$\r$\n$\r$\nClique sur Terminer pour fermer cet assistant."
LangString T_BRAVO ${LANG_ENGLISH} "The installation is complete. You can create your first AI right now.$\r$\n$\r$\nClick Finish to close this wizard."
LangString T_BRAVO_DEJA ${LANG_FRENCH} "Les fichiers ont été vérifiés, et réparés si besoin. Tes IA et tes textes sont toujours là.$\r$\n$\r$\nClique sur Terminer pour fermer cet assistant."
LangString T_BRAVO_DEJA ${LANG_ENGLISH} "The files were checked, and repaired if needed. Your AIs and texts are still there.$\r$\n$\r$\nClick Finish to close this wizard."
LangString T_TERMINER ${LANG_FRENCH} "Terminer"
LangString T_TERMINER ${LANG_ENGLISH} "Finish"
LangString T_OUVRIR ${LANG_FRENCH} "Ouvrir WishAI"
LangString T_OUVRIR ${LANG_ENGLISH} "Open WishAI"
LangString T_BUREAU ${LANG_FRENCH} "Créer un raccourci sur le Bureau"
LangString T_BUREAU ${LANG_ENGLISH} "Create a Desktop shortcut"
LangString T_OUVERT ${LANG_FRENCH} "WishAI est ouvert. Ferme-le, y compris son icône près de l'horloge, puis clique sur Réessayer."
LangString T_OUVERT ${LANG_ENGLISH} "WishAI is open. Close it, including its icon near the clock, then click Retry."
LangString T_DOSSIER ${LANG_FRENCH} "Ce dossier contient déjà autre chose que WishAI. Choisis un dossier vide ou nouveau."
LangString T_DOSSIER ${LANG_ENGLISH} "This folder already contains something other than WishAI. Choose an empty or new folder."
LangString T_WINDOWS ${LANG_FRENCH} "WishAI demande Windows 10 ou 11, en 64 bits."
LangString T_WINDOWS ${LANG_ENGLISH} "WishAI requires 64-bit Windows 10 or 11."
LangString T_ANCIENNE ${LANG_FRENCH} "WishAI est déjà là : vérification et réparation. Tes IA et tes textes sont gardés."
LangString T_ANCIENNE ${LANG_ENGLISH} "WishAI is already here: checking and repairing. Your AIs and texts are kept."
LangString T_PYTHON ${LANG_FRENCH} "Installation de Python…"
LangString T_PYTHON ${LANG_ENGLISH} "Installing Python…"
LangString T_COMPOSANTS ${LANG_FRENCH} "Installation des composants. La barre peut rester immobile plusieurs minutes…"
LangString T_COMPOSANTS ${LANG_ENGLISH} "Installing components. The bar may not move for several minutes…"
LangString T_ECHEC ${LANG_FRENCH} "Les composants n'ont pas pu être installés. Vérifie ta connexion Internet et la place libre sur le disque, puis relance l'installateur : il reprendra où il s'est arrêté."
LangString T_ECHEC ${LANG_ENGLISH} "The components could not be installed. Check your Internet connection and free disk space, then run the installer again: it will pick up where it stopped."
LangString T_WEBVIEW ${LANG_FRENCH} "Il manque Microsoft Edge WebView2, qui affiche la fenêtre de WishAI. Ouvrir la page de téléchargement de Microsoft ?"
LangString T_WEBVIEW ${LANG_ENGLISH} "Microsoft Edge WebView2, which displays the WishAI window, is missing. Open the Microsoft download page?"
LangString T_SUPPRIMER ${LANG_FRENCH} "Supprimer aussi tes IA, tes textes et tes conversations ?$\r$\n$\r$\nC'est définitif. Choisis Non pour les garder dans :$\r$\n$INSTDIR"
LangString T_SUPPRIMER ${LANG_ENGLISH} "Also delete your AIs, your texts and your conversations?$\r$\n$\r$\nThis cannot be undone. Choose No to keep them in:$\r$\n$INSTDIR"

; Le fichier d'un programme ouvert ne peut pas être modifié : inutile de fermer quoi que ce soit de force.
!macro AttendreFermeture un
Function ${un}AttendreFermeture
  encore:
  ${IfNot} ${FileExists} "$INSTDIR\wishai.exe"
    Return
  ${EndIf}
  ClearErrors
  FileOpen $0 "$INSTDIR\wishai.exe" a
  ${IfNot} ${Errors}
    FileClose $0
    Return
  ${EndIf}
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(T_OUVERT)" /SD IDCANCEL IDRETRY encore
  SetErrorLevel 2
  Quit
FunctionEnd
!macroend
!insertmacro AttendreFermeture ""
!insertmacro AttendreFermeture "un."

Function .onInit
  !insertmacro MUI_LANGDLL_DISPLAY
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/LANGUE=" $R1
  ${IfNot} ${Errors}
    ${If} $R1 == "fr"
      StrCpy $LANGUAGE ${LANG_FRENCH}
    ${Else}
      StrCpy $LANGUAGE ${LANG_ENGLISH}
    ${EndIf}
  ${EndIf}
  ${IfNot} ${AtLeastWin10}
  ${OrIfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "$(T_WINDOWS)" /SD IDOK
    SetErrorLevel 3
    Quit
  ${EndIf}
FunctionEnd

; Un dossier vide, nouveau, ou déjà marqué par WishAI : le désinstallateur ne trouvera jamais les fichiers d'un autre.
Function VerifierDossier
  ${If} ${FileExists} "$INSTDIR\${MARQUE}"
  ${OrIf} ${FileExists} "$INSTDIR\${OLD_MARK}"
    Return
  ${EndIf}
  ${DirState} "$INSTDIR" $0
  ${If} $0 == 1
    MessageBox MB_OK|MB_ICONSTOP "$(T_DOSSIER)" /SD IDOK
    SetErrorLevel 4
    Abort
  ${EndIf}
FunctionEnd

Function PreparerAccueil
  StrCpy $Accueil "$(T_BIENVENUE)"
  ${If} ${FileExists} "$INSTDIR\wishai.exe"
  ${AndIf} ${FileExists} "$INSTDIR\${MARQUE}"
  ${OrIf} ${FileExists} "$INSTDIR\${OLD_MARK}"
    StrCpy $Accueil "$(T_DEJA)"
  ${EndIf}
FunctionEnd

Function PreparerFin
  StrCpy $Bravo "$(T_BRAVO)"
  ${If} $Deja == 1
    StrCpy $Bravo "$(T_BRAVO_DEJA)"
  ${EndIf}
FunctionEnd

; Mise à jour : l'icône du bureau reste comme elle est. Supprimée, elle ne revient pas ; présente, elle reste.
Function ChoixBureau
  ${If} $Deja == 1
    ${NSD_Uncheck} $mui.FinishPage.ShowReadme
    ShowWindow $mui.FinishPage.ShowReadme ${SW_HIDE}
  ${EndIf}
FunctionEnd

Function RaccourciBureau
  SetOutPath "$INSTDIR"
  CreateShortcut "$DESKTOP\WishAI.lnk" "$INSTDIR\wishai.exe"
FunctionEnd

Section "WishAI" SecWishAI
  AddSize 4000000        ; Python et PyTorch pour NVIDIA, téléchargés pendant l'installation
  ${If} ${Silent}
    ${DirState} "$INSTDIR" $0
    ${If} $0 == 1
    ${AndIfNot} ${FileExists} "$INSTDIR\${MARQUE}"
    ${AndIfNot} ${FileExists} "$INSTDIR\${OLD_MARK}"
      SetErrorLevel 4
      Quit
    ${EndIf}
  ${EndIf}
  Call AttendreFermeture
  ${If} ${FileExists} "$DESKTOP\WishAI.lnk"
    StrCpy $Bureau 1
  ${EndIf}

  ; L'ancienne version retire ses propres fichiers ; IA, textes et composants restent
  ${If} ${FileExists} "$INSTDIR\uninstall.exe"
    StrCpy $Deja 1
    DetailPrint "$(T_ANCIENNE)"
    ExecWait '"$INSTDIR\uninstall.exe" /S /MISEAJOUR _?=$INSTDIR' $0
  ${ElseIf} ${FileExists} "$INSTDIR\${OLD_UNINSTALLER}"
    StrCpy $Deja 1
    DetailPrint "$(T_ANCIENNE)"
    ExecWait '"$INSTDIR\${OLD_UNINSTALLER}" /S /MISEAJOUR _?=$INSTDIR' $0
    ; _?= empêche le désinstallateur de se supprimer lui-même
    Delete "$INSTDIR\${OLD_UNINSTALLER}"
    RMDir /r "$INSTDIR\telechargements"
  ${EndIf}

  !include "${LISTES}\copier.nsh"
  SetOutPath "$INSTDIR"
  File "/oname=wishai.exe" "${APP}"
  FileOpen $0 "$INSTDIR\${MARQUE}" w
  FileWrite $0 "WishAI ${VERSION}"
  FileClose $0
  Delete "$INSTDIR\${OLD_MARK}"
  RMDir "$INSTDIR\installateur"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  CreateDirectory "$INSTDIR\model"
  CreateDirectory "$INSTDIR\system"
  CreateDirectory "$INSTDIR\data\en"
  CreateDirectory "$INSTDIR\data\fr"
  CreateDirectory "$INSTDIR\data\multi"

  ; La langue choisie ici est celle de l'application
  StrCpy $R1 "en"
  ${If} $LANGUAGE == ${LANG_FRENCH}
    StrCpy $R1 "fr"
  ${EndIf}
  FileOpen $0 "$INSTDIR\system\langue.json" w
  FileWrite $0 '{"langue": "$R1"}'
  FileClose $0

  WriteRegStr HKCU "${CLE_APP}" "Dossier" "$INSTDIR"
  WriteRegStr HKCU "${CLE_APP}" "Langue" "$LANGUAGE"
  WriteRegStr HKCU "${CLE}" "DisplayName" "WishAI"
  WriteRegStr HKCU "${CLE}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${CLE}" "Publisher" "DevLiamDb"
  WriteRegStr HKCU "${CLE}" "DisplayIcon" "$INSTDIR\wishai.exe"
  WriteRegStr HKCU "${CLE}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${CLE}" "URLInfoAbout" "https://github.com/DevLiamDb/WishAi"
  WriteRegStr HKCU "${CLE}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${CLE}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${CLE}" "NoModify" 1
  WriteRegDWORD HKCU "${CLE}" "NoRepair" 1
  CreateShortcut "$SMPROGRAMS\WishAI.lnk" "$INSTDIR\wishai.exe"
  ; une ancienne version a pu retirer l'icône du bureau en partant
  ${If} $Bureau == 1
  ${AndIfNot} ${FileExists} "$DESKTOP\WishAI.lnk"
    Call RaccourciBureau
  ${EndIf}

  ; Python et ses composants restent dans le dossier de WishAI, sans toucher à ceux de l'utilisateur
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_PYTHON_INSTALL_DIR", t "$INSTDIR\python")'
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_CACHE_DIR", t "$INSTDIR\downloads")'
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_PYTHON_INSTALL_BIN", t "0")'
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_PYTHON_INSTALL_REGISTRY", t "0")'
  ; Connexion lente ou instable : un gros fichier à la fois, une minute sans données avant de réessayer
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_CONCURRENT_DOWNLOADS", t "1")'
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_HTTP_TIMEOUT", t "60")'
  System::Call 'kernel32::SetEnvironmentVariable(t "UV_HTTP_RETRIES", t "10")'
  System::Call 'kernel32::SetEnvironmentVariable(t "PYTHONHOME", t n)'
  System::Call 'kernel32::SetEnvironmentVariable(t "PYTHONPATH", t n)'
  InitPluginsDir
  File "/oname=$PLUGINSDIR\uv.exe" "${UV}"
  StrCpy $R2 "$INSTDIR\.venv\Scripts\python.exe"
  nsExec::Exec '"$R2" -c "import pip, ssl, ctypes, sqlite3, lzma, bz2, asyncio, http.server, multiprocessing"'
  Pop $0
  ${If} $0 != 0
    RMDir /r "$INSTDIR\python"        ; absent ou abîmé : uv le reprend en entier
    DetailPrint "$(T_PYTHON)"
    nsExec::ExecToLog /OEM '"$PLUGINSDIR\uv.exe" venv --no-config --no-project --no-progress --clear --force --seed --managed-python --python 3.12 "$INSTDIR\.venv"'
    Pop $0
  ${EndIf}
  ${If} $0 == 0
    DetailPrint "$(T_COMPOSANTS)"
    nsExec::ExecToLog /OEM '"$R2" -u "$INSTDIR\installer\components.py" "$PLUGINSDIR\uv.exe" $R1'
    Pop $0
  ${EndIf}
  ${If} $0 != 0
    MessageBox MB_OK|MB_ICONSTOP "$(T_ECHEC)" /SD IDOK
    SetErrorLevel 5
    Abort "$(T_ECHEC)"
  ${EndIf}
  RMDir /r "$INSTDIR\downloads"

  ; Affichée dans les applications de Windows (${GetSize} met plusieurs minutes sur autant de fichiers)
  nsExec::ExecToStack '"$R2" -c "import os; print(sum(e.stat().st_size for d in os.walk(os.getcwd()) for e in os.scandir(d[0]) if e.is_file()) // 1024, end=str())"'
  Pop $0
  Pop $1
  ${If} $0 == 0
    WriteRegDWORD HKCU "${CLE}" "EstimatedSize" $1
  ${EndIf}

  ReadRegStr $0 HKLM "${WEBVIEW}" "pv"
  ReadRegStr $1 HKCU "${WEBVIEW_USER}" "pv"
  ${If} "$0$1" == ""
    MessageBox MB_YESNO|MB_ICONEXCLAMATION "$(T_WEBVIEW)" /SD IDNO IDNO sans_webview
    ExecShell "open" "https://developer.microsoft.com/microsoft-edge/webview2/"
    sans_webview:
  ${EndIf}
SectionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd

; L'antivirus ou l'indexation peuvent retenir un fichier quelques secondes
!macro Retirer dossier
  StrCpy $R9 0
  ${Do}
    RMDir /r "$INSTDIR\${dossier}"
    ${IfNot} ${FileExists} "$INSTDIR\${dossier}\*.*"
      ${ExitDo}
    ${EndIf}
    IntOp $R9 $R9 + 1
    Sleep 1000
  ${LoopUntil} $R9 >= 15
!macroend

Section "Uninstall"
  ; Déplacé ailleurs, le désinstallateur ne doit rien effacer
  ${IfNot} ${FileExists} "$INSTDIR\${MARQUE}"
    SetErrorLevel 4
    Abort
  ${EndIf}
  Call un.AttendreFermeture
  !include "${LISTES}\retirer.nsh"
  Delete "$INSTDIR\wishai.exe"
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/MISEAJOUR" $R1
  ${If} ${Errors}
    !insertmacro Retirer ".venv"
    !insertmacro Retirer "python"
    !insertmacro Retirer "downloads"
    ; Le jeton Hugging Face est un secret : il ne reste pas, même si les IA sont gardées
    Delete "$INSTDIR\system\hf_token.txt"
    Delete "$SMPROGRAMS\WishAI.lnk"
    Delete "$DESKTOP\WishAI.lnk"
    DeleteRegKey HKCU "${CLE}"
    DeleteRegKey HKCU "${CLE_APP}"
    ; La marque reste avec les IA gardées : une réinstallation au même endroit les retrouve
    MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "$(T_SUPPRIMER)" /SD IDNO IDNO garder
      ; seules les IA de WishAI partent : un dossier venu d'ailleurs, et model\ avec lui, restent
      FindFirst $0 $1 "$INSTDIR\model\*"
      ia:
        StrCmp $1 "" fin_ia
        StrCmp $1 "." ia_suivante
        StrCmp $1 ".." ia_suivante
        ; même règle que core/fiche.est_wishai : la fiche, le journal écrit par WishAI ou une reprise
        IfFileExists "$INSTDIR\model\$1\wishai.json" ia_retirer
        IfFileExists "$INSTDIR\model\$1\reprise.json" ia_retirer
        IfFileExists "$INSTDIR\model\$1\log_active.json" 0 ia_vide
        ClearErrors
        FileOpen $2 "$INSTDIR\model\$1\log_active.json" r
        ia_ligne:
          FileRead $2 $3
          IfErrors ia_lu
          ${UnStrLoc} $4 $3 '"n_embd"' ">"
          StrCmp $4 "" ia_ligne
          FileClose $2
          Goto ia_retirer
        ia_lu:
          FileClose $2
          Goto ia_suivante
        ia_vide:
        ; à peine réservé : couleur choisie ou départ interrompu (RMDir n'enlève qu'un dossier vide)
        Delete "$INSTDIR\model\$1\couleur.json"
        RMDir "$INSTDIR\model\$1"
        Goto ia_suivante
      ia_retirer:
        RMDir /r "$INSTDIR\model\$1"
      ia_suivante:
        FindNext $0 $1
        Goto ia
      fin_ia:
      FindClose $0
      Delete "$INSTDIR\model\active.json"
      RMDir "$INSTDIR\model"
      RMDir /r "$INSTDIR\data"
      RMDir /r "$INSTDIR\examples"
      RMDir /r "$INSTDIR\exemples"
      RMDir /r "$INSTDIR\system"
      RMDir /r "$INSTDIR\src"
      RMDir /r "$LOCALAPPDATA\io.github.devliamdb.wishai"
      ; une IA venue d'ailleurs est restée : la marque aussi, pour pouvoir réinstaller ici
      IfFileExists "$INSTDIR\model\*.*" +2
      Delete "$INSTDIR\${MARQUE}"
      RMDir "$INSTDIR\installer"
    garder:
    Delete "$INSTDIR\uninstall.exe"
    SetOutPath "$TEMP"
    RMDir "$INSTDIR"
  ${EndIf}
SectionEnd
