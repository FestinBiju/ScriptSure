import 'dart:async';
import 'package:archive/archive.dart';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'api.dart';
import 'download.dart';
import 'image_editor.dart';
import 'models.dart';

const ink = Color(0xFF1D3438);
const teal = Color(0xFF16756C);
const muted = Color(0xFF627477);
const border = Color(0xFFDFE6E6);
const paper = Color(0xFFF6F8F8);

void main() => runApp(const PhiMaskApp());

class PhiMaskApp extends StatelessWidget {
  const PhiMaskApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'ScriptSure',
    debugShowCheckedModeBanner: false,
    theme: ThemeData(
      useMaterial3: true,
      colorScheme: ColorScheme.fromSeed(seedColor: teal, surface: Colors.white),
      scaffoldBackgroundColor: paper,
      fontFamily: 'RobotoLocal',
      textTheme: const TextTheme(
        bodyMedium: TextStyle(color: ink, height: 1.5),
        bodyLarge: TextStyle(color: ink, height: 1.5),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: teal,
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 18),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 18),
          side: const BorderSide(color: border),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
        ),
      ),
      dividerColor: border,
    ),
    home: const Workspace(),
  );
}

class Workspace extends StatefulWidget {
  const Workspace({super.key, this.api});
  final PhiApi? api;
  @override
  State<Workspace> createState() => _WorkspaceState();
}

class _WorkspaceState extends State<Workspace> {
  late final PhiApi api;
  final List<UploadDocument> documents = [];
  Timer? healthTimer;
  String health = 'checking';
  String pipelineMode = '';
  bool checkingHealth = false;
  bool processing = false;
  bool picking = false;
  bool savingMask = false;
  int selected = 0;
  String? notice;

  @override
  void initState() {
    super.initState();
    api = widget.api ?? PhiApi();
    checkHealth();
    healthTimer = Timer.periodic(
      const Duration(seconds: 5),
      (_) => checkHealth(),
    );
  }

  Future<void> checkHealth() async {
    if (checkingHealth) return;
    checkingHealth = true;
    try {
      final result = await api.health();
      if (mounted) {
        setState(() {
          health = result['status'] as String? ?? 'error';
          pipelineMode = result['pipeline_mode'] as String? ?? '';
        });
      }
    } catch (_) {
      if (mounted) setState(() => health = 'offline');
    } finally {
      checkingHealth = false;
    }
    unawaited(processDocuments());
  }

  @override
  void dispose() {
    healthTimer?.cancel();
    api.close();
    super.dispose();
  }

  Future<void> chooseFiles() async {
    if (processing || picking || savingMask || documents.length >= 20) return;
    setState(() => picking = true);
    try {
      final result = await FilePicker.pickFiles(
        type: FileType.custom,
        allowedExtensions: ['png', 'jpg', 'jpeg', 'webp'],
      );
      if (!mounted || result.isEmpty) return;
      final rejected = <String>[];
      final accepted = <UploadDocument>[];
      var totalBytes = documents.fold<int>(0, (sum, d) => sum + d.bytes.length);
      for (final file in result) {
        if (documents.length + accepted.length >= 20) {
          rejected.add('You can add up to 20 images.');
          break;
        }
        final size = await file.length();
        if (size == null || size > 15 * 1024 * 1024) {
          rejected.add('${file.name}: choose an image smaller than 15 MB.');
          continue;
        }
        if (totalBytes + size > 80 * 1024 * 1024) {
          rejected.add('The batch must be smaller than 80 MB.');
          break;
        }
        final bytes = await file.readAsBytes();
        if (!mounted) return;
        accepted.add(UploadDocument(name: file.name, bytes: bytes));
        totalBytes += bytes.length;
      }
      setState(() {
        documents.addAll(accepted);
        notice = rejected.isEmpty ? null : rejected.join('\n');
      });
    } catch (_) {
      if (mounted) {
        setState(
          () => notice = 'Could not open these files. Please try again.',
        );
      }
    } finally {
      if (mounted) {
        setState(() => picking = false);
        unawaited(processDocuments());
      }
    }
  }

