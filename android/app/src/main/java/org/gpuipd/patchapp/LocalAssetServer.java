package org.gpuipd.patchapp;

import android.content.res.AssetManager;
import android.net.Uri;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

// Loopback gives module workers, WebGPU and AudioWorklet a normal trustworthy
// origin. Nothing is served on Wi-Fi and no remote host is needed.
final class LocalAssetServer implements AutoCloseable {
    private final AssetManager assets;
    private final ServerSocket listener;
    private final ExecutorService connections = Executors.newFixedThreadPool(4);
    private volatile boolean closed;

    LocalAssetServer(AssetManager assets) throws IOException {
        this.assets = assets;
        listener = new ServerSocket(0, 16, InetAddress.getByName("127.0.0.1"));
        Thread accept = new Thread(() -> {
            while (!closed) {
                try {
                    Socket socket = listener.accept();
                    socket.setSoTimeout(10000);
                    connections.execute(() -> serve(socket));
                } catch (IOException | RejectedExecutionException error) {
                    if (!closed) android.util.Log.w("PdPatchHTTP", "Asset server", error);
                }
            }
        }, "pd-patch-http");
        accept.setDaemon(true);
        accept.start();
    }

    String url() { return "http://127.0.0.1:" + listener.getLocalPort() + "/"; }
    boolean isLocal(Uri uri) {
        return "http".equals(uri.getScheme()) && "127.0.0.1".equals(uri.getHost())
            && uri.getPort() == listener.getLocalPort();
    }

    private void serve(Socket socket) {
        try (Socket client = socket) {
            BufferedReader reader = new BufferedReader(new InputStreamReader(client.getInputStream(), StandardCharsets.US_ASCII));
            String first = reader.readLine();
            if (first == null || first.length() > 8192) return;
            String[] request = first.split(" ");
            int headerBytes = 0;
            String header;
            while ((header = reader.readLine()) != null && !header.isEmpty()) {
                headerBytes += header.length();
                if (headerBytes > 16384) return;
            }
            OutputStream out = client.getOutputStream();
            if (request.length != 3 || !(request[0].equals("GET") || request[0].equals("HEAD"))) {
                reply(out, "405 Method Not Allowed", "text/plain", new ByteArrayInputStream(new byte[0]), true);
                return;
            }
            String path = Uri.decode(request[1].split("\\?", 2)[0]);
            if (!path.startsWith("/") || path.contains("\\") || path.indexOf('\0') >= 0) {
                reply(out, "400 Bad Request", "text/plain", new ByteArrayInputStream(new byte[0]), true);
                return;
            }
            for (String segment : path.split("/")) {
                if (segment.equals("..") || segment.equals(".")) {
                    reply(out, "403 Forbidden", "text/plain", new ByteArrayInputStream(new byte[0]), true);
                    return;
                }
            }
            String name = path.equals("/") ? "index.html" : path.substring(1);
            try (InputStream input = assets.open(name, AssetManager.ACCESS_STREAMING)) {
                reply(out, "200 OK", mime(name), input, request[0].equals("HEAD"));
            } catch (FileNotFoundException error) {
                reply(out, "404 Not Found", "text/plain", new ByteArrayInputStream(new byte[0]), true);
            }
        } catch (IOException error) {
            if (!closed) android.util.Log.d("PdPatchHTTP", "Connection ended", error);
        }
    }

    private static String mime(String name) {
        if (name.endsWith(".wasm")) return "application/wasm";
        if (name.endsWith(".js") || name.endsWith(".mjs")) return "text/javascript; charset=utf-8";
        if (name.endsWith(".html")) return "text/html; charset=utf-8";
        if (name.endsWith(".json")) return "application/json";
        if (name.endsWith(".css")) return "text/css";
        if (name.endsWith(".svg")) return "image/svg+xml";
        if (name.endsWith(".png")) return "image/png";
        if (name.endsWith(".wav")) return "audio/wav";
        return "application/octet-stream";
    }
    private static void reply(OutputStream out, String status, String type, InputStream input, boolean head) throws IOException {
        // Close-delimited responses stream WASM without a second 24 MB allocation.
        out.write(("HTTP/1.1 " + status + "\r\nContent-Type: " + type
            + "\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
        if (!head) {
            byte[] buffer = new byte[65536];
            int count;
            while ((count = input.read(buffer)) != -1) out.write(buffer, 0, count);
        }
        out.flush();
    }
    @Override public void close() {
        closed = true;
        try { listener.close(); } catch (IOException ignored) {}
        connections.shutdownNow();
    }
}
