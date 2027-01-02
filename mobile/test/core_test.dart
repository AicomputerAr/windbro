import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:windbro_mobile/core/config_builder.dart';
import 'package:windbro_mobile/core/netfix.dart';
import 'package:windbro_mobile/core/quota.dart';
import 'package:windbro_mobile/core/updater.dart';
import 'package:windbro_mobile/core/windscribe_api.dart';

void main() {
  test('session and server list parsing', () {
    final s = parseSession({'session_auth_hash': 'h', 'traffic_used': '12', 'traffic_max': 100});
    expect((s.trafficUsed, s.trafficMax, s.unlimited), (12, 100, false));
    final list = parseServerList([
      {
        'name': 'Poland',
        'groups': [
          {
            'id': 20,
            'city': 'Warsaw',
            'hosts': [
              {'hostname': 'a.example', 'weight': 1},
              {'hostname': 'b.example', 'weight': 5},
            ],
          },
          {'id': 21, 'city': 'Empty', 'hosts': []},
        ],
      },
    ]);
    expect(list.single.datacenters.single.tunnelHostnames, ['b.example', 'a.example']);
  });

  test('config keeps this app outside the VPN and rejects UDP', () {
    final c = buildConfig([(hostname: 'h.example.com', address: '203.0.113.1')], 'u', 'p', 'com.x');
    final tun = (c['inbounds'] as List).first as Map;
    expect(tun['exclude_package'], ['com.x']);
    expect(tun['stack'], 'gvisor');
    final rules = (c['route'] as Map)['rules'] as List;
    expect(rules.last, {'network': 'udp', 'action': 'reject', 'no_drop': true});
  });

  test('false DNS answers and splitting', () {
    expect(usableIp('10.10.34.34'), false);
    expect(usableIp('1.1.1.1'), true);
    const host = 'de.example.com';
    final body = [1, 0, 0, 20, ...host.codeUnits, 9, 9];
    final hello = Uint8List.fromList([22, 3, 1, 0, body.length, ...body]);
    final parts = splitHello(hello, host, 'tcp');
    expect(parts.expand((p) => p).toList(), hello);
    final records = splitHello(hello, host, 'both');
    expect([...records[0].sublist(5), ...records[1].sublist(5)], body);
  });

  test('apps that skip or use the VPN', () {
    Map<Object?, Object?> tun(Split split) {
      final config = buildConfig(
          [(hostname: 'a.example', address: '203.0.113.1')], 'u', 'p', 'me', 'plain', null, split);
      return (config['inbounds'] as List).first as Map;
    }

    expect(tun(('off', ['x']))['exclude_package'], ['me']);
    expect(tun(('exclude', ['x', 'me']))['exclude_package'], ['me', 'x']);
    final only = tun(('include', ['x']));
    expect(only['include_package'], ['x']);
    expect(only.containsKey('exclude_package'), false);
    expect(tun(('include', []))['exclude_package'], ['me']);
  });

  test('update picking', () {
    expect(isNewer('v1.10.0', '1.9.3'), true);
    expect(isNewer('v1.0.0', '1.0.0'), false);
    final data = {
      'tag_name': 'v1.1.0',
      'assets': [
        {'name': 'WindBro-android-arm64-v8a.apk', 'browser_download_url': 'u'},
        {'name': 'SHA256SUMS.txt', 'browser_download_url': 's'},
      ],
    };
    expect(pickRelease(data, 'arm64-v8a', '1.0.0')?.url, 'u');
    expect(pickRelease(data, 'armeabi-v7a', '1.0.0'), null);
  });

  test('data left', () {
    expect(remaining(12, 10), 0);
    expect(remaining(4, 10), 6);
    expect(remaining(4, -1), null);
  });
}