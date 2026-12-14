package org.gpuipd.patchapp;

import android.app.Activity;
import android.os.Bundle;
import android.graphics.Color;
import android.view.View;
import android.view.WindowInsets;
import android.webkit.ConsoleMessage;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.util.Log;
import java.io.IOException;

public final class MainActivity extends Activity {
    private WebView web;
    private LocalAssetServer server;
    private PdDeviceSpeech speech;
    private PdDeviceWindow deviceWindow;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);
        getWindow().setStatusBarColor(Color.WHITE);
        getWindow().setNavigationBarColor(Color.WHITE);
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.WHITE);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            // Keep Android's clock, navigation controls and keyboard outside the editor.
            if (deviceWindow != null && deviceWindow.isFullscreen()) { view.setPadding(0, 0, 0, 0); return insets.consumeSystemWindowInsets(); }
            view.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                            insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        setContentView(root);
        root.requestApplyInsets();
        try {
            server = new LocalAssetServer(getAssets());
            web = new WebView(this);
            speech = new PdDeviceSpeech(this);
            web.addJavascriptInterface(speech, "PdDeviceSpeech");
            deviceWindow = new PdDeviceWindow(this, root);
            web.addJavascriptInterface(deviceWindow, "PdDeviceWindow");
            web.setBackgroundColor(Color.WHITE);
            web.getSettings().setJavaScriptEnabled(true);
            web.getSettings().setDomStorageEnabled(true);
            web.getSettings().setMediaPlaybackRequiresUserGesture(true);
            web.getSettings().setAllowFileAccess(false);
            web.getSettings().setAllowContentAccess(false);
            WebView.setWebContentsDebuggingEnabled(BuildConfig.DEBUG);
            web.setWebChromeClient(new WebChromeClient() {
                @Override public boolean onConsoleMessage(ConsoleMessage message) {
                    Log.d("PdPatchWeb", message.message() + " at " + message.sourceId() + ":" + message.lineNumber());
                    return true;
                }
            });
            web.setWebViewClient(new WebViewClient() {
                @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                    return !server.isLocal(request.getUrl());
                }
            });
            root.addView(web, new FrameLayout.LayoutParams(-1, -1));
            web.loadUrl(server.url());
        } catch (IOException error) {
            TextView text = new TextView(this);
            text.setText("Could not start the patch app: " + error.getMessage());
            text.setPadding(24,24,24,24);
            root.addView(text);
        }
    }

    @Override protected void onPause() {
        if (speech != null) speech.stop();
        if (web != null) {
            // Suspend foreground audio; resuming exposes Enable sound again.
            web.evaluateJavascript("globalThis.pd?.stopAssistant?.();globalThis.patchAppSuspend?.()", null);
            web.onPause();
        }
        super.onPause();
    }
    @Override protected void onResume() {
        super.onResume();
        if (web != null) web.onResume();
    }
    @Override protected void onDestroy() {
        if (speech != null) { speech.close(); speech = null; }
        if (web != null) { web.stopLoading(); web.destroy(); web = null; }
        if (server != null) server.close();
        super.onDestroy();
    }
}