  Future<void> loadExample() async {
    if (processing || picking || savingMask || documents.isNotEmpty) return;
    setState(() => picking = true);
    try {
      final bytes = await rootBundle.load('assets/example.png');
      if (!mounted) return;
      setState(() {
        documents.add(
          UploadDocument(
            name: 'example.png',
            bytes: bytes.buffer.asUint8List(),
          ),
        );
        selected = documents.length - 1;
        notice = null;
      });
    } catch (_) {
      if (mounted) {
        setState(
          () => notice = 'Could not load the example. Please choose an image.',
        );
      }
    } finally {
      if (mounted) {
        setState(() => picking = false);
        unawaited(processDocuments());
      }
    }
  }

  Future<void> processDocuments() async {
    if (!mounted || processing || picking || savingMask || health != 'ready') {
      return;
    }
    if (!documents.any((d) => d.status == UploadStatus.queued)) return;
    setState(() => processing = true);
    for (final document in documents) {
      if (document.status != UploadStatus.queued) continue;
      if (!mounted) return;
      setState(() {
        document.status = UploadStatus.processing;
        document.error = null;
      });
      try {
        final result = await api.process(document);
        if (!mounted) return;
        setState(() {
          document.result = result;
          document.status = UploadStatus.complete;
          selected = documents.indexOf(document);
        });
      } catch (error) {
        if (!mounted) return;
        setState(() {
          document.error = error is ApiException
              ? error.message
              : 'Processing failed. Please retry.';
          document.status = UploadStatus.error;
        });
      }
    }
    if (mounted) setState(() => processing = false);
  }

  void retryFailedDocuments() {
    setState(() {
      for (final document in documents) {
        if (document.status == UploadStatus.error) {
          document.status = UploadStatus.queued;
          document.error = null;
        }
      }
    });
    unawaited(processDocuments());
  }

  void downloadAll() {
    final archive = Archive();
    for (var i = 0; i < documents.length; i++) {
      final result = documents[i].result;
      if (result != null) {
        archive.addFile(ArchiveFile.bytes(exportName(i), result.image));
      }
    }
    downloadBytes(
      Uint8List.fromList(ZipEncoder().encode(archive)),
      'masked-documents.zip',
      'application/zip',
    );
  }

  String exportName(int index) =>
      'document-${(index + 1).toString().padLeft(3, '0')}-masked.png';

