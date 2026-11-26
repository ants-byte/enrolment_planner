#Region ;**** Directives created by AutoIt3Wrapper_GUI ****
#AutoIt3Wrapper_Icon=strata ICON.ico
#EndRegion ;**** Directives created by AutoIt3Wrapper_GUI ****

#include <WindowsConstants.au3>
#include <GUIConstantsEx.au3>
#include <StaticConstants.au3>
#include <WinAPIShellEx.au3>
#include <WinAPIHObj.au3>
#include <WinAPI.au3>
#include <WinAPISysWin.au3>
#include <GuiButton.au3>

; ============================================
; CONFIGURATION FILE LOADING
; ============================================
Global $configFile = @ScriptDir & "\config.ini"

If Not FileExists($configFile) Then
	MsgBox(16, "Configuration Error", "config.ini file not found in script directory!" & @CRLF & @CRLF & "Expected location:" & @CRLF & $configFile)
	Exit
EndIf

; Load credentials and locate the user-editable section.
; The supplied config.ini deliberately uses a long [INSTRUCTIONS ...] heading.
; Rather than relying on that heading text, locate the section containing all
; four essential user settings: VPN_App, Strata_App, Username, and Password.
Global $username = ""
Global $password = ""
Local $loadedFromDPAPI = False
Local $debugPlaintextCreds = False
Local $userSettingsSection = FindUserSettingsSection($configFile)
Local Const $DPAPI_LEGACY_SECTION = "Login - DPAPI encrypted"

If $userSettingsSection = "" Then
	MsgBox(16, "Configuration Error", _
		"Could not find the user settings section in config.ini." & @CRLF & @CRLF & _
		"The section containing VPN_App, Strata_App, Username, and Password could not be found.")
	Exit
EndIf

ConsoleWrite("Using user settings section: [" & $userSettingsSection & "]" & @CRLF)

; Preferred format: Username/Password in the user settings section.
Local $dpapiUser = ""
Local $dpapiPass = ""

If $userSettingsSection <> "" Then
	$dpapiUser = StringStripWS(IniRead($configFile, $userSettingsSection, "Username", ""), 3)
	$dpapiPass = StringStripWS(IniRead($configFile, $userSettingsSection, "Password", ""), 3)
EndIf

; Backward-compatible fallback section
If $dpapiUser = "" Or $dpapiPass = "" Then
	$dpapiUser = StringStripWS(IniRead($configFile, $DPAPI_LEGACY_SECTION, "Username", ""), 3)
	$dpapiPass = StringStripWS(IniRead($configFile, $DPAPI_LEGACY_SECTION, "Password", ""), 3)
EndIf

If $dpapiUser <> "" And $dpapiPass <> "" Then
	Local $decodedUser = DPAPI_UnprotectString($dpapiUser)
	Local $decodedPass = DPAPI_UnprotectString($dpapiPass)
	If Not @error And $decodedUser <> "" And $decodedPass <> "" Then
		$username = $decodedUser
		$password = $decodedPass
		$loadedFromDPAPI = True
		ConsoleWrite("DPAPI decode success. Username length=" & StringLen($username) & ", Password length=" & StringLen($password) & @CRLF)
	Else
		MsgBox(48, "Configuration Warning", "DPAPI credentials were found but could not be decrypted for this Windows user profile. Falling back to legacy credential entries.")
	EndIf
EndIf

If Not $loadedFromDPAPI Then
	; Current legacy format: [a] b/c (Caesar shift)
	Local $encodedUsername = IniRead($configFile, "a", "b", "")
	Local $encodedPassword = IniRead($configFile, "a", "c", "")
	; Ignore accidental leading/trailing whitespace in INI values.
	$encodedUsername = StringStripWS($encodedUsername, 3)
	$encodedPassword = StringStripWS($encodedPassword, 3)

	If $encodedUsername <> "" Or $encodedPassword <> "" Then
		; Caesar-shifted credentials.
		$username = CaesarDecode($encodedUsername, 3)
		$password = CaesarDecode($encodedPassword, 3)
	Else
		; Backward compatibility with previous config formats.
		$encodedUsername = IniRead($configFile, "credentials", "us", "")
		$encodedPassword = IniRead($configFile, "credentials", "pw", "")
		$encodedUsername = StringStripWS($encodedUsername, 3)
		$encodedPassword = StringStripWS($encodedPassword, 3)
		If $encodedUsername <> "" Or $encodedPassword <> "" Then
			$username = CaesarDecode($encodedUsername, 3)
			$password = CaesarDecode($encodedPassword, 3)
		Else
			$username = IniRead($configFile, "Credentials", "Username", "")
			$password = IniRead($configFile, "Credentials", "Password", "")
		EndIf
	EndIf
EndIf

; Optional DEBUG override: force plaintext credentials from config.ini.
; This is intentionally a separate section so you can remove it after diagnosis.
; NOTE: When enabled, we skip credential migration to avoid persisting debug plaintext.
Local $debugUser = IniRead($configFile, "Debug", "PlaintextUsername", "")
Local $debugPass = IniRead($configFile, "Debug", "PlaintextPassword", "")
If $debugUser <> "" Or $debugPass <> "" Then
	If $debugUser <> "" Then $username = $debugUser
	If $debugPass <> "" Then $password = $debugPass
	$debugPlaintextCreds = True
	ConsoleWrite("DEBUG: Using plaintext credentials from [Debug]." & @CRLF)
EndIf

; Load paths
Global $vpnApp = ""
Global $strataApp = ""

If $userSettingsSection <> "" Then
	$vpnApp = IniRead($configFile, $userSettingsSection, "VPN_App", "")
	$strataApp = IniRead($configFile, $userSettingsSection, "Strata_App", "")
EndIf

If $vpnApp = "" Then $vpnApp = IniRead($configFile, "Paths", "VPN_App", "")
If $strataApp = "" Then $strataApp = IniRead($configFile, "Paths", "Strata_App", "")

; Load VPN settings
Global $vpnServer = IniRead($configFile, "VPN_Settings", "VPN_Server", "vpn.mp.edu.au")
Global Const $VPN_CONNECTED_WINDOW = IniRead($configFile, "VPN_Settings", "VPN_Connected_Window_Title", "Cisco AnyConnect Secure Mobility Client")

; Load Strata settings
Global Const $STRATA_MAIN_TITLE = IniRead($configFile, "Strata_Settings", "Strata_Main_Title", "")
Global Const $STRATA_LOGIN_TITLE = IniRead($configFile, "Strata_Settings", "Strata_Login_Title", "")
Global Const $STRATA_UNLOCK_TITLE = IniRead($configFile, "Strata_Settings", "Strata_Unlock_Title", "")
Global Const $STRATA_PRIVACY_TITLE = IniRead($configFile, "Strata_Settings", "Strata_Privacy_Title", "")
Global Const $STRATA_MFA_TITLE = IniRead($configFile, "Strata_Settings", "Strata_MFA_Title", "")
Global Const $STRATA_EXE_NAME = IniRead($configFile, "Strata_Settings", "Strata_Exe_Name", "Strata.exe")
Global Const $STRATA_ALT_NAME = IniRead($configFile, "Strata_Settings", "Strata_Alt_Name", "Hypershell.exe")
Global Const $STRATA_LOCK_TEXT_1 = IniRead($configFile, "Strata_Settings", "Strata_Lock_Text_1", "Session locked by")
Global Const $STRATA_LOCK_TEXT_2 = IniRead($configFile, "Strata_Settings", "Strata_Lock_Text_2", "Login to access Strata")

; Load MFA settings
Global Const $MAX_MFA_ATTEMPTS = Int(IniRead($configFile, "MFA_Settings", "Max_MFA_Attempts", "3"))
Global $mfaTryCount = 0

; MFA coordinates - first try
Global $mfaXOffsets[6]
$mfaXOffsets[0] = Int(IniRead($configFile, "MFA_Settings", "MFA_X_Offset_1", "50"))
$mfaXOffsets[1] = Int(IniRead($configFile, "MFA_Settings", "MFA_X_Offset_2", "100"))
$mfaXOffsets[2] = Int(IniRead($configFile, "MFA_Settings", "MFA_X_Offset_3", "150"))
$mfaXOffsets[3] = Int(IniRead($configFile, "MFA_Settings", "MFA_X_Offset_4", "200"))
$mfaXOffsets[4] = Int(IniRead($configFile, "MFA_Settings", "MFA_X_Offset_5", "250"))
$mfaXOffsets[5] = Int(IniRead($configFile, "MFA_Settings", "MFA_X_Offset_6", "300"))
Global $mfaYOffset = Int(IniRead($configFile, "MFA_Settings", "MFA_Y_Offset", "130"))

; MFA coordinates - retry
Global $mfaRetryXOffsets[6]
$mfaRetryXOffsets[0] = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_X_Offset_1", "90"))
$mfaRetryXOffsets[1] = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_X_Offset_2", "168"))
$mfaRetryXOffsets[2] = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_X_Offset_3", "242"))
$mfaRetryXOffsets[3] = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_X_Offset_4", "320"))
$mfaRetryXOffsets[4] = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_X_Offset_5", "396"))
$mfaRetryXOffsets[5] = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_X_Offset_6", "473"))
Global $mfaRetryYOffset = Int(IniRead($configFile, "MFA_Settings", "MFA_Retry_Y_Offset", "178"))

Global $mfaVerifyX = Int(IniRead($configFile, "MFA_Settings", "MFA_Verify_X", "440"))
Global $mfaVerifyY = Int(IniRead($configFile, "MFA_Settings", "MFA_Verify_Y", "280"))

