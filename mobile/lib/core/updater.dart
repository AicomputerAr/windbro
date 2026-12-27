/// Looks for a newer GitHub release, downloads the APK and checks its SHA-256.
library;

import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

/// Set by the release workflow with --dart-define; empty in other builds, which never update.
const appVersion = String.fromEnvironment('APP_VERSION', defaultValue: '0.0.0');
const appRepo = String.fromEnvironment('APP_REPO');
const _sums = 'SHA256SUMS.txt';

class Release {
  const Release(this.version, this.url, this.sumsUrl, this.name);
  final String version, url, sumsUrl, name;
}

List<int>? parseVersion(String text) {
  final parts = text.trim().replaceFirst(RegExp('^v'), '').split('-').first.split('.');
  final numbers = [for (final p in parts) int.tryParse(p)];
  return numbers.contains(null) ? null : numbers.cast<int>();
}

bool isNewer(String tag, String current) {
  final a = parseVersion(tag), b = parseVersion(current);
  if (a == null || b == null) return false;
  for (var i = 0; i < a.length || i < b.length; i++) {
    final x = i < a.length ? a[i] : 0, y = i < b.length ? b[i] : 0;
    if (x != y) return x > y;
  }
  return false;
}

Release? pickRelease(Map<String, dynamic> data, String abi, String current) {
  final tag = '${data['tag_name'] ?? ''}';
  if (!isNewer(tag, current)) return null;
  final files = {
    for (final a in (data['assets'] as List?) ?? const [])
      '${(a as Map)['name']}': '${a['browser_download_url']}'
  };
  final name = 'WindBro-android-$abi.apk';
  final url = files[name], sums = files[_sums];
  if (url == null || sums == null) return null; // still uploading, or this build failed
  return Release(tag.replaceFirst(RegExp('^v'), ''), url, sums, name);
}

/// Runs [body] directly, then through the tunnel's local listener if that fails.
Future<T> _get<T>(String url, int proxyPort, Future<T> Function(HttpClientResponse r) body) async {
  Future<T> attempt(String proxy) async {
    final client = HttpClient()
      ..findProxy = ((_) => proxy)
      ..connectionTimeout = const Duration(seconds: 15);
    try {
      final req = await client.getUrl(Uri.parse(url));
      req.headers.set(HttpHeaders.userAgentHeader, 'WindBro');
      final res = await req.close();
      if (res.statusCode != 200) throw HttpException('HTTP ${res.statusCode}');
      return await body(res);
    } finally {
      client.close(force: true);
    }
  }

  try {
    return await attempt('DIRECT');
  } on IOException {
    return attempt('PROXY 127.0.0.1:$proxyPort');
  }
}

Future<Release?> checkRelease(String abi, int proxyPort) async {
  if (appRepo.isEmpty || appVersion == '0.0.0') return null;
  final data = await _get('https://api.github.com/repos/$appRepo/releases/latest', proxyPort,
      (r) async => jsonDecode(await r.transform(utf8.decoder).join()) as Map<String, dynamic>);
  return pickRelease(data, abi, appVersion);
}

/// Downloads into [folder] and returns the file's path, only if the checksum matches.
Future<String> downloadRelease(
    Release release, String folder, int proxyPort, void Function(double) progress) async {
  final sums = await _get(release.sumsUrl, proxyPort, (r) => r.transform(utf8.decoder).join());
  String? wanted;
  for (final line in const LineSplitter().convert(sums)) {
    final parts = line.trim().split(RegExp(r'\s+'));
    if (parts.length == 2 && parts[1].replaceFirst('*', '') == release.name) wanted = parts[0];
  }
  if (wanted == null) throw const FormatException('The release has no checksum for this file.');
  final file = File('$folder/${release.name}');
  await _get(release.url, proxyPort, (r) async {
    final out = file.openWrite();
    var done = 0;
    try {
      await for (final chunk in r) {
        out.add(chunk);
        done += chunk.length;
        if (r.contentLength > 0) progress(done / r.contentLength);
      }
    } finally {
      await out.close();
    }
  });
  final digest = await sha256.bind(file.openRead()).first;
  if ('$digest' != wanted.toLowerCase()) {
    await file.delete();
    throw const FormatException('Checksum mismatch: the download is incomplete or was altered.');
  }
  return file.path;
}
