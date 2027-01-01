/// Measures every protocol on the best servers with real requests to YouTube (benchmark.py).
///
/// The engine runs in proxy-only mode here: local listeners, no VPN, nothing else goes through it.
library;

import 'dart:async';
import 'dart:io';

import 'config_builder.dart';
import 'ike_probe.dart';
import 'netfix.dart';
import 'protocols.dart';
import 'windscribe_api.dart';

const testServers = 4;
const _pingUrl = 'https://www.youtube.com/generate_204';
const _pageUrl = 'https://www.youtube.com/';
const _userAgent = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36';
const _connectTime = Duration(seconds: 15);
const _pageTime = Duration(seconds: 6);
const _pageBytes = 1500000;

class Cancelled implements Exception {}

class NothingWorks implements Exception {
  @override
  String toString() => 'No protocol got through on this network.';
}

class Sample {
  Sample(this.server);
  final String server;
  double speed = 0; // bytes per second; 0 = failed
  int? ping;
  String error = '';
}

class Result {
  Result(this.protocol, this.samples);
  final String protocol;
  final List<Sample> samples;
  int port = 0; // 0 = the usual one
  final notes = <String>[];

  int get working => samples.where((s) => s.speed > 0).length;

  /// Average over all the servers, so failing on one counts against the protocol.
  double get speed =>
      samples.isEmpty ? 0 : samples.fold<double>(0, (sum, s) => sum + s.speed) / samples.length;

  int get ping {
    final values = [for (final s in samples) if (s.ping != null) s.ping!]..sort();
    return values.isEmpty ? 1 << 30 : values[values.length ~/ 2];
  }
}

/// The best protocol that can split traffic by app, which IKEv2 can't.
Result? runnerUp(List<Result> results) {
  final others = [for (final r in results) if (r.working > 0 && r.protocol != 'ikev2') r];
  return others.isEmpty ? null : best(others);
}

String bestOf(List<Result> results) => best(results).protocol;

Result best(List<Result> results) {
  final usable = results.where((r) => r.working > 0).toList()
    ..sort((a, b) {
      final bySpeed = b.speed.compareTo(a.speed);
      return bySpeed != 0 ? bySpeed : a.ping.compareTo(b.ping);
    });
  if (usable.isEmpty) throw NothingWorks();
  return usable.first;
}

List<String> report(List<Result> results) => [
      for (final r in results) ...[
        '${protocolLabels[r.protocol]}: ${r.working}/${r.samples.length} servers, '
            '${(r.speed / 1024).round()} KB/s${r.port == 0 ? '' : ', port ${r.port}'}',
        for (final s in r.samples)
          '  ${s.server}: ${s.speed > 0 ? '${(s.speed / 1024).round()} KB/s, ${s.ping} ms' : s.error}',
        for (final note in r.notes) '  $note',
      ]
    ];

HttpClient _client(int port) => HttpClient()
  ..findProxy = ((_) => port == 0 ? 'DIRECT' : 'PROXY 127.0.0.1:$port') // 0: IKEv2 carries it
  ..connectionTimeout = const Duration(seconds: 6)
  ..autoUncompress = false
  ..userAgent = _userAgent;

/// Fetches [url] through the listener on [port]; with [limit], reads the body and counts it.
Future<int> _get(int port, String url, {int limit = 0}) async {
  final client = _client(port);
  try {
    final request = await client.getUrl(Uri.parse(url)).timeout(const Duration(seconds: 6));
    request.headers.set(HttpHeaders.acceptEncodingHeader, 'identity');
    request.headers.set(HttpHeaders.acceptLanguageHeader, 'en');
    final response = await request.close().timeout(const Duration(seconds: 8));
    var total = 0;
    if (limit > 0) {
      final watch = Stopwatch()..start();
      await for (final chunk in response.timeout(const Duration(seconds: 6))) {
        total += chunk.length;
        if (total >= limit || watch.elapsed >= _pageTime) break;
      }
    }
    return total;
  } finally {
    client.close(force: true);
  }
}

