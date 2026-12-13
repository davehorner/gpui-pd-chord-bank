import Foundation
import Network

// HTTP loopback provides a potentially trustworthy origin for WebGPU and
// AudioWorklet. WKURLSchemeHandler/file:// cannot substitute for that origin.
final class LocalAssetServer {
    private let root: URL
    private let listener: NWListener
    private let queue = DispatchQueue(label: "org.gpuipd.patchapp.assets")

    init(root: URL) throws {
        self.root = root.resolvingSymlinksInPath().standardizedFileURL
        let params = NWParameters.tcp
        params.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .any)
        listener = try NWListener(using: params)
        guard FileManager.default.fileExists(atPath: root.appendingPathComponent("index.html").path) else {
            throw NSError(domain: "Patch", code: 2,
                          userInfo: [NSLocalizedDescriptionKey: "Build and bundle web-dist first"])
        }
    }

    func start(completion: @escaping (Result<URL, Error>) -> Void) {
        var reported = false
        listener.stateUpdateHandler = { [weak self] state in
            guard !reported else { return }
            switch state {
            case .ready:
                guard let port = self?.listener.port else { return }
                reported = true
                completion(.success(URL(string: "http://127.0.0.1:\(port.rawValue)/")!))
            case .failed(let error):
                reported = true
                completion(.failure(error))
            default: break
            }
        }
        listener.newConnectionHandler = { [weak self] connection in
            guard let self else { connection.cancel(); return }
            connection.start(queue: self.queue)
            self.receive(connection, collected: Data())
        }
        listener.start(queue: queue)
    }

    private func receive(_ connection: NWConnection, collected: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 16384) { [weak self] data, _, done, error in
            guard let self, error == nil, let data else { connection.cancel(); return }
            var request = collected
            request.append(data)
            if request.count > 16384 { connection.cancel(); return }
            if let text = String(data: request, encoding: .utf8), text.contains("\r\n\r\n") {
                self.respond(connection, request: text)
            } else if done { connection.cancel() }
            else { self.receive(connection, collected: request) }
        }
    }

    private func respond(_ connection: NWConnection, request: String) {
        let parts = request.components(separatedBy: "\r\n")[0].split(separator: " ")
        guard parts.count == 3, parts[0] == "GET" || parts[0] == "HEAD" else {
            send(connection, status: "405 Method Not Allowed", type: "text/plain", body: Data())
            return
        }
        let raw = String(parts[1]).components(separatedBy: "?")[0]
        guard raw.hasPrefix("/"), let decoded = raw.removingPercentEncoding else {
            send(connection, status: "400 Bad Request", type: "text/plain", body: Data())
            return
        }
        let relative = decoded == "/" ? "index.html" : String(decoded.dropFirst())
        let file = root.appendingPathComponent(relative).resolvingSymlinksInPath().standardizedFileURL
        guard file.path.hasPrefix(root.path + "/"), let body = try? Data(contentsOf: file) else {
            send(connection, status: "404 Not Found", type: "text/plain", body: Data())
            return
        }
        let types = ["html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8",
                     "wasm": "application/wasm", "json": "application/json", "css": "text/css",
                     "svg": "image/svg+xml", "png": "image/png", "wav": "audio/wav"]
        send(connection, status: "200 OK", type: types[file.pathExtension] ?? "application/octet-stream",
             body: body, head: parts[0] == "HEAD")
    }

    private func send(_ connection: NWConnection, status: String, type: String, body: Data, head: Bool = false) {
        let header = "HTTP/1.1 \(status)\r\nContent-Type: \(type)\r\nContent-Length: \(body.count)\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n"
        var response = Data(header.utf8)
        if !head { response.append(body) }
        connection.send(content: response, completion: .contentProcessed { _ in connection.cancel() })
    }

    deinit { listener.cancel() }
}
