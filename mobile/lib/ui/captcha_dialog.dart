/// Windscribe's slider puzzle: the person drags the piece into the gap (never automated).
library;

import 'dart:convert';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../core/windscribe_api.dart';

/// The width the extension renders at, so the trail has the units Windscribe expects.
const _width = 221.0;

typedef CaptchaAnswer = ({int solution, List<int> xs, List<int> ys});

Future<CaptchaAnswer?> showCaptcha(BuildContext context, Captcha c) async {
  final background = base64.decode(c.background), piece = base64.decode(c.slider);
  final bg = await _size(background), pc = await _size(piece);
  if (!context.mounted) return null;
  return showDialog<CaptchaAnswer>(
    context: context,
    barrierDismissible: false,
    builder: (_) => _Puzzle(c.top, background, piece, bg, pc),
  );
}

Future<Size> _size(Uint8List bytes) async {
  final codec = await ui.instantiateImageCodec(bytes);
  final image = (await codec.getNextFrame()).image;
  return Size(image.width.toDouble(), image.height.toDouble());
}

class _Puzzle extends StatefulWidget {
  const _Puzzle(this.top, this.background, this.piece, this.bg, this.pc);
  final int top;
  final Uint8List background, piece;
  final Size bg, pc;
  @override
  State<_Puzzle> createState() => _PuzzleState();
}

class _PuzzleState extends State<_Puzzle> {
  double x = 0;
  double? grab;
  List<int> xs = [], ys = [];

  @override
  Widget build(BuildContext context) {
    final scale = _width / widget.bg.width;
    final height = (widget.bg.height * scale).roundToDouble();
    final pw = (widget.pc.width * scale).roundToDouble();
    final ph = (widget.pc.height * scale).roundToDouble();
    final track = height + 10;
    final colors = Theme.of(context).colorScheme;
    return AlertDialog(
      title: const Text('Slide the piece into place', style: TextStyle(fontSize: 16)),
      content: SizedBox(
        width: _width,
        height: height + 44,
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onPanStart: (d) {
            grab = d.localPosition.dx - x;
            xs = [];
            ys = [];
          },
          onPanUpdate: (d) {
            if (grab == null) return;
            setState(() {
              x = (d.localPosition.dx - grab!).clamp(0.0, _width - pw);
              xs.add(x.round());
              ys.add(d.localPosition.dy.round());
              if (xs.length > 50) xs.removeAt(0);
              if (ys.length > 50) ys.removeAt(0);
            });
          },
          onPanEnd: (_) {
            if (grab == null) return;
            grab = null;
            Navigator.pop<CaptchaAnswer>(
                context, (solution: (x / scale).round(), xs: xs, ys: ys));
          },
          child: Stack(children: [
            Image.memory(widget.background, width: _width, height: height, fit: BoxFit.fill),
            Positioned(
              top: track,
              width: _width,
              height: 26,
              child: DecoratedBox(
                  decoration: BoxDecoration(
                      color: colors.surfaceContainerHighest,
                      borderRadius: BorderRadius.circular(13))),
            ),
            Positioned(
              left: x,
              top: (widget.top * scale).roundToDouble(),
              child: Image.memory(widget.piece, width: pw, height: ph, fit: BoxFit.fill),
            ),
            Positioned(
              left: x,
              top: track - 3,
              child: CircleAvatar(radius: 16, backgroundColor: colors.primary),
            ),
          ]),
        ),
      ),
      actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel'))],
    );
  }
}
