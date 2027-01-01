/// Settings > Apps and the VPN: which apps use the tunnel (split tunnelling).
library;

import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../controller.dart';

class SplitPage extends StatefulWidget {
  const SplitPage({super.key, required this.app});
  final AppController app;
  @override
  State<SplitPage> createState() => _SplitPageState();
}

class _SplitPageState extends State<SplitPage> {
  late String _mode = widget.app.store.splitMode;
  late final Set<String> _chosen = {...widget.app.store.splitApps};
  late final Future<List<({String package, String name})>> _apps = widget.app.installedApps();
  final _icons = <String, Future<Uint8List?>>{};
  Set<String> _first = {}; // the ones chosen when the page opened are listed on top
  String _query = '';

  @override
  void initState() {
    super.initState();
    _first = {..._chosen};
  }

  Widget _icon(String package) => FutureBuilder<Uint8List?>(
        future: _icons[package] ??= widget.app.appIcon(package),
        builder: (context, snapshot) => SizedBox.square(
            dimension: 36,
            child: snapshot.data == null
                ? const Icon(Icons.android_rounded)
                : Image.memory(snapshot.data!, gaplessPlayback: true)),
      );

  Future<void> _save() async {
    await widget.app.setSplit(_mode, _chosen.toList()..sort());
    if (mounted) Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(
          title: const Text('Apps and the VPN'),
          actions: [TextButton(onPressed: _save, child: const Text('Save'))]),
      body: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
          child: SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'off', label: Text('All apps')),
              ButtonSegment(value: 'exclude', label: Text('Skip VPN')),
              ButtonSegment(value: 'include', label: Text('Only these')),
            ],
            selected: {_mode},
            onSelectionChanged: (v) => setState(() => _mode = v.first),
          ),
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16),
          child: Text(
              switch (_mode) {
                'exclude' => 'The ticked apps connect directly; everything else uses the VPN.',
                'include' => 'Only the ticked apps use the VPN; everything else connects directly.',
                _ => 'Every app uses the VPN.',
              },
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall),
        ),
        if (_mode != 'off') ...[
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
            child: TextField(
              decoration: const InputDecoration(
                  hintText: 'Search apps', prefixIcon: Icon(Icons.search_rounded), isDense: true),
              onChanged: (v) => setState(() => _query = v.trim().toLowerCase()),
            ),
          ),
          Expanded(
            child: FutureBuilder<List<({String package, String name})>>(
              future: _apps,
              builder: (context, snapshot) {
                if (snapshot.hasError) {
                  return Center(child: Text('Could not list the apps: ${snapshot.error}'));
                }
                final all = snapshot.data;
                if (all == null) return const Center(child: CircularProgressIndicator());
                final shown = [
                  for (final a in all)
                    if (_query.isEmpty || a.name.toLowerCase().contains(_query)) a
                ]..sort((a, b) {
                    final top = (_first.contains(a.package) ? 0 : 1) - (_first.contains(b.package) ? 0 : 1);
                    return top != 0 ? top : a.name.toLowerCase().compareTo(b.name.toLowerCase());
                  });
                return ListView.builder(
                  itemCount: shown.length,
                  itemBuilder: (context, i) {
                    final a = shown[i];
                    return CheckboxListTile(
                      secondary: _icon(a.package),
                      title: Text(a.name),
                      value: _chosen.contains(a.package),
                      onChanged: (v) => setState(() =>
                          v == true ? _chosen.add(a.package) : _chosen.remove(a.package)),
                    );
                  },
                );
              },
            ),
          ),
        ],
      ]),
    );
  }
}
