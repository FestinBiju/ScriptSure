import 'dart:convert';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:phi_mask/api.dart';
import 'package:phi_mask/image_editor.dart';
import 'package:phi_mask/main.dart';
import 'package:phi_mask/models.dart';

void main() {
  testWidgets(
    'date reading review states it is kept visible, separate from name masks',
    (tester) async {
      final reviews = [
        HandwritingReview(
          kind: 'DATE',
          original: '251412024',
          reading: '25/4/2024',
          alternatives: [],
          applied: true,
          reason: 'Date separators were inferred; verify against the image.',
        ),
        HandwritingReview(
          kind: 'NAME',
          original: 'Jahn',
          reading: 'Jahn',
          alternatives: ['John'],
          applied: false,
          reason: 'Readers disagree; compare this field with the image.',
        ),
      ];
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: HandwritingReviewList(reviews: reviews)),
        ),
      );
      await tester.tap(find.text('Check handwriting (2)'));
      await tester.pumpAndSettle();
      expect(find.text('Date · kept visible'), findsOneWidget);
      expect(find.text('Name · masked'), findsOneWidget);
      expect(find.text('25/4/2024'), findsOneWidget);
      expect(find.text('First reading: 251412024'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('upload flow is usable at mobile width', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final api = PhiApi(
      client: MockClient((_) async => http.Response('{"status":"ready"}', 200)),
      baseUrl: 'http://localhost',
    );
    await tester.pumpWidget(MaterialApp(home: Workspace(api: api)));
    await tester.pump();
    expect(find.text('Choose images'), findsOneWidget);
    expect(find.text('ScriptSure'), findsOneWidget);
    expect(find.text('Local processing · English'), findsNothing);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
  });

  test(
    'a partial-batch error is shown instead of accepting an unmasked image',
    () async {
      final api = PhiApi(
        client: MockClient(
          (_) async => http.Response(
            jsonEncode({
              'documents': [
                {'status': 'error', 'error': 'Invalid image'},
              ],
            }),
            200,
          ),
        ),
        baseUrl: 'http://localhost',
      );
      await expectLater(
        api.process(UploadDocument(name: 'bad.png', bytes: Uint8List(0))),
        throwsA(
          isA<ApiException>().having(
            (e) => e.message,
            'message',
            'Invalid image',
          ),
        ),
      );
      api.close();
    },
  );

  testWidgets(
    'manual mask destroys pixels while retaining the rest of the image',
    (tester) async {
      await tester.runAsync(() async {
        final recorder = ui.PictureRecorder();
        final canvas = Canvas(recorder);
        canvas.drawRect(
          const Rect.fromLTWH(0, 0, 20, 20),
          Paint()..color = Colors.white,
        );
        final picture = recorder.endRecording();
        final source = await picture.toImage(20, 20);
        final sourceData = await source.toByteData(
          format: ui.ImageByteFormat.png,
        );
        final masked = await applyPixelMask(
          sourceData!.buffer.asUint8List(),
          const Rect.fromLTWH(.25, .25, .5, .5),
        );
        final codec = await ui.instantiateImageCodec(masked);
        final frame = await codec.getNextFrame();
        final pixels = (await frame.image.toByteData())!.buffer.asUint8List();
        expect(pixels.sublist((10 * 20 + 10) * 4, (10 * 20 + 10) * 4 + 4), [
          0,
          0,
          0,
          255,
        ]);
        expect(pixels.sublist(0, 4), [255, 255, 255, 255]);
        frame.image.dispose();
        codec.dispose();
        source.dispose();
        picture.dispose();
      });
    },
  );
}
