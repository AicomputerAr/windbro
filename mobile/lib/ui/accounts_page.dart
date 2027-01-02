import 'package:flutter/material.dart';

import '../controller.dart';
import '../core/accounts.dart';
import '../core/quota.dart';
import 'sign_in.dart';
import 'theme.dart';

class AccountsPage extends StatelessWidget {
  const AccountsPage({super.key, required this.app, this.onUse});
  final AppController app;

  /// Set when this page is a tab; without it the page was pushed and closes itself.
  final VoidCallback? onUse;

  void _say(BuildContext context, String text) {
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
    }
  }

  /// A form with one text field per entry of [fields]: (label, start value, secret).
  Future<List<String>?> _form(
      BuildContext context, String title, List<(String, String, bool)> fields) {
    final controllers = [for (final f in fields) TextEditingController(text: f.$2)];
    return showDialog<List<String>>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: Text(title),
        content: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            for (var i = 0; i < fields.length; i++)
              TextField(
                controller: controllers[i],
                obscureText: fields[i].$3,
                autocorrect: false,
                decoration: InputDecoration(labelText: fields[i].$1),
              ),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialog), child: const Text('Cancel')),
          FilledButton(
              onPressed: () => Navigator.pop(dialog, [for (final c in controllers) c.text]),
              child: const Text('OK')),
        ],
      ),
    );
  }

  Future<void> _add(BuildContext context) async {
    app.warmUp();
    final v = await _form(context, 'Add account', [
      ('Username', '', false),
      ('Password', '', true),
      ('2FA code (if enabled)', '', false),
      ('Email (optional)', '', false),
    ]);
    if (v == null || v[0].trim().isEmpty || v[1].isEmpty || !context.mounted) return;
    try {
      final done = await signIn(context, app, v[0].trim(), v[1], code: v[2].trim());
      if (!done) return;
      final added = app.store.byUser(v[0].trim());
      if (added != null) added.email = v[3].trim();
      await app.saveAccounts();
      if (context.mounted) _say(context, '${v[0].trim()} is saved and stays signed in.');
    } catch (e) {
      if (context.mounted) _say(context, '$e');
    }
  }

  Future<void> _signIn(BuildContext context, Account a) async {
    app.warmUp();
    final v = await _form(context, 'Sign in', [
      ('Username', a.user, false),
      ('Password', a.password, true),
      ('2FA code (if enabled)', '', false),
    ]);
    if (v == null || v[0].trim().isEmpty || v[1].isEmpty || !context.mounted) return;
    try {
      final done = await signIn(context, app, v[0].trim(), v[1], code: v[2].trim(), into: a);
      if (done && context.mounted) _say(context, '${a.user} is ready.');
    } catch (e) {
      if (context.mounted) _say(context, '$e');
    }
  }

  Future<void> _use(BuildContext context, Account a) async {
    // progress shows on the main screen
    final go = onUse;
    if (go != null) {
      go();
    } else {
      Navigator.of(context).popUntil((r) => r.isFirst);
    }
    await app.switchAccount(a);
  }

  Future<void> _import(BuildContext context) async {
    final v = await _form(context, 'Paste arm_data.json', [('JSON', '', false)]);
    if (v == null) return;
    try {
      final added = app.store.importArm(v[0]);
      await app.saveAccounts();
      if (context.mounted) _say(context, 'Imported $added account(s). Sign in on each once.');
    } catch (e) {
      if (context.mounted) _say(context, 'Import failed: not a valid arm_data.json');
    }
  }

  String _data(Account a) {
    if (!a.signedIn) return 'Not signed in';
    if (a.maximum != null && a.maximum! < 0) return 'Unlimited data';
    final left = remaining(a.used, a.maximum);
    return left == null ? 'Signed in' : '${fmtBytes(left)} left';
  }

  Widget _card(BuildContext context, Account a) {
    final active = a.id == app.current?.id;
    final maximum = a.maximum;
    final left = remaining(a.used, maximum);
    final low = left != null && left <= app.threshold;
    final theme = Theme.of(context);
    return Panel(
      highlight: active,
      child: Column(children: [
        Row(children: [
          CircleAvatar(
            backgroundColor: theme.colorScheme.primary.withValues(alpha: 0.18),
            child: Text(a.user.isEmpty ? '?' : a.user.substring(0, 1).toUpperCase()),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(a.user, style: const TextStyle(fontWeight: FontWeight.w700)),
              Text(active ? 'In use  •  ${_data(a)}' : _data(a),
                  style: theme.textTheme.bodySmall?.copyWith(color: low ? bad : null)),
            ]),
          ),
          IconButton(
              tooltip: 'Remove',
              icon: const Icon(Icons.delete_outline_rounded),
              onPressed: active ? null : () => _confirmRemove(context, a)),
        ]),
        if (a.signedIn && left != null && maximum != null && maximum > 0)
          Padding(
            padding: const EdgeInsets.only(top: 10),
            child: ClipRRect(
              borderRadius: BorderRadius.circular(6),
              child: LinearProgressIndicator(
                  minHeight: 6,
                  value: (left / maximum).clamp(0.0, 1.0).toDouble(),
                  color: low ? bad : good),
            ),
          ),
        if (!active)
          Padding(
            padding: const EdgeInsets.only(top: 12),
            child: Row(children: [
              Expanded(
                  child: FilledButton(
                      onPressed: app.switching ? null : () => _use(context, a),
                      child: const Text('Use'))),
              const SizedBox(width: 10),
              Expanded(
                  child: OutlinedButton(
                      onPressed: () => _signIn(context, a), child: const Text('Sign in'))),
            ]),
          ),
      ]),
    );
  }

  void _confirmRemove(BuildContext context, Account a) {
    showDialog<void>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: Text('Remove ${a.user}?'),
        content: const Text('Its saved login is deleted from this phone.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialog), child: const Text('Cancel')),
          FilledButton(
              onPressed: () {
                Navigator.pop(dialog);
                app.removeAccount(a);
              },
              child: const Text('Remove')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: app,
        builder: (context, _) => Scaffold(
          appBar: AppBar(title: const Text('Accounts'), actions: [
            IconButton(
                tooltip: 'Check data of all accounts',
                icon: const Icon(Icons.refresh_rounded),
                onPressed: app.checkAll),
            IconButton(
                tooltip: 'Import from ARM',
                icon: const Icon(Icons.upload_file_rounded),
                onPressed: () => _import(context)),
          ]),
          floatingActionButton: FloatingActionButton.extended(
              heroTag: 'add-account',
              onPressed: () => _add(context),
              icon: const Icon(Icons.person_add_alt_1_rounded),
              label: const Text('Add account')),
          body: ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 96), children: [
            if (app.store.accounts.isEmpty)
              const Padding(
                  padding: EdgeInsets.all(32),
                  child: Text('No accounts yet.', textAlign: TextAlign.center)),
            for (final a in app.store.accounts) _card(context, a),
          ]),
        ),
      );
}
