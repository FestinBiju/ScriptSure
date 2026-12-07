import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:phi_mask/api.dart';
import 'package:phi_mask/main.dart';
import 'package:phi_mask/models.dart';

final _image = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC',
);

MaskResult _result() => MaskResult(
  image: _image,
  text: 'Patient name: Example',
  maskedText: 'Patient name: [NAME]',
  entities: [PhiEntity(kind: 'NAME', text: 'Example')],
  warnings: [],
  milliseconds: 100,
  width: 1,
  height: 1,
  needsReview: false,
);

final class _PickedImage extends PlatformFile {
  _PickedImage(this.name, {this.size = 100});

  @override
  final String name;
  final int size;

  @override
  Future<int?> length() async => size;

  @override
  Future<Uint8List> readAsBytes() async => _image;

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

class _Picker extends FilePickerPlatform {
  List<PlatformFile> files = [];

  @override
  Future<List<PlatformFile>> pickFiles({
    String? dialogTitle,
    String? initialDirectory,
    FileType type = FileType.any,
    List<String>? allowedExtensions,
    Function(FilePickerStatus)? onFileLoading,
    int compressionQuality = 0,
    AndroidOptions androidOptions = const AndroidOptions(),
    DarwinOptions darwinOptions = const DarwinOptions(),
    WindowsOptions windowsOptions = const WindowsOptions(),
    LinuxOptions linuxOptions = const LinuxOptions(),
    WebOptions webOptions = const WebOptions(),
  }) async => files;
}

class _Api extends PhiApi {
  String status = 'ready';
  final requests = <String>[];
  final responses = <Completer<MaskResult>>[];
  final firstRequest = Completer<void>();

  @override
  Future<Map<String, dynamic>> health() async {
    if (status == 'offline') throw ApiException('Backend unavailable');
    return {'status': status};
  }

  @override
  Future<MaskResult> process(UploadDocument document) {
    requests.add(document.name);
    final response = Completer<MaskResult>();
    responses.add(response);
    if (!firstRequest.isCompleted) firstRequest.complete();
    return response.future;
  }
}

void main() {
  late _Picker picker;
  late FilePickerPlatform originalPicker;
  late _Api api;

  setUp(() {
    originalPicker = FilePickerPlatform.instance;
    picker = _Picker();
    FilePickerPlatform.instance = picker;
    api = _Api();
  });

  tearDown(() {
    FilePickerPlatform.instance = originalPicker;
    api.close();
  });

  Future<void> openWorkspace(WidgetTester tester) async {
    await tester.pumpWidget(MaterialApp(home: Workspace(api: api)));
    await tester.pumpAndSettle();
  }

  testWidgets('uploads process in order and added images start automatically', (
    tester,
  ) async {
    picker.files = [_PickedImage('first.png'), _PickedImage('second.png')];
    await openWorkspace(tester);
    await tester.tap(find.text('Choose images'));
    await tester.pumpAndSettle();

    expect(api.requests, ['first.png']);
    expect(find.text('Processing 1 of 2…'), findsOneWidget);
    expect(
      find.ancestor(
        of: find.text('Extract & mask'),
        matching: find.byWidgetPredicate((w) => w is ButtonStyleButton),
      ),
      findsNothing,
    );

    // A readiness poll during processing must not start a duplicate batch.
    await tester.pump(const Duration(seconds: 5));
    expect(api.requests, ['first.png']);
    api.responses[0].complete(_result());
    await tester.pumpAndSettle();
    expect(api.requests, ['first.png', 'second.png']);
    expect(find.text('Processing 2 of 2…'), findsOneWidget);
    api.responses[1].complete(_result());
    await tester.pumpAndSettle();
    expect(find.text('Processed'), findsNWidgets(2));

    picker.files = [_PickedImage('third.png')];
    await tester.tap(find.text('Add images'));
    await tester.pumpAndSettle();
    expect(api.requests, ['first.png', 'second.png', 'third.png']);
    api.responses[2].complete(_result());
    await tester.pumpAndSettle();
    expect(find.text('Download all (3)'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
  });

  for (final status in ['loading', 'offline']) {
    testWidgets('uploads wait while $status and start when ready', (
      tester,
    ) async {
      api.status = status;
      picker.files = [_PickedImage('waiting.png')];
      await openWorkspace(tester);
      await tester.tap(find.text('Choose images'));
      await tester.pumpAndSettle();
      expect(api.requests, isEmpty);
      expect(find.text('Queued'), findsOneWidget);

      api.status = 'ready';
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();
      expect(api.requests, ['waiting.png']);
      api.responses.single.complete(_result());
      await tester.pumpAndSettle();
      await tester.pump(const Duration(seconds: 5));
      expect(api.requests, ['waiting.png']);
      expect(find.text('Processed'), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox());
    });
  }

  testWidgets('failed images wait for retry while other uploads continue', (
    tester,
  ) async {
    picker.files = [_PickedImage('failed.png'), _PickedImage('good.png')];
    await openWorkspace(tester);
    await tester.tap(find.text('Choose images'));
    await tester.pumpAndSettle();
    api.responses[0].completeError(ApiException('Please retry this image.'));
    await tester.pumpAndSettle();
    expect(api.requests, ['failed.png', 'good.png']);
    api.responses[1].complete(_result());
    await tester.pumpAndSettle();
    expect(find.text('Retry failed images'), findsOneWidget);

    await tester.pump(const Duration(seconds: 5));
    expect(api.requests, ['failed.png', 'good.png']);
    picker.files = [_PickedImage('new.png')];
    await tester.tap(find.text('Add images'));
    await tester.pumpAndSettle();
    expect(api.requests, ['failed.png', 'good.png', 'new.png']);
    api.responses[2].complete(_result());
    await tester.pumpAndSettle();

    await tester.tap(find.text('Retry failed images'));
    await tester.pumpAndSettle();
    expect(api.requests, ['failed.png', 'good.png', 'new.png', 'failed.png']);
    api.responses[3].complete(_result());
    await tester.pumpAndSettle();
    expect(find.text('Retry failed images'), findsNothing);
    expect(find.text('Processed'), findsNWidgets(3));
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('cancelled and rejected uploads do not trigger processing', (
    tester,
  ) async {
    await openWorkspace(tester);
    await tester.tap(find.text('Choose images'));
    await tester.pumpAndSettle();
    expect(api.requests, isEmpty);

    picker.files = [_PickedImage('large.png', size: 16 * 1024 * 1024)];
    await tester.tap(find.text('Choose images'));
    await tester.pumpAndSettle();
    expect(api.requests, isEmpty);

    picker.files.add(_PickedImage('valid.png'));
    await tester.tap(find.text('Choose images'));
    await tester.pumpAndSettle();
    expect(api.requests, ['valid.png']);
    expect(
      find.text('large.png: choose an image smaller than 15 MB.'),
      findsOneWidget,
    );
    api.responses.single.complete(_result());
    await tester.pumpAndSettle();
    expect(
      find.text('large.png: choose an image smaller than 15 MB.'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
  });

  testWidgets('the bundled example also processes without another click', (
    tester,
  ) async {
    await openWorkspace(tester);
    await tester.runAsync(() async {
      await tester.tap(find.text('Try an example'));
      await api.firstRequest.future;
      api.responses.single.complete(_result());
      await api.responses.single.future;
    });
    expect(api.requests, ['example.png']);
    await tester.pumpAndSettle();
    expect(find.text('Processed'), findsOneWidget);
    expect(find.text('Download image'), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tester.pumpWidget(const SizedBox());
  });
}
