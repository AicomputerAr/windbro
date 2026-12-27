/// Colours, theme and the few widgets every screen shares.
library;

import 'package:flutter/material.dart';

// One accent, taken from the logo; everything else is neutral.
const accent = Color(0xFF12B580);
const good = accent;
const warn = Color(0xFFD9A441);
const bad = Color(0xFFE5645F);

ThemeData appTheme(Brightness b) {
  final dark = b == Brightness.dark;
  final ink = dark ? const Color(0xFFF2F2F0) : const Color(0xFF141518);
  final paper = dark ? const Color(0xFF0A0B0E) : const Color(0xFFF7F7F5);
  final raised = dark ? const Color(0xFF121317) : Colors.white;
  final line = dark ? const Color(0xFF23252B) : const Color(0xFFE4E4E0);
  final muted = dark ? const Color(0xFF8B8E96) : const Color(0xFF6B6E75);
  final scheme = ColorScheme.fromSeed(seedColor: accent, brightness: b).copyWith(
    primary: ink,
    onPrimary: paper,
    secondaryContainer: line,
    onSecondaryContainer: ink,
    surface: paper,
    onSurface: ink,
    onSurfaceVariant: muted,
    surfaceContainerLow: raised,
    surfaceContainer: raised,
    surfaceContainerHigh: raised,
    surfaceContainerHighest: line,
    outline: muted,
    outlineVariant: line,
  );
  final round = RoundedRectangleBorder(borderRadius: BorderRadius.circular(12));
  return ThemeData(
    colorScheme: scheme,
    scaffoldBackgroundColor: paper,
    dividerTheme: DividerThemeData(color: line, thickness: 1, space: 1),
    appBarTheme: AppBarTheme(
        backgroundColor: paper, surfaceTintColor: Colors.transparent, elevation: 0),
    navigationBarTheme: NavigationBarThemeData(
        backgroundColor: paper,
        surfaceTintColor: Colors.transparent,
        indicatorColor: Colors.transparent,
        height: 64),
    filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(minimumSize: const Size(64, 48), shape: round)),
    outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(minimumSize: const Size(64, 48), shape: round)),
    floatingActionButtonTheme:
        FloatingActionButtonThemeData(backgroundColor: ink, foregroundColor: paper, elevation: 0),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: raised,
      enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: line)),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    snackBarTheme: SnackBarThemeData(behavior: SnackBarBehavior.floating, shape: round),
  );
}

/// A flat bordered block used on the list screens.
class Panel extends StatelessWidget {
  const Panel({super.key, required this.child, this.onTap, this.highlight = false, this.padding = 16});
  final Widget child;
  final VoidCallback? onTap;
  final bool highlight;
  final double padding;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Material(
        color: scheme.surfaceContainer,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: highlight ? accent : scheme.outlineVariant),
        ),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
            onTap: onTap, child: Padding(padding: EdgeInsets.all(padding), child: child)),
      ),
    );
  }
}

/// Two letters to a flag emoji; a globe when the code is unknown.
String flag(String? code) {
  final c = (code ?? '').toUpperCase();
  if (!RegExp(r'^[A-Z]{2}$').hasMatch(c)) return '🌐';
  return String.fromCharCodes(c.codeUnits.map((u) => 0x1F1E6 + u - 65));
}

class PingBadge extends StatelessWidget {
  const PingBadge({super.key, required this.ms, required this.known});
  final int? ms;
  final bool known;

  @override
  Widget build(BuildContext context) {
    if (!known) return const SizedBox.shrink();
    final value = ms;
    final color = value == null ? bad : (value < 250 ? good : (value < 600 ? warn : bad));
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
          color: color.withValues(alpha: 0.15), borderRadius: BorderRadius.circular(20)),
      child: Text(value == null ? 'no reply' : '$value ms',
          style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w600)),
    );
  }
}

class Logo extends StatelessWidget {
  const Logo({super.key, this.size = 88});
  final double size;

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(size * 0.24),
        child: Image.asset('assets/logo.png',
            width: size, height: size, filterQuality: FilterQuality.medium),
      );
}

class Splash extends StatelessWidget {
  const Splash({super.key});

  @override
  Widget build(BuildContext context) => const Scaffold(
        body: Center(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Logo(),
            SizedBox(height: 32),
            SizedBox(width: 120, child: LinearProgressIndicator()),
          ]),
        ),
      );
}