; Load timing settings
Local $baseShortDelay = Int(IniRead($configFile, "Timing", "Short_Delay", "200"))
Local $baseMediumDelay = Int(IniRead($configFile, "Timing", "Medium_Delay", "300"))
Local $baseLongDelay = Int(IniRead($configFile, "Timing", "Long_Delay", "500"))
Local $baseLaunchDelay = Int(IniRead($configFile, "Timing", "Launch_Delay", "1000"))

; Speed is a percentage of script speed where 100 = default speed.
; Higher speed means shorter delays.
Local $speed = 100
If $userSettingsSection <> "" Then
	$speed = Int(IniRead($configFile, $userSettingsSection, "Speed", "100"))
Else
	; Backward compatibility if Speed is placed in [Timing].
	$speed = Int(IniRead($configFile, "Timing", "Speed", "100"))
EndIf

If $speed < 10 Then $speed = 10
If $speed > 500 Then $speed = 500

Global $shortDelay = Int(($baseShortDelay * 100) / $speed)
Global $mediumDelay = Int(($baseMediumDelay * 100) / $speed)
Global $longDelay = Int(($baseLongDelay * 100) / $speed)
Global $launchDelay = Int(($baseLaunchDelay * 100) / $speed)

; Ensure no delay drops to zero due to rounding.
If $shortDelay < 1 Then $shortDelay = 1
If $mediumDelay < 1 Then $mediumDelay = 1
If $longDelay < 1 Then $longDelay = 1
If $launchDelay < 1 Then $launchDelay = 1

; Optional A/B toggle for more aggressive interaction timing once prompts are visible.
; Can be set in [Timing] or [Debug] as 1/0, true/false, yes/no, on/off.
Global $g_aggressiveInteractionMode = ReadIniBool($configFile, "Timing", "Aggressive_Interaction_Mode", False)
If ReadIniBool($configFile, "Debug", "Aggressive_Interaction_Mode", False) Then $g_aggressiveInteractionMode = True
If $g_aggressiveInteractionMode Then ConsoleWrite("Aggressive interaction mode ENABLED." & @CRLF)

; Validate critical settings
If $username = "" Or $password = "" Then
	MsgBox(16, "Configuration Error", "Username or Password not set in config.ini")
	Exit
EndIf

; One-time migration: if credentials were loaded from legacy formats, persist DPAPI and clear legacy keys.
If Not $loadedFromDPAPI Then
	If $debugPlaintextCreds Then
		ConsoleWrite("DEBUG: Skipping credential migration to DPAPI (plaintext debug override active)." & @CRLF)
	Else
	Local $dpapiWriteSection = $DPAPI_LEGACY_SECTION
	If $userSettingsSection <> "" Then $dpapiWriteSection = $userSettingsSection

	If MigrateLegacyCredentialsToDPAPI($configFile, $username, $password, $dpapiWriteSection) Then
		ConsoleWrite("Migrated credentials to DPAPI and cleared legacy config entries." & @CRLF)
	Else
		ConsoleWrite("Credential migration to DPAPI failed. Continuing with loaded credentials for this run." & @CRLF)
	EndIf
	EndIf
EndIf

If $vpnApp = "" Or Not FileExists($vpnApp) Then
	MsgBox(16, "Configuration Error", "VPN application path not found. Check VPN_App in config.ini:" & @CRLF & $vpnApp)
	Exit
EndIf

If $strataApp = "" Or Not FileExists($strataApp) Then
	MsgBox(16, "Configuration Error", "Strata application path not found. Check Strata_App in config.ini:" & @CRLF & $strataApp)
	Exit
EndIf

; Other global variables
Global $width = 360
Global $height = 100
Global Const $CS_DROPSHADOW = 0x00020000
; Prevent credential re-submission loops when Cisco recreates/refreshes dialogs.
; Keyed by the actual window handle, not title.
Global $g_lastCredSubmitHwnd = 0
Global $g_lastCredSubmitTick = 0
; Fast UI polling/settle delays used once a window/control is already present.
Global Const $FAST_UI_POLL_MS = 20
Global Const $FAST_UI_SETTLE_MS = 15


; MFA Entry collects a code after Cisco has been connected for one second.
Global $g_mfaCapturing = False
Global $g_mfaGui = 0, $g_mfaInput = 0, $g_mfaCode = "", $g_mfaOwner = 0

; === Entry Point ===
PopUpCurrentlyRunningWindow()
CheckIfDialogsOrStrataNeedClosing()
Local $startedStrata = StartStrataInBackgroundIfProcessNotRunning()

; VPN must be confirmed before we touch/activate Strata
; Note: DoVPNConnect returns True if already connected OR if successfully connected
If Not DoVPNConnect(0) Then
	ConsoleWrite("VPN was not confirmed connected. Exiting before launching Strata." & @CRLF)
	CleanUpStatus()
	Exit
EndIf

Sleep(1000)
If $startedStrata Then StartMFAEntry()
DoRunStrata()
CleanUpStatus()
Exit


Func StartStrataInBackgroundIfProcessNotRunning()
	If IsStrataProcessRunning() Then
		ConsoleWrite("Strata process already running. Not launching early." & @CRLF)
		Return False
	EndIf

	ConsoleWrite("Starting Strata early while VPN connects..." & @CRLF)
	ShellExecute($strataApp)
	If @error Then
		ConsoleWrite("Early Strata ShellExecute failed. @error=" & @error & @CRLF)
		Return False
	EndIf

	Return True
EndFunc

Func CheckIfDialogsOrStrataNeedClosing()
	Local $title = "Application Error"
	Local $class = "[CLASS:WindowsForms10.Window.8.app.0.3ce0bb8_r]"

	If WinExists($title, "") Or WinGetClassTitle($title) = $class Then
		WinActivate($title)
		WinWaitActive($title, "", 2)
		Local $buttonClass = "[CLASS:WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad1; INSTANCE:2]"
		If WaitForControlVisible($title, $buttonClass, 500) Then
			ControlClick($title, "", $buttonClass)
		EndIf
	EndIf

	$title = "Cisco AnyConnect"
	$class = "[CLASS:#32770]"
	Local $button = "[CLASS:Button; INSTANCE:1]"

	If WinExists($title, "") Or WinGetClassTitle($title) = $class Then
		WinActivate($title)
		WinWaitActive($title, "", 2)
		If WaitForControlVisible($title, $button, 500) Then
			ControlClick($title, "", $button)
		EndIf
	EndIf

	ConnectAlreadyInInProgressDialog()
EndFunc


Func ConnectAlreadyInInProgressDialog()
	Local $title = "[TITLE:Cisco AnyConnect; CLASS:#32770]"
	Local $button = "[CLASS:Button; INSTANCE:1]"

	If WinExists($title) Then
		Local $dialogText = WinGetText($title)
		If StringInStr($dialogText, "Connect already in progress") = 0 Then Return False

		WinActivate($title)
		WinWaitActive($title, "", 2)
		If WaitForControlVisible($title, $button, 500) Then
			ControlClick($title, "", $button)
			Return True
		EndIf
	EndIf
	Return False
EndFunc


