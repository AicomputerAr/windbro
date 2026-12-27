import 'package:flutter/material.dart';

import 'controller.dart';
import 'ui/login_page.dart';
import 'ui/shell.dart';
import 'ui/theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const WindBroApp());
}

class WindBroApp extends StatefulWidget {
  const WindBroApp({super.key});
  @override
  State<WindBroApp> createState() => _WindBroAppState();
}

class _WindBroAppState extends State<WindBroApp> {
  final app = AppController();
  final _messenger = GlobalKey<ScaffoldMessengerState>();

  @override
  void initState() {
    super.initState();
    app.messages.listen(
        (text) => _messenger.currentState?.showSnackBar(SnackBar(content: Text(text))));
    app.start();
  }

  final _light = appTheme(Brightness.light), _dark = appTheme(Brightness.dark);

  @override
  Widget build(BuildContext context) => ValueListenableBuilder<bool>(
        valueListenable: app.dark,
        builder: (context, dark, _) => MaterialApp(
          title: 'WindBro',
          debugShowCheckedModeBanner: false,
          scaffoldMessengerKey: _messenger,
          theme: _light,
          darkTheme: _dark,
          themeMode: dark ? ThemeMode.dark : ThemeMode.light,
          home: ListenableBuilder(
            listenable: app,
            builder: (context, _) {
              if (app.loading) return const Splash();
              if (app.session == null) return LoginPage(app: app);
              return Shell(app: app);
            },
          ),
        ),
      );
}
