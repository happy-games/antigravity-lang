import AppKit
import ApplicationServices
import WebKit

// Only send a dictionary index to the web view, never accessibility text.
final class Companion: NSObject, NSApplicationDelegate, WKScriptMessageHandler {
    private var window: NSWindow!
    private var web: WKWebView!
    private var indices: [String:Int] = [:]
    private var timer: Timer?
    private var last = ""
    private let controls: Set<String> = ["AXButton","AXMenuItem","AXMenuButton","AXCheckBox",
        "AXRadioButton","AXPopUpButton","AXTab","AXMenuBarItem","AXDisclosureTriangle"]
    private let ax = AXUIElementCreateSystemWide()

    func applicationDidFinishLaunching(_ notification: Notification) {
        guard let html = Bundle.main.url(forResource: "index", withExtension: "html"),
              let json = Bundle.main.url(forResource: "controls", withExtension: "json"),
              let bytes = try? Data(contentsOf: json),
              let keys = try? JSONDecoder().decode([String].self, from: bytes) else {
            NSApp.terminate(nil)
            return
        }
        for (i,key) in keys.enumerated() { indices[key] = i }
        let config = WKWebViewConfiguration()
        config.userContentController.add(self, name: "lookup")
        web = WKWebView(frame: .zero, configuration: config)
        window = NSWindow(contentRect: NSRect(x:0,y:0,width:680,height:620),
                          styleMask:[.titled,.closable,.miniaturizable,.resizable],
                          backing:.buffered,defer:false)
        window.title = "Antigravity Lang"
        window.isReleasedWhenClosed = false
        window.contentMinSize = NSSize(width:350,height:360)
        window.contentView = web
        window.center()
        window.makeKeyAndOrderFront(nil)
        web.loadFileURL(html, allowingReadAccessTo: html)
        NSApp.activate(ignoringOtherApps:true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.frameInfo.isMainFrame, message.webView === web,
              let enabled = message.body as? Bool else { return }
        timer?.invalidate()
        timer = nil
        last = ""
        window.level = enabled ? .floating : .normal
        guard enabled else { return }
        let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String:true] as CFDictionary
        _ = AXIsProcessTrustedWithOptions(options)
        timer = Timer.scheduledTimer(withTimeInterval:0.45,repeats:true) { [weak self] _ in self?.lookup() }
        lookup()
    }

    private func display(_ index:Int = -1, _ reason:String = "idle") {
        let command = "showHit(\(index),'\(reason)')"
        if command == last { return }
        last = command
        web.evaluateJavaScript(command,completionHandler:nil)
    }

    private func attribute(_ node:AXUIElement, _ name:String) -> String? {
        var result: CFTypeRef?
        guard AXUIElementCopyAttributeValue(node,name as CFString,&result) == .success else { return nil }
        return result as? String
    }

    private func lookup() {
        guard window.isVisible, !window.isMiniaturized else { return }
        guard AXIsProcessTrusted() else { display(-1,"permission"); return }
        guard let app = NSWorkspace.shared.frontmostApplication else { return }
        if app.processIdentifier == ProcessInfo.processInfo.processIdentifier { display(); return }
        guard let bundle = app.bundleURL, bundle.lastPathComponent == "Antigravity.app",
              app.executableURL?.lastPathComponent == "Antigravity",
              FileManager.default.fileExists(atPath:bundle.appendingPathComponent("Contents/Resources/app.asar").path)
        else { display(-1,"missing"); return }
        guard let pos = CGEvent(source:nil)?.location else { return }
        var element: AXUIElement?
        var pid: pid_t = 0
        guard AXUIElementCopyElementAtPosition(ax,Float(pos.x),Float(pos.y),&element) == .success,
              let node = element, AXUIElementGetPid(node,&pid) == .success, pid == app.processIdentifier,
              let role = attribute(node,"AXRole"), controls.contains(role)
        else { display(); return }
        for field in ["AXTitle","AXDescription","AXHelp"] {
            if let text = attribute(node,field), let index = indices[text] {
                display(index,"")
                return
            }
        }
        display()
    }
}

let app = NSApplication.shared
let delegate = Companion()
app.setActivationPolicy(.regular)
app.delegate = delegate
let menu = NSMenu()
let top = menu.addItem(withTitle:"",action:nil,keyEquivalent:"")
let actions = NSMenu()
actions.addItem(withTitle:"Quit Antigravity Lang",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
top.submenu = actions
let edit = menu.addItem(withTitle:"",action:nil,keyEquivalent:"")
let edits = NSMenu(title:"Edit")
for (title,key) in [("Cut","x"),("Copy","c"),("Paste","v"),("Select All","a")] {
    edits.addItem(withTitle:title,action:NSSelectorFromString(key=="a" ? "selectAll:" : title.lowercased()+":"),keyEquivalent:key)
}
edit.submenu = edits
app.mainMenu = menu
app.run()
