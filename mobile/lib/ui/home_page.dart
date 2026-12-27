import 'dart:math' as math;
import 'dart:ui' show FontFeature;

import 'package:flutter/material.dart';

import '../controller.dart';
import '../core/quota.dart';
import 'theme.dart';

String _speed(num bps) {
  if (bps < 1024) return '${bps.toStringAsFixed(0)} B/s';
  if (bps < mb) return '${(bps / 1024).toStringAsFixed(0)} KB/s';
  return '${(bps / mb).toStringAsFixed(1)} MB/s';
}

String _two(int n) => n.toString().padLeft(2, '0');

class HomePage extends StatelessWidget {
  const HomePage(
      {super.key, required this.app, required this.onServers, required this.onAccounts});
  final AppController app;
  final VoidCallback onServers, onAccounts;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final muted = theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant);
    final title = switch (app.link) {
      Link.idle => 'Not connected',
      Link.connecting => 'Connecting',
      Link.connected => 'Connected',
      Link.error => 'Couldn’t connect',
    };
    return SafeArea(
      bottom: false,
      child: ListView(padding: const EdgeInsets.fromLTRB(24, 16, 24, 16), children: [
        _header(context),
        if (app.update != null)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: UpdatePanel(app: app),
          ),
        const SizedBox(height: 40),
        Center(
            child: _PowerButton(state: app.link, onTap: app.switching ? null : app.toggle)),
        const SizedBox(height: 24),
        Text(title,
            textAlign: TextAlign.center,
            style: theme.textTheme.titleLarge
                ?.copyWith(fontWeight: FontWeight.w600, color: app.link == Link.error ? bad : null)),
        const SizedBox(height: 4),
        if (app.link == Link.connected && app.since != null) _Uptime(since: app.since!),
        if (app.info.isNotEmpty)
          Text(app.info,
              textAlign: TextAlign.center,
              maxLines: 4,
              overflow: TextOverflow.ellipsis,
              style: muted),
        if (app.wantsSwitch)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Center(
              child: OutlinedButton(
                  onPressed: app.toggle, child: const Text('Switch to selected server')),
            ),
          ),
        const SizedBox(height: 36),
        const Divider(),
        _location(context, muted),
        const Divider(),
        _data(context, muted),
        const Divider(),
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 14),
          child: Row(children: [
            Expanded(child: _speedCell('Download', _speed(app.downSpeed), muted)),
            Expanded(child: _speedCell('Upload', _speed(app.upSpeed), muted)),
          ]),
        ),
        const Divider(),
      ]),
    );
  }

  Widget _header(BuildContext context) => Row(children: [
        const Logo(size: 32),
        const SizedBox(width: 10),
        const Text('WindBro', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
        const Spacer(),
        TextButton(
          onPressed: onAccounts,
          child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 140),
              child: Text(app.session!.username, overflow: TextOverflow.ellipsis)),
        ),
      ]);

  Widget _location(BuildContext context, TextStyle? muted) {
    final selected = app.selected;
    return InkWell(
      onTap: onServers,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14),
        child: Row(children: [
          Text(flag(app.codes[selected?.country]), style: const TextStyle(fontSize: 26)),
          const SizedBox(width: 14),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(selected?.country ?? 'Choose a server',
                  style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
              if (selected != null) Text(selected.dc.displayName, style: muted),
            ]),
          ),
          if (selected != null && app.pings[selected.dc.id] != null)
            Text('${app.pings[selected.dc.id]} ms', style: muted),
          const SizedBox(width: 4),
          Icon(Icons.chevron_right_rounded, color: muted?.color),
        ]),
      ),
    );
  }

  Widget _data(BuildContext context, TextStyle? muted) {
    final s = app.session!;
    final left = app.left;
    final at = app.checkedAt;
    final low = left != null && left <= app.threshold;
    final share = s.unlimited || s.trafficMax <= 0 ? 1.0 : (left ?? 0) / s.trafficMax;
    final value = s.unlimited
        ? 'Unlimited'
        : '${fmtBytes(left ?? 0)} of ${fmtBytes(s.trafficMax)}';
    return InkWell(
      onTap: app.checkData,
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Expanded(child: Text('Data left', style: muted)),
            Text(value,
                style: TextStyle(fontWeight: FontWeight.w600, color: low ? bad : null)),
          ]),
          const SizedBox(height: 10),
          LinearProgressIndicator(
              minHeight: 3, value: share.clamp(0.0, 1.0).toDouble(), color: low ? bad : accent),
          if (at != null || app.offline)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Text(
                  app.offline
                      ? 'Offline, showing saved data'
                      : 'Updated ${_two(at!.hour)}:${_two(at.minute)}. Tap to refresh.',
                  style: muted),
            ),
        ]),
      ),
    );
  }

  Widget _speedCell(String label, String value, TextStyle? muted) =>
      Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, style: muted),
        const SizedBox(height: 2),
        Text(value,
            style: const TextStyle(
                fontSize: 16,
                fontWeight: FontWeight.w600,
                fontFeatures: [FontFeature.tabularFigures()])),
      ]);
}

