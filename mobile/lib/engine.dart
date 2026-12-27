/// The only file that knows about the sing_box plugin.
library;

import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:sing_box/sing_box.dart';

import 'core/config_builder.dart';
import 'core/net.dart';
import 'core/windscribe_api.dart';

const _native = MethodChannel('windbro/native');

class Engine {
  final _box = SingBox.instance;
  String _package = '';

  Future<void> init() async {
    _package = await _native.invokeMethod<String>('packageName') ?? '';
    await _box.initialize(const SingBoxOptions(
        android: SingBoxAndroidOptions(notificationTitle: 'WindBro')));
    try {
      await _box.requestNotificationPermission();
    } catch (_) {
      // the VPN works without it
    }
  }

  Stream<bool> get connected => _box
      .watchConnectionStatus()
      .map((s) => s == SingBoxConnectionStatus.connected);

  /// The engine's own log, one line per entry.
  Stream<String> get logs => _box.watchLogs().expand<String>(
      (dynamic e) => e is Iterable ? [for (final x in e) _line(x)] : [_line(e)]);

  static String _line(dynamic entry) {
    // the plugin doesn't document the entry's fields beyond `level`
    try {
      return '${entry.level}  ${entry.message}';
    } catch (_) {
      return '$entry';
    }
  }

  /// (download B/s, upload B/s, total bytes this connection)
  Stream<(num, num, num)> get traffic => _box.watchConnectionStats().map((s) {
        // the plugin's docs name these fields but not their types
        num n(Object? v) => v is num ? v : 0;
        return (n(s.downloadSpeed), n(s.uploadSpeed), n(s.downloadTotal));
      });

  Future<void> start(List<String> hostnames, ProxyCreds creds, String mode) async {
    final hosts = await resolveHosts(hostnames);
    final config = buildConfig(hosts, creds.username, creds.password, _package, mode);
    await _box.connect(jsonEncode(config), applyRules: false);
  }

  Future<void> stop() => _box.disconnect();

  Future<String> abi() async => await _native.invokeMethod<String>('abi') ?? '';
  Future<String> cacheDir() async => await _native.invokeMethod<String>('cacheDir') ?? '';
  Future<void> install(String path) => _native.invokeMethod('install', {'path': path});

  Future<void> notify(String title, String text) async {
    try {
      await _native.invokeMethod('notify', {'title': title, 'text': text});
    } catch (_) {
      // the app also shows it on screen
    }
  }
}
