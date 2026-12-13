import SwiftUI
import WebKit
import AVFoundation

// A native UIKit/WebKit container for the bundled GPUI WASM app. This is not
// the experimental native GPUI/QuickJS iOS port. No external hosting is used.
@main
struct PatchApp: App {
    var body: some Scene {
        WindowGroup { PatchScreen() }
    }
}

struct PatchScreen: View {
    @StateObject private var model = PatchModel()
    var body: some View {
        Group {
            if let url = model.url {
                EditorWebView(url: url)
            } else if let error = model.error {
                Text(error).padding().textSelection(.enabled)
            } else {
                ProgressView("Loading patch…")
            }
        }
        .background(Color.white)
        .task { model.start() }
    }
}

@MainActor
final class PatchModel: ObservableObject {
    @Published var url: URL?
    @Published var error: String?
    private var server: LocalAssetServer?

    func start() {
        guard server == nil else { return }
        do {
            guard let root = Bundle.main.resourceURL?.appendingPathComponent("web-dist") else {
                throw NSError(domain: "Patch", code: 1,
                              userInfo: [NSLocalizedDescriptionKey: "Bundled web-dist is missing"])
            }
            try AVAudioSession.sharedInstance().setCategory(.playback, mode: .default)
            try AVAudioSession.sharedInstance().setActive(true)
            let server = try LocalAssetServer(root: root)
            self.server = server
            server.start { result in
                Task { @MainActor in
                    switch result {
                    case .success(let url): self.url = url
                    case .failure(let error): self.error = error.localizedDescription
                    }
                }
            }
        } catch { self.error = error.localizedDescription }
    }
}

struct EditorWebView: UIViewRepresentable {
    let url: URL
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        // Retain the same explicit Play gesture as Safari.
        config.mediaTypesRequiringUserActionForPlayback = .all
        let view = WKWebView(frame: .zero, configuration: config)
        view.isOpaque = false
        view.backgroundColor = .white
        view.scrollView.isScrollEnabled = false
        view.load(URLRequest(url: url))
        return view
    }
    func updateUIView(_ view: WKWebView, context: Context) {}
}
