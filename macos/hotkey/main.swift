// Read Aloud Hotkey: a menu-bar-less helper that owns one global shortcut (default Control-Shift-R).
// On press it waits for the keys to be released, presses Cmd-C in the front app, then runs
// read-clipboard.sh, which reads the copied text (or stops the current reading: toggle).
//
// Unlike the macOS Quick Action this works in every app, including Terminal (which sends Control
// keys to the program running in it) and Electron apps such as VS Code, Slack and Notion.
// Pressing Cmd-C needs Accessibility permission for this app; macOS asks once.
//
// Usage: read-aloud-hotkey [--key r] [--mods control,shift]

import Carbon
import Cocoa

let script = NSString(string: "~/.claude/skills/read-aloud/read-clipboard.sh").expandingTildeInPath

func option(_ name: String, _ fallback: String) -> String {
    let a = CommandLine.arguments
    if let i = a.firstIndex(of: name), i + 1 < a.count { return a[i + 1] }
    return fallback
}

let keyCodes: [String: Int] = [
    "a": kVK_ANSI_A, "b": kVK_ANSI_B, "c": kVK_ANSI_C, "d": kVK_ANSI_D, "e": kVK_ANSI_E, "f": kVK_ANSI_F,
    "g": kVK_ANSI_G, "h": kVK_ANSI_H, "i": kVK_ANSI_I, "j": kVK_ANSI_J, "k": kVK_ANSI_K, "l": kVK_ANSI_L,
    "m": kVK_ANSI_M, "n": kVK_ANSI_N, "o": kVK_ANSI_O, "p": kVK_ANSI_P, "q": kVK_ANSI_Q, "r": kVK_ANSI_R,
    "s": kVK_ANSI_S, "t": kVK_ANSI_T, "u": kVK_ANSI_U, "v": kVK_ANSI_V, "w": kVK_ANSI_W, "x": kVK_ANSI_X,
    "y": kVK_ANSI_Y, "z": kVK_ANSI_Z,
]
let modBits: [String: Int] = ["control": controlKey, "shift": shiftKey, "option": optionKey, "command": cmdKey]

let keyName = option("--key", "r").lowercased()
let modNames = option("--mods", "control,shift").lowercased().split(separator: ",").map(String.init)
guard let keyCode = keyCodes[keyName], !modNames.isEmpty, modNames.allSatisfy({ modBits[$0] != nil }) else {
    FileHandle.standardError.write("read-aloud-hotkey: --key must be a letter, --mods a list of control,shift,option,command\n".data(using: .utf8)!)
    exit(2)
}
let modifiers = modNames.reduce(0) { $0 | modBits[$1]! }

let busy = DispatchQueue(label: "press")   // one press at a time

func modifiersHeld() -> Bool {
    let flags = CGEventSource.flagsState(.combinedSessionState)
    return !flags.intersection([.maskShift, .maskControl, .maskAlternate, .maskCommand]).isEmpty
}

func pressCommandC() {
    let src = CGEventSource(stateID: .combinedSessionState)
    for down in [true, false] {
        let e = CGEvent(keyboardEventSource: src, virtualKey: CGKeyCode(kVK_ANSI_C), keyDown: down)
        e?.flags = .maskCommand
        e?.post(tap: .cghidEventTap)
    }
}

// Clipboard change count at the end of the previous press (only touched on the `busy` queue).
var countAfterLastPress = -1

/// True while our reader is speaking: speak.pid exists and names a live read-aloud/speak.py process.
func isReading() -> Bool {
    let pidfile = NSString(string: "~/.local/share/read-aloud/speak.pid").expandingTildeInPath
    guard let text = try? String(contentsOfFile: pidfile, encoding: .utf8),
          let pid = Int32(text.trimmingCharacters(in: .whitespacesAndNewlines)) else { return false }
    let ps = Process(), out = Pipe()
    ps.executableURL = URL(fileURLWithPath: "/bin/ps")
    ps.arguments = ["-p", String(pid), "-o", "command="]
    ps.standardOutput = out
    ps.standardError = FileHandle.nullDevice
    guard (try? ps.run()) != nil else { return false }
    let command = String(data: out.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? ""
    ps.waitUntilExit()
    return command.contains("read-aloud/speak.py")
}

func runReader(_ label: String) {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: "/bin/zsh")
    p.arguments = [script]
    var env = ProcessInfo.processInfo.environment
    env["READ_ALOUD_LAUNCHER"] = "hotkey-helper (\(label))"
    p.environment = env
    p.standardInput = FileHandle.nullDevice
    p.standardOutput = FileHandle.nullDevice
    p.standardError = FileHandle.nullDevice
    do { try p.run(); p.waitUntilExit() } catch {
        NSLog("read-aloud-hotkey: could not run \(script): \(error)")
    }
}

func handlePress() {
    busy.async {
        // A press while reading only stops it: no Cmd-C (which would wait for a copy that never
        // comes, and could overwrite the clipboard), so the reading stops at once.
        if isReading() { runReader("stop"); return }

        // Cmd-C sent while the user still holds Control/Shift would arrive as a different shortcut.
        for _ in 0..<75 where modifiersHeld() { usleep(20_000) }

        // Some apps (Claude Code, iTerm2, Ghostty) copy a selection on their own as soon as it is made,
        // so the clipboard can already hold the new text before our Cmd-C. Say so in the log.
        let atPress = NSPasteboard.general.changeCount
        let already = countAfterLastPress < 0 ? "unknown on the first press"
            : atPress != countAfterLastPress ? "new text since the last press" : "same text as the last press"

        var copied: String
        if AXIsProcessTrusted() {
            pressCommandC()
            copied = "Cmd-C copied nothing"
            // Wait up to 1.5 s for the copy to land: a busy app (Terminal running a full-screen
            // program) can take longer than half a second to handle Cmd-C.
            for i in 1...30 {
                usleep(50_000)
                if NSPasteboard.general.changeCount != atPress { copied = "copied the selection in \(i * 50) ms"; break }
            }
        } else {
            copied = "no Accessibility permission, so no Cmd-C"
        }
        if !copied.hasPrefix("copied") { copied += "; clipboard has \(already)" }
        countAfterLastPress = NSPasteboard.general.changeCount

        runReader(copied)
    }
}

// Ask for Accessibility once (shows the system prompt the first time; later launches stay quiet).
let promptKey = kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
_ = AXIsProcessTrustedWithOptions([promptKey: true] as CFDictionary)

var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
InstallEventHandler(GetApplicationEventTarget(), { _, _, _ in handlePress(); return noErr }, 1, &spec, nil, nil)

var ref: EventHotKeyRef?
let id = EventHotKeyID(signature: OSType(0x5241_4C44), id: 1)   // 'RALD'
let status = RegisterEventHotKey(UInt32(keyCode), UInt32(modifiers), id, GetApplicationEventTarget(), 0, &ref)
if status != noErr {
    // Exit 0 so launchd does not restart us every 30 seconds for a shortcut that stays taken.
    FileHandle.standardError.write("read-aloud-hotkey: the shortcut is already taken by another app (error \(status))\n".data(using: .utf8)!)
    exit(0)
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)   // no Dock icon, no menu bar
app.run()