/// Waits for the tunnel to carry a request; then returns the time of one in ms.
Future<int> _firstReply(int port, bool Function() cancelled) async {
  final total = Stopwatch()..start();
  while (true) {
    if (cancelled()) throw Cancelled();
    try {
      await _get(port, _pingUrl);
      break;
    } catch (_) {
      if (total.elapsed > _connectTime) rethrow;
      await Future<void>.delayed(const Duration(milliseconds: 500));
    }
  }
  final watch = Stopwatch()..start();
  await _get(port, _pingUrl);
  return watch.elapsedMilliseconds < 1 ? 1 : watch.elapsedMilliseconds;
}

Future<double> _pageSpeed(int port) async {
  final watch = Stopwatch()..start();
  final size = await _get(port, _pageUrl, limit: _pageBytes);
  if (size < 2000) throw const HttpException('YouTube sent almost nothing');
  final seconds = watch.elapsedMicroseconds / 1e6;
  return size / (seconds < 0.05 ? 0.05 : seconds);
}

Future<List<int>> _freePorts(int n) async {
  final sockets = [
    for (var i = 0; i < n; i++) await ServerSocket.bind(InternetAddress.loopbackIPv4, 0)
  ];
  final ports = [for (final s in sockets) s.port];
  for (final s in sockets) {
    await s.close();
  }
  return ports;
}

String _why(Object e) {
  final text = '$e';
  return text.length > 160 ? text.substring(0, 160) : text;
}

/// Asks every server at once whether IKEv2 gets there: milliseconds, null or what is wrong.
Future<List<Object?>> ikeAnswers(Provider provider, List<(String, DataCenter)> chosen) =>
    Future.wait(chosen.map((server) async {
      try {
        final host = await provider.ikeHost(server.$2);
        // Android's own VPN asks the system's DNS, which a filter may answer falsely
        try {
          final system = await InternetAddress.lookup(host, type: InternetAddressType.IPv4)
              .timeout(const Duration(seconds: 4));
          if (!usableIp(system.first.address)) {
            return 'this network\'s DNS gives a false address for the server '
                '(try Private DNS in Android settings)';
          }
        } catch (_) {
          // the probe below decides
        }
        final ip = await lookup(host);
        return ip == null ? null : await ikeProbe(ip);
      } catch (e) {
        return _why(e);
      }
    }));

/// One protocol on all of [chosen], in one engine; [ports] overrides the usual port per server.
Future<Result> _round({
  required String protocol,
  required Provider provider,
  required List<(String, DataCenter)> chosen,
  required Future<void> Function(Map<String, Object> config) start,
  required Future<void> Function() stop,
  required void Function(String text) tick,
  required bool Function() cancelled,
  Future<void> Function(IkeLogin login)? startIke,
  List<int>? ports,
  List<Object?> answers = const [], // IKEv2: what each server said to ikeAnswers
  bool again = false,
}) async {
  final label = protocolLabels[protocol]!;
  final result = Result(protocol, [for (final (name, _) in chosen) Sample(name)]);
  final tunnels = <int, Tunnel>{};
  try {
    for (var i = 0; i < chosen.length; i++) {
      if (cancelled()) throw Cancelled();
      try {
        tunnels[i] = await provider.tunnel(protocol, chosen[i].$2, 0, ports?[i] ?? 0);
      } catch (e) {
        result.samples[i].error = _why(e);
      }
    }
    if (tunnels.isEmpty) return result;
    if (protocol == 'ikev2') {
      // Android's own VPN carries the whole phone: one server at a time, asked directly
      // only the servers that answered; if none did, one anyway, in case only the question was lost
      final heard = [
        for (final i in tunnels.keys)
          if (answers[i] is int) i
      ]..sort((a, b) => (answers[a] as int).compareTo(answers[b] as int));
      final order = heard.isNotEmpty
          ? heard
          : again
              ? <int>[]
              : tunnels.keys.where((i) => answers[i] is! String).take(1).toList();
      for (final i in tunnels.keys) {
        if (order.contains(i)) continue;
        final said = answers[i];
        result.samples[i].error = said is String ? said : 'no IKEv2 answer, not dialled';
      }
      result.notes.add('IKEv2 answered on ${heard.length} of ${chosen.length} servers');
      var failed = 0;
      for (final i in order) {
        if (cancelled()) throw Cancelled();
        final sample = result.samples[i], tunnel = tunnels[i]!;
        if (failed >= 2 && result.working == 0) {
          sample.error = 'skipped: IKEv2 failed on two servers';
          continue;
        }
        tick('$label · ${sample.server}');
        try {
          await startIke!(tunnel.ike!);
          final ping = await _firstReply(0, cancelled);
          sample
            ..speed = await _pageSpeed(0)
            ..ping = ping;
        } on Cancelled {
          rethrow;
        } catch (e) {
          sample.error = _why(e);
          failed++;
        } finally {
          await stop();
        }
      }
      return result;
    }
    final indexes = tunnels.keys.toList();
    final listen = Map.fromIterables(indexes, await _freePorts(indexes.length));
    try {
      await start(buildTestConfig([for (final i in indexes) (tunnels[i]!, listen[i]!)]));
      // connect to all servers at once, then time the downloads one at a time
      final pings = await Future.wait([
        for (final i in indexes)
          _firstReply(listen[i]!, cancelled).then<int?>((v) => v).catchError((Object e) {
            result.samples[i].error = 'did not connect: ${_why(e)}';
            return null;
          })
      ]);
      for (var k = 0; k < indexes.length; k++) {
        if (cancelled()) throw Cancelled();
        final i = indexes[k];
        if (pings[k] == null) continue;
        tick('$label · ${result.samples[i].server}');
        try {
          result.samples[i]
            ..speed = await _pageSpeed(listen[i]!)
            ..ping = pings[k];
        } catch (e) {
          result.samples[i].error = 'download failed: ${_why(e)}';
        }
      }
    } catch (e) {
      if (e is Cancelled) rethrow;
      for (final i in indexes) {
        if (result.samples[i].error.isEmpty) result.samples[i].error = _why(e);
      }
    } finally {
      await stop();
    }
    return result;
  } finally {
    for (final t in tunnels.values) {
      t.close();
    }
  }
}