  @override
  Widget build(BuildContext context) {
    final completed = documents
        .where((d) => d.status == UploadStatus.complete)
        .length;
    final attempted = documents
        .where(
          (d) =>
              d.status == UploadStatus.complete ||
              d.status == UploadStatus.error,
        )
        .length;
    final hasFailed = documents.any((d) => d.status == UploadStatus.error);
    final active = documents.isEmpty
        ? null
        : documents[selected.clamp(0, documents.length - 1)];
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 28),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 1120),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    pipelineMode.startsWith('vlm-')
                        ? 'ScriptSure · Local VLM'
                        : 'ScriptSure',
                    style: const TextStyle(
                      fontSize: 32,
                      fontWeight: FontWeight.w700,
                      letterSpacing: -1,
                      color: ink,
                    ),
                  ),
                  const SizedBox(height: 10),
                  const Text(
                    'Remove patient information from medical images.',
                    style: TextStyle(fontSize: 16, color: muted),
                  ),
                  const SizedBox(height: 25),
                  Wrap(
                    spacing: 18,
                    runSpacing: 10,
                    children: [
                      StepLabel(
                        number: '1',
                        label: 'Upload images',
                        active: !processing && completed == 0,
                      ),
                      StepLabel(
                        number: '2',
                        label: 'Extract & mask',
                        active: processing,
                      ),
                      StepLabel(
                        number: '3',
                        label: 'Review & download',
                        active: !processing && completed > 0,
                      ),
                    ],
                  ),
                  const SizedBox(height: 24),
                  Surface(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          if (documents.isEmpty) ...[
                            const Icon(
                              Icons.upload_file_outlined,
                              size: 32,
                              color: teal,
                            ),
                            const SizedBox(height: 14),
                            const Text(
                              'Add your documents',
                              style: TextStyle(
                                fontSize: 19,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                            const SizedBox(height: 7),
                            const Text(
                              'Printed, handwritten, or both. One image or a batch.',
                              style: TextStyle(color: muted),
                            ),
                            const SizedBox(height: 20),
                          ],
                          Wrap(
                            spacing: 12,
                            runSpacing: 12,
                            crossAxisAlignment: WrapCrossAlignment.center,
                            children: [
                              OutlinedButton.icon(
                                onPressed:
                                    processing ||
                                        picking ||
                                        savingMask ||
                                        documents.length >= 20
                                    ? null
                                    : chooseFiles,
                                icon: const Icon(
                                  Icons.add_photo_alternate_outlined,
                                  size: 19,
                                ),
                                label: Text(
                                  picking
                                      ? 'Opening files…'
                                      : documents.isEmpty
                                      ? 'Choose images'
                                      : 'Add images',
                                ),
                              ),
                              if (documents.isEmpty)
                                TextButton(
                                  onPressed: picking ? null : loadExample,
                                  child: const Text('Try an example'),
                                ),
                              if (processing)
                                Text(
                                  'Processing ${attempted + 1} of ${documents.length}…',
                                  style: const TextStyle(color: teal),
                                ),
                              if (hasFailed && !processing)
                                OutlinedButton.icon(
                                  onPressed:
                                      !picking &&
                                          !savingMask &&
                                          health == 'ready'
                                      ? retryFailedDocuments
                                      : null,
                                  icon: const Icon(Icons.refresh, size: 18),
                                  label: const Text('Retry failed images'),
                                ),
                              if (completed > 1)
                                OutlinedButton.icon(
                                  onPressed: processing || savingMask
                                      ? null
                                      : downloadAll,
                                  icon: const Icon(
                                    Icons.download_outlined,
                                    size: 19,
                                  ),
                                  label: Text('Download all ($completed)'),
                                ),
                              if (documents.isNotEmpty)
                                TextButton(
                                  onPressed: processing || picking || savingMask
                                      ? null
                                      : () => setState(() {
                                          documents.clear();
                                          selected = 0;
                                          notice = null;
                                        }),
                                  child: const Text('Clear'),
                                ),
                            ],
                          ),
                          const SizedBox(height: 14),
                          const Text(
                            'PNG, JPG, WebP · Up to 20 images · 15 MB per image',
                            style: TextStyle(fontSize: 12, color: muted),
                          ),
                          if (health != 'ready')
                            Padding(
                              padding: const EdgeInsets.only(top: 14),
                              child: HealthLabel(
                                status: health,
                                onRetry: checkHealth,
                              ),
                            ),
                          if (notice != null)
                            Padding(
                              padding: const EdgeInsets.only(top: 14),
                              child: MessageBox(text: notice!),
                            ),
                          if (documents.isNotEmpty) ...[
                            const SizedBox(height: 18),
                            const Divider(height: 1),
                            const SizedBox(height: 6),
                            for (var i = 0; i < documents.length; i++)
                              DocumentRow(
                                document: documents[i],
                                selected: selected == i,
                                onTap: () {
                                  if (!savingMask) setState(() => selected = i);
                                },
                                onRemove: processing || picking || savingMask
                                    ? null
                                    : () => setState(() {
                                        documents.removeAt(i);
                                        selected = selected.clamp(
                                          0,
                                          documents.isEmpty
                                              ? 0
                                              : documents.length - 1,
                                        );
                                      }),
                              ),
                          ],
                        ],
                      ),
                    ),
                  ),
                  if (processing)
                    Padding(
                      padding: const EdgeInsets.only(top: 16),
                      child: LinearProgressIndicator(
                        value: attempted / documents.length,
                        minHeight: 3,
                      ),
                    ),
                  if (active?.error != null)
                    Padding(
                      padding: const EdgeInsets.only(top: 20),
                      child: MessageBox(text: active!.error!),
                    ),
                  if (active?.result != null) ...[
                    const SizedBox(height: 28),
                    ResultView(
                      onMaskBusy: (busy) => setState(() => savingMask = busy),
                      key: ObjectKey(active),
                      document: active!,
                      onDownload: () => downloadBytes(
                        active.result!.image,
                        exportName(selected),
                        'image/png',
                      ),
                    ),
                  ],
                  const SizedBox(height: 30),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class ResultView extends StatefulWidget {
  const ResultView({
    super.key,
    required this.document,
    required this.onDownload,
    required this.onMaskBusy,
  });
  final UploadDocument document;
  final VoidCallback onDownload;
  final ValueChanged<bool> onMaskBusy;
  @override
  State<ResultView> createState() => _ResultViewState();
}

