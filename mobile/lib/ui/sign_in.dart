/// Token, then the puzzle (solved by the person) if asked, then the session.
library;

import 'package:flutter/material.dart';

import '../controller.dart';
import '../core/accounts.dart';
import 'captcha_dialog.dart';

/// Returns false if the person cancelled the puzzle. Throws on failure.
Future<bool> signIn(BuildContext context, AppController app, String user, String password,
    {String? code, Account? into, bool keepPassword = false}) async {
  final token = await app.requestToken(user, password);
  CaptchaAnswer? answer;
  if (token.captcha != null) {
    if (!context.mounted) return false;
    answer = await showCaptcha(context, token.captcha!);
    if (answer == null) return false;
  }
  await app.finishSignIn(user, password, token,
      solution: answer?.solution, xs: answer?.xs, ys: answer?.ys, code: code, into: into, keepPassword: keepPassword);
  return true;
}
