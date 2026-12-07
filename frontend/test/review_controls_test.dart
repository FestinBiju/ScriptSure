import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:phi_mask/main.dart';
import 'package:phi_mask/models.dart';

void main() {
  testWidgets('review highlights navigate without changing export pixels', (
    tester,
  ) async {
    final bytes = await tester.runAsync(() async {
      final recorder = ui.PictureRecorder();
      Canvas(recorder).drawColor(Colors.white, BlendMode.src);
      final picture = recorder.endRecording();
      final image = await picture.toImage(100, 100);
      final data = await image.toByteData(format: ui.ImageByteFormat.png);
      final bytes = Uint8List.fromList(data!.buffer.asUint8List());
      image.dispose();
      picture.dispose();
      return bytes;
    });
    final result = MaskResult(
      image: bytes!,
      text: '',
      maskedText: '',
      entities: [],
      warnings: [],
      milliseconds: 10,
      width: 100,
      height: 100,
      pipelineMode: 'vlm-direct',
      textScope: 'detected_fields',
      reviewAreas: [
        ReviewArea(
          id: 'first',
          box: [10, 10, 30, 30],
          reason: 'Check missed writing.',
        ),
        ReviewArea(
          id: 'second',
          box: [40, 40, 70, 70],
          reason: 'Check patient role.',
        ),
      ],
    );
    final document = UploadDocument(name: 'fictional.png', bytes: bytes)
      ..result = result;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: SingleChildScrollView(
            child: ResultView(
              document: document,
              onDownload: () {},
              onMaskBusy: (_) {},
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Field readings'), findsOneWidget);
    expect(find.text('Full text'), findsNothing);
    expect(find.text('Masked fields'), findsOneWidget);
    await tester.ensureVisible(find.text('Show areas to check (2)'));
    await tester.tap(find.text('Show areas to check (2)'));
    await tester.pumpAndSettle();
    expect(
      find.byKey(const ValueKey('review-region-highlight')),
      findsOneWidget,
    );
    expect(find.text('Check missed writing.'), findsOneWidget);
    await tester.tap(find.byTooltip('Next review area'));
    await tester.pumpAndSettle();
    expect(find.text('Check patient role.'), findsOneWidget);
    expect(result.image, same(bytes));
    expect(result.manualMasks, 0);
    expect(tester.takeException(), isNull);
  });
}
