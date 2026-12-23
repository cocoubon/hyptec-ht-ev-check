from pathlib import Path
import re

MANIFEST_FILTERS = """
      <intent-filter>
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data android:scheme="geo" />
        <data android:scheme="google.navigation" />
      </intent-filter>
      <intent-filter>
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data android:scheme="https" android:host="www.google.com" android:pathPrefix="/maps" />
        <data android:scheme="https" android:host="maps.google.com" />
        <data android:scheme="https" android:host="maps.app.goo.gl" />
      </intent-filter>
      <intent-filter>
        <action android:name="android.intent.action.SEND" />
        <category android:name="android.intent.category.DEFAULT" />
        <data android:mimeType="text/plain" />
      </intent-filter>
"""

JS_HELPER = """
  private void forwardNavIntent(android.content.Intent intent) {
    if (intent == null) return;
    String target = null;
    if (android.content.Intent.ACTION_VIEW.equals(intent.getAction()) && intent.getData() != null) {
      target = intent.getDataString();
    } else if (android.content.Intent.ACTION_SEND.equals(intent.getAction())) {
      target = intent.getStringExtra(android.content.Intent.EXTRA_TEXT);
    }
    if (target == null || target.trim().isEmpty()) return;
    final String escaped = target.replace("\\\\", "\\\\\\\\").replace("'", "\\\\'").replace("\\n", " ").replace("\\r", " ");
    getBridge().getWebView().post(() ->
      getBridge().getWebView().evaluateJavascript(
        "if(window.handleExternalNavIntent){window.handleExternalNavIntent('" + escaped + "');}",
        null
      )
    );
  }
"""

def patch_manifest(root: Path) -> None:
    manifest = root / "android/app/src/main/AndroidManifest.xml"
    if not manifest.exists():
        return
    text = manifest.read_text(encoding="utf-8")
    if 'android:scheme="google.navigation"' in text:
        return
    pattern = re.compile(r'(<activity\b[^>]*android:name="\.MainActivity"[^>]*>)(.*?)(</activity>)', re.S)
    m = pattern.search(text)
    if not m:
        return
    updated = text[:m.start(3)] + MANIFEST_FILTERS + text[m.start(3):]
    manifest.write_text(updated, encoding="utf-8")

def patch_main_activity(root: Path) -> None:
    java_files = list((root / "android/app/src/main").rglob("MainActivity.java"))
    for path in java_files:
        text = path.read_text(encoding="utf-8")
        if "forwardNavIntent" in text:
            continue
        if "onCreate(" in text:
            text = re.sub(
                r'(super\.onCreate\([^;]*\);)',
                r'\1\n    forwardNavIntent(getIntent());',
                text,
                count=1,
            )
        hook = """
  @Override
  public void onNewIntent(android.content.Intent intent) {
    super.onNewIntent(intent);
    setIntent(intent);
    forwardNavIntent(intent);
  }
"""
        idx = text.rfind("}")
        if idx != -1:
            text = text[:idx] + JS_HELPER + hook + "}\n"
            path.write_text(text, encoding="utf-8")

def main() -> None:
    root = Path(".")
    patch_manifest(root)
    patch_main_activity(root)

if __name__ == "__main__":
    main()
