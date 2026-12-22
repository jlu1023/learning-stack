' Study Desk launcher for Windows: starts the server if it is not already up and
' opens the app in its own window, with no console window. The desktop shortcut
' made by make_shortcut.ps1 points here, and so does the morning task made by
' register_morning.ps1, which adds -Morning: an open app window is then brought
' forward instead of a second one being opened.
'
'   wscript launch.vbs ["<study folder>" [<port>]] [-Morning]
'
' Every path is worked out from where this script sits.
Option Explicit
Dim fso, shell, here, serve, tail, i, a, n
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
serve = fso.BuildPath(fso.GetParentFolderName(here), "serve.py")
tail = " """ & serve & """ --background --window app --dialog"
n = 0
For i = 0 To WScript.Arguments.Count - 1
  a = WScript.Arguments(i)
  If LCase(a) = "-morning" Then
    tail = tail & " --morning"
  ElseIf n = 0 Then
    tail = tail & " --folder """ & a & """"
    n = 1
  ElseIf n = 1 Then
    tail = tail & " --port " & CLng(a)
    n = 2
  End If
Next

' The Python launcher first (python.org installs it), then python on PATH.
On Error Resume Next
shell.Run "pyw -3" & tail, 0, False
If Err.Number <> 0 Then
  Err.Clear
  shell.Run "pythonw" & tail, 0, False
End If
If Err.Number <> 0 Then
  MsgBox "Study Desk needs Python 3.10 or later (python.org). It was not found.", 16, "Study Desk"
End If
