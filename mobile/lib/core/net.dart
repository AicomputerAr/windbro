library;

import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'config_builder.dart';
import 'netfix.dart';

final _known = <String, String>{};

Future<String?> _resolve(String host) async {
  final ip = await lookup(host);
  if (ip != null) _known[host] = ip;
  return ip ?? _known[host];
}

Future<List<ResolvedHost>> resolveHosts(List<String> names) async {
  final ips = await Future.wait(names.map(_resolve));
  final out = <ResolvedHost>[
    for (var i = 0; i < names.length; i++)
      if (ips[i] != null) (hostname: names[i], address: ips[i]!)
  ];
  if (out.isEmpty) throw const SocketException('Could not look up any server for this location.');
  return out;
}

Future<int?> _splitLatency(String host) async {
  final port = await fragmentPort('both');
  final client = HttpClient()..findProxy = (_) => 'PROXY 127.0.0.1:$port';
  try {
    final watch = Stopwatch()..start();
    final req = await client.getUrl(Uri.parse('https://$host/')).timeout(const Duration(seconds: 5));
    await (await req.close().timeout(const Duration(seconds: 5))).drain<void>();
    return watch.elapsedMilliseconds;
  } catch (_) {
    return null;
  } finally {
    client.close(force: true);
  }
}

/// TLS-handshake time in ms to the best of the first two hosts.
Future<int?> latency(List<String> hostnames) async {
  Future<int?> one(String host) async {
    final ip = await _resolve(host);
    if (ip == null) return null;
    Socket? raw;
    try {
      raw = await Socket.connect(ip, 443, timeout: const Duration(seconds: 2));
      final watch = Stopwatch()..start();
      final secure =
          await SecureSocket.secure(raw, host: host).timeout(const Duration(seconds: 4));
      final ms = watch.elapsedMilliseconds;
      secure.destroy();
      return ms < 1 ? 1 : ms;
    } catch (_) {
      raw?.destroy();
      return _splitLatency(host); // the server name may be filtered here
    }
  }

  final values = (await Future.wait(hostnames.take(2).map(one))).whereType<int>().toList()..sort();
  return values.isEmpty ? null : values.first;
}

/// Whether the phone itself is online (this app is outside the VPN).
Future<bool> hasInternet() async {
  try {
    (await Socket.connect('1.1.1.1', 443, timeout: const Duration(seconds: 4))).destroy();
    return true;
  } catch (_) {
    return false;
  }
}

/// Asked through the engine's local listener, because this app itself is outside the VPN.
Future<String> publicIp() async {
  final client = HttpClient()..findProxy = (_) => 'PROXY 127.0.0.1:$probePort';
  try {
    final req = await client.getUrl(Uri.parse('https://api.ipify.org'));
    final res = await req.close().timeout(const Duration(seconds: 10));
    return (await res.transform(utf8.decoder).join()).trim();
  } finally {
    client.close(force: true);
  }
}
