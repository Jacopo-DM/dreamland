// The Mac and iPhone program that shows an app's web page, and keeps its data.

import SwiftUI
import WebKit

#if os(macOS)
typealias Representable = NSViewRepresentable
#else
typealias Representable = UIViewRepresentable
#endif

@main
struct Shell: App {
    #if os(macOS)
    @NSApplicationDelegateAdaptor(Delegate.self) private var delegate
    #endif

    var body: some Scene {
        #if os(macOS)
        Window(Bundle.main.infoDictionary?["CFBundleName"] as? String ?? "", id: "main") {
            PageView().frame(minWidth: 320, minHeight: 320)
        }
        .defaultSize(width: 720, height: 800)
        #else
        WindowGroup {
            // The web page itself keeps clear of the notch. It ends above the
            // keyboard, which would else hide the messages at its bottom.
            PageView().ignoresSafeArea(.container)
        }
        #endif
    }
}

#if os(macOS)
final class Delegate: NSObject, NSApplicationDelegate {
    // An app with Python on the computer goes on with its background work.
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { Python.start == nil }
}
#endif

#if os(macOS)
/// The Python of an app that inherits from `LocalApp`: `main` in window.py.
@MainActor
enum Python {
    struct Failure: LocalizedError {
        let errorDescription: String?
    }

    /// Starts Python when it is first used, and gives the address of the page. Other apps have none.
    static let start = Bundle.main.url(forResource: "python", withExtension: nil).map { folder in
        Task { try await run(folder) }
    }

    private static func run(_ folder: URL) async throws -> URL {
        let identifier = Bundle.main.bundleIdentifier!
        let data = URL.applicationSupportDirectory.appending(path: identifier)
        try FileManager.default.createDirectory(
            at: data, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])
        let log = data.appending(path: "log.txt")
        try Data().write(to: log)
        let file = Bundle.main.infoDictionary?["DreamlandFile"] as? String ?? ""
        // Files that Python adds to the app itself would break the app's signature.
        let cache = URL.cachesDirectory.appending(path: identifier)
        let output = Pipe()
        let process = Process()
        process.executableURL = folder.appending(path: "env/bin/python")
        process.currentDirectoryURL = .homeDirectory
        process.arguments = [
            "-I", "-X", "pycache_prefix=\(cache.path(percentEncoded: false))", "-c", "from dreamland.window import main; main()",
            folder.appending(path: "app/\(file)").path(percentEncoded: false),
            data.appending(path: "data.json").path(percentEncoded: false),
        ]
        process.standardInput = FileHandle.nullDevice
        process.standardOutput = output
        process.standardError = try FileHandle(forWritingTo: log)
        try process.run()
        let answer = try await Task.detached { try output.fileHandleForReading.readToEnd() }.value
        guard let port = Int(String(decoding: answer ?? Data(), as: UTF8.self)) else {
            // The end of it says what went wrong.
            throw Failure(errorDescription: String(try String(contentsOf: log, encoding: .utf8).suffix(1000)))
        }
        return URL(string: "http://127.0.0.1:\(port)/")!
    }
}
#endif

struct PageView: Representable {
    func makeCoordinator() -> Coordinator { Coordinator() }

    /// Whether the app's Python runs in the page, rather than on the computer.
    private static let hasPage = Bundle.main.url(forResource: "page", withExtension: nil) != nil

