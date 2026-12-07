import 'dart:typed_data';
import 'dart:ui' as ui;
import 'package:flutter/material.dart';

/// An explicit user correction restores original pixels in the chosen rectangle.
/// Previously added manual masks remain opaque, even when they overlap it.
Future<Uint8List> restorePixelArea(
  Uint8List currentBytes,
  Uint8List originalBytes,
  Rect normalized,
  List<Rect> manualMasks,
) async {
  final currentCodec = await ui.instantiateImageCodec(currentBytes);
  final originalCodec = await ui.instantiateImageCodec(originalBytes);
  final current = (await currentCodec.getNextFrame()).image;
  final original = (await originalCodec.getNextFrame()).image;
  try {
    if (current.width != original.width || current.height != original.height) {
      throw StateError('Image orientation differs; restoring is unavailable.');
    }
    Rect pixels(Rect area) => Rect.fromLTRB(
      (area.left * current.width).floorToDouble(),
      (area.top * current.height).floorToDouble(),
      (area.right * current.width).ceilToDouble(),
      (area.bottom * current.height).ceilToDouble(),
    );
    final recorder = ui.PictureRecorder();
    final canvas = Canvas(recorder);
    canvas.drawImage(current, Offset.zero, Paint());
    canvas.save();
    canvas.clipRect(pixels(normalized), doAntiAlias: false);
    canvas.drawColor(Colors.white, BlendMode.srcOver);
    canvas.drawImage(original, Offset.zero, Paint());
    canvas.restore();
    for (final mask in manualMasks) {
      canvas.drawRect(
        pixels(mask),
        Paint()
          ..color = Colors.black
          ..isAntiAlias = false,
      );
    }
    final picture = recorder.endRecording();
    final output = await picture.toImage(current.width, current.height);
    final data = await output.toByteData(format: ui.ImageByteFormat.png);
    final result = Uint8List.fromList(data!.buffer.asUint8List());
    output.dispose();
    picture.dispose();
    return result;
  } finally {
    current.dispose();
    original.dispose();
    currentCodec.dispose();
    originalCodec.dispose();
  }
}

/// Flattens each manual mask into the exported pixels.
Future<Uint8List> applyPixelMask(Uint8List bytes, Rect normalized) async {
  final codec = await ui.instantiateImageCodec(bytes);
  final frame = await codec.getNextFrame();
  final image = frame.image;
  final recorder = ui.PictureRecorder();
  final canvas = Canvas(recorder);
  canvas.drawImage(image, Offset.zero, Paint());
  final rect = Rect.fromLTRB(
    (normalized.left * image.width).floorToDouble(),
    (normalized.top * image.height).floorToDouble(),
    (normalized.right * image.width).ceilToDouble(),
    (normalized.bottom * image.height).ceilToDouble(),
  );
  canvas.drawRect(
    rect,
    Paint()
      ..color = Colors.black
      ..isAntiAlias = false,
  );
  final picture = recorder.endRecording();
  final output = await picture.toImage(image.width, image.height);
  final data = await output.toByteData(format: ui.ImageByteFormat.png);
  final result = Uint8List.fromList(data!.buffer.asUint8List());
  output.dispose();
  image.dispose();
  picture.dispose();
  codec.dispose();
  return result;
}

class MaskImage extends StatefulWidget {
  const MaskImage({
    super.key,
    required this.bytes,
    required this.width,
    required this.height,
    required this.editing,
    required this.onMask,
    this.focusRegion,
  });
  final Uint8List bytes;
  final int width;
  final int height;
  final bool editing;
  final Future<void> Function(Rect rect) onMask;
  final Rect? focusRegion;
  @override
  State<MaskImage> createState() => _MaskImageState();
}

class _MaskImageState extends State<MaskImage> {
  Offset? _start;
  Offset? _end;
  bool _saving = false;
  Offset normalized(Offset point, Size size) => Offset(
    (point.dx / size.width).clamp(0, 1),
    (point.dy / size.height).clamp(0, 1),
  );

  Future<void> finish() async {
    if (_start == null || _end == null) return;
    final rect = Rect.fromPoints(_start!, _end!);
    setState(() {
      _start = null;
      _end = null;
    });
    if (rect.width * widget.width < 2 || rect.height * widget.height < 2) {
      return;
    }
    setState(() => _saving = true);
    try {
      await widget.onMask(rect);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) => AspectRatio(
    aspectRatio: widget.width / widget.height,
    child: LayoutBuilder(
      builder: (context, constraints) {
        final size = constraints.biggest;
        return MouseRegion(
          cursor: widget.editing
              ? SystemMouseCursors.precise
              : MouseCursor.defer,
          child: GestureDetector(
            onPanStart: widget.editing && !_saving
                ? (event) => setState(() {
                    _start = normalized(event.localPosition, size);
                    _end = _start;
                  })
                : null,
            onPanUpdate: widget.editing && !_saving
                ? (event) => setState(() {
                    _end = normalized(event.localPosition, size);
                  })
                : null,
            onPanEnd: widget.editing && !_saving ? (_) => finish() : null,
            onPanCancel: () => setState(() {
              _start = null;
              _end = null;
            }),
            child: Stack(
              fit: StackFit.expand,
              children: [
                Image.memory(
                  widget.bytes,
                  fit: BoxFit.fill,
                  gaplessPlayback: true,
                  semanticLabel:
                      'Document with detected patient information masked',
                ),
                if (widget.focusRegion != null)
                  Positioned.fromRect(
                    rect: Rect.fromLTRB(
                      widget.focusRegion!.left * size.width,
                      widget.focusRegion!.top * size.height,
                      widget.focusRegion!.right * size.width,
                      widget.focusRegion!.bottom * size.height,
                    ),
                    child: IgnorePointer(
                      child: Container(
                        key: const ValueKey('review-region-highlight'),
                        decoration: BoxDecoration(
                          border: Border.all(
                            color: Colors.deepOrange,
                            width: 2,
                          ),
                        ),
                      ),
                    ),
                  ),
                if (_start != null && _end != null)
                  Positioned.fromRect(
                    rect: Rect.fromPoints(
                      Offset(_start!.dx * size.width, _start!.dy * size.height),
                      Offset(_end!.dx * size.width, _end!.dy * size.height),
                    ),
                    child: const ColoredBox(color: Colors.black),
                  ),
                if (_saving) const Center(child: CircularProgressIndicator()),
              ],
            ),
          ),
        );
      },
    ),
  );
}
