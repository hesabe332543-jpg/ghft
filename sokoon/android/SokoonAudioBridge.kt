import android.Manifest
import android.content.ContentValues
import android.content.Context
import android.content.pm.PackageManager
import android.media.MediaScannerConnection
import android.net.Uri
import android.os.Build
import android.os.Environment
import android.provider.MediaStore
import android.util.Base64
import android.webkit.JavascriptInterface
import java.io.File
import java.io.FileOutputStream
import java.io.OutputStream

/**
 * Native save bridge for the bundled Sokoon WebView page.
 * Only expose this bridge to the trusted local HTML asset, never to arbitrary websites.
 */
class SokoonAudioBridge(private val context: Context) {
    private var output: OutputStream? = null
    private var pendingUri: Uri? = null
    private var legacyFile: File? = null
    private var pendingMime: String = "audio/wav"

    @JavascriptInterface
    @Synchronized
    fun startAudioSave(requestedName: String, mimeType: String): String {
        if (output != null) return "ERROR: هناك عملية حفظ أخرى قيد التنفيذ."
        return try {
            val safeBase = requestedName
                .replace(Regex("[\\\\/:*?\"<>|\\u0000-\\u001f]"), " ")
                .trim()
                .ifBlank { "مقطوعة سكون" }
                .take(70)
            pendingMime = mimeType.ifBlank { "audio/wav" }
            val extension = when (pendingMime.lowercase()) {
                "audio/mpeg" -> "mp3"
                "audio/ogg" -> "ogg"
                "audio/mp4" -> "m4a"
                "audio/aac" -> "aac"
                "audio/flac" -> "flac"
                "audio/wav", "audio/x-wav" -> "wav"
                else -> "wav"
            }
            val fileName = if (Regex("\\.[a-zA-Z0-9]{2,5}$").containsMatchIn(safeBase)) safeBase else "$safeBase.$extension"

            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val values = ContentValues().apply {
                    put(MediaStore.MediaColumns.DISPLAY_NAME, fileName)
                    put(MediaStore.MediaColumns.MIME_TYPE, pendingMime)
                    put(
                        MediaStore.MediaColumns.RELATIVE_PATH,
                        Environment.DIRECTORY_MUSIC + "/Sokoon"
                    )
                    put(MediaStore.MediaColumns.IS_PENDING, 1)
                }
                val uri = context.contentResolver.insert(
                    MediaStore.Audio.Media.EXTERNAL_CONTENT_URI,
                    values
                ) ?: return "ERROR: لم يستطع Android إنشاء ملف داخل مكتبة الموسيقى."
                pendingUri = uri
                output = context.contentResolver.openOutputStream(uri, "w")
                    ?: run {
                        context.contentResolver.delete(uri, null, null)
                        pendingUri = null
                        return "ERROR: لم يستطع Android فتح الملف للكتابة."
                    }
            } else {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M &&
                    context.checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) != PackageManager.PERMISSION_GRANTED
                ) {
                    return "ERROR: امنح إذن الملفات والتخزين للتطبيق من إعدادات Android أولًا."
                }
                val musicDir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_MUSIC)
                val sokoonDir = File(musicDir, "Sokoon")
                if (!sokoonDir.exists() && !sokoonDir.mkdirs()) {
                    return "ERROR: تعذر إنشاء مجلد Music/Sokoon."
                }
                val file = File(sokoonDir, fileName)
                legacyFile = file
                output = FileOutputStream(file, false)
            }
            "OK: بدأ الحفظ"
        } catch (e: Exception) {
            cancelInternal()
            "ERROR: ${e.message ?: "تعذر بدء الحفظ."}"
        }
    }

    @JavascriptInterface
    @Synchronized
    fun writeAudioChunk(base64Chunk: String): String {
        return try {
            val stream = output ?: return "ERROR: لم تبدأ عملية الحفظ."
            val bytes = Base64.decode(base64Chunk, Base64.DEFAULT)
            stream.write(bytes)
            "OK: تمت كتابة جزء"
        } catch (e: Exception) {
            "ERROR: ${e.message ?: "تعذرت كتابة البيانات."}"
        }
    }

    @JavascriptInterface
    @Synchronized
    fun finishAudioSave(): String {
        return try {
            val stream = output ?: return "ERROR: لا توجد عملية حفظ مفتوحة."
            stream.flush()
            stream.close()
            output = null

            val uri = pendingUri
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q && uri != null) {
                val values = ContentValues().apply {
                    put(MediaStore.MediaColumns.IS_PENDING, 0)
                }
                context.contentResolver.update(uri, values, null, null)
                pendingUri = null
                "OK: تم الحفظ في الموسيقى"
            } else {
                val file = legacyFile ?: return "ERROR: لم يتم العثور على الملف الناتج."
                legacyFile = null
                MediaScannerConnection.scanFile(
                    context,
                    arrayOf(file.absolutePath),
                    arrayOf(pendingMime),
                    null
                )
                "OK: تم الحفظ في ${file.absolutePath}"
            }
        } catch (e: Exception) {
            cancelInternal()
            "ERROR: ${e.message ?: "تعذر إنهاء حفظ الملف."}"
        }
    }

    @JavascriptInterface
    @Synchronized
    fun cancelAudioSave(): String {
        cancelInternal()
        return "OK: تم إلغاء الحفظ"
    }

    private fun cancelInternal() {
        try { output?.close() } catch (_: Exception) { }
        output = null
        try {
            pendingUri?.let { context.contentResolver.delete(it, null, null) }
        } catch (_: Exception) { }
        pendingUri = null
        try { legacyFile?.delete() } catch (_: Exception) { }
        legacyFile = null
    }
}