    private func make(_ coordinator: Coordinator) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.userContentController.addScriptMessageHandler(coordinator, contentWorld: .page, name: Look.name)
        if Self.hasPage {
            configuration.setURLSchemeHandler(coordinator, forURLScheme: "dreamland")
            configuration.userContentController.addScriptMessageHandler(coordinator, contentWorld: .page, name: "dreamland")
        }
        let view = LookView(frame: .zero, configuration: configuration)
        view.navigationDelegate = coordinator
        view.uiDelegate = coordinator
        // Until the page is drawn, the window would be white.
        #if os(macOS)
        view.setValue(false, forKey: "drawsBackground")
        #else
        view.isOpaque = false
        view.registerForTraitChanges([UITraitUserInterfaceStyle.self]) { (view: LookView, _) in view.paint() }
        #endif
        view.show()
        if Self.hasPage {
            view.load(URLRequest(url: URL(string: "dreamland://app/index.html")!))
            return view
        }
        #if os(macOS)
        if let python = Python.start {
            Task {
                do {
                    let url = try await python.value
                    coordinator.server = url
                    view.load(URLRequest(url: url))
                } catch {
                    let alert = NSAlert()
                    alert.messageText = "The app cannot start"
                    alert.informativeText = error.localizedDescription
                    alert.addButton(withTitle: "Quit")
                    alert.runModal()
                    NSApp.terminate(nil)
                }
            }
        }
        #endif
        return view
    }

    #if os(macOS)
    func makeNSView(context: Context) -> WKWebView { make(context.coordinator) }
    func updateNSView(_ view: WKWebView, context: Context) {}
    #else
    func makeUIView(context: Context) -> WKWebView { make(context.coordinator) }
    func updateUIView(_ view: WKWebView, context: Context) {}
    #endif
}

/// What the user chose with the switch, the spacing, the size of the text, the width of the page, and whether they folded the sidebar: `Look` in store.ts. The page's own storage may be erased,
/// and that of an app with Python on the computer is new at each start.
struct Look: Codable {
    /// Of the messages from the page, and of the variable that the page reads.
    static let name = "dreamlandLook"

    enum Choice: String, Codable { case device, silver, ivory, dark }
    enum Spacing: String, Codable { case compact, normal, roomy }
    let look: Choice?
    /// The light look that the user chose last.
    let light: Choice?
    let spacing: Spacing?
    let folded: Bool?
    /// Of the text.
    let size: Int?
    /// Of the page, in percent.
    let width: Int?

    static var kept: Look {
        let find = { (key: String) in UserDefaults.standard.string(forKey: key).flatMap(Choice.init) }
        let kept = UserDefaults.standard
        return Look(
            look: find("look"), light: find("light"), spacing: kept.string(forKey: "spacing").flatMap(Spacing.init),
            folded: kept.object(forKey: "folded") as? Bool, size: kept.object(forKey: "size") as? Int,
            width: kept.object(forKey: "width") as? Int
        )
    }

    func keep() {
        UserDefaults.standard.set(look?.rawValue, forKey: "look")
        UserDefaults.standard.set(light?.rawValue, forKey: "light")
        UserDefaults.standard.set(spacing?.rawValue, forKey: "spacing")
        UserDefaults.standard.set(folded, forKey: "folded")
        UserDefaults.standard.set(size, forKey: "size")
        UserDefaults.standard.set(width, forKey: "width")
    }
}

