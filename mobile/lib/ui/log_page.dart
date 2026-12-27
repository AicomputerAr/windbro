import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../controller.dart';

class LogPage extends StatelessWidget {
  const LogPage({super.key, required this.app});
  final AppController app;

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Connection log'), actions: [
          IconButton(
              tooltip: 'Copy all',
              icon: const Icon(Icons.copy_rounded),
              onPressed: () async {
                await Clipboard.setData(ClipboardData(text: app.logs.join('\n')));
                if (context.mounted) {
                  ScaffoldMessenger.of(context)
                      .showSnackBar(const SnackBar(content: Text('Log copied')));
                }
              }),
          IconButton(
              tooltip: 'Clear',
              icon: const Icon(Icons.delete_sweep_rounded),
              onPressed: app.clearLogs),
        ]),
        body: ValueListenableBuilder<int>(
          valueListenable: app.logTick,
          builder: (context, _, __) => app.logs.isEmpty
              ? const Center(child: Text('Nothing yet. Connect, then come back.'))
              : ListView.builder(
                  reverse: true, // newest at the bottom, and stays there
                  padding: const EdgeInsets.all(12),
                  itemCount: app.logs.length,
                  itemBuilder: (context, i) => Text(app.logs[app.logs.length - 1 - i],
                      style: const TextStyle(fontFamily: 'monospace', fontSize: 11)),
                ),
        ),
      );
}
