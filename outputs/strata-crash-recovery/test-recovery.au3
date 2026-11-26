Global $g_strataCrashHandling = False, $g_mfaGui = 0, $g_mfaCode = ""
Global $status = "", $choice = 1, $clickOK = True, $exitOK = True, $events = ""
RunCase("Connected", 1, True, True, "status:Connected|prompt:Connected|exit|wait|delay:3000|cleanup|run|")
RunCase("Disconnected", 1, True, True, "status:Disconnected|prompt:Disconnected|exit|wait|delay:3000|cleanup|run|")
RunCase("Connected", 2, True, True, "status:Connected|prompt:Connected|exit|")
RunCase("Disconnected", 1, False, True, "status:Disconnected|prompt:Disconnected|exit|warning|")
RunCase("Connected", 1, True, False, "status:Connected|prompt:Connected|exit|wait|warning|")
$g_strataCrashHandling = True
$events = ""
MonitorStrataCrash()
Assert($events = "", "Re-entry guard")
ConsoleWrite("PASS: retry connected/disconnected, cancel, click failure, exit timeout, re-entry, MFA reset" & @CRLF)
Exit
Func Assert($ok, $message)
 If Not $ok Then
  ConsoleWrite("FAIL: " & $message & " / " & $events & @CRLF)
  Exit 1
 EndIf
EndFunc
Func RunCase($s, $c, $click, $closed, $expected)
 $status = $s
 $choice = $c
 $clickOK = $click
 $exitOK = $closed
 $events = ""
 $g_strataCrashHandling = False
 $g_mfaGui = 99
 $g_mfaCode = "123456"
 MonitorStrataCrash()
 Assert($events = $expected, $s & "/" & $c)
 Assert($g_mfaGui = 0 And $g_mfaCode = "", "Stale MFA reset")
EndFunc
Func MockFindStrataCrashDialog()
 Return 42
EndFunc
Func MockAdlibUnRegister($name)
EndFunc
Func MockStopMFAEntryCapture()
EndFunc
Func MockRestoreMFAOwner()
EndFunc
Func MockGUIDelete($h)
EndFunc
Func MockWinGetProcess($h)
 Return 123
EndFunc
Func MockGetCiscoCrashStatus()
 $events &= "status:" & $status & "|"
 Return $status
EndFunc
Func MockChooseStrataCrashAction($s)
 $events &= "prompt:" & $s & "|"
 Return $choice
EndFunc
Func MockWinExists($h)
 Return True
EndFunc
Func MockControlClick($h, $text, $selector)
 Assert($h = 42 And $selector = "[CLASS:WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad1; INSTANCE:2]", "Exit selector")
 $events &= "exit|"
 Return $clickOK
EndFunc
Func MockMsgBox($flags, $title, $text)
 $events &= "warning|"
EndFunc
Func MockProcessWaitClose($pid, $timeout)
 Assert($pid = 123 And $timeout = 10, "Wait for crashed PID")
 $events &= "wait|"
 Return $exitOK
EndFunc
Func MockSleep($ms)
 $events &= "delay:" & $ms & "|"
EndFunc
Func MockCleanUpStatus()
 $events &= "cleanup|"
EndFunc
Func MockRun($command, $dir, $show)
 Assert(StringInStr($command, '" --strata-retry') > 0, "Retry command")
 $events &= "run|"
 Return SetError(0,0,456)
EndFunc

Func MonitorStrataCrash()
	If $g_strataCrashHandling Then Return
	Local $hError = MockFindStrataCrashDialog()
	If $hError = 0 Then Return
	$g_strataCrashHandling = True
	MockAdlibUnRegister("MonitorStrataCrash")
	MockAdlibUnRegister("AttachMFAEntryOwner")
	MockStopMFAEntryCapture()
	MockRestoreMFAOwner()
	If $g_mfaGui <> 0 Then MockGUIDelete($g_mfaGui)
	$g_mfaGui = 0
	$g_mfaCode = ""
	Local $crashedPID = MockWinGetProcess($hError)
	Local $choice = MockChooseStrataCrashAction(MockGetCiscoCrashStatus())
	; Close the error only AFTER the user chooses. Never click Restart.
	If MockWinExists($hError) Then
		If Not MockControlClick($hError, "", "[CLASS:WindowsForms10.BUTTON.app.0.3ce0bb8_r6_ad1; INSTANCE:2]") Then
			MockMsgBox(48, "Strata crash", "Could not click Exit Application. Please close the Application Error dialog manually.")
			Return
		EndIf
	EndIf
	If $choice <> 1 Then Return
	If $crashedPID > 0 And Not MockProcessWaitClose($crashedPID, 10) Then
		MockMsgBox(48, "Strata crash", "Strata has not finished exiting. Close it before running this script again.")
		Return
	EndIf
	MockSleep(3000)
	; Restart the driver, rather than resuming an interrupted VPN/login/MFA stack.
	; The retry flag suppresses the usual early Strata launch until VPN is ready.
	Local $command = '"' & @ScriptFullPath & '" --strata-retry'
	If Not @Compiled Then $command = '"' & @AutoItExe & '" ' & $command
	MockCleanUpStatus()
	MockRun($command, @ScriptDir, @SW_HIDE)
	If @error Then MockMsgBox(16, "Strata retry", "Could not restart the startup script. Please run it again manually.")
	Return
EndFunc
