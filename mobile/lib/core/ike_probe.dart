/// Does an IKEv2 server answer on this network? The Dart side of probe() in ikev2.py.
/// Asking takes a couple of seconds and saves a long, silent wait for a connection that can't come.
library;

import 'dart:async';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

final _random = Random.secure();

List<int> _bytes(int n) => [for (var i = 0; i < n; i++) _random.nextInt(256)];
List<int> _two(int v) => [v >> 8, v & 0xff];

/// The first IKEv2 message (IKE_SA_INIT). Any server that hears it answers, if only to refuse.
Uint8List ikeHello(List<int> spi) {
  List<int> payload(int next, List<int> body) => [next, 0, ..._two(4 + body.length), ...body];
  // AES-GCM-256, SHA-256 / SHA-512, and the usual key exchange groups: (kind, number, bits)
  const wanted = [(1, 20, 256), (2, 5, 0), (2, 7, 0), (4, 31, 0), (4, 19, 0), (4, 20, 0), (4, 14, 0)];
  final transforms = <int>[];
  for (var i = 0; i < wanted.length; i++) {
    final (kind, number, bits) = wanted[i];
    final attribute = bits == 0 ? <int>[] : [0x80, 0x0e, ..._two(bits)];
    transforms.addAll(
        [i == wanted.length - 1 ? 0 : 3, 0, ..._two(8 + attribute.length), kind, 0, ..._two(number), ...attribute]);
  }
  final proposal = [0, 0, ..._two(8 + transforms.length), 1, 1, 0, wanted.length, ...transforms];
  final body = [
    ...payload(34, proposal), // security association, then
    ...payload(40, [0, 31, 0, 0, ..._bytes(32)]), // key exchange, then
    ...payload(0, _bytes(32)), // nonce
  ];
  final length = 28 + body.length;
  return Uint8List.fromList(
      [...spi, 0, 0, 0, 0, 0, 0, 0, 0, 33, 0x20, 34, 0x08, 0, 0, 0, 0, 0, 0, ..._two(length), ...body]);
}

/// Milliseconds until [ip] answers IKEv2, or null.
Future<int?> ikeProbe(String ip,
    {Duration timeout = const Duration(milliseconds: 2500), List<int> ports = const [500, 4500]}) async {
  final spi = _bytes(8);
  final hello = ikeHello(spi);
  final result = Completer<int?>();
  final watch = Stopwatch()..start();
  final sockets = <RawDatagramSocket>[];
  final timers = <Timer>[];
  try {
    final address = InternetAddress(ip);
    for (final port in ports) {
      final socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
      sockets.add(socket);
      final marker = port == 4500 ? 4 : 0; // IKE carries four zero bytes in front on 4500
      void send() {
        try {
          socket.send([...List.filled(marker, 0), ...hello], address, port);
        } catch (_) {
          // no route: the timeout answers
        }
      }

      socket.listen((event) {
        if (event != RawSocketEvent.read) return;
        final data = socket.receive()?.data;
        if (data == null || data.length < marker + 28) return;
        for (var i = 0; i < 8; i++) {
          if (data[marker + i] != spi[i]) return;
        }
        if (data[marker + 19] & 0x20 != 0 && !result.isCompleted) {
          result.complete(max(1, watch.elapsedMilliseconds));
        }
      }, onError: (_) {});
      send();
      timers.add(Timer(const Duration(seconds: 1), send)); // once more, in case the first was lost
    }
    return await result.future.timeout(timeout, onTimeout: () => null);
  } catch (_) {
    return null;
  } finally {
    for (final t in timers) {
      t.cancel();
    }
    for (final s in sockets) {
      s.close();
    }
  }
}