class _ResultViewState extends State<ResultView> {
  bool editing = false;
  bool restoring = false;
  bool savingMask = false;
  String textTab = 'phi';
  String? maskError;
  int? reviewIndex;
  Future<void> addMask(Rect rect) async {
    widget.onMaskBusy(true);
    setState(() {
      savingMask = true;
      maskError = null;
    });
    try {
      final result = widget.document.result!;
      final bytes = restoring
          ? await restorePixelArea(
              result.image,
              widget.document.bytes,
              rect,
              result.manualRegions,
            )
          : await applyPixelMask(result.image, rect);
      result.image = bytes;
      result.imageEdited = true;
      if (!restoring) {
        result.manualMasks++;
        result.manualRegions.add(rect);
      }
      if (mounted) setState(() {});
    } catch (_) {
      if (mounted) {
        setState(
          () => maskError =
              'The image edit could not be saved. Check its orientation and retry.',
        );
      }
    } finally {
      if (mounted) {
        setState(() => savingMask = false);
        widget.onMaskBusy(false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final result = widget.document.result!;
    final area = reviewIndex != null && reviewIndex! < result.reviewAreas.length
        ? result.reviewAreas[reviewIndex!]
        : null;
    final focusRegion = area != null && area.box.length == 4
        ? Rect.fromLTRB(
            (area.box[0] / result.width).clamp(0, 1),
            (area.box[1] / result.height).clamp(0, 1),
            ((area.box[2] + 1) / result.width).clamp(0, 1),
            ((area.box[3] + 1) / result.height).clamp(0, 1),
          )
        : null;
    final imagePanel = Surface(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 12,
              runSpacing: 10,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                const Text(
                  'Masked image',
                  style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
                ),
                TextButton.icon(
                  onPressed: savingMask
                      ? null
                      : () => setState(() {
                          editing = !editing || restoring;
                          restoring = false;
                        }),
                  icon: Icon(
                    editing ? Icons.check : Icons.crop_square,
                    size: 17,
                  ),
                  label: Text(
                    editing && !restoring ? 'Done adding masks' : 'Add mask',
                  ),
                ),
                TextButton(
                  onPressed: savingMask
                      ? null
                      : () => setState(() {
                          editing = !editing || !restoring;
                          restoring = editing;
                        }),
                  child: Text(restoring ? 'Done restoring' : 'Restore area'),
                ),
              ],
            ),
            if (editing)
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: Text(
                  restoring
                      ? 'Drag to restore original text. This can reveal patient details. Added manual masks remain.'
                      : 'Drag over any remaining information to cover it.',
                  style: const TextStyle(fontSize: 12, color: teal),
                ),
              ),
            if (maskError != null) MessageBox(text: maskError!),
            const SizedBox(height: 10),
            ClipRect(
              child: MaskImage(
                bytes: result.image,
                width: result.width,
                height: result.height,
                editing: editing,
                onMask: addMask,
                focusRegion: focusRegion,
              ),
            ),
            if (result.reviewAreas.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  TextButton.icon(
                    onPressed: () =>
                        setState(() => reviewIndex = area == null ? 0 : null),
                    icon: const Icon(Icons.center_focus_strong, size: 18),
                    label: Text(
                      area == null
                          ? 'Show areas to check (${result.reviewAreas.length})'
                          : 'Hide highlight',
                    ),
                  ),
                  if (area != null) ...[
                    Text(
                      'Area ${reviewIndex! + 1} of ${result.reviewAreas.length}',
                    ),
                    IconButton(
                      tooltip: 'Previous review area',
                      onPressed: () => setState(
                        () => reviewIndex =
                            (reviewIndex! - 1 + result.reviewAreas.length) %
                            result.reviewAreas.length,
                      ),
                      icon: const Icon(Icons.chevron_left),
                    ),
                    IconButton(
                      tooltip: 'Next review area',
                      onPressed: () => setState(
                        () => reviewIndex =
                            (reviewIndex! + 1) % result.reviewAreas.length,
                      ),
                      icon: const Icon(Icons.chevron_right),
                    ),
                  ],
                ],
              ),
              if (area != null)
                Text(
                  area.reason,
                  style: const TextStyle(fontSize: 12, color: muted),
                ),
            ],
            const SizedBox(height: 18),
            Wrap(
              spacing: 12,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                FilledButton.icon(
                  onPressed: savingMask ? null : widget.onDownload,
                  icon: const Icon(Icons.download_outlined, size: 18),
                  label: const Text('Download image'),
                ),
                if (result.manualMasks > 0)
                  Text(
                    '${result.manualMasks} manual mask(s)',
                    style: const TextStyle(fontSize: 12, color: muted),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
    final textPanel = Surface(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              result.textScope == 'detected_fields'
                  ? 'Detected fields'
                  : 'Extracted information',
              style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
            ),
            if (result.pipelineMode.startsWith('vlm-'))
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(
                  '${result.pipelineMode == 'vlm-direct' ? 'Local visual review' : 'Local visual review with text boundaries'} · Experimental\n'
                  'Detected fields are not a full transcript. Review all masks and remaining text.',
                  style: const TextStyle(fontSize: 12, color: muted),
                ),
              ),
            const SizedBox(height: 7),
            Text(
              '${result.entities.length} PHI item(s) · ${(result.milliseconds / 1000).toStringAsFixed(1)} s',
              style: const TextStyle(fontSize: 12, color: muted),
            ),
            const SizedBox(height: 18),
            Wrap(
              spacing: 7,
              runSpacing: 8,
              children: [
                for (final item in [
                  (
                    'phi',
                    result.textScope == 'detected_fields'
                        ? 'Masked fields'
                        : 'Detected PHI',
                  ),
                  (
                    'raw',
                    result.textScope == 'detected_fields'
                        ? 'Field readings'
                        : 'Full text',
                  ),
                  (
                    'masked',
                    result.textScope == 'detected_fields'
                        ? 'Field decisions'
                        : 'Masked text',
                  ),
                ])
                  ChoiceChip(
                    label: Text(item.$2, style: const TextStyle(fontSize: 12)),
                    selected: textTab == item.$1,
                    onSelected: (_) => setState(() => textTab = item.$1),
                    showCheckmark: false,
                    selectedColor: const Color(0xFFE5F2EF),
                    side: const BorderSide(color: border),
                  ),
              ],
            ),
            const SizedBox(height: 20),
            if (textTab == 'phi')
              if (result.entities.isEmpty)
                Text(
                  result.textScope == 'detected_fields'
                      ? 'No automatic masks were applied. Inspect the image and highlighted areas.'
                      : 'No PHI was detected. Review the image for anything missed.',
                  style: const TextStyle(color: muted),
                )
              else
                for (final entity in result.entities)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          entity.label.toUpperCase(),
                          style: const TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            color: teal,
                            letterSpacing: 1,
                          ),
                        ),
                        const SizedBox(height: 4),
                        SelectableText(
                          entity.text,
                          style: const TextStyle(fontSize: 14, color: ink),
                        ),
                      ],
                    ),
                  )
            else
              SelectableText(
                (textTab == 'raw' ? result.text : result.maskedText).isEmpty
                    ? 'No readable text was found.'
                    : textTab == 'raw'
                    ? result.text
                    : result.maskedText,
                style: const TextStyle(fontSize: 13, height: 1.7, color: ink),
              ),
            if (result.imageEdited)
              const Padding(
                padding: EdgeInsets.only(top: 14),
                child: Text(
                  'Image edits change pixels only. These fields show the original automatic result.',
                  style: TextStyle(fontSize: 12, color: muted),
                ),
              ),
            if (textTab != 'masked' && result.handwritingReviews.isNotEmpty)
              HandwritingReviewList(reviews: result.handwritingReviews),
            for (final warning in result.warnings)
              Padding(
                padding: const EdgeInsets.only(top: 14),
                child: MessageBox(text: warning),
              ),
          ],
        ),
      ),
    );
    return LayoutBuilder(
      builder: (context, constraints) => constraints.maxWidth > 800
          ? Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(flex: 6, child: imagePanel),
                const SizedBox(width: 20),
                Expanded(flex: 4, child: textPanel),
              ],
            )
          : Column(
              children: [imagePanel, const SizedBox(height: 18), textPanel],
            ),
    );
  }
}