/// The page, whose window has the look that the user chose.
final class LookView: WKWebView {
    func show() {
        let kept = Look.kept
        // So small a struct is always valid JSON.
        let json = String(decoding: try! JSONEncoder().encode(kept), as: UTF8.self)
        let scripts = configuration.userContentController
        scripts.removeAllUserScripts()
        // The page reads it before it draws itself.
        scripts.addUserScript(WKUserScript(source: "window.\(Look.name) = \(json)", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        #if os(macOS)
        NSApp.appearance = switch kept.look {
        case .dark: NSAppearance(named: .darkAqua)
        case .silver, .ivory: NSAppearance(named: .aqua)
        case .device, nil: nil
        }
        #else
        overrideUserInterfaceStyle = switch kept.look {
        case .dark: .dark
        case .silver, .ivory: .light
        case .device, nil: .unspecified
        }
        // The colour of the clock at the top.
        window?.overrideUserInterfaceStyle = overrideUserInterfaceStyle
        #endif
        paint()
    }

    // In the dark, both colours are the same one.
    func paint() {
        let kept = Look.kept
        let name = kept.look == .ivory || kept.look != .silver && kept.light == .ivory ? "Ivory" : "Page"
        #if os(macOS)
        // WebKit keeps the colour that this is now, light or dark.
        effectiveAppearance.performAsCurrentDrawingAppearance { underPageBackgroundColor = NSColor(named: name) }
        #else
        backgroundColor = UIColor(named: name)
        underPageBackgroundColor = backgroundColor?.resolvedColor(with: traitCollection)
        #endif
    }

    #if os(macOS)
    override func viewDidChangeEffectiveAppearance() {
        super.viewDidChangeEffectiveAppearance()
        paint()
    }
    #else
    override func didMoveToWindow() {
        super.didMoveToWindow()
        if window != nil { show() }
    }
    #endif
}

/// What the page asks for: `Request` in store.ts.
struct Request: Decodable {
    enum Op: String, Decodable { case load, save, started }
    let op: Op
    let data: String?
    let milliseconds: Double?
}

@MainActor
final class Coordinator: NSObject, WKNavigationDelegate, WKURLSchemeHandler, WKScriptMessageHandlerWithReply, WKUIDelegate, WKDownloadDelegate {
    /// The address of the page, in an app with Python on the computer.
    var server: URL?
    private lazy var page = Bundle.main.url(forResource: "page", withExtension: nil)!
    private let folder = URL.applicationSupportDirectory.appending(path: Bundle.main.bundleIdentifier!)
    private var file: URL { folder.appending(path: "data.json") }

    // iOS may stop the page while the app is in the background.
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }

    // The page saves a file: `save` in buttons.tsx. A page in a frame may not, because it may show another website. The PDF viewer's save button does not come here.
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
        guard action.shouldPerformDownload else { return .allow }
        return action.sourceFrame.isMainFrame && action.request.url?.scheme == "blob" ? .download : .cancel
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    // Where each file waits until the user has said where it goes.
    private var downloads: [WKDownload: URL] = [:]

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String) async -> URL? {
        let folder = URL.temporaryDirectory.appending(path: UUID().uuidString)
        do {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        } catch {
            tell(download.webView, error)
            return nil
        }
        downloads[download] = folder.appending(path: suggestedFilename)
        return downloads[download]
    }

    func download(_ download: WKDownload, didFailWithError error: any Error, resumeData: Data?) {
        downloads[download] = nil
        tell(download.webView, error)
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let file = downloads.removeValue(forKey: download), let view = download.webView else { return }
        #if os(macOS)
        defer { try? FileManager.default.removeItem(at: file.deletingLastPathComponent()) }
        guard let place = ask(file.lastPathComponent) else { return }
        do {
            try Data(contentsOf: file).write(to: place, options: .atomic)
        } catch {
            tell(view, error)
        }
        #else
        view.window?.rootViewController?.present(UIDocumentPickerViewController(forExporting: [file]), animated: true)
        #endif
    }

