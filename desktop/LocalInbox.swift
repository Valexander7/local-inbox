// A synthetic-only desktop shell. The parent owns the database and accepts a fixed set of JSON requests.
import AppKit
import Foundation
import WebKit

@MainActor
final class Host: NSObject, NSApplicationDelegate, WKScriptMessageHandlerWithReply, WKNavigationDelegate {
    private var window: NSWindow?
    private var web: WKWebView?
    private var started = false
    private let smoke = CommandLine.arguments.contains("--smoke")

    func applicationDidFinishLaunching(_ note: Notification) {
        guard CommandLine.arguments.count >= 2,
              let html = try? String(contentsOfFile: CommandLine.arguments[1], encoding: .utf8) else {
            exit(2)
        }
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "localInbox")
        if smoke {
            let probe = """
            const watch = new MutationObserver(() => {
              if (document.documentElement.dataset.ready !== "yes") return;
              if (document.getElementById("count").textContent === "1") {
                watch.disconnect();
                window.webkit.messageHandlers.localInbox.postMessage({op:"sampleComplete"});
              } else if (!window.startedProbe) {
                window.startedProbe = true;
                const input = document.getElementById("body");
                input.value = "Mac laboratory draft";
                input.dispatchEvent(new Event("input"));
                document.getElementById("save").click();
              }
            });
            watch.observe(document, {subtree:true,attributes:true,childList:true});
            """
            config.userContentController.addUserScript(WKUserScript(source: probe, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        }
        let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 1150, height: 780), configuration: config)
        web = view
        view.navigationDelegate = self
        view.allowsBackForwardNavigationGestures = false
        if smoke {
            DispatchQueue.main.asyncAfter(deadline: .now() + 18) { exit(8) }
        } else {
            let frame = NSWindow(contentRect: view.frame, styleMask: [.titled,.closable,.miniaturizable,.resizable],
                                 backing: .buffered, defer: false)
            frame.title = "Local Inbox • Synthetic demo"
            frame.minSize = NSSize(width: 380, height: 470)
            frame.isReleasedWhenClosed = false
            frame.contentView = view
            frame.center()
            window = frame
            let main = NSMenu()
            let appMenu = NSMenu()
            appMenu.addItem(withTitle: "Quit Local Inbox", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
            let top = NSMenuItem()
            top.submenu = appMenu
            main.addItem(top)
            let edit=NSMenu(title: "Edit")
            for (label, command, key) in [("Undo","undo:","z"), ("Cut","cut:","x"), ("Copy","copy:","c"),
                                          ("Paste","paste:","v"), ("Select All","selectAll:","a")] {
                edit.addItem(withTitle: label, action: Selector(command), keyEquivalent: key)
            }
            let editing = NSMenuItem()
            editing.submenu = edit
            main.addItem(editing)
            NSApp.mainMenu = main
            frame.makeKeyAndOrderFront(nil)
            NSApp.activate()
        }
        view.loadHTMLString(html, baseURL: nil)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let local = action.request.url?.absoluteString == "about:blank" && action.targetFrame?.isMainFrame == true
        if smoke { FileHandle.standardError.write(Data("Local navigation \(local)\n".utf8)) }
        if !started && local {
            started = true
            decisionHandler(.allow)
        } else {
            decisionHandler(.cancel)
        }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage,
                               replyHandler: @escaping (Any?, String?) -> Void) {
        if smoke, let req = message.body as? [String: Any], let op = req["op"] as? String {
            if op == "sampleComplete" { exit(0) }
            FileHandle.standardError.write(Data(("Lab request: " + op + "\n").utf8))
        }
        guard message.frameInfo.isMainFrame, message.webView === web,
              let req = message.body as? [String: Any], let op = req["op"] as? String,
              ["chats","read","drafts","draft"].contains(op), JSONSerialization.isValidJSONObject(req),
              var bytes = try? JSONSerialization.data(withJSONObject: req), bytes.count < 65536 else {
            replyHandler(nil, "Request declined")
            return
        }
        bytes.append(0x0a)
        FileHandle.standardOutput.write(bytes)
        guard let line = readLine(), let data = line.data(using: .utf8),
              let answer = try? JSONSerialization.jsonObject(with: data) as? [String:Any] else {
            replyHandler(nil, "Local engine unavailable")
            return
        }
        replyHandler(answer, nil)
    }


}

@main
struct LocalInbox {
    @MainActor static func main() {
        let app = NSApplication.shared
        let delegate = Host()
        app.setActivationPolicy(CommandLine.arguments.contains("--smoke") ? .prohibited : .regular)
        app.delegate = delegate
        withExtendedLifetime(delegate) { app.run() }
    }
}
