package app.inkisle.mobile;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.MediaStore;
import android.util.Base64;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;
import java.io.BufferedOutputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.URISyntaxException;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLException;
import org.json.JSONObject;

public final class MainActivity extends Activity {
    private static final String START = "file:///android_asset/mobile/index.html";
    private static final String DESKTOP = "http://127.0.0.1:8770/book.html?mode=ink";
    private static final String PNG = "data:image/png;base64,";
    private static final int OPEN = 11, CAMERA = 12, SAVE = 13;
    private static final int MAX_DATA_URL = 40 * 1024 * 1024;
    private static final int MAX_VISION_PAYLOAD = 12 * 1024 * 1024;
    private static final int MAX_VISION_RESPONSE = 2 * 1024 * 1024;
    private static final long VISION_DEADLINE_MS = 180_000;
    private final Handler visionHandler = new Handler(Looper.getMainLooper());
    private final ThreadPoolExecutor visionExecutor = new ThreadPoolExecutor(0, 2, 20,
        TimeUnit.SECONDS, new SynchronousQueue<>(), task -> new Thread(task, "help-vision"));
    private VisionRequest currentVision;
    private WebView web;
    private ValueCallback<Uri[]> chooser;
    private File newCapture;
    private volatile File lastPhoto;
    private byte[] pendingDocument;
    private volatile boolean saving;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        expireCaptures();
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setAllowContentAccess(true);
        settings.setBlockNetworkLoads(true);
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                    FileChooserParams parameters) {
                if (chooser != null) chooser.onReceiveValue(null);
                chooser = callback;
                if (parameters.isCaptureEnabled()) capture();
                else {
                    String[] types = parameters.getAcceptTypes();
                    String values = java.util.Arrays.toString(types).toLowerCase(Locale.ROOT);
                    chooseDocument(chooseTypeface(types) || values.contains("pdf") || values.contains("dragon") || values.contains("octet-stream") || values.contains("gguf") || values.contains("json") ? "*/*" : "image/*");
                }
                return true;
            }
        });
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !START.equals(request.getUrl().toString());
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, String target) {
                return !START.equals(target);
            }
        });
        web.addJavascriptInterface(new NativeActions(), "InkIsleNative");
        setContentView(web);
        web.loadUrl(START);
    }

    public final class NativeActions {
        @JavascriptInterface public String readInk() {
            return getSharedPreferences("local_ink", MODE_PRIVATE).getString("bank", "[]");
        }

        @JavascriptInterface public boolean storeInk(String data) {
            if (data == null || data.length() > 3300000 || !data.startsWith("[")) return false;
            android.content.SharedPreferences.Editor e = getSharedPreferences("local_ink", MODE_PRIVATE).edit();
            return ("[]".equals(data) ? e.remove("bank") : e.putString("bank", data)).commit();
        }

        @JavascriptInterface public void discardPhoto() {
            File captured = lastPhoto;
            if (captured != null && captured.delete()) lastPhoto = null;
        }

        @JavascriptInterface public void openDesktop() {
            runOnUiThread(() -> new AlertDialog.Builder(MainActivity.this)
                .setTitle("连接电脑工作台")
                .setMessage("先在电脑启动帮你写，再用 USB 数据线连接手机。"
                    + "在电脑终端执行 adb reverse tcp:8770 tcp:8770，完成后在手机浏览器打开。")
                .setNegativeButton("取消", null)
                .setPositiveButton("打开浏览器", (dialog, button) -> {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(DESKTOP))); }
                    catch (ActivityNotFoundException ignored) { notifyUser("找不到可以打开链接的浏览器"); }
                }).show());
        }

        private byte[] pdf;
        private int offset;
        @JavascriptInterface public boolean beginPdf(int size) {
            if (saving || size < 8 || size > 64 * 1024 * 1024) return false;
            pdf = null;
            offset = 0;
            try { pdf = new byte[size]; return true; }
            catch (OutOfMemoryError e) { return false; }
        }
        @JavascriptInterface public boolean pdfChunk(String part) {
            if (pdf == null || part == null || part.length() > 65536) return false;
            try {
                byte[] chunk = Base64.decode(part, Base64.NO_WRAP);
                if (offset + chunk.length > pdf.length) return false;
                System.arraycopy(chunk, 0, pdf, offset, chunk.length);
                offset += chunk.length;
                return true;
            } catch (IllegalArgumentException e) { pdf = null; return false; }
        }
        @JavascriptInterface public boolean endWord() {
            final byte[] content = pdf;
            pdf = null;
            if (saving || content == null || offset != content.length || content[0] != 'P' ||
                content[1] != 'K' || content[2] != 3 || content[3] != 4) return false;
            saving = true;
            runOnUiThread(() -> selectDestination(content));
            return true;
        }
        @JavascriptInterface public boolean endDraft() {
            final byte[] content = pdf;
            pdf = null;
            if (saving || content == null || offset != content.length || content[0] != '{') return false;
            saving = true;
            runOnUiThread(() -> selectDestination(content));
            return true;
        }
        @JavascriptInterface public boolean endPdf() {
            final byte[] content = pdf;
            pdf = null;
            if (saving || content == null || offset != content.length || content[0] != '%' ||
                content[1] != 'P' || content[2] != 'D' || content[3] != 'F' || content[4] != '-') return false;
            saving = true;
            runOnUiThread(() -> selectDestination(content));
            return true;
        }
        @JavascriptInterface public void savePng(String encoded) {
            startExport(encoded, false);
        }

        @JavascriptInterface public void sharePng(String encoded) {
            startExport(encoded, true);
        }

        @JavascriptInterface public void vision(String id, String url, String key, String body) {
            if (id == null || !id.matches("[0-9]{1,24}")) return;
            if (body == null || body.isEmpty() || body.length() > MAX_VISION_PAYLOAD) {
                runOnUiThread(() -> deliverVision(id, 0, "请求过大，请裁小或缩小照片后重试。"));
                return;
            }
            runOnUiThread(() -> startVision(id, url, key, body));
        }

        @JavascriptInterface public void cancelVision(String id) {
            runOnUiThread(() -> {
                VisionRequest request = currentVision;
                if (request == null || !request.id.equals(id)) return;
                request.abort();
                finishVision(request, 0, "已取消。");
            });
        }
    }

    private static final class VisionRequest {
        final String id;
        volatile HttpsURLConnection connection;
        volatile boolean cancelled;
        Future<?> task;
        Runnable deadline;

        VisionRequest(String id) { this.id = id; }

        void abort() {
            cancelled = true;
            if (task != null) task.cancel(true);
            HttpsURLConnection active = connection;
            if (active != null) active.disconnect();
        }
    }

    private static URI visionEndpoint(String url) throws URISyntaxException {
        if (url == null || url.length() > 2048) throw new URISyntaxException("", "Invalid endpoint");
        URI endpoint = new URI(url);
        if (!"https".equalsIgnoreCase(endpoint.getScheme()) || endpoint.getHost() == null
                || endpoint.getRawUserInfo() != null || endpoint.getRawFragment() != null
                || endpoint.getRawPath() == null || !endpoint.getRawPath().endsWith("/chat/completions")
                || endpoint.getPort() > 65535 || endpoint.getPort() == 0) {
            throw new URISyntaxException("", "Invalid endpoint");
        }
        return endpoint;
    }

    private void startVision(String id, String url, String key, String body) {
        if (isFinishing() || isDestroyed() || !START.equals(web.getUrl())) return;
        if (currentVision != null) {
            if (!currentVision.id.equals(id)) deliverVision(id, 0, "正在处理上一项请求，请稍候。");
            return;
        }
        final URI endpoint;
        try {
            endpoint = visionEndpoint(url);
        } catch (URISyntaxException invalid) {
            deliverVision(id, 0, "请输入 HTTPS 接口地址，路径须以 /chat/completions 结尾。");
            return;
        }
        if (key == null || key.length() > 4096 || !key.matches("[!-~]*")) {
            deliverVision(id, 0, "API 密钥格式无效。");
            return;
        }
        VisionRequest request = new VisionRequest(id);
        currentVision = request;
        request.deadline = () -> {
            request.abort();
            finishVision(request, 0, "请求超时，请缩小照片或稍后重试。");
        };
        try {
            request.task = visionExecutor.submit(() -> sendVision(request, endpoint, key, body));
            visionHandler.postDelayed(request.deadline, VISION_DEADLINE_MS);
        } catch (RejectedExecutionException busy) {
            finishVision(request, 0, "上一项连接仍在关闭，请稍后重试。");
        }
    }

    private void sendVision(VisionRequest request, URI endpoint, String key, String body) {
        int status = 0;
        String result;
        HttpsURLConnection connection = null;
        try {
            if (request.cancelled) return;
            byte[] payload = body.getBytes(StandardCharsets.UTF_8);
            if (payload.length > MAX_VISION_PAYLOAD) {
                runOnUiThread(() -> finishVision(request, 0, "请求过大，请裁小或缩小照片后重试。"));
                return;
            }
            connection = (HttpsURLConnection) endpoint.toURL().openConnection();
            request.connection = connection;
            if (request.cancelled) return;
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(15_000);
            connection.setReadTimeout(170_000);
            connection.setUseCaches(false);
            connection.setRequestMethod("POST");
            connection.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            connection.setRequestProperty("Accept", "application/json");
            if (!key.isEmpty()) connection.setRequestProperty("Authorization", "Bearer " + key);
            connection.setDoOutput(true);
            connection.setFixedLengthStreamingMode(payload.length);
            try (OutputStream output = connection.getOutputStream()) {
                output.write(payload);
            }
            status = connection.getResponseCode();
            if (status >= 200 && status < 300) {
                result = readVisionResponse(connection);
            } else {
                result = describeVisionStatus(status);
            }
        } catch (ResponseTooLarge excessive) {
            status = 0;
            result = "接口响应过大，请缩小识别范围后重试。";
        } catch (SSLException insecure) {
            status = 0;
            result = "HTTPS 证书或连接验证失败，请检查接口域名。";
        } catch (java.net.SocketTimeoutException timeout) {
            status = 0;
            result = "接口响应超时，请检查网络或稍后重试。";
        } catch (IOException | RuntimeException failed) {
            status = 0;
            result = "无法连接接口，请检查地址和网络。";
        } finally {
            request.connection = null;
            if (connection != null) connection.disconnect();
        }
        final int responseStatus = status;
        final String responseBody = result;
        if (!request.cancelled) {
            runOnUiThread(() -> finishVision(request, responseStatus, responseBody));
        }
    }

    private static final class ResponseTooLarge extends IOException {}

    private static String readVisionResponse(HttpsURLConnection connection) throws IOException {
        if (connection.getContentLength() > MAX_VISION_RESPONSE) throw new ResponseTooLarge();
        try (InputStream input = connection.getInputStream();
                ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                if (output.size() + count > MAX_VISION_RESPONSE) throw new ResponseTooLarge();
                output.write(buffer, 0, count);
            }
            return new String(output.toByteArray(), StandardCharsets.UTF_8);
        }
    }

    private static String describeVisionStatus(int status) {
        if (status >= 300 && status < 400) return "接口返回了重定向，请填写最终 HTTPS 地址。";
        if (status == 401 || status == 403) return "接口鉴权失败，请检查密钥和模型权限。";
        if (status == 429) return "接口限流或额度不足，请检查服务商设置。";
        if (status == 413) return "照片超出接口限制，请缩小照片。";
        if (status == 404) return "接口或模型未找到，请检查地址和模型名。";
        if (status == 400 || status == 422) return "接口拒绝了请求，请确认模型支持图片输入。";
        if (status >= 500) return "服务商暂时不可用，请稍后重试。";
        return "接口请求未成功（HTTP " + status + "）。";
    }

    private void finishVision(VisionRequest request, int status, String body) {
        if (currentVision != request) return;
        visionHandler.removeCallbacks(request.deadline);
        currentVision = null;
        deliverVision(request.id, status, body);
    }

    private void deliverVision(String id, int status, String body) {
        if (isFinishing() || isDestroyed() || !START.equals(web.getUrl())) return;
        String quoted = JSONObject.quote(body).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029");
        web.evaluateJavascript("if(typeof window.helpVisionResult==='function'){window.helpVisionResult("
            + JSONObject.quote(id) + "," + status + "," + quoted + ");}", null);
    }

    private void startExport(String encoded, boolean share) {
        runOnUiThread(() -> {
            if (saving) return;
            if (encoded == null || !encoded.startsWith(PNG) || encoded.length() > MAX_DATA_URL) {
                notifyUser("图片太大或格式无效，请缩小后再保存");
                return;
            }
            saving = true;
            new Thread(() -> decodePng(encoded, share), "inkisle-decode").start();
        });
    }

    private void decodePng(String encoded, boolean share) {
        try {
            byte[] bytes = Base64.decode(encoded.substring(PNG.length()), Base64.DEFAULT);
            if (bytes.length < 24 || bytes[0] != (byte)0x89 || bytes[1] != 'P' || bytes[2] != 'N'
                    || bytes[3] != 'G' || bytes[4] != 13 || bytes[5] != 10 || bytes[6] != 26 || bytes[7] != 10) {
                throw new IllegalArgumentException("Not PNG");
            }
            if (share) shareImage(bytes);
            else runOnUiThread(() -> selectDestination(bytes));
        } catch (IllegalArgumentException invalidImage) {
            runOnUiThread(() -> { saving = false; notifyUser("照片无法保存，请重新导入"); });
        }
    }

    private void shareImage(byte[] bytes) {
        File file = new File(getCacheDir(), "share-" + UUID.randomUUID() + ".png");
        try (OutputStream stream = new BufferedOutputStream(new FileOutputStream(file))) {
            stream.write(bytes);
        } catch (IOException error) {
            file.delete();
            runOnUiThread(() -> { saving = false; notifyUser("无法生成分享图片"); });
            return;
        }
        runOnUiThread(() -> {
            saving = false;
            if (isFinishing() || isDestroyed()) return;
            Uri image = captureUri(file);
            Intent share = new Intent(Intent.ACTION_SEND);
            share.setType("image/png");
            share.putExtra(Intent.EXTRA_STREAM, image);
            share.setClipData(ClipData.newRawUri("帮你写批注", image));
            share.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            try { startActivity(Intent.createChooser(share, "分享帮你写批注")); }
            catch (ActivityNotFoundException ignored) { notifyUser("找不到可接收图片的应用"); }
        });
    }

    private void selectDestination(byte[] bytes) {
        if (isFinishing() || isDestroyed()) return;
        pendingDocument = bytes;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        boolean draft = bytes[0] == '{';
        boolean pdfFile = bytes[0] == '%';
        boolean word = bytes[0] == 'P' && bytes[1] == 'K';
        intent.setType(word ? "application/vnd.openxmlformats-officedocument.wordprocessingml.document" : draft ? "application/json" : pdfFile ? "application/pdf" : "image/png");
        intent.putExtra(Intent.EXTRA_TITLE, "帮你写-" + System.currentTimeMillis() + (word ? ".docx" : draft ? ".json" : pdfFile ? ".pdf" : ".png"));
        try { startActivityForResult(intent, SAVE); }
        catch (ActivityNotFoundException e) {
            pendingDocument = null;
            saving = false;
            notifyUser("无法打开系统文件选择器");
        }
    }

    private static boolean chooseTypeface(String[] types) {
        for (String type : types) {
            for (String item : type.toLowerCase(Locale.ROOT).split(",")) {
                item = item.trim();
                if (item.startsWith("font/") || item.equals(".ttf") || item.equals(".otf")
                        || item.equals(".woff") || item.equals(".woff2")
                        || item.equals("application/font-woff") || item.equals("application/x-font-ttf")) {
                    return true;
                }
            }
        }
        return false;
    }

    private void chooseDocument(String mime) {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.setType(mime);
        try { startActivityForResult(intent, OPEN); }
        catch (ActivityNotFoundException e) {
            finishChooser(null);
            notifyUser("无法打开系统文件选择器");
        }
    }

    private void capture() {
        Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        File file = new File(getCacheDir(), "photo-" + UUID.randomUUID() + ".jpg");
        try {
            if (!file.createNewFile()) throw new IOException("Capture already exists");
            newCapture = file;
            Uri uri = captureUri(file);
            intent.putExtra(MediaStore.EXTRA_OUTPUT, uri);
            intent.setClipData(ClipData.newRawUri("capture", uri));
            intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
            startActivityForResult(intent, CAMERA);
        } catch (IOException | ActivityNotFoundException | SecurityException e) {
            file.delete();
            newCapture = null;
            notifyUser("摄像头暂不可用，可以从相册选择照片");
            chooseDocument("image/*");
        }
    }

    private static Uri captureUri(File photo) {
        return new Uri.Builder().scheme("content").authority(CaptureProvider.AUTHORITY)
            .appendPath(photo.getName()).build();
    }

    private void expireCaptures() {
        long cutoff = System.currentTimeMillis() - 24 * 60 * 60 * 1000L;
        File[] captures = getCacheDir().listFiles((folder, name) ->
            name.matches("(photo-[a-f0-9-]{36}\\.jpg|share-[a-f0-9-]{36}\\.png)"));
        if (captures == null) return;
        for (File file : captures) if (file.lastModified() < cutoff) file.delete();
    }

    private void finishChooser(Uri uri) {
        ValueCallback<Uri[]> callback = chooser;
        chooser = null;
        if (callback != null) callback.onReceiveValue(uri == null ? null : new Uri[]{uri});
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        Uri selected = result == RESULT_OK && data != null ? data.getData() : null;
        if (request == OPEN) finishChooser(selected);
        else if (request == CAMERA) {
            File file = newCapture;
            newCapture = null;
            if (file != null && result == RESULT_OK && file.length() > 0) {
                Uri uri = captureUri(file);
                revokeUriPermission(uri, Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
                lastPhoto = file;
                finishChooser(uri);
            } else {
                if (file != null) file.delete();
                finishChooser(null);
            }
        } else if (request == SAVE) {
            byte[] bytes = pendingDocument;
            pendingDocument = null;
            if (selected == null || bytes == null) saving = false;
            else new Thread(() -> writeDocument(selected, bytes), "inkisle-export").start();
        }
    }

    private void writeDocument(Uri destination, byte[] bytes) {
        boolean success = false;
        try (OutputStream stream = getContentResolver().openOutputStream(destination, "w")) {
            if (stream != null) {
                try (OutputStream buffered = new BufferedOutputStream(stream)) {
                    buffered.write(bytes);
                }
                success = true;
            }
        } catch (IOException | SecurityException e) {
            success = false;
        }
        boolean saved = success;
        runOnUiThread(() -> {
            saving = false;
            notifyUser(saved ? "文件已连同笔迹导出" : "没有写入文件，请再保存一次");
        });
    }

    private void notifyUser(String text) { Toast.makeText(this, text, Toast.LENGTH_SHORT).show(); }

    @Override protected void onDestroy() {
        VisionRequest request = currentVision;
        currentVision = null;
        if (request != null) {
            visionHandler.removeCallbacks(request.deadline);
            request.abort();
        }
        visionExecutor.shutdownNow();
        finishChooser(null);
        web.removeJavascriptInterface("InkIsleNative");
        web.destroy();
        super.onDestroy();
    }
}