Func SubmitVPNPasswordIfPromptVisible($vpnLoginWindow)
	If Not WinExists($vpnLoginWindow) Then Return False
	If Not IsVPNCredentialPromptVisible($vpnLoginWindow) Then Return False

	Local $hCred = WinGetHandle($vpnLoginWindow)
	Local $winTxt = WinGetText($vpnLoginWindow)
	Local $isLoginFailedPrompt = (StringInStr($winTxt, "Login failed") > 0)

	; Guard against rapid re-submits while Cisco is transitioning/repainting.
	; Allow immediate resubmit only when explicit "Login failed" is shown.
	If $hCred = $g_lastCredSubmitHwnd And Not $isLoginFailedPrompt Then
		; Treat as success: we already submitted to this exact dialog recently.
		If TimerDiff($g_lastCredSubmitTick) < 8000 Then Return True
	EndIf

	WinActivate($vpnLoginWindow)
	WinWaitActive($vpnLoginWindow, "", 3)
	Sleep($FAST_UI_SETTLE_MS)

	; Ensure fields are actually ready before writing.
	Local $ready = False
	For $i = 1 To 10
		If ControlCommand($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", "IsVisible", "") _
				And ControlCommand($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", "IsVisible", "") Then
			$ready = True
			ExitLoop
		EndIf
		Sleep($FAST_UI_POLL_MS)
	Next
	If Not $ready Then Return False

	; Re-apply username only when missing/wrong or on explicit login-failed prompt.
	Local $currentUser = ControlGetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]")
	If $isLoginFailedPrompt Or $currentUser <> $username Then
		ControlSetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", "")
	EndIf
	; Always clear password field before typing.
	ControlSetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", "")
	Sleep($FAST_UI_SETTLE_MS)

	Local $usernameSet = False
	For $setUserRetry = 1 To 3
		ControlSetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", $username)
		Sleep($FAST_UI_SETTLE_MS)
		Local $verifyUser = ControlGetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]")
		If $verifyUser = $username Then
			$usernameSet = True
			ExitLoop
		EndIf
	Next

	Local $passwordSet = False
	; Prefer ControlSetText first (most reliable when prompt already exists before script start).
	If ControlSetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", $password) Then
		$passwordSet = True
	Else
		; Fallback for secure edits that reject ControlSetText.
		ControlFocus($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]")
		Sleep($FAST_UI_SETTLE_MS)
		ControlSend($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", "^a")
		Sleep($FAST_UI_SETTLE_MS)
		ControlSend($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", "{DEL}")
		Sleep($FAST_UI_SETTLE_MS)
		ControlSend($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", "{RAW}" & $password)
		$passwordSet = True
	EndIf

	ConsoleWrite("Credential submit prep: usernameSet=" & $usernameSet & ", passwordSet=" & $passwordSet & @CRLF)

	For $clickRetry = 1 To 3
		If ControlClick($vpnLoginWindow, "", "[CLASS:Button; INSTANCE:1]") Then
			$g_lastCredSubmitHwnd = $hCred
			$g_lastCredSubmitTick = TimerInit()
			Return True
		EndIf
		Sleep($FAST_UI_POLL_MS)
	Next

	Return False
EndFunc


Func IsVPNCredentialPromptVisible($vpnLoginWindow)
	If Not WinExists($vpnLoginWindow) Then Return False
	If IsVPNDuoPromptVisible($vpnLoginWindow) Then Return False
	If Not ControlCommand($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:2]", "IsVisible", "") Then Return False
	Return True
EndFunc


Func IsVPNDuoPromptVisible($vpnLoginWindow)
	If Not WinExists($vpnLoginWindow) Then Return False

	Local $txt = WinGetText($vpnLoginWindow)
	If StringInStr($txt, "Duo two-factor login") > 0 Then Return True
	If StringInStr($txt, "Enter a passcode or select one of the following options") > 0 Then Return True
	If StringInStr($txt, "Answer:") > 0 And StringInStr($txt, "Duo") > 0 Then Return True

	Return False
EndFunc


Func IsVPNAuthPromptVisible($vpnLoginWindow)
	If Not WinExists($vpnLoginWindow) Then Return False
	If IsVPNDuoPromptVisible($vpnLoginWindow) Then Return True
	If IsVPNCredentialPromptVisible($vpnLoginWindow) Then Return True
	Return False
EndFunc


Func SubmitVPNDuoPushIfPromptVisible($vpnLoginWindow)
	If Not WinExists($vpnLoginWindow) Then Return False
	If Not IsVPNDuoPromptVisible($vpnLoginWindow) Then Return False
	If Not ControlCommand($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", "IsVisible", "") Then Return False

	WinActivate($vpnLoginWindow)
	WinWaitActive($vpnLoginWindow, "", 3)
	Sleep($FAST_UI_SETTLE_MS)

	ControlSetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", "1")
	Sleep($FAST_UI_SETTLE_MS)

	For $clickRetry = 1 To 3
		If ControlClick($vpnLoginWindow, "", "[CLASS:Button; INSTANCE:1]") Then
			ExitLoop
		EndIf
		Sleep($FAST_UI_POLL_MS)
	Next

	; Wait only until Duo prompt transitions (or a bounded timeout), then retry once if still visible.
	If Not WaitForVPNDuoPromptToChange($vpnLoginWindow, GetAdaptiveDuoRetryProbeWaitMs()) Then
		ControlSetText($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", "1")
		Sleep($FAST_UI_SETTLE_MS)
		ControlClick($vpnLoginWindow, "", "[CLASS:Button; INSTANCE:1]")
	EndIf

	Return True
EndFunc


Func StartVPNConnectAttemptIfNeeded($vpnLoginWindow)
	If IsVPNAlreadyConnected() Then Return False
	; If any auth/login window is already up, never trigger another Connect click.
	If WinExists($vpnLoginWindow) Then Return False
	If ConnectAlreadyInInProgressDialog() Then Return False
	If IsVPNAuthPromptVisible($vpnLoginWindow) Then Return False

	If Not WinExists($VPN_CONNECTED_WINDOW) Then
		ShellExecute($vpnApp)
		If Not WaitForWindow($VPN_CONNECTED_WINDOW, 5) Then Return False
	EndIf

	WinActivate($VPN_CONNECTED_WINDOW)
	WinWaitActive($VPN_CONNECTED_WINDOW, "", 3)

	Local $buttonText = ControlGetText($VPN_CONNECTED_WINDOW, "", "[CLASS:Button; INSTANCE:1]")
	If $buttonText = "Disconnect" Then Return False

	For $clickRetry = 1 To 3
		If ControlClick($VPN_CONNECTED_WINDOW, "", "[CLASS:Button; INSTANCE:1]") Then ExitLoop
		Sleep($FAST_UI_POLL_MS)
	Next

	Sleep($FAST_UI_SETTLE_MS)
	Return True
EndFunc


Func HandleAuthenticationTimeoutDialog($vpnLoginWindow)
	Local $title = "[TITLE:Cisco AnyConnect; CLASS:#32770]"
	Local $button = "[CLASS:Button; INSTANCE:1]"

	If Not WinExists($title) Then Return False

	Local $dialogText = WinGetText($title)
	If StringInStr($dialogText, "Authentication attempt timed out") = 0 Then Return False

	WinActivate($title)
	WinWaitActive($title, "", 2)
	If WaitForControlVisible($title, $button, 500) Then
		ControlClick($title, "", $button)
	EndIf

	; Timeout returns to auth flow: allow immediate credential re-submit.
	$g_lastCredSubmitHwnd = 0
	$g_lastCredSubmitTick = 0

	StartVPNConnectAttemptIfNeeded($vpnLoginWindow)
	Return True
EndFunc


Func HandleConnectInProgressAndLogin($vpnLoginWindow)
	Local $handledConnectInProgress = ConnectAlreadyInInProgressDialog()
	Local $handledAuthTimeout = HandleAuthenticationTimeoutDialog($vpnLoginWindow)

	; This helper should only resolve Cisco transition/error dialogs.
	; Credential submission is handled explicitly in DoVPNConnect flow.
	If $handledConnectInProgress Or $handledAuthTimeout Then Return
EndFunc


Func DoVPNConnect($retry)
	Local $vpnLoginWindow = "Cisco AnyConnect | " & $vpnServer
	Local $hadExistingAuthPrompt = WinExists($vpnLoginWindow)
	Local $hadConnectWindow = WinExists($VPN_CONNECTED_WINDOW)

	; If Cisco is already waiting for credentials, do not relaunch vpnui.
	; Relaunching can interrupt the focus/state of the existing authentication dialog.
	If Not $hadExistingAuthPrompt And Not $hadConnectWindow Then
		ShellExecute($vpnApp)
		Sleep($launchDelay)
		HandleConnectInProgressAndLogin($vpnLoginWindow)
	Else
		ConsoleWrite("Existing Cisco window detected. Reusing without relaunch." & @CRLF)
	EndIf

	; If Cisco already opened the auth dialog, do not drive the main window again.
	If Not WinExists($vpnLoginWindow) Then
		If Not WaitForWindow($VPN_CONNECTED_WINDOW, 10) Then
			ConsoleWrite("Cisco main window did not appear after launch. VPN connection was not confirmed." & @CRLF)
			Return False
		EndIf

		WinActivate($VPN_CONNECTED_WINDOW)
		WinWaitActive($VPN_CONNECTED_WINDOW, "", 3)
		Sleep($FAST_UI_SETTLE_MS)
		HandleConnectInProgressAndLogin($vpnLoginWindow)

		Local $buttonText = ControlGetText($VPN_CONNECTED_WINDOW, "", "[CLASS:Button; INSTANCE:1]")

		If $buttonText = "Disconnect" Then
			If IsVPNAlreadyConnected() Then
				ConsoleWrite("VPN is already connected. Closing window." & @CRLF)
				WinClose($VPN_CONNECTED_WINDOW)
				Return True
			EndIf
		EndIf

		; If auth is already in progress, do not click Connect again.
		If IsVPNAuthPromptVisible($vpnLoginWindow) Then
			ConsoleWrite("VPN auth prompt already visible. Skipping Connect click." & @CRLF)
		Else
			; Click connect button with retry
			For $clickRetry = 1 To 3
				If ControlClick($VPN_CONNECTED_WINDOW, "", "[CLASS:Button; INSTANCE:1]") Then
					ExitLoop
				EndIf
				Sleep($FAST_UI_POLL_MS)
			Next
			Sleep($FAST_UI_SETTLE_MS)
		EndIf
	EndIf

	If Not WaitForWindow($vpnLoginWindow, 10) Then Return False

	WinActivate($vpnLoginWindow)
	WinWaitActive($vpnLoginWindow, "", 3)
	Sleep($FAST_UI_SETTLE_MS)

	; Duo already active from a previous attempt/session path.
	If IsVPNDuoPromptVisible($vpnLoginWindow) Then
		If SubmitVPNDuoPushIfPromptVisible($vpnLoginWindow) Then
			; Continue into connection-complete wait below.
		Else
			MsgBox(48, "2FA Error", "Duo prompt was detected but could not be submitted.")
			Return False
		EndIf
	Else
	; Verify credential fields are ready (and not the Duo prompt)
		Local $ready = False
		For $i = 1 To 10
			If IsVPNCredentialPromptVisible($vpnLoginWindow) Then
				$ready = True
				ExitLoop
			EndIf
			Sleep($FAST_UI_POLL_MS)
		Next

		If Not $ready Then
			ConsoleWrite("VPN credential fields did not become ready in time." & @CRLF)
			Return False
		EndIf

		If Not SubmitVPNPasswordIfPromptVisible($vpnLoginWindow) Then
			ConsoleWrite("Initial credential submit failed to execute." & @CRLF)
			Return False
		EndIf

		HandleConnectInProgressAndLogin($vpnLoginWindow)

		If Not WaitForWindow($vpnLoginWindow, 10) Then Return False

		; Wait for Duo field to appear
		Local $duoTimeout = TimerInit()
		While TimerDiff($duoTimeout) < 10000
			If IsVPNDuoPromptVisible($vpnLoginWindow) And ControlCommand($vpnLoginWindow, "", "[CLASS:Edit; INSTANCE:1]", "IsVisible", "") Then ExitLoop
			Sleep($FAST_UI_POLL_MS)
		WEnd

		If Not SubmitVPNDuoPushIfPromptVisible($vpnLoginWindow) Then
			If IsVPNCredentialPromptVisible($vpnLoginWindow) Then
				Local $credText = WinGetText($vpnLoginWindow)
				ConsoleWrite("Credential prompt reappeared before Duo. Retrying bounded login path." & @CRLF)
				If $retry < 2 Then
					Return DoVPNConnect($retry + 1)
				EndIf
				If StringInStr($credText, "Login failed") > 0 Then
					MsgBox(48, "VPN Error", "Cisco rejected the username/password after retries. Please verify credentials in config.ini.")
				Else
					MsgBox(48, "VPN Error", "Cisco returned to the username/password prompt before Duo after retries. Please confirm credentials and retry.")
				EndIf
				Return False
			EndIf

			MsgBox(48, "2FA Error", "Duo prompt did not appear in expected time.")
			Return False
		EndIf
	EndIf

	; Wait for connection to complete
	Local $timeout = 0
	Local $authRecoveryCount = 0
	Local $lastAuthRecoveryAt = -100
	While $timeout < 120
		HandleConnectInProgressAndLogin($vpnLoginWindow)

		; If Cisco drops back to auth during connect wait (common after slow Duo approval),
		; re-drive the auth flow in-place instead of idling until timeout.
		If WinExists($vpnLoginWindow) Then
			If IsVPNDuoPromptVisible($vpnLoginWindow) Then
				ConsoleWrite("Duo prompt visible during connect wait. Re-submitting push request." & @CRLF)
				SubmitVPNDuoPushIfPromptVisible($vpnLoginWindow)
			ElseIf IsVPNCredentialPromptVisible($vpnLoginWindow) Then
				If ($timeout - $lastAuthRecoveryAt) >= 3 Then
					ConsoleWrite("Credential prompt reappeared during connect wait. Re-submitting credentials." & @CRLF)
					If SubmitVPNPasswordIfPromptVisible($vpnLoginWindow) Then
						$authRecoveryCount += 1
						$lastAuthRecoveryAt = $timeout

						; Wait briefly for Duo prompt to return and auto-submit push.
						Local $duoRecoverWait = TimerInit()
						While TimerDiff($duoRecoverWait) < 12000
							HandleConnectInProgressAndLogin($vpnLoginWindow)
							If IsVPNDuoPromptVisible($vpnLoginWindow) Then
								SubmitVPNDuoPushIfPromptVisible($vpnLoginWindow)
								ExitLoop
							EndIf
							If Not WinExists($vpnLoginWindow) Then ExitLoop
							Sleep($FAST_UI_POLL_MS)
						WEnd
					EndIf
				EndIf

				If $authRecoveryCount > 3 Then
					ConsoleWrite("Exceeded in-loop auth recovery attempts." & @CRLF)
					If $retry < 2 Then
						Return DoVPNConnect($retry + 1)
					EndIf
					MsgBox(48, "VPN Error", "Cisco repeatedly returned to username/password after Duo timeout. Please retry and approve Duo promptly.")
					Return False
				EndIf
			EndIf
		EndIf

		If WinExists("Cisco AnyConnect") Then
			If WinGetText("Cisco AnyConnect") = "Connection attempt failed.  Please try again." Then
				ControlClick("Cisco AnyConnect", "", "[CLASS:Button; INSTANCE:1]")
				Sleep($FAST_UI_SETTLE_MS)
				If $retry < 2 Then
					Return DoVPNConnect($retry + 1)
				Else
					Local $res = MsgBox(4, "Retry VPN?", "VPN authentication failed twice. Try again?")
					If $res = 6 Then Return DoVPNConnect(0)
					Return False
				EndIf
			EndIf
		EndIf

		; Check if connected - improved detection
		If WinExists($VPN_CONNECTED_WINDOW) Then
			Local $buttonText = ControlGetText($VPN_CONNECTED_WINDOW, "", "[CLASS:Button; INSTANCE:1]")
			If $buttonText = "Disconnect" Then
				ConsoleWrite("VPN button shows 'Disconnect' - assuming connected." & @CRLF)
				WinClose($VPN_CONNECTED_WINDOW)
				Return True
			EndIf
		EndIf

		Sleep(1000)
		$timeout += 1
	WEnd

	ConsoleWrite("VPN connection timeout after 120 seconds." & @CRLF)
	Return False
EndFunc


Func IsVPNAlreadyConnected()
	; IMPORTANT: Simplified check - if the button says "Disconnect", VPN is connected
	; The exact status text varies and is unreliable
	ConsoleWrite("IsVPNAlreadyConnected() called" & @CRLF)

	If Not WinExists($VPN_CONNECTED_WINDOW) Then
		ConsoleWrite("  - VPN window does not exist" & @CRLF)
		Return False
	EndIf

	ConsoleWrite("  - VPN window exists" & @CRLF)

	Local $buttonText = ControlGetText($VPN_CONNECTED_WINDOW, "", "[CLASS:Button; INSTANCE:1]")

	ConsoleWrite("  - Button text: '" & $buttonText & "'" & @CRLF)

	If $buttonText = "Disconnect" Then
		ConsoleWrite("  - Result: TRUE (button is 'Disconnect')" & @CRLF)
		Return True
	EndIf

	ConsoleWrite("  - Result: FALSE (button is not 'Disconnect')" & @CRLF)
	Return False
EndFunc


; ============================================
; UPDATED: DoRunStrata() with safer timing + MFA/Privacy detection
; ============================================
Func DoRunStrata()
	ConsoleWrite("=== DoRunStrata() STARTED ===" & @CRLF)

	; VPN was already confirmed by DoVPNConnect() before this function was called
	; We don't need to check again here

	; === Handle mid-login states first (prevents fall-through relaunch) ===
	ConsoleWrite("Checking for Privacy window..." & @CRLF)
	If WinExists($STRATA_PRIVACY_TITLE) Then
		ConsoleWrite("Privacy screen already present. Accepting..." & @CRLF)
		AcceptPrivacy()
		Return
	EndIf
	ConsoleWrite("Privacy window: NOT FOUND" & @CRLF)

	ConsoleWrite("Checking for MFA window..." & @CRLF)
	If WinExists($STRATA_MFA_TITLE) Then
		ConsoleWrite("MFA window already present. Proceeding with MFA..." & @CRLF)
		ManageMFA()
		Return
	EndIf
	ConsoleWrite("MFA window: NOT FOUND" & @CRLF)

	; === FIX #2: Add proper waits after login ===
	ConsoleWrite("Checking for Login window..." & @CRLF)
	If WinExists($STRATA_LOGIN_TITLE) Then
		ConsoleWrite("Strata login window detected. Submitting credentials/unlock..." & @CRLF)
		unlockWithPassOrUserAndPass()

		; Wait for login window to close
		WinWaitClose($STRATA_LOGIN_TITLE, "", 5)
		Local $state = WaitForStrataPostLoginState(12)
		Switch $state
			Case "MAIN_READY"
				ConsoleWrite("Strata main window ready after login/unlock." & @CRLF)
				Return
			Case "PRIVACY"
				ConsoleWrite("Privacy window reached after login/unlock." & @CRLF)
				AcceptPrivacy()
				Return
			Case "MFA"
				ConsoleWrite("MFA window reached after login/unlock." & @CRLF)
				ManageMFA()
				Return
			Case Else
				ConsoleWrite("Post-login state not detected in time." & @CRLF)
				; Try to detect what state we're actually in
				Sleep(1000)
				If WinExists($STRATA_MFA_TITLE) Then
					ConsoleWrite("Found MFA window on second check." & @CRLF)
					ManageMFA()
				ElseIf WinExists($STRATA_PRIVACY_TITLE) Then
					ConsoleWrite("Found Privacy window on second check." & @CRLF)
					AcceptPrivacy()
				Else
					ConsoleWrite("No known state detected after fallback check." & @CRLF)
				EndIf
				Return
		EndSwitch
	EndIf
	ConsoleWrite("Login window: NOT FOUND" & @CRLF)

	; === Handle Application Error ===
	ConsoleWrite("Checking for Application Error window..." & @CRLF)
	If WinExists("Application Error") Then
		ConsoleWrite("Application Error window found!" & @CRLF)
		Local $winText = WinGetText("Application Error")
		If StringInStr($winText, "Server communication error") Then
			ConsoleWrite("Strata server error dialog detected. Clicking Restart..." & @CRLF)
			WinActivate("Application Error")
			WinWaitActive("Application Error", "", 2)
			ControlClick("Application Error", "", "[NAME:restartButton]")
			Local $state2 = WaitForStrataAnyState(10)
			If $state2 <> "" Then
				DoRunStrata() ; one pass to handle whichever state it reached
			EndIf
		Else
			ConsoleWrite("Application Error window found, but text did not match expected server error. No action taken." & @CRLF)
		EndIf
		Return
	EndIf
	ConsoleWrite("Application Error window: NOT FOUND" & @CRLF)

	; === Strata already open - handle locked/unlocked state ===
	If WinExists($STRATA_UNLOCK_TITLE) Then
		ConsoleWrite("Strata unlock window already present. Submitting password..." & @CRLF)
		unlockWithPassOrUserAndPass()
		Return
	EndIf

	ConsoleWrite("Checking for Strata Main window..." & @CRLF)
	Local $hStrataMain = FindStrataMainWindow()
	If $hStrataMain <> 0 Then
		ConsoleWrite("Strata Main window found!" & @CRLF)
		If IsStrataLocked($hStrataMain) Then
			ConsoleWrite("Strata is open but locked. Attempting to unlock..." & @CRLF)
			UnlockStrataSession($hStrataMain)

			Local $state3 = WaitForStrataPostLoginState(12)
			Switch $state3
				Case "MAIN_READY"
					ConsoleWrite("Strata unlocked and main window ready." & @CRLF)
					Return
				Case "PRIVACY"
					ConsoleWrite("Privacy window reached after unlock." & @CRLF)
					AcceptPrivacy()
					Return
				Case "MFA"
					ConsoleWrite("MFA window reached after unlock." & @CRLF)
					ManageMFA()
					Return
				Case Else
					ConsoleWrite("Post-unlock state not detected in time." & @CRLF)
					; Try to detect what state we're actually in
					Sleep(1000)
					If WinExists($STRATA_MFA_TITLE) Then
						ConsoleWrite("Found MFA window on second check." & @CRLF)
						ManageMFA()
					ElseIf WinExists($STRATA_PRIVACY_TITLE) Then
						ConsoleWrite("Found Privacy window on second check." & @CRLF)
						AcceptPrivacy()
					EndIf
					Return
			EndSwitch
		Else
			ConsoleWrite("Strata is already open and unlocked. Activating it..." & @CRLF)
			WinActivate($hStrataMain)
			WinWaitActive($hStrataMain, "", 2)
			Return
		EndIf
	EndIf

	; If process is running but window title/state is slow or non-standard, still try unlock path first.
	If IsStrataProcessRunning() Then
		ConsoleWrite("Strata process detected without matched main window. Trying unlock/login dialogs..." & @CRLF)
		If WinExists($STRATA_UNLOCK_TITLE) Or WinExists($STRATA_LOGIN_TITLE) Then
			unlockWithPassOrUserAndPass()
			Return
		EndIf
	EndIf

	ConsoleWrite("Strata Main window: NOT FOUND" & @CRLF)

	; === If we got here, Strata is not open - Launch it ===
	ConsoleWrite("*** REACHED LAUNCH SECTION ***" & @CRLF)
	ConsoleWrite("Strata not detected. Launching Strata..." & @CRLF)
	ConsoleWrite("Strata app path: " & $strataApp & @CRLF)

	StartMFAEntry()
	ShellExecute($strataApp)
	ConsoleWrite("ShellExecute called. Polling immediately for Strata state..." & @CRLF)

	ConsoleWrite("Waiting for Strata to reach any state (20 second timeout)..." & @CRLF)
	Local $state4 = WaitForStrataAnyState(20)
	ConsoleWrite("WaitForStrataAnyState returned: '" & $state4 & "'" & @CRLF)

	Switch $state4
		Case "LOGIN"
			ConsoleWrite("Strata reached LOGIN state after launch." & @CRLF)
			WinWait($STRATA_LOGIN_TITLE, "", 5)
			WinActivate($STRATA_LOGIN_TITLE)
			WinWaitActive($STRATA_LOGIN_TITLE, "", 3)

			; Verify controls are ready
			Local $controlReady = False
			For $i = 1 To 10
				If ControlCommand($STRATA_LOGIN_TITLE, "", "Edit2", "IsVisible", "") Then
					$controlReady = True
					ExitLoop
				EndIf
				Sleep($FAST_UI_POLL_MS)
			Next

			If $controlReady Then
				ControlSetText($STRATA_LOGIN_TITLE, "", "Edit2", $username)
				Sleep($FAST_UI_SETTLE_MS)
				ControlSetText($STRATA_LOGIN_TITLE, "", "Edit3", $password)
				Sleep($FAST_UI_SETTLE_MS)
				ControlClick($STRATA_LOGIN_TITLE, "", "Button1")
				Sleep($FAST_UI_SETTLE_MS)
			EndIf

			ManageMFA()
			Return
		Case "MFA"
			ConsoleWrite("Strata reached MFA state after launch." & @CRLF)
			ManageMFA()
			Return
		Case "PRIVACY"
			ConsoleWrite("Strata reached PRIVACY state after launch." & @CRLF)
			AcceptPrivacy()
			Return
		Case "MAIN"
			ConsoleWrite("Strata reached MAIN state after launch." & @CRLF)
			Local $hStrataMainReady = FindStrataMainWindow()
			If $hStrataMainReady <> 0 Then
				If IsStrataLocked($hStrataMainReady) Then
					ConsoleWrite("MAIN state is login/locked. Clicking login and continuing flow..." & @CRLF)
					UnlockStrataSession($hStrataMainReady)
					Local $state5 = WaitForStrataPostLoginState(12)
					Switch $state5
						Case "PRIVACY"
							AcceptPrivacy()
						Case "MFA"
							ManageMFA()
						Case Else
							; Either already ready or next state did not need action.
					EndSwitch
				Else
					WinActivate($hStrataMainReady)
					WinWaitActive($hStrataMainReady, "", 2)
				EndIf
			Else
				WinActivate($STRATA_MAIN_TITLE)
				WinWaitActive($STRATA_MAIN_TITLE, "", 2)
			EndIf
			Return
		Case Else
			ConsoleWrite("Strata did not reach a known state after launch (timeout)." & @CRLF)
			Return
	EndSwitch
EndFunc


; ============================================
; NEW helpers (timing/state)
; ============================================
Func WaitForStrataPostLoginState($timeoutSeconds = 12)
	Local $start = TimerInit()

	While TimerDiff($start) < ($timeoutSeconds * 1000)
		If WinExists($STRATA_PRIVACY_TITLE) Then Return "PRIVACY"
		If WinExists($STRATA_MFA_TITLE) Then Return "MFA"

		If FindStrataMainWindow() <> 0 Then
			If IsStrataMainReady() Then Return "MAIN_READY"
		EndIf

		Sleep(25)
	WEnd

	Return ""
EndFunc


Func WaitForStrataAnyState($timeoutSeconds = 20)
	Local $start = TimerInit()

	While TimerDiff($start) < ($timeoutSeconds * 1000)
		If WinExists($STRATA_LOGIN_TITLE) Then Return "LOGIN"
		If WinExists($STRATA_MFA_TITLE) Then Return "MFA"
		If WinExists($STRATA_PRIVACY_TITLE) Then Return "PRIVACY"
		If FindStrataMainWindow() <> 0 Then Return "MAIN"
		Sleep(25)
	WEnd

	Return ""
EndFunc


Func IsStrataMainReady()
	; Keep your original heuristic, but allow more time via WaitForStrataPostLoginState.
	; If "Server: Strata MP Production" title is unreliable on your machine,
	; replace this with a different stable marker.
	Local $t = WinGetText("Server: Strata MP Production")
	If @error Then Return False

	If StringInStr($t, "Class Enrolment Lists") And StringInStr($t, "Statement of Attainment") Then
		Return True
	EndIf

	Return False
EndFunc


Func IsStrataProcessRunning()
	If ProcessExists($STRATA_EXE_NAME) Then Return True
	If ProcessExists($STRATA_ALT_NAME) Then Return True
	Return False
EndFunc


Func FindStrataMainWindow()
	; Prefer configured title first.
	Local $hWnd = WinGetHandle($STRATA_MAIN_TITLE)
	If Not @error And $hWnd <> 0 Then Return $hWnd

	; Fallback for title variants while keeping the known Strata class family.
	Local $aList = WinList("[REGEXPTITLE:.*Strata MP Production Horizon.*]")
	For $i = 1 To $aList[0][0]
		If $aList[$i][0] = "" Then ContinueLoop
		Local $hCandidate = $aList[$i][1]
		Local $cls = WinGetClassList($hCandidate)
		If StringInStr($cls, "WindowsForms10.Window.8.app.0.3ce0bb8") Then
			Return $hCandidate
		EndIf
	Next

	Return 0
EndFunc


; ============================================
; MFA / Privacy
; ============================================
Func ManageMFA()
	WaitForMFA()
	AcceptPrivacy()
EndFunc


Func WaitForMFA()
	Local $digits, $tryCount = 0
	Local $startTime = TimerInit()

	Do
		If TimerDiff($startTime) > 60000 Then
			MsgBox(48, "Timeout", "MFA process timed out after 60 seconds.")
			ProcessClose($STRATA_EXE_NAME)
			ProcessClose($STRATA_ALT_NAME)
			Exit
		EndIf

		If WinExists($STRATA_PRIVACY_TITLE) Then Return

		$digits = PromptForMFA()
		If @error Then Exit

		If WinExists($STRATA_PRIVACY_TITLE) Then Return

		If Not EnterMFA($digits, $tryCount) Then
			MsgBox(48, "MFA entry failed", "Could not set and verify all six digits. Please check the Strata MFA window.")
			Return
		EndIf

		Local $timer = TimerInit()
		Local $mfaPostSubmitPollMs = 100
		If $g_aggressiveInteractionMode Then $mfaPostSubmitPollMs = 25
		While TimerDiff($timer) < 5000
			Sleep($mfaPostSubmitPollMs)

			If WinExists($STRATA_PRIVACY_TITLE) Then
				Return
			EndIf

			Local $errorText = WinGetText($STRATA_MFA_TITLE)
			If StringInStr($errorText, "validating passcode") Then
				ConsoleWrite("MFA validation error detected. Retry count: " & ($tryCount + 1) & @CRLF)
				$tryCount += 1
				ExitLoop
			EndIf
		WEnd

		If WinExists($STRATA_PRIVACY_TITLE) Then Return
	Until $tryCount >= $MAX_MFA_ATTEMPTS

	MsgBox(48, "MFA Failed", "You have exceeded the maximum number of MFA attempts.")
	ProcessClose($STRATA_EXE_NAME)
	ProcessClose($STRATA_ALT_NAME)
	Exit
EndFunc


Func AcceptPrivacy()
	Local $hPrivacy = WinWait($STRATA_PRIVACY_TITLE, "", 5)
	If $hPrivacy = 0 Then Return
	Local $accept = "WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad12"
	If WaitForControlVisible($hPrivacy, $accept, 2000) Then ControlClick($hPrivacy, "", $accept)
EndFunc


Func StartMFAEntry()
	If $g_mfaGui <> 0 Or $g_mfaCode <> "" Then Return
	Opt("GUIOnEventMode", 1)
	$g_mfaGui = GUICreate("MFA Entry", 320, 160, -1, -1, -1, $WS_EX_TOPMOST)
	Local $label = GUICtrlCreateLabel("Enter 6-digit MFA code (e.g., 123456):", 20, 15, 280, 20)
	GUICtrlSetFont($label, 10, 400, 0, "Verdana")
	$g_mfaInput = GUICtrlCreateInput("", 20, 40, 280, 32)
	GUICtrlSetFont($g_mfaInput, 14, 700, 0, "Courier New")
	Local $ok = GUICtrlCreateButton("OK", 50, 95, 80, 30)
	Local $cancel = GUICtrlCreateButton("Cancel", 180, 95, 80, 30)
	GUICtrlSetState($ok, $GUI_DEFBUTTON)
	GUICtrlSetOnEvent($ok, "SaveMFAEntry")
	GUICtrlSetOnEvent($cancel, "CancelMFAEntry")
	GUISetOnEvent($GUI_EVENT_CLOSE, "CancelMFAEntry", $g_mfaGui)
	GUIRegisterMsg(0x0111, "MFAEntryChanged") ; WM_COMMAND / EN_CHANGE
	GUISetState(@SW_SHOW, $g_mfaGui)
	AdlibRegister("AttachMFAEntryOwner", 50)
	AttachMFAEntryOwner()
EndFunc

Func AttachMFAEntryOwner()
	If $g_mfaGui = 0 Then Return
	If Not WinExists($g_mfaGui) Then Return
	; Keep MFA Entry active throughout Strata startup and login.
	If BitAND(WinGetState($g_mfaGui), 4) And Not WinActive($g_mfaGui) Then WinActivate($g_mfaGui)
	Local $hOwner = WinGetHandle($STRATA_MFA_TITLE)
	If $hOwner = 0 Or $hOwner = $g_mfaOwner Then Return

	; GWLP_HWNDPARENT sets the owner of a top-level window, not a child parent.
	Local $setter = "SetWindowLongW"
	If @AutoItX64 Then $setter = "SetWindowLongPtrW"
	DllCall("user32.dll", "long_ptr", $setter, "hwnd", $g_mfaGui, "int", -8, "hwnd", $hOwner)
	If @error Then Return
	Local $ownerCheck = DllCall("user32.dll", "hwnd", "GetWindow", "hwnd", $g_mfaGui, "uint", 4)
	If @error Then Return
	If $ownerCheck[0] <> $hOwner Then Return

	; Disable the authentication window while its MFA Entry dialog is open.
	$g_mfaOwner = $hOwner
	WinSetState($g_mfaOwner, "", @SW_DISABLE)
	WinActivate($g_mfaGui)
EndFunc

; Arm capture synchronously after the first digit reaches the MFA input.
Func MFAEntryChanged($hWnd, $msg, $wParam, $lParam)
	If $hWnd = $g_mfaGui And $g_mfaGui <> 0 And Not $g_mfaCapturing Then
		If BitAND($wParam, 0xFFFF) = $g_mfaInput And BitShift($wParam, 16) = 0x0300 Then
			If StringRegExp(GUICtrlRead($g_mfaInput), "^\d{1,6}$") Then
				$g_mfaCapturing = True
				SetMFAEntryHotkeys(True)
			EndIf
		EndIf
	EndIf
	Return $GUI_RUNDEFMSG
EndFunc

Func SetMFAEntryHotkeys($enabled)
	Local $handler = ""
	If $enabled Then $handler = "CaptureMFAEntryKey"
	For $i = 0 To 9
		HotKeySet(String($i), $handler)
		HotKeySet("{NUMPAD" & $i & "}", $handler)
	Next
	HotKeySet("{ENTER}", $handler)
	HotKeySet("{NUMPADENTER}", $handler)
	HotKeySet("{BACKSPACE}", $handler)
EndFunc

Func CaptureMFAEntryKey()
	If $g_mfaGui = 0 Or Not $g_mfaCapturing Then Return
	Local $key = @HotKeyPressed
	Local $text = GUICtrlRead($g_mfaInput)
	Switch $key
		Case "{ENTER}", "{NUMPADENTER}"
			If StringRegExp($text, "^\d{6}$") Then SaveMFAEntry()
			Return
		Case "{BACKSPACE}"
			$text = StringTrimRight($text, 1)
		Case Else
			If StringLen($text) >= 6 Then Return
			$text &= StringRegExpReplace($key, "\D", "")
	EndSwitch
	GUICtrlSetData($g_mfaInput, $text)
	; Keep subsequent native input/paste positioned after the captured digits.
	GUICtrlSendMsg($g_mfaInput, 0x00B1, StringLen($text), StringLen($text))
EndFunc

Func StopMFAEntryCapture()
	If $g_mfaCapturing Then SetMFAEntryHotkeys(False)
	$g_mfaCapturing = False
	GUIRegisterMsg(0x0111, "")
EndFunc

Func SaveMFAEntry()
	Local $text = GUICtrlRead($g_mfaInput)
	If Not StringRegExp($text, "^\d{6}$") Then
		MsgBox(48, "Invalid", "Please enter exactly 6 digits.", 0, $g_mfaGui)
		Return
	EndIf
	StopMFAEntryCapture()
	$g_mfaCode = $text
	AdlibUnRegister("AttachMFAEntryOwner")
	RestoreMFAOwner()
	GUIDelete($g_mfaGui)
	$g_mfaGui = 0
EndFunc

Func RestoreMFAOwner()
	If $g_mfaOwner <> 0 And WinExists($g_mfaOwner) Then WinSetState($g_mfaOwner, "", @SW_ENABLE)
	$g_mfaOwner = 0
EndFunc

Func CancelMFAEntry()
	StopMFAEntryCapture()
	ProcessClose($STRATA_EXE_NAME)
	ProcessClose($STRATA_ALT_NAME)
	Exit
EndFunc

Func PromptForMFA()
	StartMFAEntry()
	While $g_mfaCode = ""
		Sleep(20)
	WEnd
	Local $digits[6]
	For $i = 0 To 5
		$digits[$i] = StringMid($g_mfaCode, $i + 1, 1)
	Next
	$g_mfaCode = ""
	Return $digits
EndFunc

Func EnterMFA($digits, $tryCount)
	; A code collected during startup stays unused until this window is ready.
	Local $hWnd = WinWait($STRATA_MFA_TITLE, "", 30)
	If $hWnd = 0 Then Return False
	Local $clear = "[CLASS:WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad1; INSTANCE:3]"
	Local $verify = "[CLASS:WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad1; INSTANCE:2]"
	If Not WaitForControlVisible($hWnd, $clear, 2000) Then Return False
	If Not WaitForControlVisible($hWnd, $verify, 2000) Then Return False

	; Left to right: EDIT instances 6 down to 1.
	Local $controls[6]
	For $i = 0 To 5
		$controls[$i] = "[CLASS:WindowsForms10.EDIT.app.0.3ce0bb8_r6_ad1; INSTANCE:" & (6 - $i) & "]"
		If Not WaitForControlVisible($hWnd, $controls[$i], 2000) Then Return False
	Next

	If Not ControlClick($hWnd, "", $clear) Then Return False
	Local $clearTimer = TimerInit(), $allEmpty = False
	While TimerDiff($clearTimer) < 2000
		$allEmpty = True
		For $i = 0 To 5
			Local $value = ControlGetText($hWnd, "", $controls[$i])
			If @error Or $value <> "" Then $allEmpty = False
		Next
		If $allEmpty Then ExitLoop
		Sleep(25)
	WEnd
	If Not $allEmpty Then Return False

	For $i = 0 To 5
		Local $matched = False
		For $attempt = 1 To 3
			If ControlSetText($hWnd, "", $controls[$i], $digits[$i]) Then
				Sleep(50)
				Local $entered = ControlGetText($hWnd, "", $controls[$i])
				If Not @error And $entered = $digits[$i] Then
					$matched = True
					ExitLoop
				EndIf
			EndIf
			Sleep(50)
		Next
		If Not $matched Then Return False
	Next

	; Verify the complete code before clicking the explicit Verify control.
	For $i = 0 To 5
		Local $finalDigit = ControlGetText($hWnd, "", $controls[$i])
		If @error Or $finalDigit <> $digits[$i] Then Return False
	Next
	Return ControlClick($hWnd, "", $verify) <> 0
EndFunc

; ============================================
; Strata lock handling
; ============================================
Func IsStrataLocked($hStrataMain = 0)
	If $hStrataMain = 0 Then $hStrataMain = FindStrataMainWindow()
	If $hStrataMain = 0 Then Return False

	; Some Strata builds show a Login button on the main shell instead of an unlock dialog.
	If ControlCommand($hStrataMain, "", "[NAME:_loginButton]", "IsVisible", "") Then Return True
	If ControlCommand($hStrataMain, "", "[NAME:_unlockButton]", "IsVisible", "") Then Return True

	Local $text = WinGetText($hStrataMain)
	If StringInStr($text, $STRATA_LOCK_TEXT_1) Or StringInStr($text, $STRATA_LOCK_TEXT_2) Then
		ConsoleWrite("Strata MP is locked." & @CRLF)
		Return True
	EndIf

	Return False
EndFunc


Func UnlockStrataSession($hStrataMain = 0)
	If $hStrataMain = 0 Then $hStrataMain = FindStrataMainWindow()
	If $hStrataMain = 0 Then Return ""

	ConsoleWrite("Attempting to unlock Strata MP session..." & @CRLF)
	WinActivate($hStrataMain)
	WinWaitActive($hStrataMain, "", 2)

	For $clickRetry = 1 To 3
		If ControlClick($hStrataMain, "", "[NAME:_loginButton]") Then
			ConsoleWrite("Login button clicked by name..." & @CRLF)
			ExitLoop
		EndIf
		If ControlClick($hStrataMain, "", "[NAME:_unlockButton]") Then
			ConsoleWrite("Unlock button clicked by name..." & @CRLF)
			ExitLoop
		EndIf
		If ControlClick($hStrataMain, "", "[CLASS:WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad1; INSTANCE:1]") Then
			ConsoleWrite("Unlock button clicked by class..." & @CRLF)
			ExitLoop
		EndIf
		If ControlClick($hStrataMain, "", "[CLASS:Button; INSTANCE:1]") Then
			ConsoleWrite("Unlock button clicked..." & @CRLF)
			ExitLoop
		EndIf
		Sleep($FAST_UI_POLL_MS)
	Next

	Return unlockWithPassOrUserAndPass()
EndFunc


Func unlockWithPassOrUserAndPass()
	Local $timer = TimerInit()

	While TimerDiff($timer) < 3000
		Sleep(25)

		If WinExists($STRATA_UNLOCK_TITLE) Then
			WinActivate($STRATA_UNLOCK_TITLE)
			WinWaitActive($STRATA_UNLOCK_TITLE, "", 2)
			If Not WaitForControlVisible($STRATA_UNLOCK_TITLE, "[CLASS:Edit; INSTANCE:3]", 500) Then ContinueLoop

			For $setRetry = 1 To 3
				ControlSetText($STRATA_UNLOCK_TITLE, "", "[CLASS:Edit; INSTANCE:3]", $password)
				Sleep($FAST_UI_SETTLE_MS)
				Local $verify = ControlGetText($STRATA_UNLOCK_TITLE, "", "[CLASS:Edit; INSTANCE:3]")
				If $verify = $password Then ExitLoop
				Sleep($FAST_UI_POLL_MS)
			Next

			For $clickRetry = 1 To 3
				If ControlClick($STRATA_UNLOCK_TITLE, "", "[CLASS:Button; INSTANCE:1]") Then
					ExitLoop
				EndIf
				Sleep($FAST_UI_POLL_MS)
			Next

			ConsoleWrite("Unlocking with password only." & @CRLF)
			Return "Password only"
		EndIf

		If WinExists($STRATA_LOGIN_TITLE) Then
			WinActivate($STRATA_LOGIN_TITLE)
			WinWaitActive($STRATA_LOGIN_TITLE, "", 2)
			If Not WaitForControlVisible($STRATA_LOGIN_TITLE, "[CLASS:Edit; INSTANCE:2]", 500) Then ContinueLoop

			; Set username with verification
			For $setRetry = 1 To 3
				ControlSetText($STRATA_LOGIN_TITLE, "", "[CLASS:Edit; INSTANCE:2]", $username)
				Sleep($FAST_UI_SETTLE_MS)
				Local $verify = ControlGetText($STRATA_LOGIN_TITLE, "", "[CLASS:Edit; INSTANCE:2]")
				If $verify = $username Then ExitLoop
				Sleep($FAST_UI_POLL_MS)
			Next

			ControlSetText($STRATA_LOGIN_TITLE, "", "[CLASS:Edit; INSTANCE:3]", $password)
			Sleep($FAST_UI_SETTLE_MS)

			For $clickRetry = 1 To 3
				If ControlClick($STRATA_LOGIN_TITLE, "", "[CLASS:Button; INSTANCE:1]") Then
					ExitLoop
				EndIf
				Sleep($FAST_UI_POLL_MS)
			Next

			ConsoleWrite("Lock/login screen detected. Submitting username and password." & @CRLF)
			Return "Username and password"
		EndIf
	WEnd

	Return ""
EndFunc


; ============================================
; Window wait helpers
; ============================================
Func FindUserSettingsSection($iniFile)
	Local $sections = IniReadSectionNames($iniFile)
	If @error Or Not IsArray($sections) Then Return ""

	For $i = 1 To $sections[0]
		Local $section = $sections[$i]
		Local $vpnPath = StringStripWS(IniRead($iniFile, $section, "VPN_App", ""), 3)
		Local $strataPath = StringStripWS(IniRead($iniFile, $section, "Strata_App", ""), 3)
		Local $encUser = StringStripWS(IniRead($iniFile, $section, "Username", ""), 3)
		Local $encPass = StringStripWS(IniRead($iniFile, $section, "Password", ""), 3)

		If $vpnPath <> "" And $strataPath <> "" And $encUser <> "" And $encPass <> "" Then
			Return $section
		EndIf
	Next

	Return ""
EndFunc


Func ReadIniBool($iniFile, $section, $key, $default = False)
	Local $raw = StringLower(StringStripWS(IniRead($iniFile, $section, $key, ""), 3))
	If $raw = "" Then Return $default

	Switch $raw
		Case "1", "true", "yes", "on"
			Return True
		Case "0", "false", "no", "off"
			Return False
	EndSwitch

	Return (Int($raw) <> 0)
EndFunc


Func GetAdaptiveDuoRetryProbeWaitMs()
	Local $waitMs = $longDelay
	If Not $g_aggressiveInteractionMode Then Return $waitMs

	; In aggressive mode, retry sooner if Duo prompt has not transitioned.
	$waitMs = 300
	If $longDelay < $waitMs Then $waitMs = $longDelay
	If $waitMs < 120 Then $waitMs = 120
	Return $waitMs
EndFunc


Func WaitForVPNDuoPromptToChange($vpnLoginWindow, $timeoutMs)
	Local $start = TimerInit()
	While TimerDiff($start) <= $timeoutMs
		If Not WinExists($vpnLoginWindow) Then Return True
		If Not IsVPNDuoPromptVisible($vpnLoginWindow) Then Return True
		Sleep($FAST_UI_POLL_MS)
	WEnd
	Return False ; Still visible after timeout
EndFunc


Func GetAdaptiveMFAWindowSettleMs()
	Local $waitMs = $longDelay
	If Not $g_aggressiveInteractionMode Then Return $waitMs

	; Cap the pre-coordinate settle in aggressive mode but still allow short layout stabilization.
	$waitMs = 250
	If $longDelay < $waitMs Then $waitMs = $longDelay
	If $waitMs < 80 Then $waitMs = 80
	Return $waitMs
EndFunc


Func GetAdaptiveMFAInputStepDelayMs()
	If $g_aggressiveInteractionMode Then Return 15
	Return 25
EndFunc


Func WaitForWindowRectStable($hWnd, $timeoutMs = 500, $pollMs = 20, $stableSamplesNeeded = 2)
	Local $start = TimerInit()
	Local $lastSig = ""
	Local $stableCount = 0

	While TimerDiff($start) <= $timeoutMs
		If Not WinExists($hWnd) Then Return False

		Local $pos = WinGetPos($hWnd)
		If Not @error And IsArray($pos) And UBound($pos) >= 4 Then
			Local $sig = $pos[0] & "," & $pos[1] & "," & $pos[2] & "," & $pos[3]
			If $sig = $lastSig Then
				$stableCount += 1
				If $stableCount >= $stableSamplesNeeded Then Return True
			Else
				$lastSig = $sig
				$stableCount = 0
			EndIf
		EndIf

		Sleep($pollMs)
	WEnd

	Return False
EndFunc


Func WaitForControlVisible($title, $control, $timeoutMs = 500, $pollMs = 20)
	Local $start = TimerInit()
	While 1
		If Not WinExists($title) Then Return False
		If ControlCommand($title, "", $control, "IsVisible", "") Then Return True
		If TimerDiff($start) > $timeoutMs Then Return False
		Sleep($pollMs)
	WEnd
EndFunc


Func WaitForWindow($title, $timeout = 5)
	Local $start = TimerInit()
	While Not WinExists($title)
		If TimerDiff($start) > $timeout * 1000 Then Return False
		Sleep(20)
	WEnd
	Return True
EndFunc


Func WaitForActive($title, $timeout = 2)
	Local $start = TimerInit()
	While Not WinActive($title)
		If TimerDiff($start) > $timeout * 1000 Then Return False
		Sleep(20)
	WEnd
	Return True
EndFunc


; ============================================
; Status window and misc
; ============================================
Func PopUpCurrentlyRunningWindow()
	Local $screenWidth = @DesktopWidth
	Local $screenHeight = @DesktopHeight

	Local $xPos = $screenWidth - $width - 200
	Local $yPos = $screenHeight - $height - 150

	Global $hStatusWin = GUICreate("", $width, $height, $xPos, $yPos, $WS_POPUP, BitOR($WS_EX_TOPMOST, $WS_EX_TOOLWINDOW))

	GUISetBkColor(0xFFFFFF, $hStatusWin)
	Global $mainBorder = GUICtrlCreateGraphic(0, 0, $width, $height)
	GUICtrlSetBkColor($mainBorder, $GUI_BKCOLOR_TRANSPARENT)
	GUICtrlSetColor($mainBorder, 0x0000FF)

	Local $aGet = DllCall("user32.dll", "int", "GetClassLongW", "hwnd", $hStatusWin, "int", $GCL_STYLE)
	If @error Or Not IsArray($aGet) Then
		MsgBox(16, "Error", "Failed to get class style.")
	Else
		DllCall("user32.dll", "int", "SetClassLongW", "hwnd", $hStatusWin, "int", $GCL_STYLE, "int", BitOR($aGet[0], $CS_DROPSHADOW))
	EndIf

	Global $label = GUICtrlCreateLabel("Launching VPN and STRATA...", 20, 35, $width - 40, 30, BitOR($SS_CENTER, $SS_NOPREFIX))
	GUICtrlSetFont($label, 10, 800, 0, "Verdana")

	GUISetState(@SW_SHOW, $hStatusWin)

	GUIRegisterMsg($WM_LBUTTONDOWN, "WM_LBUTTONDOWN")
	OnAutoItExitRegister("CleanUpStatus")
EndFunc


Func WinGetClassTitle($winTitle)
	Local $hwnd = WinGetHandle($winTitle)
	If @error Then Return ""

	Local $classList = WinGetClassList($hwnd)
	If @error Then Return ""

	Local $classes = StringSplit($classList, @CRLF, 1)
	If $classes[0] > 0 Then
		Return $classes[1]
	EndIf

	Return ""
EndFunc


Func WM_LBUTTONDOWN($hWnd, $iMsg, $wParam, $lParam)
	DllCall("user32.dll", "int", "SendMessage", "hwnd", $hWnd, "int", $WM_NCLBUTTONDOWN, "int", $HTCAPTION, "int", 0)
EndFunc


Func CleanUpStatus()
	StopMFAEntryCapture()
	RestoreMFAOwner()
	If WinExists($hStatusWin) Then GUIDelete($hStatusWin)
EndFunc


Func CaesarDecode($text, $shift = 3)
	Local $result = ""

	For $i = 1 To StringLen($text)
		Local $ch = StringMid($text, $i, 1)
		Local $code = Asc($ch)

		; Lowercase a-z
		If $code >= 97 And $code <= 122 Then
			Local $offset = Mod(($code - 97 - $shift), 26)
			If $offset < 0 Then $offset += 26
			$result &= Chr(97 + $offset)
			ContinueLoop
		EndIf

		; Uppercase A-Z
		If $code >= 65 And $code <= 90 Then
			Local $offsetU = Mod(($code - 65 - $shift), 26)
			If $offsetU < 0 Then $offsetU += 26
			$result &= Chr(65 + $offsetU)
			ContinueLoop
		EndIf

		; Preserve non-letters (spaces, digits, punctuation).
		$result &= $ch
	Next

	Return $result
EndFunc


Func MigrateLegacyCredentialsToDPAPI($iniFile, $plainUser, $plainPass, $targetSection = "Login - DPAPI encrypted")
	If $plainUser = "" Or $plainPass = "" Then Return False

	Local $encUser = DPAPI_ProtectString($plainUser)
	If @error Or $encUser = "" Then Return False

	Local $encPass = DPAPI_ProtectString($plainPass)
	If @error Or $encPass = "" Then Return False

	IniWrite($iniFile, $targetSection, "Username", $encUser)
	IniWrite($iniFile, $targetSection, "Password", $encPass)

	; Clear less-secure legacy entries once DPAPI values are stored.
	IniWrite($iniFile, "a", "b", "")
	IniWrite($iniFile, "a", "c", "")
	IniWrite($iniFile, "credentials", "us", "")
	IniWrite($iniFile, "credentials", "pw", "")
	IniWrite($iniFile, "Credentials", "Username", "")
	IniWrite($iniFile, "Credentials", "Password", "")

	Return True
EndFunc


Func DPAPI_ProtectString($plainText)
	If $plainText = "" Then Return SetError(1, 0, "")

	Local $inBin = StringToBinary($plainText, 4) ; UTF-8
	Local $inLen = BinaryLen($inBin)
	If $inLen = 0 Then Return SetError(2, 0, "")

	Local $tInData = DllStructCreate("byte[" & $inLen & "]")
	DllStructSetData($tInData, 1, $inBin)

	Local $tInBlob = DllStructCreate("dword cbData;ptr pbData")
	DllStructSetData($tInBlob, "cbData", $inLen)
	DllStructSetData($tInBlob, "pbData", DllStructGetPtr($tInData))

	Local $tOutBlob = DllStructCreate("dword cbData;ptr pbData")
	Local $aRet = DllCall("Crypt32.dll", "bool", "CryptProtectData", _
		"struct*", $tInBlob, _
		"wstr", "", _
		"ptr", 0, _
		"ptr", 0, _
		"ptr", 0, _
		"dword", 0, _
		"struct*", $tOutBlob)
	If @error Or Not IsArray($aRet) Or $aRet[0] = 0 Then Return SetError(3, 0, "")

	Local $outLen = DllStructGetData($tOutBlob, "cbData")
	Local $outPtr = DllStructGetData($tOutBlob, "pbData")
	If $outLen <= 0 Or $outPtr = 0 Then Return SetError(4, 0, "")

	Local $tOutData = DllStructCreate("byte[" & $outLen & "]", $outPtr)
	Local $outBin = DllStructGetData($tOutData, 1)

	DllCall("Kernel32.dll", "ptr", "LocalFree", "ptr", $outPtr)

	Return "0x" & Hex($outBin)
EndFunc


Func DPAPI_UnprotectString($cipherHex)
	$cipherHex = StringStripWS($cipherHex, 3)
	If $cipherHex = "" Then Return SetError(1, 0, "")

	; First try PowerShell-native decryption for ConvertFrom-SecureString values.
	Local $psCipher = $cipherHex
	If StringLeft($psCipher, 2) = "0x" Then $psCipher = StringTrimLeft($psCipher, 2)
	Local $psDecoded = UnprotectSecureStringViaPowerShell($psCipher)
	If Not @error And $psDecoded <> "" Then
		Return $psDecoded
	EndIf

	; Fallback: raw DPAPI blob format used by older script versions.
	Local $rawCipher = $cipherHex
	If StringLeft($rawCipher, 2) <> "0x" Then $rawCipher = "0x" & $rawCipher
	Local $inBin = Binary($rawCipher)
	Local $inLen = BinaryLen($inBin)
	If $inLen = 0 Then Return SetError(2, 0, "")

	Local $tInData = DllStructCreate("byte[" & $inLen & "]")
	DllStructSetData($tInData, 1, $inBin)

	Local $tInBlob = DllStructCreate("dword cbData;ptr pbData")
	DllStructSetData($tInBlob, "cbData", $inLen)
	DllStructSetData($tInBlob, "pbData", DllStructGetPtr($tInData))

	Local $tOutBlob = DllStructCreate("dword cbData;ptr pbData")
	Local $aRet = DllCall("Crypt32.dll", "bool", "CryptUnprotectData", _
		"struct*", $tInBlob, _
		"ptr", 0, _
		"ptr", 0, _
		"ptr", 0, _
		"ptr", 0, _
		"dword", 0, _
		"struct*", $tOutBlob)
	If @error Or Not IsArray($aRet) Or $aRet[0] = 0 Then Return SetError(3, 0, "")

	Local $outLen = DllStructGetData($tOutBlob, "cbData")
	Local $outPtr = DllStructGetData($tOutBlob, "pbData")
	If $outLen <= 0 Or $outPtr = 0 Then Return SetError(4, 0, "")

	Local $tOutData = DllStructCreate("byte[" & $outLen & "]", $outPtr)
	Local $outBin = DllStructGetData($tOutData, 1)

	DllCall("Kernel32.dll", "ptr", "LocalFree", "ptr", $outPtr)

	; Decode robustly:
	; - Legacy values created by this script decode as UTF-8.
	; - PowerShell ConvertFrom-SecureString values commonly decode as UTF-16LE.
	Local $decodedUtf8 = BinaryToString($outBin, 4)
	Local $decodedUtf16 = BinaryToString($outBin, 2)

	; If UTF-8 likely collapsed to first character (common when bytes are UTF-16LE), use UTF-16 result.
	If StringLen($decodedUtf8) <= 1 And StringLen($decodedUtf16) > 1 Then
		Return $decodedUtf16
	EndIf

	; Prefer whichever decode produced a fuller printable value.
	If StringLen($decodedUtf16) > StringLen($decodedUtf8) Then
		Return $decodedUtf16
	EndIf

	Return $decodedUtf8
EndFunc


Func UnprotectSecureStringViaPowerShell($cipherText)
	$cipherText = StringStripWS($cipherText, 3)
	If $cipherText = "" Then Return SetError(1, 0, "")

	; Escape single quotes for PowerShell single-quoted string literals.
	Local $safeCipher = StringReplace($cipherText, "'", "''")
	Local $psCmd = '$ErrorActionPreference=''Stop'';' & _
			'$s=ConvertTo-SecureString ''' & $safeCipher & ''';' & _
			'$b=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($s);' & _
			'try{[Runtime.InteropServices.Marshal]::PtrToStringBSTR($b)}' & _
			'finally{if($b -ne [IntPtr]::Zero){[Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b)}}'

	Local $cmd = @ComSpec & ' /c powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "' & $psCmd & '"'
	Local $pid = Run($cmd, @ScriptDir, @SW_HIDE, BitOR($STDOUT_CHILD, $STDERR_CHILD))
	If $pid = 0 Then Return SetError(2, 0, "")

	Local $stdout = ""
	Local $stderr = ""

	While ProcessExists($pid)
		$stdout &= StdoutRead($pid)
		$stderr &= StderrRead($pid)
		Sleep(15)
	WEnd

	$stdout &= StdoutRead($pid)
	$stderr &= StderrRead($pid)

	$stdout = StringStripWS($stdout, 3)
	$stderr = StringStripWS($stderr, 3)

	If $stdout = "" Then Return SetError(3, 0, "")
	Return $stdout
EndFunc
