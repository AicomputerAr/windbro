/// The same rules as quota.py. Only the server's figures are used.
library;

const mb = 1024 * 1024;
const gb = 1024 * mb;

/// Bytes left; null if unlimited or unknown.
int? remaining(int used, int? maximum) {
  if (maximum == null || maximum < 0) return null;
  return used >= maximum ? 0 : maximum - used;
}

String fmtBytes(int n) =>
    n >= gb ? '${(n / gb).toStringAsFixed(2)} GB' : '${(n / mb).toStringAsFixed(0)} MB';

Duration pollInterval(int? left, int threshold) {
  if (left == null) return const Duration(minutes: 10);
  if (left > threshold + gb) return const Duration(minutes: 2);
  if (left > threshold + 300 * mb) return const Duration(seconds: 45);
  return const Duration(seconds: 20);
}