class HandwritingReviewList extends StatelessWidget {
  const HandwritingReviewList({super.key, required this.reviews});
  final List<HandwritingReview> reviews;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 12),
    child: ExpansionTile(
      tilePadding: EdgeInsets.zero,
      childrenPadding: EdgeInsets.zero,
      title: Text(
        'Check handwriting (${reviews.length})',
        style: const TextStyle(fontSize: 13),
      ),
      subtitle: const Text(
        'Compare these readings with the image.',
        style: TextStyle(fontSize: 12, color: muted),
      ),
      children: [
        for (final review in reviews)
          Padding(
            padding: const EdgeInsets.only(bottom: 16),
            child: Align(
              alignment: Alignment.centerLeft,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    switch (review.kind) {
                      'DATE' => 'Date · kept visible',
                      'NAME' => 'Name · masked',
                      'GEOGRAPHIC' => 'Address or location · masked',
                      'PHONE' => 'Phone · masked',
                      'SSN' => 'SSN · masked',
                      'IDENTIFIER' => 'Patient ID · masked',
                      _ => 'Handwritten text · check transcription',
                    },
                    style: const TextStyle(
                      fontSize: 11,
                      fontWeight: FontWeight.w700,
                      color: teal,
                    ),
                  ),
                  const SizedBox(height: 4),
                  SelectableText(
                    review.reading,
                    style: const TextStyle(fontSize: 14),
                  ),
                  if (review.applied)
                    Text(
                      'First reading: ${review.original}',
                      style: const TextStyle(fontSize: 12, color: muted),
                    ),
                  if (review.alternatives.isNotEmpty)
                    Text(
                      'Other readings: ${review.alternatives.join(' / ')}',
                      style: const TextStyle(fontSize: 12, color: muted),
                    ),
                  const SizedBox(height: 4),
                  Text(
                    review.reason,
                    style: const TextStyle(fontSize: 12, color: muted),
                  ),
                ],
              ),
            ),
          ),
      ],
    ),
  );
}