class UpdatePanel extends StatelessWidget {
  const UpdatePanel({super.key, required this.app});
  final AppController app;

  @override
  Widget build(BuildContext context) {
    final progress = app.downloading;
    return Panel(
      highlight: true,
      padding: 12,
      child: Row(children: [
        Expanded(
            child: Text(progress == null
                ? 'Version ${app.update!.version} is available'
                : 'Downloading ${(progress * 100).round()}%')),
        FilledButton(
            onPressed: progress == null ? app.installUpdate : null, child: const Text('Update')),
      ]),
    );
  }
}

class _Uptime extends StatelessWidget {
  const _Uptime({required this.since});
  final DateTime since;

  @override
  Widget build(BuildContext context) => StreamBuilder<int>(
        stream: Stream<int>.periodic(const Duration(seconds: 1), (i) => i),
        builder: (context, _) {
          final d = DateTime.now().difference(since);
          return Text(
              '${_two(d.inHours)}:${_two(d.inMinutes % 60)}:${_two(d.inSeconds % 60)}',
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 15, fontFeatures: [FontFeature.tabularFigures()]));
        },
      );
}

/// A plain round button inside a thin ring. Like the logo, a single green dot sits on the line:
/// it travels while connecting and rests once connected.
class _PowerButton extends StatefulWidget {
  const _PowerButton({required this.state, required this.onTap});
  final Link state;
  final VoidCallback? onTap;
  @override
  State<_PowerButton> createState() => _PowerButtonState();
}

class _PowerButtonState extends State<_PowerButton> with SingleTickerProviderStateMixin {
  late final AnimationController _anim =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1600));

  @override
  void initState() {
    super.initState();
    if (widget.state == Link.connecting) _anim.repeat();
  }

  @override
  void didUpdateWidget(_PowerButton old) {
    super.didUpdateWidget(old);
    if (widget.state == Link.connecting) {
      if (!_anim.isAnimating) _anim.repeat();
    } else {
      _anim.reset();
    }
  }

  @override
  void dispose() {
    _anim.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final on = widget.state == Link.connected;
    final ring = switch (widget.state) {
      Link.connected => accent,
      Link.error => bad,
      _ => scheme.outlineVariant,
    };
    return Semantics(
      button: true,
      label: on || widget.state == Link.connecting ? 'Disconnect' : 'Connect',
      child: GestureDetector(
        onTap: widget.onTap,
        child: AnimatedBuilder(
          animation: _anim,
          builder: (context, child) => CustomPaint(
            painter: _Ring(_anim.value, ring,
                widget.state == Link.connecting || on ? accent : scheme.onSurfaceVariant),
            child: child,
          ),
          child: SizedBox(
            width: 196,
            height: 196,
            child: Center(
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 250),
                width: 148,
                height: 148,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: on ? scheme.primary : scheme.surfaceContainer,
                  border: Border.all(color: on ? scheme.primary : scheme.outlineVariant),
                ),
                child: Icon(Icons.power_settings_new_rounded,
                    size: 52, color: on ? scheme.onPrimary : scheme.onSurface),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _Ring extends CustomPainter {
  _Ring(this.t, this.ring, this.dot);
  final double t;
  final Color ring, dot;

  @override
  void paint(Canvas canvas, Size size) {
    final center = size.center(Offset.zero);
    final radius = size.width / 2 - 8;
    canvas.drawCircle(
        center,
        radius,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 1.5
          ..color = ring);
    final angle = math.pi / 4 + t * 2 * math.pi;
    canvas.drawCircle(
        center + Offset(math.cos(angle), math.sin(angle)) * radius, 6, Paint()..color = dot);
  }

  @override
  bool shouldRepaint(_Ring old) => old.t != t || old.ring != ring || old.dot != dot;
}
