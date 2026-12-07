import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:phi_mask/image_editor.dart';

Future<Uint8List> bitmap(Color color) async {
  final recorder = ui.PictureRecorder();
  Canvas(recorder).drawColor(color, BlendMode.src);
  final picture = recorder.endRecording();
  final image = await picture.toImage(20, 20);
  final data = await image.toByteData(format: ui.ImageByteFormat.png);
  final bytes = Uint8List.fromList(data!.buffer.asUint8List());
  image.dispose();
  picture.dispose();
  return bytes;
}

void main() {
  testWidgets('explicit restoration keeps manual masks and untouched pixels', (
    tester,
  ) async {
    await tester.runAsync(() async {
      final original = await bitmap(Colors.blue);
      final current = await bitmap(Colors.black);
      final restored = await restorePixelArea(
        current,
        original,
        const Rect.fromLTWH(0, 0, 0.5, 1),
        [const Rect.fromLTWH(0, 0, 0.25, 0.25)],
      );
      final codec = await ui.instantiateImageCodec(restored);
      final image = (await codec.getNextFrame()).image;
      final pixels = (await image.toByteData(
        format: ui.ImageByteFormat.rawRgba,
      ))!;
      List<int> rgb(int x, int y) =>
          List.generate(3, (c) => pixels.getUint8((y * 20 + x) * 4 + c));
      expect(rgb(2, 2), [0, 0, 0]); // manual mask survives restoration
      expect(rgb(7, 10), [
        33,
        150,
        243,
      ]); // only the selected region is restored
      expect(rgb(15, 10), [0, 0, 0]); // other automatic masks stay opaque
      image.dispose();
      codec.dispose();
    });
  });
}