class DocumentRow extends StatelessWidget {
  const DocumentRow({
    super.key,
    required this.document,
    required this.selected,
    required this.onTap,
    this.onRemove,
  });
  final UploadDocument document;
  final bool selected;
  final VoidCallback onTap;
  final VoidCallback? onRemove;
  @override
  Widget build(BuildContext context) {
    final (icon, label, color) = switch (document.status) {
      UploadStatus.queued => (Icons.image_outlined, 'Queued', muted),
      UploadStatus.processing => (Icons.hourglass_top, 'Processing', teal),
      UploadStatus.complete => (
        Icons.check_circle_outline,
        document.result?.needsReview == true ? 'Review needed' : 'Processed',
        teal,
      ),
      UploadStatus.error => (
        Icons.error_outline,
        'Failed',
        const Color(0xFFAD4937),
      ),
    };
    return Material(
      color: selected ? const Color(0xFFF0F6F5) : Colors.transparent,
      borderRadius: BorderRadius.circular(6),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(6),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(10, 8, 0, 8),
          child: Row(
            children: [
              Icon(icon, size: 18, color: color),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  document.name,
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontSize: 13),
                ),
              ),
              const SizedBox(width: 8),
              Text(label, style: TextStyle(fontSize: 11, color: color)),
              IconButton(
                onPressed: onRemove,
                tooltip: 'Remove image',
                iconSize: 16,
                icon: const Icon(Icons.close),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class Surface extends StatelessWidget {
  const Surface({super.key, required this.child});
  final Widget child;
  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    decoration: BoxDecoration(
      color: Colors.white,
      border: Border.all(color: border),
      borderRadius: BorderRadius.circular(12),
    ),
    child: child,
  );
}

class MessageBox extends StatelessWidget {
  const MessageBox({super.key, required this.text});
  final String text;
  @override
  Widget build(BuildContext context) => Container(
    width: double.infinity,
    padding: const EdgeInsets.all(12),
    decoration: BoxDecoration(
      color: const Color(0xFFFFF7E8),
      borderRadius: BorderRadius.circular(7),
    ),
    child: Text(
      text,
      style: const TextStyle(
        fontSize: 12,
        color: Color(0xFF785522),
        height: 1.5,
      ),
    ),
  );
}

class StepLabel extends StatelessWidget {
  const StepLabel({
    super.key,
    required this.number,
    required this.label,
    required this.active,
  });
  final String number;
  final String label;
  final bool active;
  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Container(
        width: 24,
        height: 24,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: active ? teal : const Color(0xFFE8EEEE),
          shape: BoxShape.circle,
        ),
        child: Text(
          number,
          style: TextStyle(fontSize: 11, color: active ? Colors.white : muted),
        ),
      ),
      const SizedBox(width: 8),
      Text(
        label,
        style: TextStyle(
          fontSize: 12,
          color: active ? ink : muted,
          fontWeight: active ? FontWeight.w600 : FontWeight.w400,
        ),
      ),
    ],
  );
}

class HealthLabel extends StatelessWidget {
  const HealthLabel({super.key, required this.status, required this.onRetry});
  final String status;
  final VoidCallback onRetry;
  @override
  Widget build(BuildContext context) {
    final label = switch (status) {
      'loading' => 'Loading local models…',
      'checking' => 'Connecting to backend…',
      'error' => 'Model setup failed',
      _ => 'Backend unavailable',
    };
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          Icons.circle,
          size: 7,
          color: status == 'ready' ? teal : const Color(0xFFA57530),
        ),
        const SizedBox(width: 7),
        Text(label, style: const TextStyle(fontSize: 12, color: muted)),
        if (status == 'offline' || status == 'error')
          IconButton(
            onPressed: onRetry,
            tooltip: 'Retry connection',
            icon: const Icon(Icons.refresh, size: 17),
          ),
      ],
    );
  }
}