/// [start] and [stop] run the engine with a given configuration. [progress] gets (0..1, text).
/// [servers] best first: the first four are tested; if nothing gets through, the next four.
Future<List<Result>> runTest({
  required Provider provider,
  required List<(String, DataCenter)> servers,
  required Future<void> Function(Map<String, Object> config) start,
  required Future<void> Function() stop,
  required void Function(double done, String text) progress,
  required bool Function() cancelled,
  Future<void> Function(IkeLogin login)? startIke, // null: this phone has no IKEv2
}) async {
  final wanted = [for (final p in protocols) if (p != 'ikev2' || startIke != null) p];
  final results = <Result>[];
  for (var from = 0; from < servers.length; from += testServers) {
    final chosen = servers.skip(from).take(testServers).toList();
    // asked while the other protocols are being tested
    final answers = startIke == null ? null : ikeAnswers(provider, chosen);
    for (var n = 0; n < wanted.length; n++) {
      final protocol = wanted[n], label = protocolLabels[protocol]!;
      void tick(String text) =>
          progress(n / wanted.length, from == 0 ? text : 'Other locations · $text');
      var said = const <Object?>[];
      Future<Result> round([List<int>? ports]) => _round(
          protocol: protocol,
          provider: provider,
          chosen: chosen,
          start: start,
          stop: stop,
          tick: tick,
          cancelled: cancelled,
          startIke: startIke,
          answers: said,
          again: from > 0,
          ports: ports);

      tick('$label: connecting');
      if (protocol == 'ikev2') said = await answers!;
      var result = await round();
      // the usual port carried nothing: a different one per server, then the winner on all
      final ports = result.working == 0
          ? (await provider.alternatives(protocol)).take(chosen.length).toList()
          : const <int>[];
      if (ports.isNotEmpty) {
        final spread = [for (var i = 0; i < chosen.length; i++) ports[i % ports.length]];
        tick('$label: trying other ports');
        final scout = await round(spread);
        var port = 0;
        var fastest = 0.0;
        for (var i = 0; i < chosen.length; i++) {
          if (scout.samples[i].speed > fastest) (fastest, port) = (scout.samples[i].speed, spread[i]);
        }
        if (port == 0) {
          result.notes.add('also tried ports ${ports.join(', ')}: nothing got through');
        } else {
          result = await round(List.filled(chosen.length, port))..port = port;
        }
      }
      results.add(result);
    }
    if (results.any((r) => r.working > 0) || from > 0) break; // at most two groups
  }
  if (cancelled()) throw Cancelled();
  progress(1, 'Done');
  return results;
}
