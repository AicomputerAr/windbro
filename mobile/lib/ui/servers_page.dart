import 'package:flutter/material.dart';

import '../controller.dart';
import 'theme.dart';

class ServersPage extends StatefulWidget {
  const ServersPage({super.key, required this.app, required this.onPicked});
  final AppController app;
  final VoidCallback onPicked;
  @override
  State<ServersPage> createState() => _ServersPageState();
}

class _ServersPageState extends State<ServersPage> {
  String _query = '';

  AppController get app => widget.app;

  void _pick(Server server) {
    app.select(server);
    FocusScope.of(context).unfocus();
    widget.onPicked();
  }

  int _best(String country) {
    var best = 1 << 30;
    for (final d in app.usable[country] ?? const []) {
      final ms = app.pings[d.id];
      if (ms != null && ms < best) best = ms;
    }
    return best;
  }

  @override
  Widget build(BuildContext context) {
    final q = _query.trim().toLowerCase();
    final countries = [
      for (final e in app.usable.entries)
        if (q.isEmpty ||
            e.key.toLowerCase().contains(q) ||
            e.value.any((d) => d.displayName.toLowerCase().contains(q)))
          e.key
    ]..sort((a, b) => _best(a).compareTo(_best(b)));
    final fastest = app.fastest;
    return Scaffold(
      appBar: AppBar(title: const Text('Servers'), actions: [
        IconButton(
            tooltip: 'Measure ping again',
            icon: const Icon(Icons.speed_rounded),
            onPressed: app.scanning ? null : app.scan),
      ]),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 4, 16, 16), children: [
        TextField(
          onChanged: (v) => setState(() => _query = v),
          decoration: const InputDecoration(
              prefixIcon: Icon(Icons.search_rounded), hintText: 'Country or city'),
        ),
        const SizedBox(height: 12),
        if (app.scanning)
          const Padding(
              padding: EdgeInsets.only(bottom: 12), child: LinearProgressIndicator()),
        if (q.isEmpty && fastest != null)
          Panel(
            highlight: true,
            onTap: () => _pick(fastest),
            child: Row(children: [
              const Icon(Icons.bolt_rounded, color: warn, size: 30),
              const SizedBox(width: 12),
              Expanded(
                  child: Text('Fastest: ${fastest.country}, ${fastest.dc.displayName}',
                      style: const TextStyle(fontWeight: FontWeight.w700))),
              PingBadge(ms: app.pings[fastest.dc.id], known: true),
            ]),
          ),
        for (final country in countries) _country(country),
      ]),
    );
  }

  Widget _country(String country) {
    final dcs = [...app.usable[country]!]
      ..sort((a, b) => (app.pings[a.id] ?? 1 << 30).compareTo(app.pings[b.id] ?? 1 << 30));
    final active = app.selected?.country == country;
    final best = _best(country);
    return Panel(
      highlight: active,
      padding: 0,
      child: ExpansionTile(
        key: PageStorageKey<String>(country),
        shape: const Border(),
        collapsedShape: const Border(),
        leading: Text(flag(app.codes[country]), style: const TextStyle(fontSize: 28)),
        title: Text(country, style: const TextStyle(fontWeight: FontWeight.w600)),
        subtitle: Text(
            '${dcs.length} location${dcs.length == 1 ? '' : 's'}${best < (1 << 30) ? '  •  $best ms' : ''}'),
        children: [
          for (final d in dcs)
            ListTile(
              selected: d.id == app.selected?.dc.id,
              title: Text(d.displayName),
              trailing: PingBadge(ms: app.pings[d.id], known: app.pings.containsKey(d.id)),
              onTap: () => _pick((country: country, dc: d)),
            ),
        ],
      ),
    );
  }
}
