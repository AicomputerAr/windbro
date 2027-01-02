import 'package:flutter/material.dart';

import '../controller.dart';
import 'accounts_page.dart';
import 'sign_in.dart';
import 'theme.dart';

class LoginPage extends StatefulWidget {
  const LoginPage({super.key, required this.app});
  final AppController app;
  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _user = TextEditingController(),
      _password = TextEditingController(),
      _code = TextEditingController();
  bool _busy = false, _hidden = true;
  String _error = '';

  @override
  void initState() {
    super.initState();
    widget.app.warmUp();
  }

  @override
  void dispose() {
    _user.dispose();
    _password.dispose();
    _code.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final user = _user.text.trim();
    if (user.isEmpty || _password.text.isEmpty) {
      setState(() => _error = 'Enter your username and password.');
      return;
    }
    setState(() {
      _busy = true;
      _error = '';
    });
    try {
      await signIn(context, widget.app, user, _password.text, code: _code.text.trim());
    } catch (e) {
      if (mounted) setState(() => _error = '$e');
    }
    if (mounted) setState(() => _busy = false);
  }

  Widget _field(TextEditingController c, String label, IconData icon, {bool secret = false}) =>
      Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: TextField(
          controller: c,
          obscureText: secret && _hidden,
          autocorrect: false,
          enableSuggestions: !secret,
          decoration: InputDecoration(
            labelText: label,
            prefixIcon: Icon(icon),
            suffixIcon: secret
                ? IconButton(
                    icon: Icon(_hidden ? Icons.visibility_rounded : Icons.visibility_off_rounded),
                    onPressed: () => setState(() => _hidden = !_hidden))
                : null,
          ),
        ),
      );

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
          child: Center(
            child: ListView(shrinkWrap: true, padding: const EdgeInsets.all(24), children: [
              const Center(child: Logo()),
              const SizedBox(height: 16),
              Text('WindBro',
                  textAlign: TextAlign.center,
                  style: theme.textTheme.headlineLarge?.copyWith(fontWeight: FontWeight.w800)),
              Text('Sign in with your Windscribe account',
                  textAlign: TextAlign.center, style: theme.textTheme.bodyMedium),
              const SizedBox(height: 28),
              _field(_user, 'Username', Icons.person_rounded),
              _field(_password, 'Password', Icons.lock_rounded, secret: true),
              _field(_code, '2FA code (if enabled)', Icons.pin_rounded),
              FilledButton(
                  onPressed: _busy ? null : _submit,
                  child: Text(_busy ? 'Signing in…' : 'Sign in')),
              if (_error.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Text(_error,
                      textAlign: TextAlign.center,
                      style: TextStyle(color: theme.colorScheme.error)),
                ),
              const SizedBox(height: 8),
              TextButton.icon(
                icon: const Icon(Icons.group_rounded),
                label: const Text('Saved accounts'),
                onPressed: () => Navigator.push(context,
                    MaterialPageRoute<void>(builder: (_) => AccountsPage(app: widget.app))),
              ),
              Text('Your password is not saved; you stay signed in.',
                  textAlign: TextAlign.center, style: theme.textTheme.bodySmall),
            ]),
          ),
        ),
    );
  }
}