    private func tell(_ view: WKWebView?, _ error: any Error) {
        #if os(macOS)
        NSAlert(error: error).runModal()
        #else
        let alert = UIAlertController(title: "The file was not saved", message: error.localizedDescription, preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Dismiss", style: .default))
        view?.window?.rootViewController?.present(alert, animated: true)
        #endif
    }

    #if os(macOS)
    // Where the user wants a file, or nil if they do not want it.
    private func ask(_ name: String) -> URL? {
        let panel = NSSavePanel()
        panel.nameFieldStringValue = name
        return panel.runModal() == .OK ? panel.url : nil
    }

    // The save button of WebKit's own PDF viewer, which does nothing without this. Apple does not document this method.
    @objc(_webView:saveDataToFile:suggestedFilename:mimeType:originatingURL:)
    func webView(_ webView: WKWebView, save data: Data, suggestedFilename: String, mimeType: String, from url: URL?) {
        // A `Pdf` has a blob: address, for which WebKit suggests the name "Unknown".
        let name = url?.scheme == "blob" ? "\(webView.title ?? "").pdf" : suggestedFilename
        guard let place = ask(name) else { return }
        do {
            try data.write(to: place, options: .atomic)
        } catch {
            tell(webView, error)
        }
    }

    // The page opens a file. The iPhone does this by itself.
    func webView(_ webView: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters, initiatedByFrame frame: WKFrameInfo) async -> [URL]? {
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        return panel.runModal() == .OK ? panel.urls : nil
    }
    #endif

    func webView(_ webView: WKWebView, start task: any WKURLSchemeTask) {
        // Each has a URL, because WebKit asks only for dreamland://.
        let url = task.request.url!
        let file = page.appending(path: url.path(percentEncoded: false)).standardizedFileURL
        // Some requests need the status 404 rather than an error, which tells them nothing.
        let data = file.path().hasPrefix(page.standardizedFileURL.path()) ? try? Data(contentsOf: file, options: .mappedIfSafe) : nil
        let headers = [
            "Content-Type": Self.types[file.pathExtension] ?? "application/octet-stream",
            "Content-Length": String(data?.count ?? 0),
        ]
        let status = data == nil ? 404 : 200
        task.didReceive(HTTPURLResponse(url: url, statusCode: status, httpVersion: "HTTP/1.1", headerFields: headers)!)
        task.didReceive(data ?? Data())
        task.didFinish()
    }

    // Every answer is complete when the method above returns.
    func webView(_ webView: WKWebView, stop task: any WKURLSchemeTask) {}

    private static let types = [
        "css": "text/css; charset=utf-8", "html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8",
        "json": "application/json", "mjs": "text/javascript; charset=utf-8", "png": "image/png", "svg": "image/svg+xml",
        "ttf": "font/ttf", "wasm": "application/wasm",
    ]

    func userContentController(
        _ controller: WKUserContentController, didReceive message: WKScriptMessage,
        replyHandler reply: @escaping @MainActor @Sendable (Any?, String?) -> Void
    ) {
        // A frame inside the page, or a website that a link opened, is not the app and must not read its data.
        let origin = message.frameInfo.securityOrigin
        let isLook = message.name == Look.name
        let isPage = origin.protocol == "dreamland" && origin.host == "app"
        // The page of an app with Python on the computer may only change the look.
        let isLocal = isLook && origin.protocol == "http" && origin.host == server?.host() && origin.port == server?.port
        guard message.frameInfo.isMainFrame, isPage || isLocal else { return reply(nil, "Only the app itself can ask for this.") }
        do {
            if isLook {
                try read(Look.self, message.body).keep()
                (message.webView as? LookView)?.show()
                reply(nil, nil)
            } else {
                reply(try answer(read(Request.self, message.body)), nil)
            }
        } catch {
            reply(nil, error.localizedDescription)
        }
    }

    private func read<Message: Decodable>(_ type: Message.Type, _ body: Any) throws -> Message {
        // Anything else would end the program, because Swift cannot catch that error.
        guard JSONSerialization.isValidJSONObject(body) else { throw CocoaError(.coderInvalidValue) }
        return try JSONDecoder().decode(type, from: JSONSerialization.data(withJSONObject: body))
    }

    private func answer(_ request: Request) throws -> String? {
        switch request.op {
        case .load:
            // Only a missing file means that there is no data yet.
            do { return try String(contentsOf: file, encoding: .utf8) }
            catch CocoaError.fileReadNoSuchFile { return nil }
        case .save:
            guard let data = request.data else { throw CocoaError(.coderValueNotFound) }
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            try Data(data.utf8).write(to: file, options: .atomic)
        case .started:
            guard let milliseconds = request.milliseconds else { throw CocoaError(.coderValueNotFound) }
            // The Mac reads this line to measure how fast the iPhone starts the app.
            print("dreamland: started after \(Int(milliseconds)) ms")
            fflush(stdout)
        }
        return nil
    }
}
